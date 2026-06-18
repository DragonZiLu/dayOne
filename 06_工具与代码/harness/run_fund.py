#!/usr/bin/env python3
"""
Harness 基金数据获取接口 — 基于 Tushare fund 相关 API

将结果写入 workspace/{ts_code}/data.json

Tushare 基金接口：
  - fund_basic      → 基金基本信息（类型/管理公司/成立日期/规模）
  - fund_nav        → 基金净值数据
  - fund_portfolio  → 基金持仓穿透（前10大重仓）
  - fund_manager    → 基金经理信息
  - fund_daily      → 基金日线行情（净值走势）
  - fund_share      → 基金规模变动（申购/赎回）
"""

import sys
import json
import re
import time
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime

# 添加 tushare_tools 到 sys.path
_TUSHARE_DIR = Path(__file__).parent.parent / "tushare_tools"
sys.path.insert(0, str(_TUSHARE_DIR))

try:
    import tushare as ts
    from config import tushare_cfg
except ImportError as e:
    print(f"❌ 导入 tushare_tools 失败: {e}")
    sys.exit(1)

# 基金类型映射（Tushare fund_type → 中文）
FUND_TYPE_MAP = {
    '股票型': '股票型',
    '混合型': '混合型',
    '债券型': '债券型',
    '货币型': '货币型',
    'QDII': 'QDII',
    'ETF': 'ETF',
    'LOF': 'LOF',
    'FOF': 'FOF',
    '指数型': '指数型',
    '指数增强型': '指数增强型',
    '联接基金': '联接基金',
    '短期理财': '短期理财',
}


def _init_pro():
    """初始化 Tushare API"""
    token = tushare_cfg.token
    if not token:
        raise RuntimeError("TUSHARE_TOKEN 未配置")
    return ts.pro_api(token)


# ============================================================
# 基金搜索
# ============================================================

def search_fund(pro, query: str) -> Optional[Dict[str, Any]]:
    """
    通过名称或代码搜索基金，返回最匹配的结果
    """
    query = query.strip()

    # ---- 代码检测 ----
    # 标准 Tushare 格式：6位数字.SH / .SZ / .OF
    if re.match(r'^\d{6}\.(SH|SZ|OF|BJ)$', query, re.IGNORECASE):
        ts_code = query.upper()
        df = pro.fund_basic(ts_code=ts_code, fields='ts_code,name,management,found_date,invest_type,type')
        if df is not None and not df.empty:
            return df.iloc[0].to_dict()

    # 6位纯数字（基金代码，优先尝试 .SH 和 .SZ，ETF 通常用交易所后缀）
    if re.match(r'^\d{6}$', query):
        for suffix in ['.SH', '.SZ', '.OF']:
            ts_code = f"{query}{suffix}"
            df = pro.fund_basic(ts_code=ts_code, fields='ts_code,name,management,found_date,invest_type,type')
            if df is not None and not df.empty:
                return df.iloc[0].to_dict()

    # ---- 名称搜索 ----
    df = pro.fund_basic(name=query, fields='ts_code,name,management,found_date,invest_type,type')
    if df is not None and not df.empty:
        if len(df) > 1:
            # 优先 ETF 类型
            etf_df = df[df['type'] == 'ETF']
            if not etf_df.empty:
                return etf_df.iloc[0].to_dict()
            print(f"⚠️  找到 {len(df)} 只匹配基金，取第一个: {df.iloc[0]['name']}")
        return df.iloc[0].to_dict()

    return None


# ============================================================
# 数据获取主函数
# ============================================================

