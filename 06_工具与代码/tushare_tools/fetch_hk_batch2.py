#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""港股补充采集：中报/报告期数据、长周期估值分位、汇率"""
import akshare as ak
import pandas as pd
import traceback
from pathlib import Path

OUT = Path("/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache/hk_batch")

CODES = ["00512", "00220", "00151", "00303", "06110", "00968"]

print("[1] 汇率 HKD/CNY")
try:
    fx = ak.currency_boc_sina(symbol="港币", start_date="20261001", end_date="20261108")
    print(fx.tail(3).to_string())
except Exception:
    traceback.print_exc()
    try:
        fx = ak.fx_spot_quote()
        print(fx.head(20).to_string())
    except Exception:
        traceback.print_exc()

print("\n[2] indicator='报告期' 最近 8 期")
for c in CODES:
    try:
        df = ak.stock_financial_hk_analysis_indicator_em(symbol=c, indicator="报告期")
        df.to_csv(OUT / f"{c}_indicator_period.csv", index=False)
        d = df[["REPORT_DATE", "OPERATE_INCOME", "HOLDER_PROFIT", "ROE_AVG", "BASIC_EPS", "BPS"]].copy()
        d["OPERATE_INCOME"] = (d["OPERATE_INCOME"] / 1e8).round(1)
        d["HOLDER_PROFIT"] = (d["HOLDER_PROFIT"] / 1e8).round(2)
        print(f"--- {c} rows={len(df)}")
        print(d.head(8).to_string(index=False))
    except Exception:
        print(c, "ERR", repr(e) if (e := None) else "")
        traceback.print_exc()

print("\n[3] 长周期估值分位（近十年）")
for c in CODES:
    for ind in ["市盈率(TTM)", "市净率"]:
        try:
            df = ak.stock_hk_valuation_baidu(symbol=c, indicator=ind, period="近十年")
            if df is None or not len(df):
                print(c, ind, "empty")
                continue
            df.to_csv(OUT / f"{c}_val10y_{ind.replace('(', '_').replace(')', '')}.csv", index=False)
            v = df["value"].astype(float)
            cur = v.iloc[-1]
            pct = (v < cur).mean() * 100
            print(f"{c} {ind}: 当前 {cur:.2f} 分位 {pct:.1f}% 中位 {v.median():.2f} 区间 [{v.min():.2f},{v.max():.2f}] n={len(v)}")
        except Exception:
            print(c, ind, "ERR", traceback.format_exc()[:150])
