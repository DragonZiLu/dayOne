#!/usr/bin/env python3
"""
Harness 专用数据获取接口
- A 股：Tushare（复用 tushare_tools）
- 港股：AkShare（免费、无频限）
将结果写入 workspace/{ts_code}/data.json
"""

import sys
import json
import time
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime

# 添加 tushare_tools 到 sys.path（A 股用）
_TUSHARE_DIR = Path(__file__).parent.parent / "tushare_tools"
sys.path.insert(0, str(_TUSHARE_DIR))

try:
    import tushare as ts
    from config import tushare_cfg
    from tushare_helper import (
        init_pro,
        get_stock_basic_info,
        get_financial_data,
        get_dividend_data,
    )
except ImportError as e:
    print(f"❌ 导入 tushare_tools 失败: {e}")
    print(f"   路径: {_TUSHARE_DIR}")
    sys.exit(1)

# 港股用 AkShare
try:
    import akshare as ak
except ImportError:
    ak = None
    print("⚠️  AkShare 未安装，港股数据获取将受限。安装: pip install akshare")


# ============================================================
# 市场判断
# ============================================================

def _is_hk_stock(ts_code: str) -> bool:
    """判断是否为港股（代码后缀为 .HK）"""
    return ts_code.upper().endswith('.HK')


# ============================================================
# 核心函数
# ============================================================

def fetch_for_harness(ts_code: str, workspace_dir: Path) -> Path:
    """
    获取股票研究数据，写入 workspace/{ts_code}/data.json

    参数:
        ts_code: 股票代码（如 002594.SZ, 600519.SH, 00700.HK）
        workspace_dir: harness workspace 根目录

    返回:
        data.json 的 Path
    """
    stock_dir = workspace_dir / ts_code
    stock_dir.mkdir(parents=True, exist_ok=True)
    output_path = stock_dir / "data.json"

    print(f"\n{'='*60}")
    if _is_hk_stock(ts_code):
        print(f"📊 AkShare 数据获取: {ts_code}")
    else:
        print(f"📊 Tushare 数据获取: {ts_code}")
    print(f"{'='*60}")

    # 初始化 Tushare API
    pro = init_pro()

    # 获取数据（2020-2025）
    years = list(range(2020, 2026))

    if _is_hk_stock(ts_code):
        data = _fetch_hk_akshare(ts_code, years)
    else:
        data = _fetch_all(pro, ts_code, years)

    # 写入 JSON
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)

    print(f"✅ 数据已保存: {output_path}")
    return output_path


def _fetch_all(pro, ts_code: str, years: list) -> Dict[str, Any]:
    """
    获取全维度研究数据

    返回结构:
    {
        "ts_code": "...",
        "fetch_time": "2026-06-12T13:00:00",
        "basic_info": { ... },
        "financial_summary": {
            "2020": { revenue, net_profit, ocf, fcf, capex, total_assets, total_equity, roe },
            ...
        },
        "dividend_data": [ ... ]
    }
    """
    result = {
        "ts_code": ts_code,
        "fetch_time": datetime.now().isoformat(),
        "basic_info": {},
        "financial_summary": {},
        "dividend_data": [],
    }

    # 1. 基本信息
    print(f"\n1️⃣  获取基本信息...")
    basic_info = get_stock_basic_info(pro, ts_code)
    if basic_info:
        result["basic_info"] = basic_info
        print(f"   ✅ {basic_info.get('name', 'N/A')} | "
              f"PE(TTM): {basic_info.get('pe_ttm', 'N/A')} | "
              f"PB: {basic_info.get('pb', 'N/A')} | "
              f"股息率: {basic_info.get('dv_ttm', 'N/A')}%")
    else:
        print(f"   ❌ 基本信息获取失败")

    # 2. 多年财务数据（提取关键字段，扁平化）
    print(f"\n2️⃣  获取财务数据 ({years[0]}-{years[-1]})...")
    for year in years:
        print(f"   📅 {year}...", end=" ")
        raw = get_financial_data(pro, ts_code, year)
        if raw:
            summary = _extract_financial_summary(raw)
            if summary:
                result["financial_summary"][str(year)] = summary
                print(f"✅ 营收:{summary.get('revenue')} 净利:{summary.get('net_profit')} ROE:{summary.get('roe')}%")
            else:
                print(f"⚠️  提取失败")
        else:
            print(f"⚠️  无数据")
        time.sleep(0.3)  # 速率限制

    # 3. 分红数据
    print(f"\n3️⃣  获取分红数据...")
    dividend_df = get_dividend_data(pro, ts_code, start_year=2020)
    if dividend_df is not None and not dividend_df.empty:
        result["dividend_data"] = dividend_df.to_dict('records')
        print(f"   ✅ {len(result['dividend_data'])} 条分红记录")
    else:
        print(f"   ⚠️  无分红数据")

    return result


