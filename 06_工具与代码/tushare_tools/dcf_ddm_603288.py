# -*- coding: utf-8 -*-
"""海天味业(603288.SH) DCF + DDM 绝对估值 - Damodaran 两阶段体系
WACC -> 规范 FCFE/FCFF -> 显性预测期(10年, 前5高增长+后5衰减) -> 永续 -> 敏感性
所有金额单位：亿元（股价/每股：元），Decimal 精确计算。
数据来源：Tushare 缓存 603288.SH_research_data.json（2025年报 + 2026Q1，financial_rigor.py 已验算）
"""
from decimal import Decimal, getcontext
getcontext().prec = 14

def D(x): return Decimal(str(x))

# ============ 基础输入（Tushare 直拉 / financial_rigor 已验算） ============
PRICE      = D('36.66')     # 2026-07-23 股价
SHARES     = D('58.50')     # 总股本（亿股，A+H 合计，由 市值/股价 反推 2145/36.66）
MKT_CAP    = D('2144.69')   # 总市值（亿）
OCF_2025   = D('77.46')     # 经营活动现金流（亿）
CAPEX_2025 = D('12.84')     # 购建固定资产等（亿）
FCF_OCF    = OCF_2025 - CAPEX_2025          # 64.62 亿（报表 FCF，主基准）
FCF_CONS   = D('50.00')     # 保守基准（净 CAPEX 抬高 + 营运资本正常化）
FCF_OPT    = D('72.00')     # 乐观基准（成本红利延续，FCF 略高于净利）
CASH       = D('246.00')    # 货币资金（亿，净现金≈246，零有息负债）
INT_DEBT   = D('0.00')      # 有息负债（财务费用为负，净现金）

# ============ WACC（必选消费防御，beta 低） ============
RF    = D('0.018')          # 中国10年国债 ~1.8%
ERP   = D('0.060')          # A股 ERP ≈ 6%
BETA  = D('0.75')           # 必选消费 bottom-up β ≈ 0.75
KE    = RF + BETA * ERP                     # 6.3%
# 零有息负债 → WACC ≈ Ke
WACC_THEO = KE
WACC = D('0.07')            # 主模型：理论值 + 0.7% 安全边际

# ============ 正常化分红（用于 DDM） ============
NET_PROFIT_2025 = D('70.38')   # 归母净利（亿）
PAYOUT_NORM    = D('0.70')     # 正常化分红率（2025 的 113% 含一次性，取 70% 可持续）
DPS0 = NET_PROFIT_2025 * PAYOUT_NORM / SHARES   # 0.70*70.38/58.5 ≈ 0.843 元/股

print('='*64)
print('基础输入与 WACC')
print(f'  股价={PRICE}  总股本={SHARES}亿  市值={MKT_CAP}亿')
print(f'  2025 FCF(OCF口径)={FCF_OCF}  净现金={CASH}  有息债={INT_DEBT}')
print(f'  Rf={RF*100:.1f}%  ERP={ERP*100:.1f}%  β={BETA}  → Ke={KE*100:.2f}%')
print(f'  ★ 主模型 WACC = {WACC*100:.1f}%（理论 {WACC_THEO*100:.2f}% + 安全边际）')

# ============ 两阶段 DCF（FCFF/FCFE 折现，零负债故等价） ============
def dcf(fcf0, g_high, g_stable, wacc, years_high=5, total=10):
    pv = D('0'); fcf = fcf0
    for y in range(1, years_high+1):
        fcf = fcf * (1 + g_high)
        pv += fcf / ((1+wacc)**y)
    for y in range(years_high+1, total+1):
        t = D(y - years_high) / D(total - years_high)
        g = g_high + (g_stable - g_high) * t
        fcf = fcf * (1 + g)
        pv += fcf / ((1+wacc)**y)
    fcf_term = fcf * (1 + g_stable)
    tv = fcf_term / (wacc - g_stable)
    pv_tv = tv / ((1+wacc)**total)
    return pv, pv_tv, tv

def dcf_equity(pv_fcff, pv_tv):
    firm = pv_fcff + pv_tv
    eq = firm + CASH - INT_DEBT
    ps = eq / SHARES
    return firm, eq, ps

def dcf_run(fcf0, g_high, gs, w):
    pv_f, pv_tv, tv = dcf(fcf0, g_high, gs, w)
    firm, eq, ps = dcf_equity(pv_f, pv_tv)
    return dict(pv_f=pv_f, pv_tv=pv_tv, tv=tv, firm=firm, eq=eq, ps=ps,
                upside=(ps-PRICE)/PRICE)

