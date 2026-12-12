#!/usr/bin/env python3
"""一次性测试：美图 1357.HK 的 Tushare HK 接口可用性"""
import sys, time
from pathlib import Path
_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro

pro = init_pro()

def try_call(name, fn):
    try:
        print(f"\n=== {name} ===")
        df = fn()
        if df is None:
            print("  None")
        elif hasattr(df, 'empty') and df.empty:
            print("  empty")
        else:
            print(f"  rows={len(df)} cols={list(df.columns)[:20]}")
            print(df.head(3).to_string())
    except Exception as e:
        print(f"  ❌ {e}")

# 港股基础信息
try_call("hk_basic", lambda: pro.hk_basic(ts_code="01357.HK", fields='ts_code,name,fullname,curr_type,board,list_date'))
try_call("hk_basic(all)", lambda: pro.hk_basic(ts_code="01357.HK"))
# 港股日线
try_call("hk_daily", lambda: pro.hk_daily(ts_code="01357.HK", start_date="20260701", end_date="20260720"))
# 港股财务指标
try_call("hk_financials", lambda: pro.hk_financials(ts_code="01357.HK", period="20251231"))
try_call("hk_profit", lambda: pro.hk_profit(ts_code="01357.HK", period="20251231"))
try_call("hk_cashflow", lambda: pro.hk_cashflow(ts_code="01357.HK", period="20251231"))
try_call("hk_balancesheet", lambda: pro.hk_balancesheet(ts_code="01357.HK", period="20251231"))
try_call("hk_deriv_financials", lambda: pro.hk_deriv_financials(ts_code="01357.HK", period="20251231"))
