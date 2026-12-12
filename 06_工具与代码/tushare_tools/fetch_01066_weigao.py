#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""威高股份 01066.HK 结构化数据拉取（Tushare Pro，缓存到 cache/hk_01066/）

口径警示：港股报表币种为人民币（CNY），股价/市值为港元（HKD）。
"""
import sys
from pathlib import Path

import pandas as pd

_HERE = Path(__file__).parent
sys.path.insert(0, str(_HERE))
OUT = _HERE / "cache" / "hk_01066"
OUT.mkdir(parents=True, exist_ok=True)

TS_CODE = "01066.HK"
START, END = "20150101", "20261211"


def save(df, name):
    if df is None or (hasattr(df, "empty") and df.empty):
        print(f"  [EMPTY] {name}")
        return None
    df.to_csv(OUT / f"{name}.csv", index=False)
    print(f"  [OK] {name}: rows={len(df)}")
    return df


def safe(label, fn, name=None):
    try:
        df = fn()
        return save(df, name or label)
    except Exception as e:
        print(f"  [ERR] {label}: {type(e).__name__}: {str(e)[:200]}")
        return None


from tushare_helper import init_pro

pro = init_pro()

safe("hk_basic", lambda: pro.hk_basic(ts_code=TS_CODE), "ts_hk_basic")
safe("hk_daily", lambda: pro.hk_daily(ts_code=TS_CODE, start_date=START, end_date=END), "ts_hk_daily")

for api in ["hk_fina_indicator", "hk_income", "hk_balancesheet", "hk_cashflow"]:
    f = getattr(pro, api, None)
    if f is None:
        print(f"  [SKIP] {api}")
        continue
    safe(f"all_{api}", lambda f=f: f(ts_code=TS_CODE), f"ts_{api}_all")

# 同行：港股同赛道 + A 股子公司/可比
HK_PEERS = ["00853.HK", "01789.HK", "01858.HK", "02160.HK", "02607.HK"]
A_PEERS = ["688161.SH", "002901.SZ", "300003.SZ", "300453.SZ", "603987.SH",
           "600529.SH", "300529.SZ", "688236.SH"]

rows = []
for code in HK_PEERS + A_PEERS:
    try:
        b = pro.hk_basic(ts_code=code)
        name = b.iloc[0]["name"] if b is not None and not b.empty else code
    except Exception:
        b = pro.stock_basic(ts_code=code, fields="ts_code,name,industry")
        name = b.iloc[0]["name"] if b is not None and not b.empty else code
    rows.append({"ts_code": code, "name": name, "market": "HK" if code.endswith("HK") else "A"})
    print("  peer:", code, name)
pd.DataFrame(rows).to_csv(OUT / "peers_list.csv", index=False)

# 宏观：汇率
safe("fx", lambda: pro.fx_daily(ts_code="USDHKD.FXCM", start_date="20260101", end_date=END), "fx_usdhkd")

print("DONE ->", OUT)
