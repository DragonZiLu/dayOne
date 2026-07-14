# -*- coding: utf-8 -*-
"""分众传媒(002027) DCF 绝对估值 - Damodaran 两阶段体系
WACC -> 规范 FCFF -> 显性预测期(10年, 前5高增长+后5衰减) -> 永续 -> 敏感性
所有金额单位：亿元（股价/每股：元），Decimal 精确计算。
数据来源：Tushare 缓存 002027.SZ_research_data.json（2025年报 + 2026Q1）
"""
from decimal import Decimal, getcontext
getcontext().prec = 12

def D(x): return Decimal(str(x))

# ============ 基础输入（来自 Tushare 缓存 / 公开披露） ============
PRICE      = D('4.81')      # 2026-07-10 股价
SHARES     = D('144.42')    # 总股本（亿股）
MKT_CAP    = D('694.67')    # 股权市值（亿）
OCF_2025   = D('72.09')     # 经营活动现金流（亿）
CAPEX_2025 = D('1.57')      # 购建固定资产等（亿）→ 报表口径 FCF = 70.52
EBIT_REP_2025 = D('38.92')  # 营业利润（含数禾减值）
SHUHE_IMP  = D('21.67')     # 数禾科技长期股权投资减值（一次性）
# 规范 EBIT（剔除一次性减值）= 主业 EBIT
EBIT_NORM  = EBIT_REP_2025 + SHUHE_IMP   # 60.59
TAX_RATE   = D('0.15')      # 高新技术企业实际税率
NOPAT_NORM = EBIT_NORM * (1 - TAX_RATE)  # 51.50
NET_CAPEX  = D('-1.50')     # CAPEX(1.57) - 折旧(~3亿) < 0，资产轻、净再投资为负
WC_NORM    = D('3.00')      # 正常化营运资本占用（2025应收异常增12亿，剔除）
# 规范 FCFF（NOPAT 口径，保守）
FCFF_NORM  = NOPAT_NORM + NET_CAPEX - WC_NORM   # ~47.0
# 报表 FCFF（OCF 口径，含营运资本有利变动，乐观验证）
FCFF_OCF   = OCF_2025 - CAPEX_2025              # 70.52
# 主模型采用两者之间的保守中枢
FCFF_BASE  = D('55.00')

CASH       = D('32.39')     # 货币资金（亿）
LT_EQUITY  = D('30.00')     # 长期股权投资（保守，含剩余数禾等，非运营资产）
INT_DEBT   = D('10.00')     # 有息负债（保守估计，fin_exp≈0 说明极少）

# ============ WACC ============
RF   = D('0.018')   # 中国10年国债 ~1.8%
ERP  = D('0.060')   # A股 ERP = 美国4.5% + 中国CRP 1.5% ≈ 6%
BETA = D('0.90')    # 广告营销行业 bottom-up β ≈ 0.9（轻资产/周期）
KE   = RF + BETA * ERP                       # 7.2%
KD_PRE  = D('0.023')                          # Rf + AAA信用利差0.5%
KD_AFTER= KD_PRE * (1 - TAX_RATE)            # 1.96%
E = MKT_CAP
D_DEBT = INT_DEBT
WE = E / (E + D_DEBT)     # 股权权重
WD = D_DEBT / (E + D_DEBT) # 债务权重
WACC_THEO = KE * WE + KD_AFTER * WD   # 理论 WACC（市场隐含）

# —— 用户指定：采用 12% 作为保守折现率（隐含较高风险溢价 / β 假设）——
WACC = D('0.12')

print('='*60)
print('WACC 计算')
print(f'  Rf={RF*100:.2f}%  ERP={ERP*100:.2f}%  β={BETA}')
print(f'  Ke = {RF*100:.2f} + {BETA}*{ERP*100:.2f} = {KE*100:.2f}%')
print(f'  Kd(税后) = {KD_AFTER*100:.2f}%')
print(f'  理论 WACC（市场隐含） = {WACC_THEO*100:.2f}%')
print(f'  ★ 用户指定保守 WACC = {WACC*100:.2f}%')

print('='*60)
print('规范 FCFF 基准年')
print(f'  规范 EBIT(主业) = 营业利润 {EBIT_REP_2025} + 数禾减值 {SHUHE_IMP} = {EBIT_NORM} 亿')
print(f'  NOPAT = {EBIT_NORM} * (1-{TAX_RATE}) = {NOPAT_NORM:.2f} 亿')
print(f'  净CAPEX={NET_CAPEX}  正常化WC={WC_NORM}')
print(f'  规范 FCFF(NOPAT口径) = {FCFF_NORM:.2f} 亿')
print(f'  报表 FCFF(OCF口径)   = {FCFF_OCF:.2f} 亿')
print(f'  ★ 主模型 FCFF_BASE   = {FCFF_BASE} 亿（保守中枢）')