print('='*64)
print(f'DCF 基准 (FCF0={FCF_OCF}, g_high=8%, g_stable=2.5%, WACC={WACC*100:.1f}%)')
base = dcf_run(FCF_OCF, D('0.08'), D('0.025'), WACC)
print(f'  PV(显性FCFF)={base["pv_f"]:.1f}   PV(终值)={base["pv_tv"]:.1f} (TV={base["tv"]:.1f})')
print(f'  企业价值={base["firm"]:.1f}  +现金{CASH} = 股权价值 {base["eq"]:.1f}亿')
print(f'  ★ 每股内在价值={base["ps"]:.2f}元  (vs {PRICE}元, 上行 {base["upside"]*100:+.1f}%)')

# ============ DCF 敏感性（g_high × WACC） ============
print('='*64)
print('DCF 敏感性：每股内在价值（元）  FCF0=64.62, g_stable=2.5%')
g_list = [D('0.05'), D('0.07'), D('0.08'), D('0.10')]
w_list = [D('0.065'), D('0.07'), D('0.08')]
wl = ['6.5%', '7.0%', '8.0%']
print(f'{"g\\WACC":>8}' + ''.join(f'{l:>10}' for l in wl))
for g in g_list:
    row = f'{g*100:>6.0f}%'
    for w in w_list:
        s = dcf_run(FCF_OCF, g, D('0.025'), w)
        row += f'{s["ps"]:>10.2f}'
    print(row)

# 不同 FCF 基准
print('='*64)
print('DCF 基准 FCF 敏感性：每股价值（g_high=8%, g_stable=2.5%, WACC=7%）')
for f0 in [FCF_CONS, FCF_OCF, FCF_OPT]:
    s = dcf_run(f0, D('0.08'), D('0.025'), WACC)
    print(f'  FCF0={f0:>6}亿 → 每股 {s["ps"]:.2f}元 (上行 {s["upside"]*100:+.1f}%)')

# ============ DDM（两阶段 Gordon） ============
def ddm(d0, g_high, g_stable, r, years_high=5):
    pv = D('0'); d = d0
    for y in range(1, years_high+1):
        d = d * (1 + g_high)
        pv += d / ((1+r)**y)
    d_term = d * (1 + g_stable)
    tv = d_term / (r - g_stable)
    pv_tv = tv / ((1+r)**years_high)
    ps = pv + pv_tv
    return pv, pv_tv, tv, ps

print('='*64)
print(f'DDM 两阶段 (D0正常化={DPS0:.3f}元, 分红率70%, g_dps=7%前5年→2.5%永续, r={WACC*100:.1f}%)')
pv_d, pv_tv_d, tv_d, ps_d = ddm(DPS0, D('0.07'), D('0.025'), WACC)
print(f'  PV(前5年分红)={pv_d:.2f}  PV(终值)={pv_tv_d:.2f} (TV={tv_d:.2f})')
print(f'  ★ DDM 每股内在价值={ps_d:.2f}元  (vs {PRICE}元, 上行 {(ps_d-PRICE)/PRICE*100:+.1f}%)')

# ============ DDM 敏感性 ============
print('='*64)
print('DDM 敏感性：每股价值（元）  D0=0.843, g_stable=2.5%')
print(f'{"g\\r":>8}' + ''.join(f'{l:>10}' for l in wl))
for g in [D('0.05'), D('0.07'), D('0.09')]:
    row = f'{g*100:>6.0f}%'
    for r in w_list:
        _, _, _, ps = ddm(DPS0, g, D('0.025'), r)
        row += f'{ps:>10.2f}'
    print(row)

# ============ 结论对比 ============
print('='*64)
print('模型结论对比（主假设 WACC/r=7%）')
print(f'  DCF(全部FCF) 每股 = {base["ps"]:.2f}元  → 市值 {base["eq"]:.0f}亿')
print(f'  DDM(仅分红)  每股 = {ps_d:.2f}元  → 市值 {ps_d*SHARES:.0f}亿')
print(f'  当前股价           = {PRICE:.2f}元  → 市值 {MKT_CAP:.0f}亿')
print(f'  解读：DCF>DDM 因海天高留存(30%未分)+高ROE再投资创造价值；')
print(f'        市场价介于两者之间，反映对留存再投资回报的预期折价。')
