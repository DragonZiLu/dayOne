#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""港股 6 家：最终指标表（修正 TTM 年报判定 + 分红口径）"""
import pandas as pd
import numpy as np
from pathlib import Path

D = Path("/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache/hk_batch")
FX = 0.855
MCAP = {"00512": 157.96, "00220": 357.21, "00151": 347.18, "00303": 135.02, "06110": 69.14, "00968": 194.51}
NAME = {"00512": "远大医药", "00220": "统一企业中国", "00151": "中国旺旺", "00303": "VTECH", "06110": "滔搏", "00968": "信义光能"}


def pv(code, tbl):
    df = pd.read_csv(D / f"{code}_{tbl}.csv")
    df["d"] = pd.to_datetime(df["REPORT_DATE"])
    df["item"] = df["STD_ITEM_NAME"].astype(str).str.strip()
    return (df.pivot_table(index="d", columns="item", values="AMOUNT", aggfunc="first").sort_index() / 1e8)


def is_annual(ds, last):
    """用 START_DATE 与 REPORT_DATE 跨度判断：≈365天为年报"""
    return abs((last - START[last]).days - 365) <= 20


START = {}


def ttm(z, col):
    ds = sorted(z.index)
    last = ds[-1]
    if is_annual(ds, last):
        return z.loc[last, col] / 1e8, f"{last.date()}(年报)"
    py = [d for d in ds if d.month == last.month and d.year == last.year - 1]
    fy = [d for d in ds if d > py[-1] and d != last and is_annual(ds, d)] if py else []
    if not py or not fy:
        return z.loc[last, col] / 1e8, f"{last.date()}(单期)"
    v = z.loc[last, col] / 1e8 + z.loc[fy[-1], col] / 1e8 - z.loc[py[-1], col] / 1e8
    return v, f"{last.date()}+{fy[-1].date()}-{py[-1].date()}"


rows = []
for code in MCAP:
    ind = pd.read_csv(D / f"{code}_indicator_period.csv")
    ind["d"] = pd.to_datetime(ind["REPORT_DATE"])
    ind["s"] = pd.to_datetime(ind["START_DATE"])
    START.update(dict(zip(ind["d"], ind["s"])))
    z = ind.set_index("d").sort_index()
    bs, cf = pv(code, "资产负债表"), pv(code, "现金流量表")
    b = bs.iloc[-1]
    ni, f_n = ttm(z, "HOLDER_PROFIT")
    rev, _ = ttm(z, "OPERATE_INCOME")
    eq = float(b.get("股东权益", np.nan))

    cash_keys = [k for k in b.index if any(w in str(k) for w in ["现金", "存款"])]
    cash = sum(float(b[k]) for k in cash_keys if pd.notna(b[k]))
    debt_keys = [k for k in b.index if any(w in str(k) for w in ["短期贷款", "长期贷款", "债券", "借款"])]
    debt = sum(float(b[k]) for k in debt_keys if pd.notna(b[k]))

    div_cols = [k for k in cf.columns if "股息" in str(k)]
    div_annual = None
    if div_cols:
        s = cf[div_cols[0]].dropna()
        # 现金流表的年报期：START_DATE 与 REPORT_DATE 跨约 365 天
        cf_raw = pd.read_csv(D / f"{code}_现金流量表.csv")
        cf_raw["d"] = pd.to_datetime(cf_raw["REPORT_DATE"])
        cf_raw["s"] = pd.to_datetime(cf_raw["START_DATE"])
        ann_set = set(cf_raw.loc[(cf_raw["d"] - cf_raw["s"]).dt.days.between(340, 380), "d"])
        ann = [d for d in s.index if d in ann_set]
        if ann:
            div_annual = float(s.loc[ann[-1]])

    rows.append({
        "代码": code, "公司": NAME[code],
        "市值亿HKD": MCAP[code], "市值亿CNY": round(MCAP[code] * FX, 1),
        "报表期": str(z.index[-1].date()), "TTM净利": round(ni, 2), "TTM口径": f_n,
        "TTM营收": round(rev, 1),
        "PE_TTM": round(MCAP[code] * FX / ni, 1) if ni > 0 else None,
        "净资产": round(eq, 1), "PB": round(MCAP[code] * FX / eq, 2),
        "现金": round(cash, 1), "有息债": round(debt, 1), "净现金": round(cash - debt, 1),
        "净现金/市值%": round((cash - debt) / (MCAP[code] * FX) * 100, 1),
        "资产负债率%": round(float(b.get("总负债", 0) / b.get("总资产", 1)) * 100, 1),
        "年度分红": round(div_annual, 1) if div_annual else None,
        "股息率%": round(div_annual / (MCAP[code] * FX) * 100, 2) if div_annual else None,
        "派息率%": round(div_annual / ni * 100, 0) if div_annual and ni > 0 else None,
    })

df = pd.DataFrame(rows).set_index("公司")
pd.set_option("display.width", 320)
pd.set_option("display.max_columns", 100)
print(df.T.to_string())
df.to_csv(D / "metrics_final.csv")

print("\n\n【净现金明细】")
for code in MCAP:
    b = pv(code, "资产负债表").iloc[-1]
    ck = [k for k in b.index if any(w in str(k) for w in ["现金", "存款", "金融资产"])]
    print(code, NAME[code], {k: round(float(b[k]), 1) for k in ck if pd.notna(b[k])})
