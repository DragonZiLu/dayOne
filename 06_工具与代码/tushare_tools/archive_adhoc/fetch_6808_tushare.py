#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""高鑫零售 06808.HK Tushare 港股补充：行情/财务/估值分位/汇率 + 同行估值"""
import sys
from pathlib import Path
import pandas as pd
_H = Path(__file__).resolve().parent
sys.path.insert(0, str(_H))
OUT = _H / "cache" / "hk_6808"
OUT.mkdir(parents=True, exist_ok=True)
CODE, TS = "06808", "06808.HK"
START, END = "20160101", "20261208"

def save(df, name):
    if df is None or (hasattr(df, "empty") and df.empty):
        print(f"  [EMPTY] {name}"); return
    df.to_csv(OUT / f"{name}.csv", index=False)
    print(f"  [OK] {name}: rows={len(df)} cols={list(df.columns)[:10]}")

def safe(label, fn, name=None):
    print(f"\n--- {label} ---")
    try:
        df = fn(); save(df, name or label); return df
    except Exception as e:
        print(f"  [ERR] {type(e).__name__}: {str(e)[:160]}"); return None

from tushare_helper import init_pro
pro = init_pro()
if pro:
    safe("hk_basic", lambda: pro.hk_basic(ts_code=TS), "ts_hk_basic")
    safe("hk_daily", lambda: pro.hk_daily(ts_code=TS, start_date=START, end_date=END), "ts_hk_daily")
    for api in ["hk_fina_indicator", "hk_income", "hk_balancesheet", "hk_cashflow", "hk_daily_basic"]:
        f = getattr(pro, api, None)
        if f is None:
            print(f"[SKIP] {api}"); continue
        safe(api, lambda f=f: f(ts_code=TS), f"ts_{api}_all")

import akshare as ak
for ind in ["市盈率(TTM)", "市净率", "股息率"]:
    safe(f"val_{ind}", lambda ind=ind: ak.stock_hk_valuation_baidu(symbol=CODE, indicator=ind, period="近十年"),
         f"ak_val10y_{ind.replace('(','').replace(')','')}")
safe("fx", lambda: ak.currency_boc_sina(symbol="港币", start_date="20260101", end_date="20261208"), "fx_hkd_cny")
# 同行估值（A股）
safe("peers", lambda: ak.stock_a_indicator_lg(symbol="601933"), "peer_yonghui_indicator")  # 永辉
print("\nDONE ->", OUT)
