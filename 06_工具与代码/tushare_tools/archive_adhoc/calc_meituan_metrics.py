#!/usr/bin/env python3
"""美团 03690.HK 关键指标计算（数据源：cache/meituan_03690_ak_*.csv + daily）"""
import pandas as pd
from pathlib import Path

C = Path(__file__).resolve().parent / "cache"
inc_a = pd.read_csv(C / "meituan_03690_ak_利润表_年度.csv", index_col=0)
cf_a = pd.read_csv(C / "meituan_03690_ak_现金流量表_年度.csv", index_col=0)
bs_a = pd.read_csv(C / "meituan_03690_ak_资产负债表_年度.csv", index_col=0)
inc_p = pd.read_csv(C / "meituan_03690_ak_利润表_报告期.csv", index_col=0)
cf_p = pd.read_csv(C / "meituan_03690_ak_现金流量表_报告期.csv", index_col=0)
bs_p = pd.read_csv(C / "meituan_03690_ak_资产负债表_报告期.csv", index_col=0)

print("=" * 100)
print("【A】年度损益 & 现金流 & 资产负债（亿元）")
print("=" * 100)
df = pd.DataFrame({
    "营收": inc_a["营业额"],
    "毛利": inc_a["毛利"],
    "毛利率%": (inc_a["毛利"] / inc_a["营业额"] * 100).round(1),
    "经营溢利": inc_a["经营溢利"],
    "OPM%": (inc_a["经营溢利"] / inc_a["营业额"] * 100).round(1),
    "归母净利": inc_a["归母净利润"],
    "净利率%": (inc_a["归母净利润"] / inc_a["营业额"] * 100).round(1),
    "OCF": cf_a["经营业务现金净额_OCF"],
    "CAPEX": cf_a["购建固定资产_CAPEX_PP"].fillna(0) + cf_a["购建无形资产及其他资产_CAPEX_INT"].fillna(0),
})
df["FCF"] = (df["OCF"] - df["CAPEX"]).round(1)
df["净资产"] = bs_a["净资产"]
df["总资产"] = bs_a["总资产"]
df["总负债"] = bs_a["总负债"]
df["资产负债率%"] = (bs_a["总负债"] / bs_a["总资产"] * 100).round(1)
df["ROE%"] = (inc_a["归母净利润"] / bs_a["净资产"] * 100).round(1)
print(df.round(1).to_string())
df.round(2).to_csv(C / "meituan_03690_annual_summary.csv", encoding="utf-8-sig")

print("\n" + "=" * 100)
print("【B】报告期（累计口径，亿元）")
print("=" * 100)
dp = pd.DataFrame({
    "营收": inc_p["营业额"],
    "毛利": inc_p["毛利"],
    "毛利率%": (inc_p["毛利"] / inc_p["营业额"] * 100).round(1),
    "经营溢利": inc_p["经营溢利"],
    "归母净利": inc_p["归母净利润"],
    "OCF": cf_p["经营业务现金净额_OCF"],
    "CAPEX": cf_p["购建固定资产_CAPEX_PP"].fillna(0) + cf_p["购建无形资产及其他资产_CAPEX_INT"].fillna(0),
    "现金及等价物": bs_p["现金及等价物"],
    "短期贷款": bs_p["短期贷款"],
    "净资产": bs_p["净资产"],
})
print(dp.round(1).to_string())

# 单季还原（营收/归母/OCF）
print("\n" + "=" * 100)
print("【C】单季还原（亿元）：Q2 = H1 - Q1；2025H2 = FY - H1")
print("=" * 100)
q = {}
for y in [2025, 2026]:
    h1 = f"{y}-06-30"
    q1 = f"{y}-03-31"
    if h1 in inc_p.index and q1 in inc_p.index:
        q[f"{y}Q2"] = {
            "营收": inc_p.loc[h1, "营业额"] - inc_p.loc[q1, "营业额"],
            "归母净利": inc_p.loc[h1, "归母净利润"] - inc_p.loc[q1, "归母净利润"],
            "毛利": inc_p.loc[h1, "毛利"] - inc_p.loc[q1, "毛利"],
            "OCF": cf_p.loc[h1, "经营业务现金净额_OCF"] - cf_p.loc[q1, "经营业务现金净额_OCF"],
        }
    if q1 in inc_p.index:
        q[f"{y}Q1"] = {"营收": inc_p.loc[q1, "营业额"], "归母净利": inc_p.loc[q1, "归母净利润"],
                       "毛利": inc_p.loc[q1, "毛利"], "OCF": cf_p.loc[q1, "经营业务现金净额_OCF"]}
# 2025H2
q["2025H2"] = {
    "营收": inc_a.loc["2025-12-31", "营业额"] - inc_p.loc["2025-06-30", "营业额"],
    "归母净利": inc_a.loc["2025-12-31", "归母净利润"] - inc_p.loc["2025-06-30", "归母净利润"],
    "毛利": inc_a.loc["2025-12-31", "毛利"] - inc_p.loc["2025-06-30", "毛利"],
    "OCF": cf_a.loc["2025-12-31", "经营业务现金净额_OCF"] - cf_p.loc["2025-06-30", "经营业务现金净额_OCF"],
}
qd = pd.DataFrame(q).T
qd["毛利率%"] = (qd["毛利"] / qd["营收"] * 100).round(1)
print(qd.round(1).to_string())
qd.round(2).to_csv(C / "meituan_03690_quarterly.csv", encoding="utf-8-sig")

