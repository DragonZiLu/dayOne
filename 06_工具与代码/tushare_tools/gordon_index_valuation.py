#!/usr/bin/env python3
"""
中证红利指数 (000922.SH) 自下而上戈登估值
===========================================
对每只成分股计算戈登增长模型估值 V = D1 / (r - g)，
按指数权重聚合，判断指数整体高估/低估程度。

用法：
  python gordon_index_valuation.py
  python gordon_index_valuation.py --index 000922.SH --r 0.10
"""

import sys
import json
import time
import argparse
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List, Tuple

import pandas as pd
import numpy as np

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))

try:
    import tushare as ts
    from config import tushare_cfg
except ImportError as e:
    print(f"❌ 导入失败: {e}")
    sys.exit(1)

CACHE_DIR = _PROJ / "cache"
CACHE_DIR.mkdir(exist_ok=True)

TODAY = datetime.now().strftime("%Y%m%d")
OUTPUT_DIR = _PROJ / "output" / "gordon"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ═══════════════════════════════════════════════════════════════
# 初始化 Tushare
# ═══════════════════════════════════════════════════════════════

def init_pro():
    if not tushare_cfg.token:
        print("❌ TUSHARE_TOKEN 未配置")
        sys.exit(1)
    try:
        pro = ts.pro_api(tushare_cfg.token)
        test = pro.trade_cal(exchange='SSE', start_date='20260101', end_date='20260105')
        if test is not None and not test.empty:
            print("✅ Tushare Pro API 连接成功")
            return pro
    except Exception as e:
        print(f"❌ 初始化失败: {e}")
        sys.exit(1)


def safe_call(fn, desc="API", fast=False, **kwargs):
    """安全调用 Tushare API，含重试和速率限制"""
    for attempt in range(3):
        try:
            if not fast:
                time.sleep(0.2)  # 基础速率控制
            result = fn(**kwargs)
            return result
        except Exception as e:
            if attempt < 2:
                print(f"  ⚠️ {desc} 第{attempt+1}次重试: {e}")
                time.sleep(3)
            else:
                print(f"  ❌ {desc} 失败: {e}")
                return None


# ═══════════════════════════════════════════════════════════════
# 1. 获取成分股列表（通过 ETF 持仓）
# ═══════════════════════════════════════════════════════════════

def get_index_constituents(pro, etf_code: str = "515180.SH") -> pd.DataFrame:
    """
    通过 ETF fund_portfolio 接口获取成分股及权重。
    
    注意：Tushare fund_portfolio 季度末（03/09）只返回前10大，
    只有半年报（06）和年报（12）才返回完整持仓。
    """
    print(f"\n📊 获取 {etf_code} ETF 完整持仓...")
    
    df = safe_call(pro.fund_portfolio, desc="fund_portfolio", fast=True,
                   ts_code=etf_code)
    
    if df is None or df.empty:
        print("❌ 无法获取 ETF 持仓数据")
        return pd.DataFrame()
    
    # 只保留完整持仓期（半年报/年报），筛选持仓 > 50 只的期次
    period_counts = df.groupby('end_date').size()
    full_periods = period_counts[period_counts > 50].index.tolist()
    
    if not full_periods:
        print("❌ 无完整持仓数据（所有期次均 ≤50 只）")
        return pd.DataFrame()
    
    latest_full = max(full_periods)
    df = df[df['end_date'] == latest_full].copy()
    
    # 过滤掉权重为 0 的（新股申购等）
    df = df[df['stk_mkv_ratio'] > 0].copy()
    
    # 统一列名
    df = df.rename(columns={
        'symbol': 'con_code',
        'stk_mkv_ratio': 'weight'
    })
    df['weight'] = df['weight'].astype(float) / 100.0
    
    # 归一化权重（完整持仓总权重可能略偏离 100%）
    w_sum = df['weight'].sum()
    if w_sum > 0:
        df['weight'] = df['weight'] / w_sum
    
    print(f"  持仓日期: {latest_full}, 有效持仓: {len(df)} 只")
    return df


