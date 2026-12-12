#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中国中药 00570.HK 财务底表与估值验算
数据源：cache/hk_00570/ts_*.csv（Tushare Pro 港股结构化 API，人民币报表口径）
      + cache/hk_00570/ak_val10y_*.csv（AKShare 百度估值分位）
      + cache/hk_00570/fx_hkd_cny.csv（中行 HKD/CNY）
      + pdf/*.txt（港交所公告原文，用于回读核对）
输出：cache/hk_00570/analysis_tables.md（报告引用底表）
"""
from pathlib import Path
import numpy as np
import pandas as pd

D = Path(__file__).parent / "cache" / "hk_00570"
YI = 1e8
SHARES = 5_035_801_852          # 2026-02-02 股东特别大会公告：已发行股份总数
PRICE_HKD = 1.09                 # 2026-12-07 收盘（Tushare hk_daily）
FX = 0.8560                      # 2026-12-08 中行折算价 85.60 / 100 HKD → CNY
PRICE_DATE = "2026-12-07"

out = []
def emit(s=""):
    out.append(s)
    print(s)


def pivot(fn):
    d = pd.read_csv(D / fn)
    d["end_date"] = d["end_date"].astype(str)
    return d.pivot_table(index="end_date", columns="ind_name", values="ind_value", aggfunc="first")


fina = pd.read_csv(D / "ts_hk_fina_indicator_all.csv")
fina["end_date"] = fina["end_date"].astype(str)
fina = fina.sort_values("end_date").set_index("end_date")
inc, bs, cf = pivot("ts_hk_income_all.csv"), pivot("ts_hk_balancesheet_all.csv"), pivot("ts_hk_cashflow_all.csv")

h = pd.read_csv(D / "ts_hk_daily.csv")
h["trade_date"] = h["trade_date"].astype(str)
h = h.sort_values("trade_date").set_index("trade_date")


def col(tbl, key, idx):
    if idx not in tbl.index or key not in tbl.columns:
        return np.nan
    return tbl.loc[idx, key]


def cash_of(idx):
    """类现金：期末现金(主口径) + 受限存款 + 指定以公允价值记账之金融资产(流动)
    注意：Tushare 港股 bs 里『现金及等价物』与『短期存款』数值完全相同，系同项重复映射，只取其一。"""
    base = col(bs, "现金及等价物", idx)
    if pd.isna(base):
        base = col(bs, "短期存款", idx)
    extras = [col(bs, "受限制存款及现金", idx), col(bs, "指定以公允价值记账之金融资产(流动)", idx)]
    return (base if pd.notna(base) else 0) + sum(x for x in extras if pd.notna(x))


def debt_of(idx):
    keys = ["短期贷款", "长期贷款", "应付票据(非流动)", "融资租赁负债(流动)", "融资租赁负债(非流动)"]
    return sum(col(bs, k, idx) for k in keys if pd.notna(col(bs, k, idx)))


def capex_of(idx):
    keys = ["购建固定资产", "购建无形资产及其他资产"]
    return sum(abs(col(cf, k, idx)) for k in keys if pd.notna(col(cf, k, idx)))


def fcf_of(idx):
    ocf = col(cf, "经营业务现金净额", idx)
    return (ocf - capex_of(idx)) / YI if pd.notna(ocf) else np.nan


def mcap_hkd(idx):
    y = idx[:4]
    rows = h[h.index.str.startswith(y) & (h.index <= idx)]
    if len(rows) == 0:
        return np.nan
    return float(rows.iloc[-1]["close"]) * SHARES / YI  # 亿港元


# ================= 1. 年度核心表 =================
emit("# 中国中药 00570.HK 分析底表（全部来自 Tushare Pro 港股 API）")
emit()
emit(f"> 币种：财务报表 = 人民币（原始报表口径）；股价/市值 = 港元；换算 FX = {FX} CNY/HKD（2026-12-08 中行折算价）")
emit(f"> 最新股价 {PRICE_HKD} HKD（{PRICE_DATE}）；总股本 {SHARES:,} 股")
emit()
emit("## 1. 年度核心财务（亿元人民币）")
emit()
emit("| 年份 | 营收 | YoY | 毛利 | 毛利率 | 归母净利 | ROE | EPS(元) | BPS(元) | OCF | CAPEX | FCF | 负债率 |")
emit("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for y in range(2019, 2026):
    i = f"{y}1231"
    if i not in fina.index:
        continue
    f = fina.loc[i]
    emit(f"| {y} | {f['operate_income']/YI:.2f} | {f['operate_income_yoy']:.1f}% | {f['gross_profit']/YI:.2f} | "
         f"{f['gross_profit_ratio']:.1f}% | {f['holder_profit']/YI:.2f} | {f['roe_avg']:.2f}% | "
         f"{f['basic_eps']:.4f} | {f['bps']:.3f} | {col(cf,'经营业务现金净额',i)/YI:.2f} | "
         f"{capex_of(i)/YI:.2f} | {fcf_of(i):.2f} | {f['debt_asset_ratio']:.2f}% |")

# ================= 2. 半年度 =================
emit()
emit("## 2. 半年度趋势（亿元人民币）")
emit()
emit("| 报告期 | 营收 | YoY | 毛利 | 毛利率 | 归母净利 | ROE | OCF | CAPEX | FCF |")
emit("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for i in ["20230630", "20231231", "20240630", "20241231", "20250630", "20251231", "20260630"]:
    if i not in fina.index:
        continue
    f = fina.loc[i]
    emit(f"| {i[:4]}{'H1累计' if i[4:]=='0630' else 'FY全年累计'} | {f['operate_income']/YI:.2f} | {f['operate_income_yoy']:.1f}% | "
         f"{f['gross_profit']/YI:.2f} | {f['gross_profit_ratio']:.1f}% | {f['holder_profit']/YI:.2f} | "
         f"{f['roe_avg']:.2f}% | {col(cf,'经营业务现金净额',i)/YI:.2f} | {capex_of(i)/YI:.2f} | {fcf_of(i):.2f} |")

# ================= 3. 资产负债 / 类现金 =================
emit()
emit("## 3. 资产负债与类现金（亿元人民币）")
emit()
emit("| 报告期 | 总资产 | 总负债 | 归母权益 | 商誉 | 无形资产 | 现金类 | 有息负债 | 净现金 | 应收帐款 | 存货 |")
emit("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for i in ["20201231", "20211231", "20221231", "20231231", "20241231", "20251231", "20260630"]:
    if i not in bs.index:
        continue
    c, d = cash_of(i), debt_of(i)
    def g(k):
        v = col(bs, k, i)
        return v / YI if pd.notna(v) else np.nan
    emit(f"| {i[:4]}{'H1' if i[4:]=='0630' else 'FY'} | {g('总资产'):.2f} | {g('总负债'):.2f} | "
         f"{g('股东权益'):.2f} | {g('商誉'):.2f} | {g('无形资产'):.2f} | {c/YI:.2f} | {d/YI:.2f} | "
         f"{(c-d)/YI:.2f} | {g('应收帐款'):.2f} | {g('存货'):.2f} |")

# ================= 4. 5年 FCF/EV =================
emit()
emit("## 4. 五年 FCF / 企业价值（EV）")
emit()
emit("> 口径：FCF = OCF − 购建固定资产 − 购建无形资产及其他资产；市值 = 年末收盘价 × 总股本（港元）；")
emit("> EV = 市值×FX + 有息负债 − 现金类（统一人民币）；FCF/EV = FCF / EV。")
emit()
emit("| 年份 | FCF(亿CNY) | 年末股价(HKD) | 市值(亿HKD) | 市值(亿CNY) | 有息负债 | 现金类 | EV(亿CNY) | FCF/EV |")
emit("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
rows_fcfev = []
for y in range(2021, 2026):
    i = f"{y}1231"
    mc_hkd = mcap_hkd(i)
    mc_cny = mc_hkd * FX
    cash, debt = cash_of(i) / YI, debt_of(i) / YI
    ev = mc_cny + debt - cash
    fcf = fcf_of(i)
    r = fcf / ev * 100 if ev and ev > 0 else np.nan
    rows_fcfev.append((y, fcf, ev, r))
    yr = h[h.index.str.startswith(str(y))]
    px = float(yr.iloc[-1]["close"]) if len(yr) else np.nan
    emit(f"| {y} | {fcf:.2f} | {px:.2f} | {mc_hkd:.2f} | {mc_cny:.2f} | {debt:.2f} | {cash:.2f} | {ev:.2f} | {r:.2f}% |")
valid = [r for _, _, _, r in rows_fcfev if pd.notna(r)]
emit()
emit(f"- 5 年平均 FCF/EV：**{np.mean(valid):.2f}%**；5 年 FCF 合计 **{sum(f for _,f,_,_ in rows_fcfev):.2f} 亿**")
emit("- ⚠️ **当前静态 FCF/EV 失真**：净现金占市值近七成，EV 被压缩到十几亿，分母趋近于 0 使比率失去意义（用 2025 FCF 会算出 >200% 的荒谬值）。此处应回到 OCF/净利含金量与营运资本分析，见第 8 节。")

# ================= 5. 估值 =================
emit()
emit("## 5. 当前估值（2026-12-07）")
emit()
mc_hkd = PRICE_HKD * SHARES / YI
mc_cny = mc_hkd * FX
eq_h1 = col(bs, "股东权益", "20260630") / YI
cash_h1, debt_h1 = cash_of("20260630") / YI, debt_of("20260630") / YI
ev_h1 = mc_cny + debt_h1 - cash_h1
emit(f"- 市值：**{mc_hkd:.2f} 亿港元 = {mc_cny:.2f} 亿人民币**")
emit(f"- 归母权益（2026H1）：{eq_h1:.2f} 亿人民币 → **PB = {mc_cny/eq_h1:.3f}x**（BPS 3.911 CNY = {3.911/FX:.3f} HKD，股价/BPS = {PRICE_HKD/(3.911/FX):.3f}x）")
emit(f"- 现金类 {cash_h1:.2f} 亿、有息负债 {debt_h1:.2f} 亿 → **净现金 {cash_h1-debt_h1:.2f} 亿人民币 = 市值的 {(cash_h1-debt_h1)/mc_cny*100:.0f}%**")
emit(f"- **EV ≈ {ev_h1:.2f} 亿人民币**（{mc_cny:.1f} + {debt_h1:.1f} − {cash_h1:.1f}）")
emit("- PE(TTM)：**为负、不适用**（2025 全年 + 2026H1 连续亏损）；PS(2025) = "
     f"{mc_cny/(fina.loc['20251231','operate_income']/YI):.3f}x")

for ind, fn in [("PB", "ak_val10y_市净率.csv"), ("PE(TTM)", "ak_val10y_市盈率_TTM.csv")]:
    p = D / fn
    if not p.exists():
        continue
    v = pd.read_csv(p)
    v["value"] = pd.to_numeric(v["value"], errors="coerce")
    v = v.dropna()
    cur, s = v["value"].iloc[-1], v["value"]
    pos = s[s > 0]
    emit(f"- {ind} 历史（{v['date'].iloc[0]} ~ {v['date'].iloc[-1]}，n={len(v)}）：当前 {cur:.3f}，"
         f"正值区间 [{pos.min():.2f}, {pos.max():.2f}] 中位 {pos.median():.2f}，"
         f"当前分位 {(pos < cur).mean()*100:.1f}%（负值/异常值已剔除）")

# ================= 6. 分红 =================
emit()
emit("## 6. 分红（Tushare fina_indicator）")
emit()
emit("| 报告期 | DPS(HKD) | 派息率(%) | 股息率(%) | 上年DPS(HKD) |")
emit("|---|---:|---:|---:|---:|")
for i in sorted(fina.index):
    if i[4:] != "1231" or i < "20191231":
        continue
    f = fina.loc[i]
    emit(f"| {i[:4]} | {f['dps_hkd'] if pd.notna(f['dps_hkd']) else '—'} | "
         f"{f['divi_ratio'] if pd.notna(f['divi_ratio']) else '—'} | "
         f"{f['dividend_rate'] if pd.notna(f['dividend_rate']) else '—'} | "
         f"{f['dps_hkd_ly'] if pd.notna(f['dps_hkd_ly']) else '—'} |")

# ================= 7. 验算 =================
emit()
emit("## 7. 精确验算（防止单位/汇率混淆）")
emit()
checks = [
    ("市值(港元)", PRICE_HKD * SHARES, 5_489_024_018.68, "1.09 × 5,035,801,852"),
    ("市值(人民币)", PRICE_HKD * SHARES * FX / YI, 0, "港元市值 × 0.856 / 1e8"),
    ("2026H1 营收(亿)", fina.loc["20260630", "operate_income"] / YI, 54.38498, "公告 5,438,498 千元"),
    ("2026H1 归母(亿)", fina.loc["20260630", "holder_profit"] / YI, -7.76297, "公告 -776,297 千元"),
    ("2025 营收(亿)", fina.loc["20251231", "operate_income"] / YI, 147.44779, "年报 14,744,779 千元"),
    ("2025 归母(亿)", fina.loc["20251231", "holder_profit"] / YI, -3.4207, "年报 -342,070 千元"),
]
for name, got, expect, note in checks:
    if expect == 0:
        emit(f"- {name} = **{got:.4f}**（{note}）")
    else:
        ok = abs(got - expect) < 0.001
        emit(f"- {name} = {got:.5f} vs 公告 {expect:.5f} → {'✅ 逐位一致' if ok else '❌ 不一致'}（{note}）")

# ================= 8. 利润桥与现金流质量 =================
emit()
emit("## 8. 利润桥与经营现金流质量（关键诊断）")
emit()
emit("| 项目（亿元 CNY） | 2024 | 2025 | 2025H1 | 2026H1 |")
emit("|---|---:|---:|---:|---:|")
bridge = {
    "毛利": lambda i: col(inc, "毛利", i) / YI,
    "销售及分销开支": lambda i: -abs(col(inc, "销售及分销费用", i)) / YI,
    "行政开支": lambda i: -abs(col(inc, "行政开支", i)) / YI,
    "研发开支": lambda i: -abs(col(inc, "研发费用", i)) / YI,
    "其他收入": lambda i: col(inc, "其他收入", i) / YI,
    "其他收益及亏损": lambda i: col(inc, "其他收益", i) / YI,
    "信贷减值": lambda i: -abs(col(inc, "减值及拨备", i)) / YI,
    "= 经营溢利": lambda i: col(inc, "经营溢利", i) / YI,
}
periods = ["20241231", "20251231", "20250630", "20260630"]
for label, fn in bridge.items():
    vals = [fn(i) for i in periods]
    emit(f"| {label} | " + " | ".join(f"{v:.2f}" for v in vals) + " |")
emit()
emit("- **三费合计/营收**：" + "；".join(
    f"{i[:4]}{'H1' if i[4:]=='0630' else 'FY'} = "
    f"{abs(col(inc,'销售及分销费用',i)+col(inc,'行政开支',i)+col(inc,'研发费用',i))/col(inc,'营业额',i)*100:.1f}%"
    for i in periods))
emit()
emit("| 营运资本变动（亿元 CNY） | 2023 | 2024 | 2025 | 2026H1 |")
emit("|---|---:|---:|---:|---:|")
for label, key in [("应收帐款", "应收帐款"), ("存货", "存货")]:
    vals = [col(bs, key, i) / YI for i in ["20231231", "20241231", "20251231", "20260630"]]
    emit(f"| {label} | " + " | ".join(f"{v:.2f}" for v in vals)
         + " | 变化 " + " / ".join(f"{vals[j]-vals[j-1]:+.2f}" for j in range(1, 4)) + " |")
emit()
emit("- **结论**：2024–2025 年 OCF 从 2023 年的 11.69 亿跳升到 25.83 / 22.81 亿，"
     "主要来自应收帐款与存货的持续压降（收缩性现金释放），而非利润改善；"
     "同期归母净利仅 0.54 / −3.42 亿。业务一旦企稳、营运资本不再释放，OCF 将大幅回落。")
emit("- 验证：2026H1 营收 −27.1%、归母 −7.76 亿，但 OCF 仍有 7.53 亿，"
     "对应应收帐款较 2025 年末再降 "
     f"{(col(bs,'应收帐款','20251231')-col(bs,'应收帐款','20260630'))/YI:.2f} 亿。")

(D / "analysis_tables.md").write_text("\n".join(out), encoding="utf-8")
emit()
emit(f"底表已写入 {D / 'analysis_tables.md'}")
