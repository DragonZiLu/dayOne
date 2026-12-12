#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中国中药 00570.HK 三情景估值与盈亏平衡验算（V3.2 第八节）
因为公司连续亏损、PE 为负，改用 PB-ROE / 净现金底 / 正常化盈利三锚。
所有关键数字用精确计算，不心算。
"""
from pathlib import Path
import pandas as pd

D = Path(__file__).parent / "cache" / "hk_00570"
SHARES_YI = 50.35801852      # 亿股
PRICE = 1.09                 # HKD, 2026-12-07
FX = 0.8560                  # CNY per HKD
BPS_CNY = 3.911              # 2026H1
NET_CASH_CNY_YI = 32.25      # 亿 CNY, 2026H1
EQ_CNY_YI = 196.95
MCAP_CNY_YI = 46.9860
EV_CNY_YI = 14.73

o = []
def emit(s=""):
    o.append(s); print(s)

emit("# 中国中药 00570.HK 估值验算底表（2026-12-07）")
emit()
emit("## 1. 锚点")
emit()
bps_hkd = BPS_CNY / FX
netcash_ps = NET_CASH_CNY_YI / SHARES_YI / FX
emit(f"- BPS = {BPS_CNY} CNY / {FX} = **{bps_hkd:.3f} HKD**；当前 PB = {PRICE/bps_hkd:.3f}x")
emit(f"- 每股净现金 = {NET_CASH_CNY_YI} 亿 CNY / {SHARES_YI} 亿股 / {FX} = **{netcash_ps:.3f} HKD**")
emit(f"- 净现金占市值 = {NET_CASH_CNY_YI/MCAP_CNY_YI*100:.1f}%；EV = {EV_CNY_YI:.2f} 亿 CNY = "
     f"{EV_CNY_YI/SHARES_YI/FX:.3f} HKD/股")
emit()
emit("> ⚠️ 净现金 ≠ 可分配给股东：合并报表现金分散在子公司（少数股东权益 25.58 亿 CNY），"
     "且需支撑 80 亿应收 + 37 亿存货 + 53 亿应付的营运循环；国企无主动清算/大额分红动机。"
     "因此净现金底只能作为**理论下限**，不能作为目标价。")
emit()
emit("## 2. 三情景（3 年，PB-ROE 锚；无股息，价格回报 = 总回报）")
emit()
emit("| 情景 | 3年后 BPS(CNY) | 目标 PB | 目标价(HKD) | 较现价 | 核心假设 |")
emit("|---|---:|---:|---:|---:|---|")
sc = [
    ("悲观", 3.30, 0.20, "营收继续以 10%+ 下滑，累计再亏约 30 亿，商誉/无形资产继续减值；市场按清算折价定价"),
    ("中性", 3.90, 0.30, "2027 年止血微利，营收企稳 110~120 亿，减值出清；仍无分红，PB 维持深度折价"),
    ("乐观", 4.10, 0.50, "配方颗粒集采出清 + 三费改革见效，净利率回到 4~5%，ROE 5%；PB 修复至仍低于神威 0.74x"),
]
for n, bps, pb, note in sc:
    tp = bps / FX * pb
    emit(f"| {n} | {bps:.2f} | {pb:.2f}x | **{tp:.2f}** | {(tp/PRICE-1)*100:+.1f}% | {note} |")
emit()
emit("> 目标 PB 取值依据：当前 0.239x（10 年最低分位 0.0%，中位 0.92x）；"
     "港股同业神威药业 0.74x、A 股同业 1.03~2.71x。因连续亏损、无股息、治理折价，"
     "即便乐观情景也只给 0.50x（较港股同业仍折价 32%）。")
emit()
emit("## 3. 盈亏平衡：需要什么条件才能止血？（2026H1 年化）")
emit()
gp_h1, rev_h1 = 25.80844, 54.38498
sell, admin, rd = 18.90051, 5.52082, 1.87513
three = sell + admin + rd
other_inc, other_loss, ecl = 0.75410, 6.13382, 1.39185
op = gp_h1 - three + other_inc - other_loss - ecl
emit(f"- 2026H1 毛利 {gp_h1:.2f} − 三费 {three:.2f} + 其他收入 {other_inc:.2f} − 其他亏损 {other_loss:.2f} − 信贷减值 {ecl:.2f} "
     f"= 经营亏损 **{op:.2f} 亿**（公告 −7.26 亿，验算一致）")
emit(f"- 三费率 = {three/rev_h1*100:.1f}%，毛利率 = {gp_h1/rev_h1*100:.1f}% → "
     f"**毛利率已低于三费率 {three/rev_h1*100 - gp_h1/rev_h1*100:.1f}pct**")
need_cut = three - (gp_h1 + other_inc - other_loss - ecl)
emit(f"- 若营收不变、且剔除一次性减值（其他亏损 6.13 亿）不计，"
     f"三费需再砍 {max(0, three-(gp_h1+other_inc-ecl)):.2f} 亿/半年才能覆盖毛利+其他收支")
emit(f"- 若三费金额不变，营收需回升至 "
     f"{(three-other_inc+ecl)/ (gp_h1/rev_h1) :.2f} 亿/半年（较 2026H1 +"
     f"{((three-other_inc+ecl)/(gp_h1/rev_h1)/rev_h1-1)*100:.1f}%）才能让毛利覆盖三费")
emit()
emit("**可执行的验证清单（下期中报逐项核对）**：")
emit("1. 营收同比降幅是否收窄到 −10% 以内（2026H1 为 −27.1%）")
emit("2. 三费率是否降到 44% 以下（2026H1 为 48.4%）")
emit("3. 是否还有新增商誉减值（剩余商誉 18.86 亿 CNY）")
emit("4. 经营性现金流是否仍为正、且不再依赖应收帐款压降")
emit("5. 是否恢复派息 / 母公司是否提出新的私有化或资产重组")
emit()
emit("## 4. 同行估值对照（Tushare Pro，2026-12-07）")
emit()
emit("| 公司 | 代码 | PB | PE(TTM) | PS(TTM) | 股息率(TTM) | 总市值 |")
emit("|---|---|---:|---:|---:|---:|---:|")
peers = D / "peers"
names = {"300026.SZ": "红日药业", "000999.SZ": "华润三九", "300181.SZ": "佐力药业",
         "600129.SH": "太极集团", "002603.SZ": "以岭药业"}
for code, name in names.items():
    p = peers / f"{code}.csv"
    if not p.exists():
        continue
    r = pd.read_csv(p).iloc[0]
    def f(k):
        v = r.get(k)
        return f"{v:.2f}" if pd.notna(v) else "—"
    emit(f"| {name} | {code} | {f('pb')} | {f('pe_ttm')} | {f('ps_ttm')} | {f('dv_ttm')}% | {r['total_mv']/1e4:.1f} 亿CNY |")
r = pd.read_csv(peers / "02877.HK.csv").iloc[0]
emit(f"| 神威药业 | 02877.HK | {r['pb_ttm']:.3f} | {r['pe_ttm']:.2f} | — | — | {r['total_market_cap']/1e8:.1f} 亿HKD |")
emit(f"| **中国中药** | **00570.HK** | **0.239** | **负（不适用）** | **0.319** | **0%** | **54.89 亿HKD** |")
emit()
emit("**判断**：中国中药 PB 是同业最低（0.239x vs 0.74~2.71x），折价 68%~91%；"
     "但也是唯一营收 −27%、连续亏损、零派息的标的。折价有基本面依据，不构成自动的估值修复理由。")

(D / "valuation_tables.md").write_text("\n".join(o), encoding="utf-8")
emit()
emit(f"底表已写入 {D / 'valuation_tables.md'}")