# ═══════════════════════════════════════════════════════════════
# 2. 获取估值指标（PE、PB、股息率）
# ═══════════════════════════════════════════════════════════════

def find_latest_trade_date(pro) -> str:
    """找最近一个交易日"""
    today = datetime.now()
    for d_delta in range(0, 15):
        d = (today - timedelta(days=d_delta)).strftime("%Y%m%d")
        df = safe_call(pro.daily_basic, desc=f"trade_date {d}", fast=True,
                       ts_code="000001.SZ", trade_date=d)
        if df is not None and not df.empty:
            return d
    return today.strftime("%Y%m%d")


def get_valuation_batch(pro, ts_codes: List[str]) -> pd.DataFrame:
    """
    逐只获取估值数据（Tushare daily_basic 不支持逗号分隔批量）
    """
    print(f"\n📊 获取估值指标 ({len(ts_codes)} 只)...")
    
    trade_date = find_latest_trade_date(pro)
    print(f"  交易日: {trade_date}")
    
    all_rows = []
    for i, code in enumerate(ts_codes):
        if i % 20 == 0:
            print(f"  ... {i}/{len(ts_codes)}")
        df = safe_call(pro.daily_basic, desc=f"daily_basic {code}",
                       ts_code=code, trade_date=trade_date)
        if df is not None and not df.empty:
            all_rows.append(df)
    
    if not all_rows:
        print("  ⚠️ 未获取到任何估值数据")
        return pd.DataFrame()
    
    result = pd.concat(all_rows, ignore_index=True)
    print(f"  获取到 {len(result)} 条估值数据")
    return result


# ═══════════════════════════════════════════════════════════════
# 3. 获取分红数据（近 5 年）
# ═══════════════════════════════════════════════════════════════

def get_dividend_history(pro, ts_codes: List[str]) -> pd.DataFrame:
    """逐只获取分红记录"""
    print(f"\n📊 获取分红数据 ({len(ts_codes)} 只)...")
    
    all_rows = []
    for i, code in enumerate(ts_codes):
        if i % 30 == 0:
            print(f"  ... {i}/{len(ts_codes)}")
        df = safe_call(pro.dividend, desc=f"dividend {code}",
                       ts_code=code)
        if df is not None and not df.empty:
            all_rows.append(df)
    
    if not all_rows:
        print("  ⚠️ 未获取到任何分红数据")
        return pd.DataFrame()
    
    result = pd.concat(all_rows, ignore_index=True)
    print(f"  获取到 {len(result)} 条分红记录")
    return result


# ═══════════════════════════════════════════════════════════════
# 4. 获取财务指标（EPS、ROE）
# ═══════════════════════════════════════════════════════════════

def get_financial_indicators(pro, ts_codes: List[str]) -> pd.DataFrame:
    """逐只获取最新财务指标（2025年报）"""
    print(f"\n📊 获取财务指标 ({len(ts_codes)} 只)...")
    
    all_rows = []
    for i, code in enumerate(ts_codes):
        if i % 30 == 0:
            print(f"  ... {i}/{len(ts_codes)}")
        df = safe_call(pro.fina_indicator, desc=f"fina_indicator {code}",
                       ts_code=code, period='20251231')
        if df is not None and not df.empty:
            all_rows.append(df)
    
    if not all_rows:
        print("  ⚠️ 未获取到任何财务指标")
        return pd.DataFrame()
    
    result = pd.concat(all_rows, ignore_index=True)
    print(f"  获取到 {len(result)} 条财务指标")
    return result


# ═══════════════════════════════════════════════════════════════
# 5. 戈登估值计算
# ═══════════════════════════════════════════════════════════════