def _extract_financial_summary(raw: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    从 tushare_helper 的原始财务数据中提取关键字段，统一为扁平结构

    返回:
    {
        "revenue": 营收（元）,
        "net_profit": 归母净利润（元）,
        "operate_profit": 营业利润（元）,
        "ocf": 经营现金流净额（元）,
        "capex": 资本开支（元）,
        "fcf": 自由现金流 = OCF - CapEx（元）,
        "total_assets": 总资产（元）,
        "total_liab": 总负债（元）,
        "total_equity": 股东权益（元）,
        "net_profit_margin": 净利率（%）,
        "roe": ROE（%）,
        "debt_ratio": 资产负债率（%）,
        "ocf_to_np": 净现比,
    }
    """
    income = raw.get("income") or {}
    cashflow = raw.get("cashflow") or {}
    balance = raw.get("balance") or {}

    revenue = income.get("revenue")
    net_profit = income.get("n_income_attr_p")
    operate_profit = income.get("operate_profit")
    total_profit = income.get("total_profit")

    ocf = cashflow.get("n_cashflow_act")
    capex = cashflow.get("c_pay_acq_const_fiolta")

    total_assets = balance.get("total_assets")
    total_liab = balance.get("total_liab")
    total_equity = balance.get("total_hldr_eqy_inc_min_int")

    # 计算派生指标（所有金额单位为元）
    fcf = None
    if ocf is not None and capex is not None:
        try:
            fcf = float(ocf) - float(capex)
        except (TypeError, ValueError):
            pass

    net_profit_margin = None
    if net_profit is not None and revenue is not None and float(revenue) != 0:
        try:
            net_profit_margin = round(float(net_profit) / float(revenue) * 100, 2)
        except (TypeError, ValueError):
            pass

    roe = None
    if net_profit is not None and total_equity is not None and float(total_equity) != 0:
        try:
            roe = round(float(net_profit) / float(total_equity) * 100, 2)
        except (TypeError, ValueError):
            pass

    debt_ratio = None
    if total_liab is not None and total_assets is not None and float(total_assets) != 0:
        try:
            debt_ratio = round(float(total_liab) / float(total_assets) * 100, 2)
        except (TypeError, ValueError):
            pass

    ocf_to_np = None
    if ocf is not None and net_profit is not None and float(net_profit) != 0:
        try:
            ocf_to_np = round(float(ocf) / float(net_profit), 2)
        except (TypeError, ValueError):
            pass

    return {
        "revenue": revenue,
        "net_profit": net_profit,
        "operate_profit": operate_profit,
        "total_profit": total_profit,
        "ocf": ocf,
        "capex": capex,
        "fcf": fcf,
        "total_assets": total_assets,
        "total_liab": total_liab,
        "total_equity": total_equity,
        "net_profit_margin": net_profit_margin,
        "roe": roe,
        "debt_ratio": debt_ratio,
        "ocf_to_np": ocf_to_np,
    }


# ============================================================
# 港股数据获取（AkShare — 免费、无频限）
# ============================================================

def _fetch_hk_akshare(ts_code: str, years: list) -> Dict[str, Any]:
    """
    使用 AkShare 获取港股全维度研究数据

    数据来源:
      - stock_hk_company_profile_em → 公司概况
      - stock_hk_hist → 日线行情（无频限）
      - stock_financial_hk_analysis_indicator_em → 历年财务指标
      - stock_hk_financial_indicator_em → 当前 PE/PB/市值/股息率
      - stock_hk_dividend_payout_em → 分红历史
    """
    if ak is None:
        return {"ts_code": ts_code, "market": "港股", "error": "AkShare 未安装", "basic_info": {}, "financial_summary": {}, "dividend_data": []}

    symbol = ts_code.replace('.HK', '')  # "00700.HK" → "00700"

    result = {
        "ts_code": ts_code,
        "market": "港股",
        "fetch_time": datetime.now().isoformat(),
        "data_source": "AkShare",
        "basic_info": {},
        "financial_summary": {},
        "dividend_data": [],
    }

    # ---- 1. 公司概况 ----
    print(f"\n1️⃣  获取公司概况...")
    try:
        profile_df = ak.stock_hk_company_profile_em(symbol=symbol)
        if profile_df is not None and not profile_df.empty:
            row = profile_df.iloc[0]
            result["basic_info"]["name"] = row.get("公司名称", "")
            result["basic_info"]["enname"] = row.get("英文名称", "")
            result["basic_info"]["industry"] = row.get("所属行业", "")
            result["basic_info"]["list_date"] = str(row.get("公司成立日期", ""))
            result["basic_info"]["employees"] = str(row.get("员工人数", ""))
            result["basic_info"]["curr_type"] = "HKD"
            print(f"   ✅ {row.get('公司名称', 'N/A')} | 行业: {row.get('所属行业', 'N/A')}")
    except Exception as e:
        print(f"   ⚠️  公司概况获取失败: {e}")

    # ---- 2. 行情数据（历史日线） ----
    print(f"\n2️⃣  获取行情数据...")
    try:
        hist_df = ak.stock_hk_hist(symbol=symbol, period='daily',
                                    start_date=f'{years[0]}0101',
                                    end_date=datetime.now().strftime('%Y%m%d'),
                                    adjust='qfq')
        if hist_df is not None and not hist_df.empty:
            # 确保日期列为字符串以便比较
            hist_df['日期'] = hist_df['日期'].astype(str)
            latest = hist_df.sort_values('日期').iloc[-1]
            result["basic_info"]["close"] = _safe_float(latest.get("收盘"))
            result["basic_info"]["trade_date"] = latest.get("日期", "")
            # 52周高低：用最近252个交易日近似
            recent_1y = hist_df.tail(252)
            result["basic_info"]["year_high"] = _safe_float(recent_1y["最高"].max())
            result["basic_info"]["year_low"] = _safe_float(recent_1y["最低"].min())
            print(f"   ✅ 最新收盘: {result['basic_info'].get('close')} "
                  f"({result['basic_info'].get('trade_date')}) "
                  f"52周: {result['basic_info'].get('year_low')}-{result['basic_info'].get('year_high')}")
    except Exception as e:
        print(f"   ⚠️  行情获取失败: {e}")

    # ---- 3. 当前估值快照（PE/PB/市值/股息率） ----
    print(f"\n3️⃣  获取估值快照...")
    try:
        fina_df = ak.stock_hk_financial_indicator_em(symbol=symbol)
        if fina_df is not None and not fina_df.empty:
            row = fina_df.iloc[0]
            result["basic_info"]["pe_ttm"] = _safe_float(row.get("市盈率"))
            result["basic_info"]["pb"] = _safe_float(row.get("市净率"))
            result["basic_info"]["total_mv"] = _safe_float(row.get("总市值(港元)"))
            result["basic_info"]["eps"] = _safe_float(row.get("基本每股收益(元)"))
            result["basic_info"]["bps"] = _safe_float(row.get("每股净资产(元)"))
            result["basic_info"]["dps_ttm"] = _safe_float(row.get("每股股息TTM(港元)"))
            result["basic_info"]["payout_ratio"] = _safe_float(row.get("派息比率(%)"))
            result["basic_info"]["div_yield_ttm"] = _safe_float(row.get("股息率TTM(%)"))
            print(f"   ✅ PE(TTM): {result['basic_info'].get('pe_ttm')} | "
                  f"PB: {result['basic_info'].get('pb')} | "
                  f"市值: {result['basic_info'].get('total_mv')} | "
                  f"股息率: {result['basic_info'].get('div_yield_ttm')}%")
    except Exception as e:
        print(f"   ⚠️  估值快照获取失败: {e}")

    # ---- 4. 历年财务指标（核心数据） ----
    print(f"\n4️⃣  获取财务指标 ({years[0]}-{years[-1]})...")
    try:
        fina_hist_df = ak.stock_financial_hk_analysis_indicator_em(symbol=symbol, indicator='按年度')
        if fina_hist_df is not None and not fina_hist_df.empty:
            # 筛选年报：DATE_TYPE_CODE == '001' = 年度报告
            annual = fina_hist_df[fina_hist_df['DATE_TYPE_CODE'] == '001'].copy()
            if len(annual) == 0:
                # 如果没有年报标记，取 REPORT_DATE 含 '-12-31' 的行
                annual = fina_hist_df[fina_hist_df['REPORT_DATE'].astype(str).str.contains('-12-31')].copy()
            if len(annual) == 0:
                annual = fina_hist_df.copy()

            for _, row in annual.iterrows():
                report_date = str(row.get("REPORT_DATE", ""))
                year_str = report_date[:4]
                if year_str and years[0] <= int(year_str) <= years[-1]:
                    summary = _extract_hk_akshare_summary(row)
                    if summary:
                        result["financial_summary"][year_str] = summary

            if result["financial_summary"]:
                print(f"   ✅ 获取到 {len(result['financial_summary'])} 年财务数据")
                for yr in sorted(result["financial_summary"].keys()):
                    s = result["financial_summary"][yr]
                    print(f"      {yr}: 营收:{s.get('revenue')} 净利:{s.get('net_profit')} "
                          f"ROE:{s.get('roe')}% 毛利率:{s.get('gross_margin')}%")
            else:
                print(f"   ⚠️  无符合年份的财务数据")
    except Exception as e:
        print(f"   ⚠️  财务指标获取失败: {e}")

    # ---- 5. 分红历史 ----
    print(f"\n5️⃣  获取分红数据...")
    try:
        div_df = ak.stock_hk_dividend_payout_em(symbol=symbol)
        if div_df is not None and not div_df.empty:
            # 筛选 2020 年后的
            for _, row in div_df.iterrows():
                fiscal_year = str(row.get("财政年度", ""))
                if fiscal_year and int(fiscal_year) >= years[0]:
                    result["dividend_data"].append({
                        "fiscal_year": fiscal_year,
                        "plan": row.get("分红方案", ""),
                        "type": row.get("分配类型", ""),
                        "ex_date": str(row.get("除净日", "")),
                        "pay_date": str(row.get("发放日", "")),
                    })
            print(f"   ✅ {len(result['dividend_data'])} 条分红记录")
    except Exception as e:
        print(f"   ⚠️  分红数据获取失败: {e}")

    # ---- 总结 ----
    print(f"\n📋 港股数据获取总结 (AkShare):")
    checks = [
        ("公司概况", bool(result["basic_info"].get("name"))),
        ("行情(收盘/52周高低)", bool(result["basic_info"].get("close"))),
        ("估值(PE/PB/市值)", bool(result["basic_info"].get("pe_ttm"))),
        ("财务指标", bool(result["financial_summary"])),
        ("分红记录", bool(result["dividend_data"])),
    ]
    for name, ok in checks:
        print(f"   {'✅' if ok else '❌'} {name}")

    return result


def _extract_hk_akshare_summary(row) -> Optional[Dict[str, Any]]:
    """
    从 AkShare stock_financial_hk_analysis_indicator_em 单行提取关键财务指标

    AkShare 字段（东方财富源）:
      OPERATE_INCOME - 营业收入
      HOLDER_PROFIT - 归母净利润
      ROE_YEARLY - 年化净资产收益率(%)
      ROE_AVG - 平均净资产收益率(%)
      GROSS_PROFIT_RATIO - 毛利率(%)
      NET_PROFIT_RATIO - 净利率(%)
      DEBT_ASSET_RATIO - 资产负债率(%)
      BASIC_EPS - 基本每股收益
      BPS - 每股净资产
      PER_NETCASH_OPERATE - 每股经营现金流
      OPERATE_INCOME_YOY - 营收同比(%)
      HOLDER_PROFIT_YOY - 净利同比(%)
      ROA - 总资产净利率(%)
    """
    try:
        revenue = row.get("OPERATE_INCOME")
        net_profit = row.get("HOLDER_PROFIT")
        roe = row.get("ROE_YEARLY") or row.get("ROE_AVG")
        gross_margin = row.get("GROSS_PROFIT_RATIO")
        net_margin = row.get("NET_PROFIT_RATIO")
        debt_ratio = row.get("DEBT_ASSET_RATIO")
        eps = row.get("BASIC_EPS")
        bps = row.get("BPS")
        ocf_per_share = row.get("PER_NETCASH_OPERATE")

        # AkShare 的这个接口不直接提供 total_assets/total_equity
        # 但提供每股指标，后续可通过 BPS × 股本推算
        revenue_yoy = row.get("OPERATE_INCOME_YOY")
        profit_yoy = row.get("HOLDER_PROFIT_YOY")
        roa = row.get("ROA")

        return {
            "revenue": _safe_float(revenue),
            "net_profit": _safe_float(net_profit),
            "roe": _safe_float(roe),
            "gross_margin": _safe_float(gross_margin),
            "net_profit_margin": _safe_float(net_margin),
            "debt_ratio": _safe_float(debt_ratio),
            "eps": _safe_float(eps),
            "bps": _safe_float(bps),
            "ocf_per_share": _safe_float(ocf_per_share),
            "revenue_yoy": _safe_float(revenue_yoy),
            "profit_yoy": _safe_float(profit_yoy),
            "roa": _safe_float(roa),
        }
    except Exception as e:
        print(f"      ⚠️  提取失败: {e}")
        return None


def _safe_float(val) -> Optional[float]:
    """安全转换为 float"""
    if val is None:
        return None
    try:
        return round(float(val), 2)
    except (TypeError, ValueError):
        return None


# ============================================================
# CLI 入口（独立调用）
# ============================================================

def main():
    if len(sys.argv) < 2:
        print("用法: python run_tushare.py <ts_code> [workspace_dir]")
        print("示例: python run_tushare.py 002594.SZ")
        sys.exit(1)

    ts_code = sys.argv[1]
    if len(sys.argv) >= 3:
        workspace_dir = Path(sys.argv[2])
    else:
        workspace_dir = Path(__file__).parent / "workspace"

    fetch_for_harness(ts_code, workspace_dir)


if __name__ == "__main__":
    main()
