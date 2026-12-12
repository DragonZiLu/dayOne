#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中国中药 00570.HK 结构化数据拉取（Tushare Pro + AKShare 双源，缓存到 cache/hk_00570/）

口径警示：AKShare/东财港股财务接口会把人民币报表折算成港元展示，
必须以港交所公告原文（人民币千元）为准。本脚本两源都留档以便交叉核对。
"""
import sys
import traceback
from pathlib import Path

import pandas as pd

_HERE = Path(__file__).parent
sys.path.insert(0, str(_HERE))
OUT = _HERE / "cache" / "hk_00570"
OUT.mkdir(parents=True, exist_ok=True)

CODE = "00570"
TS_CODE = "00570.HK"
START, END = "20160101", "20261208"


def save(df, name):
    if df is None or (hasattr(df, "empty") and df.empty):
        print(f"  [EMPTY] {name}")
        return
    df.to_csv(OUT / f"{name}.csv", index=False)
    print(f"  [OK] {name}: rows={len(df)} cols={list(df.columns)[:12]}")


def safe(label, fn, name=None):
    print(f"\n--- {label} ---")
    try:
        df = fn()
        save(df, name or label)
        return df
    except Exception as e:
        print(f"  [ERR] {type(e).__name__}: {str(e)[:200]}")
        return None


# ============ 1. Tushare Pro ============
print("=" * 70)
print("1. Tushare Pro 港股接口")
print("=" * 70)
try:
    from tushare_helper import init_pro
    pro = init_pro()
    print("  init_pro OK")
except Exception as e:
    pro = None
    print(f"  init_pro ERR {e}")

if pro is not None:
    safe("hk_basic", lambda: pro.hk_basic(ts_code=TS_CODE), "ts_hk_basic")
    safe("hk_daily_all", lambda: pro.hk_daily(ts_code=TS_CODE, start_date=START, end_date=END), "ts_hk_daily")
    # 关键：不传 period 返回全部报告期（2016 至今，含 2026 中报）
    for api in ["hk_fina_indicator", "hk_income", "hk_balancesheet", "hk_cashflow"]:
        f = getattr(pro, api, None)
        if f is None:
            print(f"  [SKIP] {api} 接口不存在")
            continue
        safe(f"all_{api}", lambda f=f: f(ts_code=TS_CODE), f"ts_{api}_all")
        safe(f"latest_{api}", lambda f=f: f(ts_code=TS_CODE, period="20251231"), f"ts_{api}")

# ============ 2. AKShare 结构化接口 ============
print("\n" + "=" * 70)
print("2. AKShare 港股结构化接口")
print("=" * 70)
import akshare as ak

safe("主要指标_报告期",
     lambda: ak.stock_financial_hk_analysis_indicator_em(symbol=CODE, indicator="报告期"),
     "ak_indicator_period")
safe("主要指标_近五年",
     lambda: ak.stock_financial_hk_analysis_indicator_em(symbol=CODE, indicator="近五年"),
     "ak_indicator_5y")

for tbl in ["利润表", "资产负债表", "现金流量表"]:
    for ind in ["年度", "报告期"]:
        safe(f"财报_{tbl}_{ind}",
             lambda tbl=tbl, ind=ind: ak.stock_financial_hk_report_em(
                 stock=CODE, symbol=tbl, indicator=ind),
             f"ak_report_{tbl}_{ind}")

for ind in ["市盈率(TTM)", "市净率"]:
    safe(f"估值分位_{ind}",
         lambda ind=ind: ak.stock_hk_valuation_baidu(symbol=CODE, indicator=ind, period="近十年"),
         f"ak_val10y_{ind.replace('(', '_').replace(')', '')}")

# ============ 3. 汇率 ============
print("\n" + "=" * 70)
print("3. HKD/CNY 汇率")
print("=" * 70)
safe("汇率_中行",
     lambda: ak.currency_boc_sina(symbol="港币", start_date="20260101", end_date="20261208"),
     "fx_hkd_cny")

print("\n" + "=" * 70)
print("DONE ->", OUT)
print("=" * 70)
