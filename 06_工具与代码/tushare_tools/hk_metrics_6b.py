#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""港股 6 家：TTM / 净现金 / 分红派息率（严谨版）"""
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


def ttm(z, col):
    """z: indicator df with d index; 用 最新期 + 上一完整年 - 上年同期"""
    ds = sorted(z.index)
    last = ds[-1]
    # 找上年同月同日
    same_prev_year = [d for d in ds if d.month == last.month and d.year == last.year - 1]
    if not same_prev_year:
        return z.loc[last, col] / 1e8, f"{last.date()} 单期(无同期)"
    py = same_prev_year[-1]
    # 上一完整年（> py 的最近年报，月=last.month 且是年度）
    annual = [d for d in ds if d > py and d != last]
    if not annual:
        return z.loc[last, col] / 1e8, f"{last.date()} 单期"
    fy = annual[-1]
    v = z.loc[last, col] / 1e8 + z.loc[fy, col] / 1e8 - z.loc[py, col] / 1e8
    return v, f"{last.date()} + {fy.date()} - {py.date()}"


for code in MCAP:
    ind = pd.read_csv(D / f"{code}_indicator_period.csv")
    ind["d"] = pd.to_datetime(ind["REPORT_DATE"])
    z = ind.set_index("d").sort_index()
    bs = pv(code, "资产负债表")
    cf = pv(code, "现金流量表")
    b = bs.iloc[-1]

    print(f"\n{'='*70}\n{code} {NAME[code]}  市值 {MCAP[code]:.1f}亿HKD = {MCAP[code]*FX:.1f}亿CNY")
    print("资产负债表期:", bs.index[-1].date(), "| 现金流期:", cf.index[-1].date())

    ni, formula = ttm(z, "HOLDER_PROFIT")
    rev, _ = ttm(z, "OPERATE_INCOME")
    print(f"TTM净利 = {ni:.2f}亿 (算法 {formula}) | TTM营收 = {rev:.1f}亿")
    eq = float(b.get("股东权益", np.nan))
    print(f"PE_TTM = {MCAP[code]*FX/ni:.1f}" if ni > 0 else f"PE_TTM = 亏损/极低({ni:.2f})")
    print(f"净资产(归母) = {eq:.1f}亿 -> PB = {MCAP[code]*FX/eq:.2f}")

    # 现金类科目（打印实际存在的）
    cash_keys = [k for k in b.index if any(w in str(k) for w in ["现金", "存款", "金融资产"])]
    debt_keys = [k for k in b.index if any(w in str(k) for w in ["贷款", "债券", "票据", "融资租赁", "借款"])]
    print("现金类:", {k: round(float(b[k]), 1) for k in cash_keys if pd.notna(b[k]) and k in b.index})
    print("负债类:", {k: round(float(b[k]), 1) for k in debt_keys if pd.notna(b[k]) and k in b.index})

    # 分红：近 5 期已付股息
    dk = [k for k in cf.columns if "股息" in str(k) and "已付" in str(k)]
    if dk:
        s = cf[dk[0]].dropna()
        print("已付股息(亿):", {str(d.date()): round(float(v), 1) for d, v in s.items() if d.year >= 2021})
        last3 = s[s.index >= s.index.max() - pd.DateOffset(years=1)]
        print(f"最近12个月已付股息 = {last3.sum():.1f}亿 -> 股息率(静态) = {last3.sum()/(MCAP[code]*FX)*100:.2f}%")
        if ni > 0:
            print(f"派息率(最近12个月/ TTM净利) = {last3.sum()/ni*100:.0f}%")