# ============ 两阶段 DCF ============
def dcf(fcff0, g_high, g_stable, wacc, years_high=5, total=10):
    """前 years_high 年用 g_high，随后线性衰减到 g_stable，第(total+1)年起永续 g_stable"""
    pv = D('0')
    fcff = fcff0
    # 高速增长期
    for y in range(1, years_high+1):
        fcff = fcff * (1 + g_high)
        pv += fcff / ((1+wacc)**y)
    # 衰减期：从 g_high 线性降到 g_stable（含端点）
    for y in range(years_high+1, total+1):
        t = D(y - years_high) / D(total - years_high)   # 0->1
        g = g_high + (g_stable - g_high) * t
        fcff = fcff * (1 + g)
        pv += fcff / ((1+wacc)**y)
    # 永续（第 total+1 年起）
    fcff_term = fcff * (1 + g_stable)
    tv = fcff_term / (wacc - g_stable)
    pv_tv = tv / ((1+wacc)**total)
    return pv, pv_tv, tv

def equity_value(pv_fcff, pv_tv):
    firm = pv_fcff + pv_tv
    eq = firm + CASH + LT_EQUITY - INT_DEBT
    per_share = eq / SHARES
    return firm, eq, per_share

def scenario(g_high, gs, w):
    pv_f, pv_tv, tv = dcf(FCFF_BASE, g_high, gs, w)
    firm, eq, ps = equity_value(pv_f, pv_tv)
    upside = (ps - PRICE) / PRICE
    return dict(pv_f=pv_f, pv_tv=pv_tv, tv=tv, firm=firm, eq=eq, ps=ps, upside=upside)

print('='*60)
print('基准情景 DCF (FCFF0=55, g_high=7%, g_stable=4.5%(对齐GDP), WACC=12%)')
base = scenario(D('0.07'), D('0.045'), WACC)
print(f'  PV(显性FCFF) = {base["pv_f"]:.2f} 亿')
print(f'  PV(终值)     = {base["pv_tv"]:.2f} 亿  (TV={base["tv"]:.2f})')
print(f'  企业价值     = {base["firm"]:.2f} 亿')
print(f'  +现金{LT_EQUITY+CASH} -有息债{INT_DEBT} = 股权价值 {base["eq"]:.2f} 亿')
print(f'  ★ 每股内在价值 = {base["ps"]:.2f} 元  (vs 股价 {PRICE}，上行 {base["upside"]*100:.1f}%)')

# ============ 敏感性矩阵（g_high × WACC） ============
print('='*60)
print('敏感性分析：每股内在价值（元）  FCFF0=55, g_stable=4.5%(GDP), WACC=12%')
g_list = [D('0.03'), D('0.05'), D('0.07'), D('0.09'), D('0.11')]
w_list = [WACC - D('0.01'), WACC, WACC + D('0.01')]
w_labels = ['WACC-1%(11%)', '指定WACC(12%)', 'WACC+1%(13%)']
header = 'g_high \\ ' + ''.join(f'{l:>10}' for l in w_labels)
print(header)
for g in g_list:
    row = f'{g*100:>6.0f}%'
    for w in w_list:
        s = scenario(g, D('0.045'), w)
        row += f'{s["ps"]:>10.2f}'
    print(row)

# ============ 多 FCFF 基准的情景 ============
print('='*60)
print('主模型 FCFF 基准敏感性 (g_high × FCFF0)：每股价值')
fcff_list = [D('40'), D('47'), D('55'), D('62'), D('70')]
print(f'{"g\\FCFF":>8}' + ''.join(f'{str(f):>10}' for f in fcff_list))
for g in g_list:
    row = f'{g*100:>6.0f}%'
    for f0 in fcff_list:
        # 用临时覆盖 FCFF_BASE 不便，重算
        pv_f, pv_tv, tv = dcf(f0, g, D('0.045'), WACC)
        firm, eq, ps = equity_value(pv_f, pv_tv)
        row += f'{ps:>10.2f}'
    print(row)

# ============ 交叉验证：相对估值 ============
print('='*60)
print('相对估值交叉验证（2026-07-10）')
main_profit = D('54.75')   # 主业利润（亿，公开披露口径）
pe_main = MKT_CAP / main_profit
fcf_yield = FCFF_OCF / MKT_CAP
print(f'  按主业利润 PE = {MKT_CAP}/{main_profit} = {pe_main:.2f}x')
print(f'  FCF Yield(OCF口径) = {FCFF_OCF}/{MKT_CAP} = {fcf_yield*100:.2f}%')
print(f'  DCF 基准每股 = {base["ps"]:.2f} 元 → 对应主业 PE = {base["eq"]/SHARES/main_profit*SHARES/MKT_CAP*MKT_CAP:.2f} (参考)')
print(f'  DCF 隐含市值/主业利润 = {base["eq"]/main_profit:.2f}x')
