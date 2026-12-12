#!/usr/bin/env python3
"""中海物业 02669.HK 估值与财务指标精算
- 历史年末 PE / PB / 股息率序列 + 分位
- 当前 PE/PB/股息率/FCF Yield/EV 拆解
- 关键质量指标：ROE、应收/营收、OCF/净利、净现金结构
用法: python3 calc_zhonghai_valuation.py
"""
import json
from pathlib import Path

import pandas as pd

_PROJ = Path(__file__).resolve().parent
CACHE = _PROJ / "cache"
d = json.loads((CACHE / "zhonghai_02669_hk_data.json").read_text(encoding="utf-8"))

SHARES = 32.845  # 亿股，由 2025 归母 13.668 亿 / EPS 0.4162 反推
FX_NOW = d["fx_hkd_cny"]["rate"]

ic_a = pd.DataFrame(d["income_annual_yi"])
bs_a = pd.DataFrame(d["balancesheet_annual_yi"])
cf_a = pd.DataFrame(d["cashflow_annual_yi"])
ic_h = pd.DataFrame(d["income_half_yi"])
bs_h = pd.DataFrame(d["balancesheet_half_yi"])
cf_h = pd.DataFrame(d["cashflow_half_yi"])

# 年末收盘价（东财日线）
px = pd.read_csv(CACHE / "zhonghai_02669_daily_em.csv", parse_dates=["日期"])
px = px.sort_values("日期")
px["year"] = px["日期"].dt.year
year_end = px.groupby("year").agg(close=("收盘", "last"), date=("日期", "last"))

# 年末 HKD/CNY 汇率（近似值，来自人行中间价量级；用于历史 PE/PB 换算，误差 <3%）
FX_BY_YEAR = {2015: 0.836, 2016: 0.894, 2017: 0.836, 2018: 0.878, 2019: 0.896,
              2020: 0.841, 2021: 0.817, 2022: 0.893, 2023: 0.906, 2024: 0.940,
              2025: 0.920, 2026: FX_NOW}

rows = []
for y in range(2019, 2027):
    if y not in year_end.index:
        continue
    close = float(year_end.loc[y, "close"])
    mcap_hkd = close * SHARES
    fx = FX_BY_YEAR.get(y, FX_NOW)
    mcap_rmb = mcap_hkd * fx
    # 该年可得的最近一期归母净利（年末股价对应已披露年报）
    ni_y = ic_a.loc[f"{y-1}-12-31", "归母净利润"] if y - 1 >= 2012 else None
    # 年末实际 PE 用「上一年年报净利」（y 年末已知最新年报 = y-1）
    ni = ic_a.loc[f"{y-1}-12-31", "归母净利润"]
    eq = bs_a.loc[f"{y-1}-12-31", "净资产"]
    rows.append({
        "year": y,
        "close_HKD": round(close, 3),
        "mcap_HKD亿": round(mcap_hkd, 1),
        "fx": fx,
        "mcap_RMB亿": round(mcap_rmb, 1),
        "NI_RMB亿": round(float(ni), 2),
        "PE": round(mcap_rmb / float(ni), 2),
        "Eq_RMB亿": round(float(eq), 2),
        "PB": round(mcap_rmb / float(eq), 2),
    })
val = pd.DataFrame(rows)
print("=== 历史年末估值（PE=年末市值/上一年年报归母净利，PB=年末市值/上一年净资产）===")
print(val.to_string(index=False))

pe_hist = val.loc[val["year"] <= 2025, "PE"]
pb_hist = val.loc[val["year"] <= 2025, "PB"]

# 当前
close_now = float(d["quote"]["close"]) if "quote" in d else float(px.iloc[-1]["收盘"])
mcap_hkd_now = close_now * SHARES
mcap_rmb_now = mcap_hkd_now * FX_NOW
ni_ttm = float(ic_a.loc["2025-12-31", "归母净利润"]) - float(ic_h.loc["2025-06-30", "归母净利润"]) + float(ic_h.loc["2026-06-30", "归母净利润"])
eq_now = float(bs_h.loc["2026-06-30", "净资产"])
cash_now = float(bs_h.loc["2026-06-30", "现金及等价物"])
debt_now = float(bs_h.loc["2026-06-30", "短期贷款"]) if pd.notna(bs_h.loc["2026-06-30", "短期贷款"]) else 0.0
dps_ttm = 0.10 + 0.10  # 2026中期0.10 + 2025末期0.10（港元）