def estimate_g_by_industry(industry: str) -> Tuple[float, str]:
    """
    分行业估算永续增长率 g
    返回 (g, 依据)
    """
    industry_lower = industry.lower() if isinstance(industry, str) else ""
    
    # 保守估计——基于中国长期 GDP 增速 ~4-5%
    mapping = {
        "银行": (0.04, "GDP同步增长，保守取4%"),
        "煤炭": (0.015, "能源转型+周期性，保守取1.5%"),
        "能源": (0.02, "传统能源需求放缓，取2%"),
        "航运": (0.02, "全球贸易增速趋缓，取2%"),
        "港口": (0.03, "基础设施稳定增长，取3%"),
        "交通": (0.03, "基础设施，取3%"),
        "电力": (0.03, "公用事业，取3%"),
        "公用": (0.03, "公用事业，取3%"),
        "建筑": (0.03, "基建稳定，取3%"),
        "建材": (0.03, "跟随地产基建，取3%"),
        "钢铁": (0.02, "产能过剩，取2%"),
        "化工": (0.03, "跟随GDP，取3%"),
        "有色": (0.03, "周期性，中性取3%"),
        "家电": (0.04, "消费升级+出口，取4%"),
        "食品": (0.04, "必需消费，取4%"),
        "白酒": (0.05, "消费升级，取5%"),
        "医药": (0.04, "老龄化推动，取4%"),
        "地产": (0.01, "行业下行，保守取1%"),
        "汽车": (0.03, "新能源转换期，取3%"),
        "保险": (0.04, "金融深化，取4%"),
        "证券": (0.03, "跟随市场，取3%"),
        "零售": (0.03, "跟随消费，取3%"),
    }
    
    for key, (g, reason) in mapping.items():
        if key in industry_lower:
            return g, reason
    
    return 0.03, "未匹配行业，取默认3%"


def calculate_gordon_value(D_ttm: float, g: float, r: float, price: float) -> Dict:
    """
    计算戈登增长模型估值
    
    V = D1 / (r - g) = D_TTM * (1+g) / (r - g)
    """
    if g >= r:
        return {
            "gordon_value": None,
            "upside_pct": None,
            "status": "g≥r，模型不适用"
        }
    if D_ttm is None or D_ttm <= 0 or np.isnan(D_ttm):
        return {
            "gordon_value": None,
            "upside_pct": None,
            "status": "无分红或不适用"
        }
    
    D1 = D_ttm * (1 + g)
    V = D1 / (r - g)
    upside = (V / price - 1) * 100 if price > 0 else None
    
    return {
        "gordon_value": round(V, 2),
        "upside_pct": round(upside, 2) if upside is not None else None,
        "status": "OK"
    }


# ═══════════════════════════════════════════════════════════════
# 6. 主流程
# ═══════════════════════════════════════════════════════════════

