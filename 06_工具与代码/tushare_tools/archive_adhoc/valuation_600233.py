#!/usr/bin/env python3
"""圆通速递估值模型：正常化PE / DDM / PB-ROE / 三情景目标价。"""
import json
from pathlib import Path

PRICE = 17.44
SHARES = 34.2533  # 亿股
MV = PRICE * SHARES
NET_DEBT = 44.3 + 15.9 + 10.0 - 79.3  # 2026Q3 有息负债 - 货币资金，亿元
EV = MV + NET_DEBT
NI_2025 = 43.22
NI_2026E = 65.0
NI_2027E = 74.0
NI_2028E = 82.0
EQ_2026Q3 = 381.8
CASH = 79.3

print(f"=== 基础 ===")
print(f"股价 {PRICE} 元 | 股本 {SHARES:.2f} 亿股 | 总市值 {MV:.0f} 亿元")
print(f"有息负债 70.2 亿 - 现金 {CASH} 亿 = 净负债 {NET_DEBT:.1f} 亿 | 净现金/市值 {(-NET_DEBT)/MV*100:+.1f}%")
print(f"EV = {EV:.0f} 亿元")
print()
print("=== 盈利与估值倍数 ===")
for yr, ni in [('2025A', NI_2025), ('2026E', NI_2026E), ('2027E', NI_2027E), ('2028E', NI_2028E)]:
    eps = ni / SHARES
    print(f"{yr}: 归母 {ni:5.1f} 亿 | EPS {eps:5.2f} 元 | PE {MV/ni:5.2f}x | 净利同比 "
          f"{(ni/NI_2025-1)*100 if yr!='2025A' else 0:+6.1f}%")
print(f"TTM 净利 = 43.22 + 46.30 - 28.77 = {43.22+46.30-28.77:.2f} 亿 → PE_TTM {MV/(43.22+46.30-28.77):.2f}x")
print(f"2026Q3 归母净资产 {EQ_2026Q3} 亿 → PB {MV/EQ_2026Q3:.2f}x | 2026E ROE {NI_2026E/((348.3+EQ_2026Q3+NI_2026E/2)/2)*100:.1f}%")
print(f"2026E ROE(期末) {NI_2026E/EQ_2026Q3*100:.1f}% | 隐含要求回报 ROE/PB = {NI_2026E/EQ_2026Q3*100/(MV/EQ_2026Q3):.1f}%")
print()

# FCF
OCF_9M = 66.30
CAPEX_9M = 49.85
print("=== 现金流 ===")
print(f"2026前三季 OCF {OCF_9M} 亿 - 资本开支 {CAPEX_9M} 亿 = FCF {OCF_9M-CAPEX_9M:.2f} 亿（年化约 {(OCF_9M-CAPEX_9M)*4/3:.1f} 亿）")
print(f"FCF 收益率（年化/市值）= {(OCF_9M-CAPEX_9M)*4/3/MV*100:.2f}%")
print(f"EV/FCF = {EV/((OCF_9M-CAPEX_9M)*4/3):.1f} 年")
print(f"EBIT 年化（前三季营业利润 57.06 × 4/3）= {57.06*4/3:.1f} 亿 → EBIT/EV = {57.06*4/3/EV*100:.2f}%")
print()

print("=== 三情景目标价（3年，2028 年净利 × 退出 PE，折现 10%）===")
scen = [
    ('乐观：反内卷延续+份额提升+国际扭亏', 88.0, 13.0),
    ('中性：价格理性回归但量增放缓', 78.0, 11.0),
    ('悲观：2027 局部价格战重启', 52.0, 10.0),
]
for name, ni28, pe in scen:
    tgt_mv = ni28 * pe
    tgt_px = tgt_mv / SHARES
    pv = tgt_px / 1.10**3
    # 加三年累计分红（按 25% 派息率粗算）
    div = sum([NI_2026E, NI_2027E, ni28]) * 0.25
    div_pv = div / 1.10**1.5
    print(f"{name}")
    print(f"  2028净利 {ni28:.0f}亿 × {pe:.0f}x PE = 市值 {tgt_mv:.0f}亿 → 股价 {tgt_px:.2f} 元 "
          f"(较现价 {tgt_px/PRICE*100-100:+.1f}%)")
    print(f"  折现3年(10%) = {pv:.2f} 元 + 累计分红现值 {div_pv/SHARES:.2f} 元 ≈ {pv+div_pv/SHARES:.2f} 元")
print()

print("=== DDM（股息率视角）===")
for payout in [0.25, 0.35, 0.50]:
    d26 = NI_2026E * payout
    dy = d26 / MV * 100
    print(f"派息率 {payout*100:.0f}%: 2026E 分红 {d26:.1f} 亿 → 股息率 {dy:.2f}% "
          f"| 若市场要求 4% 股息率，对应市值 {d26/0.04:.0f} 亿 → 股价 {d26/0.04/SHARES:.2f} 元")
print()

print("=== PB-ROE 交叉 ===")
for pb in [1.4, 1.56, 1.8, 2.0, 2.2]:
    px = pb * (EQ_2026Q3 / SHARES)  # 用Q3每股净资产11.15
    print(f"PB {pb:.2f}x → 股价 {px:.2f} 元（每股价净 11.15 元）"
          f" | 对应 2026E PE {px*SHARES/NI_2026E:.1f}x")
print()

print("=== PE 均值回归（历史 2023-2026 中位 13.2x）===")
for pe in [9.0, 10.0, 11.0, 12.0, 13.0, 15.0]:
    px = NI_2026E * pe / SHARES
    print(f"2026E 净利 {NI_2026E:.0f}亿 × PE {pe:.0f}x → {px:.2f} 元 ({px/PRICE*100-100:+.1f}%)")