def fetch_fund_for_harness(ts_code: str, workspace_dir: Path) -> Path:
    """
    获取基金研究数据，写入 workspace/{ts_code}/data.json

    参数:
        ts_code: 基金代码（如 510300.OF）
        workspace_dir: harness workspace 根目录

    返回:
        data.json 的 Path
    """
    fund_dir = workspace_dir / ts_code
    fund_dir.mkdir(parents=True, exist_ok=True)
    output_path = fund_dir / "data.json"

    print(f"\n{'='*60}")
    print(f"📊 Tushare 基金数据获取: {ts_code}")
    print(f"{'='*60}")

    pro = _init_pro()
    result = {
        "ts_code": ts_code,
        "asset_type": "fund",
        "fetch_time": datetime.now().isoformat(),
        "basic_info": {},
        "nav_data": [],
        "nav_summary": {},
        "portfolio": [],
        "manager_info": [],
        "share_history": [],
    }

    # ---- 1. 基金基本信息 ----
    print(f"\n1️⃣  获取基金基本信息...")
    try:
        basic_df = pro.fund_basic(
            ts_code=ts_code,
            fields='ts_code,name,management,found_date,invest_type,type,benchmark,purchase_fee,redeem_fee,m_fee,c_fee'
        )
        if basic_df is not None and not basic_df.empty:
            row = basic_df.iloc[0]
            result["basic_info"] = {
                "ts_code": row.get("ts_code", ts_code),
                "name": row.get("name", ""),
                "management": row.get("management", ""),
                "found_date": str(row.get("found_date", "")),
                "invest_type": row.get("invest_type", ""),
                "type": row.get("type", ""),
                "benchmark": row.get("benchmark", ""),
                "purchase_fee": _safe_float(row.get("purchase_fee")),
                "redeem_fee": _safe_float(row.get("redeem_fee")),
                "m_fee": _safe_float(row.get("m_fee")),     # 管理费率(%)
                "c_fee": _safe_float(row.get("c_fee")),     # 托管费率(%)
            }
            ter = (_safe_float(row.get("m_fee")) or 0) + (_safe_float(row.get("c_fee")) or 0)
            result["basic_info"]["ter"] = round(ter, 2)
            print(f"   ✅ {row.get('name', 'N/A')} | "
                  f"类型: {row.get('type', 'N/A')} | "
                  f"管理费率: {row.get('m_fee', 'N/A')}% | "
                  f"总费率(TER): {ter}%")
    except Exception as e:
        print(f"   ⚠️  基本信息获取失败: {e}")

    # ---- 2. 基金净值 ----
    print(f"\n2️⃣  获取净值数据...")
    try:
        nav_df = pro.fund_nav(
            ts_code=ts_code,
            nav_date=datetime.now().strftime('%Y%m%d'),
            fields='ts_code,nav_date,unit_nav,accum_nav,adj_nav'
        )
        if nav_df is not None and not nav_df.empty:
            latest = nav_df.iloc[0]
            result["nav_summary"] = {
                "nav_date": str(latest.get("nav_date", "")),
                "unit_nav": _safe_float(latest.get("unit_nav")),
                "accum_nav": _safe_float(latest.get("accum_nav")),
                "adj_nav": _safe_float(latest.get("adj_nav")),
            }
            print(f"   ✅ 单位净值: {result['nav_summary'].get('unit_nav')} "
                  f"累计净值: {result['nav_summary'].get('accum_nav')}")
    except Exception as e:
        print(f"   ⚠️  净值数据获取失败: {e}")

    # ---- 3. 基金持仓 ----
    print(f"\n3️⃣  获取持仓数据...")
    try:
        port_df = pro.fund_portfolio(ts_code=ts_code)
        if port_df is not None and not port_df.empty:
            result["portfolio"] = port_df.head(15).to_dict('records')
            print(f"   ✅ {len(result['portfolio'])} 条持仓记录")
            for item in result["portfolio"][:5]:
                print(f"      {item.get('symbol', '?')} {item.get('name', '?')}: "
                      f"{item.get('mkv', '?')}万元 ({item.get('ratio', '?')}%)")
    except Exception as e:
        print(f"   ⚠️  持仓数据获取失败: {e}")

    # ---- 4. 基金经理 ----
    print(f"\n4️⃣  获取基金经理信息...")
    try:
        mgr_df = pro.fund_manager(ts_code=ts_code)
        if mgr_df is not None and not mgr_df.empty:
            result["manager_info"] = mgr_df.to_dict('records')
            for item in result["manager_info"]:
                print(f"   ✅ {item.get('name', '?')} | "
                      f"任职: {item.get('begin_date', '?')} → {item.get('end_date', '?')} | "
                      f"回报: {item.get('return_rate', '?')}%")
    except Exception as e:
        print(f"   ⚠️  基金经理数据获取失败: {e}")

    # ---- 5. 基金规模份额 ----
    print(f"\n5️⃣  获取规模/份额数据...")
    try:
        share_df = pro.fund_share(
            ts_code=ts_code,
            trade_date=datetime.now().strftime('%Y%m%d'),
            fields='ts_code,trade_date,fd_share'
        )
        if share_df is not None and not share_df.empty:
            row = share_df.iloc[0]
            if result["basic_info"]:
                result["basic_info"]["fd_share"] = _safe_float(row.get("fd_share"))
                # 估算规模：净值 × 份额
                if result["nav_summary"].get("unit_nav") and row.get("fd_share"):
                    estimated_size = (
                        _safe_float(row.get("fd_share")) *
                        _safe_float(result["nav_summary"]["unit_nav"]) / 1e8
                    )
                    result["basic_info"]["estimated_size_wan"] = round(estimated_size, 2)
            print(f"   ✅ 基金份额: {row.get('fd_share', '?')}万份")
    except Exception as e:
        print(f"   ⚠️  份额数据获取失败: {e}")

    # ---- 总结 ----
    print(f"\n📋 基金数据获取总结:")
    checks = [
        ("基本信息(费率/类型)", bool(result["basic_info"] and result["basic_info"].get("name"))),
        ("净值", bool(result["nav_summary"])),
        ("持仓", bool(result["portfolio"])),
        ("基金经理", bool(result["manager_info"])),
    ]
    for name, ok in checks:
        print(f"   {'✅' if ok else '❌'} {name}")

    # 写入 JSON
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)

    print(f"\n✅ 基金数据已保存: {output_path}")
    return output_path


# ============================================================
# 辅助
# ============================================================

def _safe_float(val) -> Optional[float]:
    """安全转换为 float"""
    if val is None:
        return None
    try:
        return round(float(val), 2)
    except (TypeError, ValueError):
        return None


# ============================================================
# CLI
# ============================================================

def main():
    if len(sys.argv) < 2:
        print("用法: python run_fund.py <fund_ts_code> [workspace_dir]")
        print("示例: python run_fund.py 510300.OF")
        sys.exit(1)

    ts_code = sys.argv[1]
    if len(sys.argv) >= 3:
        workspace_dir = Path(sys.argv[2])
    else:
        workspace_dir = Path(__file__).parent / "workspace"

    fetch_fund_for_harness(ts_code, workspace_dir)


if __name__ == "__main__":
    main()