def main(etf_code: str = "515180.SH", r: float = 0.10):
    pro = init_pro()
    
    # ── 1. 获取成分股权重（通过 ETF 持仓）──
    weight_df = get_index_constituents(pro, etf_code)
    if weight_df.empty:
        return
    
    constituents = weight_df['con_code'].unique().tolist()
    print(f"  成分股: {len(constituents)} 只")
    
    # ── 2. 批量获取数据 ──
    val_df = get_valuation_batch(pro, constituents)
    div_df = get_dividend_history(pro, constituents)
    fina_df = get_financial_indicators(pro, constituents)
    
    # ── 3. 处理分红数据：取最近年度每股分红 ──
    print("\n📊 处理分红数据...")
    dps_map = {}
    if not div_df.empty:
        # Tushare dividend 字段: cash_div(税前每股分红), cash_div_tax(税后)
        # end_date 为分红所属年度，如 20251231 = 2025年度分红
        div_df['end_date'] = pd.to_datetime(div_df['end_date'], format='%Y%m%d', errors='coerce')
        
        # 取最近一个完整年度的分红（按 end_date 降序）
        for ts_code, group in div_df.groupby('ts_code'):
            group = group.sort_values('end_date', ascending=False)
            # 取最新一条非预案/非0的分红
            # div_proc 状态: "预案" -> 还未实施, "实施" -> 已实施
            for _, row in group.iterrows():
                cash = row.get('cash_div', 0) or 0
                if cash > 0:
                    dps_map[ts_code] = float(cash)
                    break
    
    print(f"  有分红数据的股票: {len(dps_map)} 只")
    
    # ── 4. 合并数据 ──
    print("\n📊 合并数据并计算...")
    
    # 准备估值数据
    if not val_df.empty:
        val_lookup = {}
        for _, row in val_df.iterrows():
            val_lookup[row['ts_code']] = {
                'pe': row.get('pe_ttm'),
                'pb': row.get('pb'),
                'dv_ratio': row.get('dv_ratio'),  # 股息率
                'close': row.get('close'),
                'total_mv': row.get('total_mv'),
            }
    else:
        val_lookup = {}
    
    # 准备财务数据
    if not fina_df.empty:
        fina_lookup = {}
        for _, row in fina_df.iterrows():
            fina_lookup[row['ts_code']] = {
                'roe': row.get('roe'),
                'eps': row.get('eps'),
                'netprofit_yoy': row.get('netprofit_yoy'),
                'debt_to_assets': row.get('debt_to_assets'),
            }
    else:
        fina_lookup = {}
    
    # ── 5. 逐只计算 ──
    results = []
    weight_sum = 0
    weighted_upside_sum = 0
    valid_count = 0
    
    for _, wrow in weight_df.iterrows():
        ts_code = wrow['con_code']
        weight = float(wrow['weight'])  # 已经是小数
        weight_sum += weight
        
        val = val_lookup.get(ts_code, {})
        fina = fina_lookup.get(ts_code, {})
        dps = dps_map.get(ts_code)
        
        price = val.get('close')
        pe = val.get('pe')
        pb = val.get('pb')
        roe = fina.get('roe')
        
        # 估算 g
        # 对于有 ROE 的，使用 ROE 和股息率反推可持续增长
        dv_ratio_val = val.get('dv_ratio')
        if dv_ratio_val and dv_ratio_val > 0 and roe and not np.isnan(roe):
            # 可持续增长率：g = ROE × (1 - 分红率)
            payout = dv_ratio_val / 100 * (pe if pe and pe > 0 else 15) if pe else 0.5
            g_sustainable = roe / 100 * (1 - min(payout, 0.9))
            g_sustainable = max(0.005, min(g_sustainable, 0.07))  # 限制在 0.5%-7%
            g = g_sustainable
            g_source = f"ROE可持续增长({roe:.1f}%×留存率)"
        else:
            # 无 ROE 数据，用行业默认
            g, g_source = estimate_g_by_industry("")
            g_source = "行业默认"
        
        # 如果没有直接 DPS，用 股息率×股价 反推
        if dps is None or dps <= 0:
            if dv_ratio_val and dv_ratio_val > 0 and price and price > 0:
                dps = dv_ratio_val / 100 * price
            else:
                dps = 0
        
        # 戈登估值
        gordon = calculate_gordon_value(dps, g, r, price if price else 1)
        
        result = {
            "ts_code": ts_code,
            "weight": round(weight, 4),
            "price": round(price, 2) if price else None,
            "pe": round(pe, 2) if pe else None,
            "pb": round(pb, 2) if pb else None,
            "roe_pct": round(roe, 1) if roe and not np.isnan(roe) else None,
            "dv_ratio_pct": round(dv_ratio_val, 2) if dv_ratio_val else None,
            "dps_ttm": round(dps, 4) if dps else None,
            "g_est": round(g, 4),
            "g_source": g_source,
            **gordon,
        }
        results.append(result)
        
        if gordon.get('upside_pct') is not None:
            weighted_upside_sum += weight * gordon['upside_pct']
            valid_count += 1
    
    results_df = pd.DataFrame(results)
    
    # ── 6. 输出 ──
    print("\n" + "=" * 80)
    print(f"  中证红利指数 (via 515180.SH ETF 持仓) 自下而上戈登估值结果")
    print("=" * 80)
    print(f"  成分股总数: {len(constituents)}")
    print(f"  有效估值: {valid_count} 只")
    print(f"  折现率 r: {r*100:.1f}%")
    print(f"  加权偏离度: {weighted_upside_sum:.2f}%")
    
    if weighted_upside_sum > 5:
        print(f"\n  🟢 加权偏离度 {weighted_upside_sum:.1f}% → 指数可能被低估")
    elif weighted_upside_sum < -5:
        print(f"\n  🔴 加权偏离度 {weighted_upside_sum:.1f}% → 指数可能被高估")
    else:
        print(f"\n  🟡 加权偏离度 {weighted_upside_sum:.1f}% → 指数估值大致合理")
    
    # ── Top 10 偏离最大 ──
    valid_results = [r for r in results if r.get('upside_pct') is not None]
    if valid_results:
        print("\n  📈 偏离度最大的 10 只（可能被低估）:")
        top_undervalued = sorted(valid_results, key=lambda x: x['upside_pct'], reverse=True)[:10]
        for i, r in enumerate(top_undervalued, 1):
            print(f"  {i:2d}. {r['ts_code']:>10s}  权重 {r['weight']:.1%}  "
                  f"偏离 {r['upside_pct']:+.1f}%  "
                  f"DPS={r['dps_ttm']:.3f}  g={r['g_est']:.1%}")
        
        print("\n  📉 偏离度最小的 10 只（可能被高估）:")
        top_overvalued = sorted(valid_results, key=lambda x: x['upside_pct'])[:10]
        for i, r in enumerate(top_overvalued, 1):
            print(f"  {i:2d}. {r['ts_code']:>10s}  权重 {r['weight']:.1%}  "
                  f"偏离 {r['upside_pct']:+.1f}%  "
                  f"DPS={r['dps_ttm']:.3f}  g={r['g_est']:.1%}")
    
    # ── 保存结果 ──
    # CSV
    csv_path = OUTPUT_DIR / f"gordon_000922_{TODAY}.csv"
    results_df.to_csv(csv_path, index=False, encoding='utf-8-sig')
    print(f"\n  💾 CSV: {csv_path}")
    
    # JSON
    json_path = OUTPUT_DIR / f"gordon_000922_{TODAY}.json"
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump({
            "etf_code": etf_code,
            "calc_date": TODAY,
            "discount_rate_r": r,
            "total_constituents": len(constituents),
            "valid_valuations": valid_count,
            "weighted_upside_pct": round(weighted_upside_sum, 2),
            "results": results,
        }, f, ensure_ascii=False, indent=2)
    print(f"  💾 JSON: {json_path}")
    
    # ── 行业聚合 ──
    if not val_df.empty and 'ts_code' in val_df.columns:
        # 简单行业分类：通过 Tushare stock_basic 补充
        # 这里先做一个简化的按 ROE 水平分层分析
        print("\n" + "─" * 40)
        print("  按 ROE 水平分层:")
        
        high_roe = [r for r in valid_results if r.get('roe_pct') and r['roe_pct'] >= 15]
        mid_roe = [r for r in valid_results if r.get('roe_pct') and 8 <= r['roe_pct'] < 15]
        low_roe = [r for r in valid_results if r.get('roe_pct') and r['roe_pct'] < 8]
        
        for label, group in [("ROE≥15%", high_roe), ("8%≤ROE<15%", mid_roe), ("ROE<8%", low_roe)]:
            if group:
                avg_upside = np.mean([r['upside_pct'] for r in group])
                total_weight = sum(r['weight'] for r in group)
                print(f"  {label:<20s}: {len(group):3d} 只, 权重合计 {total_weight:.1%}, "
                      f"平均偏离 {avg_upside:+.1f}%")

    print("\n✅ 完成")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="中证红利指数自下而上戈登估值（通过515180持仓）")
    parser.add_argument("--etf", default="515180.SH", help="ETF代码（默认515180.SH）")
    parser.add_argument("--r", type=float, default=0.10, help="折现率（默认10%）")
    args = parser.parse_args()
    
    main(etf_code=args.etf, r=args.r)
