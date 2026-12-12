#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""港股 6 家财务汇总：FCF / 分红 / 净现金 / 估值（统一人民币口径）"""
import pandas as pd
import numpy as np
from pathlib import Path

D = Path("/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache/hk_batch")
FX = 0.855  # 1 HKD -> CNY (2026-11-07 中行 85.5/100)

CODES = {"00512": "远大医药", "00220": "统一企业中国", "00151": "中国旺旺",
         "00303": "VTECH", "06110": "滔搏", "00968": "信义光能"}
PRICE = {"00512": 4.45, "00220": 8.27, "00151": 2.985, "00303": 53.25, "06110": 1.115, "00968": 2.13}
MCAP = {"00512": 157.96, "00220": 357.21, "00151": 347.18, "00303": 135.02, "06110": 69.14, "00968": 194.51}


def pivot(code, tbl):
    df = pd.read_csv(D / f"{code}_{tbl}.csv")
    df["d"] = pd.to_datetime(df["REPORT_DATE"])
    df["item"] = df["STD_ITEM_NAME"].astype(str).str.strip()
    p = df.pivot_table(index="d", columns="item", values="AMOUNT", aggfunc="first")
    return p.sort_index() / 1e8  # 亿元


rows = []
for code, name in CODES.items():
    cf = pivot(code, "现金流量表")
    bs = pivot(code, "资产负债表")
    inc = pivot(code, "利润表")
    ind = pd.read_csv(D / f"{code}_indicator_period.csv")
    ind["d"] = pd.to_datetime(ind["REPORT_DATE"])
    ind = ind.sort_values("d")

    latest_bs = bs.index.max()
    b = bs.loc[latest_bs]

    def g(series_name, default=np.nan):
        return b.get(series_name, default)

    # 最近 5 个年报期
    yrs = [d for d in cf.index if d.month in (12, 3, 2)][-6:]

    rec = {"code": code, "name": name, "价格HKD": PRICE[code], "市值亿HKD": MCAP[code],
           "市值亿CNY": round(MCAP[code] * FX, 1), "最新报表期": str(latest_bs.date())}

    # 现金流：近 6 期 OCF / capex / FCF / 分红
    for d in yrs[-5:]:
        r = cf.loc[d]
        ocf = r.get("经营业务现金净额", np.nan)
        capex = (r.get("购建固定资产", 0) or 0) + (r.get("购建无形资产及其他资产", 0) or 0)
        div = r.get("已付股息(融资)", np.nan)
        fcf = ocf - capex if pd.notna(ocf) else np.nan
        rec[f"FY{d.year}{'Q' + str((d.month-1)//3+1) if d.month != 12 else ''}_OCF"] = round(ocf, 1) if pd.notna(ocf) else None
        rec[f"FY{d.year}{'Q' + str((d.month-1)//3+1) if d.month != 12 else ''}_CAPEX"] = round(capex, 1) if pd.notna(capex) else None
        rec[f"FY{d.year}{'Q' + str((d.month-1)//3+1) if d.month != 12 else ''}_FCF"] = round(fcf, 1) if pd.notna(fcf) else None
        rec[f"FY{d.year}{'Q' + str((d.month-1)//3+1) if d.month != 12 else ''}_DIV"] = round(div, 1) if pd.notna(div) else None

    # 资产负债表
    rec["货币资金"] = round(float(g("现金及等价物", 0) + 0 if pd.isna(g("现金及等价物")) else g("现金及等价物")), 1)
    cash = sum(float(b.get(k, 0) or 0) for k in ["现金及等价物", "短期存款", "受限制存款及现金", "指定以公允价值记账之金融资产(流动)"])
    debt = sum(float(b.get(k, 0) or 0) for k in ["短期贷款", "长期贷款", "应付债券", "可转换票据及债券", "融资租赁负债(流动)", "融资租赁负债(非流动)"])
    rec["类现金合计"] = round(cash, 1)
    rec["有息负债"] = round(debt, 1)
    rec["净现金"] = round(cash - debt, 1)
    rec["净资产_归母"] = round(float(b.get("股东权益", np.nan)), 1)
    rec["总资产"] = round(float(b.get("总资产", np.nan)), 1)
    rec["总负债"] = round(float(b.get("总负债", np.nan)), 1)
    rec["商誉"] = round(float(b.get("商誉", 0) or 0), 1)
    rec["资产负债率%"] = round(float(b.get("总负债", 0) / b.get("总资产", 1)) * 100, 1)

    # TTM 净利（最新报告期 + 上年年报 - 上年同期）
    z = ind.set_index("d")
    last = z.index.max()
    prev_fy = [d for d in z.index if d.month == last.month and d.year == last.year - 1]
    last_fy = [d for d in z.index if d < last and d.month == last.month and d.year != last.year]
    if last.month in (12, 3, 2) and (last.month == 12 or last.month == 3 and False):
        pass
    np_last = z.loc[last, "HOLDER_PROFIT"] / 1e8
    # 判断 last 是否年报：与同月上一期相隔 1 年
    annual = last.month in (12, 3, 2) and not any((d.month == last.month and d.year == last.year - 1 and (last - d).days < 400) for d in z.index if d < last) is False
    ttm = None
    if prev_fy:
        d0 = prev_fy[0]
        d1 = [d for d in z.index if d < d0 and d.month == d0.month]
        if d1:
            ttm = np_last + z.loc[d0, "HOLDER_PROFIT"] / 1e8 - z.loc[d1[0], "HOLDER_PROFIT"] / 1e8
    if ttm is None:
        ttm = np_last
    rec["TTM净利"] = round(ttm, 2)
    rec["PE_TTM"] = round(MCAP[code] * FX / ttm, 1) if ttm and ttm > 0 else None
    rec["PB"] = round(MCAP[code] * FX / rec["净资产_归母"], 2) if rec["净资产_归母"] else None

    # 股息率：最近年报已付股息 / 市值
    div_fy = [v for k, v in rec.items() if k.endswith("_DIV") and v]
    rec["最近年度分红亿"] = div_fy[-1] if div_fy else None
    rec["股息率%(最近年度)"] = round(div_fy[-1] / (MCAP[code] * FX) * 100, 2) if div_fy else None

    rows.append(rec)

df = pd.DataFrame(rows)
pd.set_option("display.width", 300)
pd.set_option("display.max_columns", 200)
print(df.T.to_string())
df.to_csv(D / "metrics_6hk.csv", index=False)