# 同比
print("\n单季同比（2026Q2 vs 2025Q2）：")
for k in ["营收", "归母净利", "毛利"]:
    print(f"  {k}: {q['2026Q2'][k]:.1f} vs {q['2025Q2'][k]:.1f} = {q['2026Q2'][k]/q['2025Q2'][k]-1:+.1%}")

# TTM
print("\n" + "=" * 100)
print("【D】TTM（2026-06-30 口径，亿元）")
print("=" * 100)
ttm_rev = inc_p.loc["2026-06-30", "营业额"] + (inc_a.loc["2025-12-31", "营业额"] - inc_p.loc["2025-06-30", "营业额"])
ttm_ni = inc_p.loc["2026-06-30", "归母净利润"] + (inc_a.loc["2025-12-31", "归母净利润"] - inc_p.loc["2025-06-30", "归母净利润"])
ttm_ocf = cf_p.loc["2026-06-30", "经营业务现金净额_OCF"] + (cf_a.loc["2025-12-31", "经营业务现金净额_OCF"] - cf_p.loc["2025-06-30", "经营业务现金净额_OCF"])
ttm_capex = (cf_p.loc["2026-06-30", "购建固定资产_CAPEX_PP"] + cf_p.loc["2026-06-30", "购建无形资产及其他资产_CAPEX_INT"]) + \
            ((cf_a.loc["2025-12-31", "购建固定资产_CAPEX_PP"] + cf_a.loc["2025-12-31", "购建无形资产及其他资产_CAPEX_INT"]) -
             (cf_p.loc["2025-06-30", "购建固定资产_CAPEX_PP"] + cf_p.loc["2025-06-30", "购建无形资产及其他资产_CAPEX_INT"]))
print(f"TTM 营收 {ttm_rev:.1f} | TTM 归母净利 {ttm_ni:.1f} | TTM OCF {ttm_ocf:.1f} | TTM CAPEX {ttm_capex:.1f} | TTM FCF {ttm_ocf-ttm_capex:.1f}")

# 估值
PX = 72.10
SHARES = 61.75  # 亿股（市值 4452.54 亿HKD / 72.10 反推）
FX = 0.85604
mc_hkd = PX * SHARES
mc_cny = mc_hkd * FX
print("\n" + "=" * 100)
print("【E】估值（2026-11-12 收盘）")
print("=" * 100)
print(f"股价 {PX} HKD | 股本 {SHARES} 亿股 | 市值 {mc_hkd:.0f} 亿HKD = {mc_cny:.0f} 亿CNY (FX {FX})")
print(f"PS(TTM) = {mc_cny/ttm_rev:.2f}x | PB(2026H1净资产 {bs_p.loc['2026-06-30','净资产']:.0f}) = {mc_cny/bs_p.loc['2026-06-30','净资产']:.2f}x")
print(f"PE(TTM归母) = {mc_cny/ttm_ni:.1f}x (亏损)")
# EV
cash = bs_p.loc["2026-06-30", "现金及等价物"]
st_inv = bs_p.loc["2026-06-30", "短期投资"] if "短期投资" in bs_p.columns else 0
lt_inv = bs_p.loc["2026-06-30", "长期投资"] if "长期投资" in bs_p.columns else 0
st_debt = bs_p.loc["2026-06-30", "短期贷款"] if not pd.isna(bs_p.loc["2026-06-30", "短期贷款"]) else 0
lt_debt = bs_p.loc["2026-06-30", "长期贷款"] if "长期贷款" in bs_p.columns and not pd.isna(bs_p.loc["2026-06-30", "长期贷款"]) else 0
notes = bs_p.loc["2026-06-30", "应付票据"] if "应付票据" in bs_p.columns and not pd.isna(bs_p.loc["2026-06-30", "应付票据"]) else 0
print(f"现金 {cash:.1f} | 短期投资 {st_inv} | 长期投资 {lt_inv} | 短贷 {st_debt:.1f} | 长贷 {lt_debt} | 应付票据 {notes}")
net_cash = cash + (st_inv if not pd.isna(st_inv) else 0) - st_debt - (lt_debt if not pd.isna(lt_debt) else 0)
print(f"净现金(现金+短投-有息负债) ≈ {net_cash:.1f} 亿元 ; 占总市值 {net_cash/mc_cny*100:.1f}%")
print(f"EV ≈ {mc_cny - net_cash:.0f} 亿元 ; FCF(TTM)/EV = {(ttm_ocf-ttm_capex)/(mc_cny-net_cash)*100:.1f}%")
print(f"EV/Sales = {(mc_cny-net_cash)/ttm_rev:.2f}x")
