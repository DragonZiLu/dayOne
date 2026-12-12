#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中国铁塔（00788.HK）估值序列与 FCF/EV 计算
- 价格统一为并股后口径（2025-02-20 前 ×10）
- TTM 归母净利用年报/中报拼接
- 输出 06_工具与代码/cache/00788/valuation_series.csv
"""
import os
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv
import tushare as ts

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent / "cache" / "00788"
load_dotenv(HERE / ".env")
pro = ts.pro_api(os.getenv("TUSHARE_TOKEN"))

SHARES = 17.6008e9          # 并股后总股本（176.008 亿股 / 10）
SPLIT = "20250220"
# 年末 HKD->CNY 中间价（历史已公布值；2025/2026 为近似）
FX = {2019: 0.8955, 2020: 0.8416, 2021: 0.8176, 2022: 0.8933,
      2023: 0.9068, 2024: 0.9398, 2025: 0.9200, 2026: 0.9200}

fi = pd.read_json(CACHE / "fina_indicator.json")
fi["end_date"] = fi["end_date"].astype(str)

daily = pd.read_json(CACHE / "daily.json")
daily["dt"] = pd.to_datetime(daily["trade_date"].astype(str))
daily = daily.sort_values("dt").set_index("dt")
daily.loc[daily.index < pd.Timestamp(SPLIT), "close"] *= 10  # 并股调整

# 利润表/资产负债表
inc = pd.read_json(CACHE / "income.json")
inc["d"] = pd.to_datetime(inc["d"].astype(str).str[:10])
inc = inc.set_index("d").sort_index()
bs = pd.read_json(CACHE / "balancesheet.json")
bs["d"] = pd.to_datetime(bs["d"].astype(str).str[:10])
bs = bs.set_index("d").sort_index()
cf = pd.read_json(CACHE / "cashflow.json")
cf["d"] = pd.to_datetime(cf["d"].astype(str).str[:10])
cf = cf.set_index("d").sort_index()

np_series = (inc["股东应占溢利"] / 1e8).dropna()
equity = (bs["股东权益"] / 1e8).dropna()


def ttm_profit(d):
    """截至 d 的 TTM 归母净利润（亿元）"""
    past = np_series[np_series.index <= d]
    if len(past) == 0:
        return np.nan
    last = past.index[-1]
    if last.month == 12:
        return past.iloc[-1]
    prev_annual = past[past.index.month == 12]
    prev_interim = past[(past.index.month == 6) & (past.index.year == last.year - 1)]
    if len(prev_annual) and len(prev_interim):
        return past.iloc[-1] + prev_annual.iloc[-1] - prev_interim.iloc[-1]
    return past.iloc[-1]


def latest_equity(d):
    past = equity[equity.index <= d]
    return past.iloc[-1] if len(past) else np.nan


rows = []
for dt, px in daily["close"].items():
    tp = ttm_profit(dt)
    eq = latest_equity(dt)
    mcap_hkd = px * SHARES / 1e8
    mcap_cny = mcap_hkd * FX.get(dt.year, 0.92)
    rows.append({"date": dt, "close": px, "mcap亿HKD": mcap_hkd, "mcap亿CNY": mcap_cny,
                 "ttm_np亿": tp, "PE": mcap_cny / tp if tp and tp > 0 else np.nan,
                 "equity亿": eq, "PB": mcap_cny / eq if eq else np.nan})
v = pd.DataFrame(rows).set_index("date")
v.to_csv(CACHE / "valuation_series.csv")

pd.set_option("display.width", 220)
print("=== 最新 ===")
last = v.iloc[-1]
print(f"{last.name.date()} 收盘 {last.close:.3f} HKD  市值 {last['mcap亿HKD']:.0f} 亿HKD / "
      f"{last['mcap亿CNY']:.0f} 亿CNY  TTM净利 {last['ttm_np亿']:.1f} 亿  "
      f"PE {last.PE:.2f}x  PB {last.PB:.2f}x")

print("\n=== 近一年区间 ===")
y = v[v.index >= v.index[-1] - pd.Timedelta(days=365)]
print(f"52周 高 {y.close.max():.2f} / 低 {y.close.min():.2f} / 现价 {y.close.iloc[-1]:.2f}，"
      f"距高点 {y.close.iloc[-1]/y.close.max()-1:+.1%}")

print("\n=== 年度末估值 ===")
print(v[v.index.month == 12].groupby(v[v.index.month == 12].index.year).last()[
    ["close", "mcap亿HKD", "mcap亿CNY", "ttm_np亿", "PE", "PB"]].round(2).to_string())

w = v[v.index >= "2021-12-09"]
print("\n=== 5年分位（2021-12 至今，日频）===")
for col in ["PE", "PB"]:
    s = w[col].dropna()
    print(f"{col}: 当前 {s.iloc[-1]:.2f} | 均值 {s.mean():.2f} | 中位 {s.median():.2f} | "
          f"区间 {s.min():.2f}~{s.max():.2f} | 分位 {(s < s.iloc[-1]).mean():.0%}")

# ---- FCF / EV 逐年 ----
print("\n=== FCF / EV（年末市值，FX 年末中间价）===")
out = []
for yr in range(2019, 2026):
    d = pd.Timestamp(f"{yr}-12-31")
    c, b = cf.loc[cf.index <= d].iloc[-1], bs.loc[bs.index <= d].iloc[-1]
    if c.name.year != yr:
        continue
    ocf = c["经营业务现金净额"] / 1e8
    capex = (c.get("购建固定资产", 0) + c.get("购建无形资产及其他资产", 0)) / 1e8
    fcf = ocf - capex
    debt = sum(b.get(k, 0) for k in ["短期贷款", "长期贷款", "融资租赁负债(流动)", "融资租赁负债(非流动)"]) / 1e8
    cash = b["现金及等价物"] / 1e8
    px = daily["close"][daily.index <= d].iloc[-1]
    mcap = px * SHARES / 1e8 * FX[yr]
    ev = mcap + debt - cash
    out.append({"年份": yr, "FCF": round(fcf, 1), "市值CNY": round(mcap), "有息负债": round(debt, 1),
                "现金": round(cash, 1), "EV": round(ev), "FCF/EV%": round(fcf / ev * 100, 1),
                "净债务/权益%": round((debt - cash) / (b["股东权益"] / 1e8) * 100, 1)})
t = pd.DataFrame(out)
print(t.to_string(index=False))
print(f"\n5年（2021-2025）平均 FCF/EV：{t[t['年份']>=2021]['FCF/EV%'].mean():.1f}%")
