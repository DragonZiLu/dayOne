#!/usr/bin/env python3
"""Comprehensive metrics computation for 振华新材 and peers."""
import json
import pandas as pd
from tushare_helper import init_pro

pro = init_pro()

with open('cache/688707.SH_research_data.json', 'r') as f:
    data = json.load(f)

print('=== 688707 振华新材 comprehensive metrics (亿元) ===')
header = ['Year', 'Rev', 'NetP', 'OCF', 'CAPEX', 'FCF', 'Cash', 'AR', 'Assets', 'Liab', 'Equity', 'D/A%']
print('{:<6}{:<8}{:<8}{:<8}{:<8}{:<8}{:<8}{:<8}{:<8}{:<8}{:<8}{:<6}'.format(*header))
print('-' * 100)

for year_str in ['2020', '2021', '2022', '2023', '2024', '2025']:
    d = data['annual'][year_str]
    inc = d.get('income') or {}
    cf = d.get('cashflow') or {}
    bal = d.get('balance') or {}
    rev = (inc.get('revenue') or 0) / 1e8
    np = (inc.get('n_income_attr_p') or 0) / 1e8
    ocf = (cf.get('n_cashflow_act') or 0) / 1e8
    capex = (cf.get('c_pay_acq_const_fiolta') or 0) / 1e8
    fcf = ocf - capex
    assets = (bal.get('total_assets') or 0) / 1e8
    liab = (bal.get('total_liab') or 0) / 1e8
    eq = (bal.get('total_hldr_eqy_inc_min_int') or 0) / 1e8
    cash = (bal.get('money_cap') or 0) / 1e8
    ar = (bal.get('accounts_receiv') or 0) / 1e8
    d_a = (liab / assets * 100) if assets else 0
    print('{:<6}{:<8.2f}{:<8.2f}{:<8.2f}{:<8.2f}{:<8.2f}{:<8.2f}{:<8.2f}{:<8.2f}{:<8.2f}{:<8.2f}{:<6.1f}'.format(
        year_str, rev, np, ocf, capex, fcf, cash, ar, assets, liab, eq, d_a))

print()
print('=== 688707 振华新材 利息负债明细 ===')
for year in [2023, 2024, 2025]:
    df = pro.balancesheet(ts_code='688707.SH', period='{}1231'.format(year),
        fields='ts_code,end_date,short_loan,long_loan,bonds_payable,money_cap,total_hldr_eqy_inc_min_int,total_liab')
    if df is not None and not df.empty:
        r = df.sort_values('end_date').iloc[-1]
        sl = r.get('short_loan') or 0
        ll = r.get('long_loan') or 0
        bp = r.get('bonds_payable') or 0
        cash = r.get('money_cap') or 0
        # Convert to 亿
        sl_yi = sl / 1e8 if sl else 0
        ll_yi = ll / 1e8 if ll else 0
        bp_yi = bp / 1e8 if bp else 0
        cash_yi = cash / 1e8 if cash else 0
        net_debt = sl_yi + ll_yi + bp_yi - cash_yi
        print('  {}: 短期借款={:.2f}亿 长期借款={:.2f}亿 应付债券={:.2f}亿 货币资金={:.2f}亿 净有息负债={:.2f}亿'.format(
            year, sl_yi, ll_yi, bp_yi, cash_yi, net_debt))

print()
print('=== Q1 2026 vs Q1 2025 (peers + 688707) ===')
peers = ['300073.SZ', '688005.SH', '688778.SH', '300769.SZ', '600884.SH', '603906.SH', '688707.SH']
names = {
    '688707.SH': '振华新材',
    '300073.SZ': '当升科技',
    '688005.SH': '容百科技',
    '688778.SH': '厦钨新能',
    '300769.SZ': '德方纳米',
    '600884.SH': '杉杉股份',
    '603906.SH': '龙蟠科技',
}
print('{:<11}{:<10}{:<10}{:<10}{:<10}'.format('Code', 'Name', 'Q1 Rev', 'Q1 Net', 'YoY%'))
print('-' * 60)
for code in peers:
    df = pro.income(ts_code=code, period='20260331',
        fields='ts_code,ann_date,end_date,revenue,n_income_attr_p')
    rev_q1, net_q1 = None, None
    if df is not None and not df.empty:
        r = df.sort_values('ann_date', ascending=False).iloc[0]
        rev_q1 = r.get('revenue') / 1e8 if pd.notna(r.get('revenue')) else None
        net_q1 = r.get('n_income_attr_p') / 1e8 if pd.notna(r.get('n_income_attr_p')) else None
    df2 = pro.income(ts_code=code, period='20250331',
        fields='ts_code,ann_date,end_date,revenue,n_income_attr_p')
    rev_q1_25 = None
    if df2 is not None and not df2.empty:
        r2 = df2.sort_values('ann_date', ascending=False).iloc[0]
        rev_q1_25 = r2.get('revenue') / 1e8 if pd.notna(r2.get('revenue')) else None
    yoy = (rev_q1 / rev_q1_25 - 1) * 100 if (rev_q1 and rev_q1_25 and rev_q1_25 != 0) else None
    print('{:<11}{:<10}{:<10.2f}{:<10.2f}{:<10.1f}'.format(
        code, names[code], rev_q1 or 0, net_q1 or 0, yoy or 0))
