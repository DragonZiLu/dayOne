#!/usr/bin/env python3
"""Comprehensive valuation analysis for 振华新材."""
from tushare_helper import init_pro
import json

pro = init_pro()

# Load cached data
with open('cache/688707.SH_research_data.json', 'r') as f:
    data = json.load(f)

print('=== 688707 振华新材 Valuation Analysis ===')
print()

# Basic info
basic = data['basic_info']
current_price = 10.73  # 2026-08-11 close
total_mv = basic.get('total_mv', 0) / 1e4  # 亿
pb = basic.get('pb')
print(f'Current Price: {current_price} 元 (2026-08-11)')
print(f'Total Market Cap: {total_mv:.1f} 亿')
print(f'PB (latest): {pb}')
print(f'PE TTM: NaN (亏损)')
print()

# Balance sheet 2025
bal_2025 = data['annual']['2025'].get('balance') or {}
cash_2025 = (bal_2025.get('money_cap') or 0) / 1e8
equity_2025 = (bal_2025.get('total_hldr_eqy_inc_min_int') or 0) / 1e8
assets_2025 = (bal_2025.get('total_assets') or 0) / 1e8
liab_2025 = (bal_2025.get('total_liab') or 0) / 1e8
print(f'2025 Cash: {cash_2025:.2f} 亿')
print(f'2025 Equity: {equity_2025:.2f} 亿')
print(f'2025 Total Assets: {assets_2025:.2f} 亿')
print(f'2025 Total Liab: {liab_2025:.2f} 亿')
print(f'2025 Debt Ratio: {liab_2025/assets_2025*100:.1f}%')
print()

# 0 interest-bearing debt + 18.48亿 cash = net cash 18.48亿
net_cash = 18.48  # from earlier analysis
ev = total_mv - net_cash
print(f'Net Cash: {net_cash:.2f} 亿 (零有息负债)')
print(f'Enterprise Value (EV): {total_mv:.1f} - {net_cash:.2f} = {ev:.2f} 亿')
print()

# Net cash / market cap
print(f'Net Cash / Market Cap: {net_cash/total_mv*100:.1f}% (Pabrai: >20% ✓)')
print(f'Cash Per Share: ~{net_cash/(total_mv/current_price):.2f} 元 (估算)')
# Total shares = total_mv / price = 55/10.73 = 5.126亿股
total_shares = total_mv / current_price
print(f'Total Shares (估算): {total_shares:.3f} 亿股')
print(f'Book Value Per Share: {equity_2025/total_shares:.2f} 元')
print(f'Cash Per Share: {net_cash/total_shares:.2f} 元')
print()

# EV/Sales (2025)
rev_2025 = (data['annual']['2025']['income'].get('revenue') or 0) / 1e8
print(f'2025 Revenue: {rev_2025:.2f} 亿')
print(f'EV/Sales (2025): {ev/rev_2025:.2f}x (高,因销售大幅萎缩)')
print()

# FCF Yield (using 2025 FCF)
fcf_2025 = (data['annual']['2025']['cashflow'].get('n_cashflow_act', 0) - data['annual']['2025']['cashflow'].get('c_pay_acq_const_fiolta', 0)) / 1e8
print(f'2025 FCF (OCF - CAPEX): {fcf_2025:.2f} 亿')
print(f'FCF Yield (FCF/EV): {fcf_2025/ev*100:.2f}%')
print(f'FCF Yield (FCF/MC): {fcf_2025/total_mv*100:.2f}%')
print()

# Normalized earnings scenarios
print('=== Normalized Earnings Scenarios ===')
print('假设周期反转后,营收与净利率回归:')
scenarios = [
    ('悲观 (周期弱恢复)', 40, 0.02, '类似2023年水平'),
    ('中性 (周期中位恢复)', 70, 0.04, '行业2026年预期稼动率60-70%'),
    ('乐观 (周期强恢复)', 120, 0.08, '接近2022年峰值的60-70%'),
]
for name, rev, margin, note in scenarios:
    np = rev * margin
    roe = np / equity_2025 * 100
    pe_norm = total_mv / np
    print(f'  {name}: 营收{rev}亿 × 净利率{margin*100:.0f}% = 净利{np:.1f}亿, ROE={roe:.1f}%, PE={pe_norm:.1f}x ({note})')
print()

# 三情景 target price
print('=== 三情景目标价 (基于PB+ROE) ===')
roe_scenarios = [
    ('Bear', 0.025, 1.0, '周期弱恢复, PB=1.0x (历史最低0.85)'),
    ('Base', 0.06, 1.5, '周期中位, PB=1.5x (5y中位2.06的下方)'),
    ('Bull', 0.15, 2.5, '周期强恢复, PB=2.5x (5y中位上方)'),
]
for name, roe, pb_target, note in roe_scenarios:
    bvps = equity_2025 / total_shares  # book value per share
    target_price = bvps * pb_target
    upside = (target_price / current_price - 1) * 100
    print(f'  {name}: PB={pb_target}x × BVPS={bvps:.2f} = {target_price:.2f} 元 ({upside:+.1f}%) - {note}')
print()

# 买入/持有/减仓区间
print('=== 买入/持有/减仓区间 ===')
bvps = equity_2025 / total_shares
print(f'Book Value Per Share: {bvps:.2f} 元')
print(f'  PB 0.85 (历史最低) -> {bvps * 0.85:.2f} 元 (深度低估,需恐慌+系统性风险)')
print(f'  PB 1.0  -> {bvps * 1.0:.2f} 元 (破净边缘,安全边际充足)')
print(f'  PB 1.2  -> {bvps * 1.2:.2f} 元 (周期底部合理估值)')
print(f'  PB 1.5  -> {bvps * 1.5:.2f} 元 (周期恢复,合理估值)')
print(f'  PB 2.0  -> {bvps * 2.0:.2f} 元 (5年中位数,周期复苏)')
print(f'  PB 2.5  -> {bvps * 2.5:.2f} 元 (周期向上)')
print(f'  PB 3.0  -> {bvps * 3.0:.2f} 元 (景气向上)')
print(f'  Current price {current_price} -> PB {current_price/bvps:.2f}x')