cur = {
    "date": str(px.iloc[-1]["日期"].date()),
    "close_HKD": close_now,
    "mcap_HKD亿": round(mcap_hkd_now, 1),
    "mcap_RMB亿": round(mcap_rmb_now, 1),
    "NI_2025_RMB亿": round(float(ic_a.loc["2025-12-31", "归母净利润"]), 2),
    "NI_TTM_RMB亿": round(ni_ttm, 2),
    "PE_2025": round(mcap_rmb_now / float(ic_a.loc["2025-12-31", "归母净利润"]), 2),
    "PE_TTM": round(mcap_rmb_now / ni_ttm, 2),
    "Eq_now_RMB亿": round(eq_now, 2),
    "PB_now": round(mcap_rmb_now / eq_now, 2),
    "DPS_TTM_HKD": dps_ttm,
    "div_yield": f"{dps_ttm/close_now*100:.2f}%",
    "div_yield_after_tax": f"{dps_ttm*0.8/close_now*100:.2f}%",
    "cash_RMB亿": round(cash_now, 2),
    "net_cash_RMB亿": round(cash_now - debt_now, 2),
    "net_cash_pct_of_mcap": f"{(cash_now-debt_now)/mcap_rmb_now*100:.1f}%",
    "EV_RMB亿": round(mcap_rmb_now - (cash_now - debt_now), 2),
}
print("\n=== 当前估值 ===")
for k, v in cur.items():
    print(f"  {k}: {v}")

print("\n=== 分位（2019-2025 年末样本）===")
for name, s, v in [("PE", pe_hist, cur["PE_2025"]), ("PB", pb_hist, cur["PB_now"])]:
    pct = (s < v).sum() / len(s) * 100
    print(f"  {name}: 当前 {v:.2f} vs 区间 {s.min():.1f}-{s.max():.1f}，均值 {s.mean():.1f}，分位 {pct:.0f}%")

# FCF / ROE / 质量
print("\n=== 质量指标（亿人民币）===")
q = pd.DataFrame({
    "营收": ic_a.loc["2019-12-31":, "营业额"],
    "归母净利": ic_a.loc["2019-12-31":, "归母净利润"],
    "毛利": ic_a.loc["2019-12-31":, "毛利"],
    "OCF": cf_a.loc["2019-12-31":, "经营业务现金净额_OCF"],
    "FCF": cf_a.loc["2019-12-31":, "FCF"],
    "净资产": bs_a.loc["2019-12-31":, "净资产"],
    "应收": bs_a.loc["2019-12-31":, "应收帐款"],
    "现金": bs_a.loc["2019-12-31":, "现金及等价物"],
}).astype(float)
q["毛利率%"] = (q["毛利"] / q["营收"] * 100).round(2)
q["净利率%"] = (q["归母净利"] / q["营收"] * 100).round(2)
q["ROE%"] = (q["归母净利"] / q["净资产"].shift(0) * 100).round(1)
q["应收/营收%"] = (q["应收"] / q["营收"] * 100).round(1)
q["OCF/净利"] = (q["OCF"] / q["归母净利"]).round(2)
q["FCF/净利"] = (q["FCF"] / q["归母净利"]).round(2)
print(q.round(2).to_string())

# 2026H1 单期质量
print("\n=== 2026H1 / 2025H1 对比（亿人民币）===")
h = pd.DataFrame({
    "2025H1": [ic_h.loc["2025-06-30", "营业额"], ic_h.loc["2025-06-30", "毛利"], ic_h.loc["2025-06-30", "归母净利润"],
               cf_h.loc["2025-06-30", "经营业务现金净额_OCF"], bs_h.loc["2025-06-30", "应收帐款"],
               bs_h.loc["2025-06-30", "现金及等价物"]],
    "2026H1": [ic_h.loc["2026-06-30", "营业额"], ic_h.loc["2026-06-30", "毛利"], ic_h.loc["2026-06-30", "归母净利润"],
               cf_h.loc["2026-06-30", "经营业务现金净额_OCF"], bs_h.loc["2026-06-30", "应收帐款"],
               bs_h.loc["2026-06-30", "现金及等价物"]],
}, index=["营收", "毛利", "归母净利", "OCF", "应收账款", "现金"]).astype(float)
h["同比%"] = ((h["2026H1"] / h["2025H1"] - 1) * 100).round(1)
h["毛利率%"] = [round(h.loc["毛利", "2026H1"] / h.loc["营收", "2026H1"] * 100, 2), "", "", "", "", ""]
print(h.round(2).to_string())
print(f"  2026H1 毛利率 = {h.loc['毛利','2026H1']/h.loc['营收','2026H1']*100:.2f}% ; 2025H1 = {h.loc['毛利','2025H1']/h.loc['营收','2025H1']*100:.2f}%")
ttm_rev = float(ic_a.loc["2025-12-31", "营业额"]) - float(ic_h.loc["2025-06-30", "营业额"]) + float(ic_h.loc["2026-06-30", "营业额"])
print(f"  TTM 营收 = {ttm_rev:.2f} 亿 ; 应收/TTM营收 = {float(bs_h.loc['2026-06-30','应收帐款'])/ttm_rev*100:.1f}% (2025末 19.2%)")

out = {"history": val.to_dict("records"), "current": cur,
       "quality_annual": q.round(3).reset_index().rename(columns={"index": "period"}).to_dict("records")}
(CACHE / "zhonghai_02669_valuation.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
print("\n✅ 已保存 cache/zhonghai_02669_valuation.json")
