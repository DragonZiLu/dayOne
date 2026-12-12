#!/usr/bin/env python3
"""联瑞新材 688300.SH 5年FCF/EV + 估值验算"""
import json, sys
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')

CACHE = Path('/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache')

# Load main data
with open(CACHE / '688300.SH_research_data.json') as f:
    main = json.load(f)
with open(CACHE / '688300_SH_percentile.json') as f:
    pct = json.load(f)
with open(CACHE / '688300_SH_balance_detail.json') as f:
    bal = json.load(f)

# Current price (from daily_basic)
cur_price = pct['latest']['close']
cur_mv_yi = pct['latest']['total_mv_yi']  # 亿
shares_yi = round(main['basic_info']['total_mv'] / 10000 / cur_price, 4)  # 亿股
print(f'=== 当前 (2026-09-09) ===')
print(f'  收盘价: {cur_price} 元')
print(f'  总股本: {shares_yi} 亿股 (Tushare total_share={main["basic_info"].get("total_mv")/1e4/cur_price:.4f}亿)')
print(f'  总市值: {cur_mv_yi} 亿')
print(f'  PE(TTM): {pct["latest"]["pe_ttm"]}')
print(f'  PB: {pct["latest"]["pb"]}')

# Compute FCF/EV for 2021-2025
print(f'\n=== 5年 FCF/EV 计算 ===')
print(f'{"年份":<6}{"OCF":<10}{"CAPEX":<10}{"FCF":<10}{"年末MV":<10}{"有息债":<10}{"现金":<10}{"EV":<10}{"FCF/EV":<10}')
fcf_ev_results = {}
for y in ['2021', '2022', '2023', '2024', '2025']:
    cf = main['annual'][y]['cashflow'] or {}
    bl = main['annual'][y]['balance'] or {}
    ocf = float(cf.get('n_cashflow_act') or 0) / 1e8
    capex = float(cf.get('c_pay_acq_const_fiolta') or 0) / 1e8
    fcf = ocf - capex
    # 年末市值 from percentile cache
    ymv = pct['year_end_mv'][y]['total_mv'] / 1e4  # 万元 → 亿
    # 有息负债 = sto_borr + lt_borr + bond_payable + non_cur_liab_due_within_1y
    b = bal.get(y, {})
    int_debt = (float(b.get('sto_borr') or 0) + float(b.get('lt_borr') or 0)
                + float(b.get('bond_payable') or 0) + float(b.get('non_cur_liab_due_within_1y') or 0)) / 1e8
    cash = float(b.get('money_cap') or 0) / 1e8
    ev = ymv + int_debt - cash
    fcfev = fcf / ev * 100 if ev > 0 else None
    fcf_ev_results[y] = {'ocf': ocf, 'capex': capex, 'fcf': fcf, 'mv': ymv,
                          'int_debt': int_debt, 'cash': cash, 'ev': ev, 'fcf_ev': fcfev}
    print(f'{y:<6}{ocf:<10.2f}{capex:<10.2f}{fcf:<10.2f}{ymv:<10.2f}{int_debt:<10.2f}{cash:<10.2f}{ev:<10.2f}{fcfev:<10.2f}' if fcfev else f'{y} FCF/EV N/A')

# 5年均值
avg_fcf_ev = sum(r['fcf_ev'] for r in fcf_ev_results.values() if r['fcf_ev']) / 5
print(f'\n  5年平均 FCF/EV: {avg_fcf_ev:.2f}%')

# Current FCF/EV (use 2025 FCF + current MV)
# Current EV = cur_mv + int_debt_2026H1 - cash_2026H1
b26 = bal.get('2026H1', {})
cur_int_debt = (float(b26.get('sto_borr') or 0) + float(b26.get('lt_borr') or 0)
              + float(b26.get('bond_payable') or 0) + float(b26.get('non_cur_liab_due_within_1y') or 0)) / 1e8
cur_cash = float(b26.get('money_cap') or 0) / 1e8
cur_ev = cur_mv_yi + cur_int_debt - cur_cash
# Use 2025 FCF as proxy (or TTM FCF)
ocf_2025 = float(main['annual']['2025']['cashflow']['n_cashflow_act']) / 1e8
capex_2025 = float(main['annual']['2025']['cashflow']['c_pay_acq_const_fiolta']) / 1e8
fcf_2025 = ocf_2025 - capex_2025
# TTM FCF: 2025 annual - 2025H1 + 2026H1
ocf_2025_h1 = float(main['quarterly']['2025Q2']['cashflow']['n_cashflow_act']) / 1e8
capex_2025_h1 = float(main['quarterly']['2025Q2']['cashflow']['c_pay_acq_const_fiolta']) / 1e8
ocf_2026_h1 = float(main['quarterly']['2026Q2']['cashflow']['n_cashflow_act']) / 1e8
capex_2026_h1 = float(main['quarterly']['2026Q2']['cashflow']['c_pay_acq_const_fiolta']) / 1e8
fcf_ttm = (ocf_2025 - ocf_2025_h1 + ocf_2026_h1) - (capex_2025 - capex_2025_h1 + capex_2026_h1)
cur_fcf_ev = fcf_ttm / cur_ev * 100
print(f'\n=== 当前 FCF/EV ===')
print(f'  TTM OCF = 2025 OCF ({ocf_2025:.2f}) - 2025H1 ({ocf_2025_h1:.2f}) + 2026H1 ({ocf_2026_h1:.2f}) = {ocf_2025 - ocf_2025_h1 + ocf_2026_h1:.2f}亿')
print(f'  TTM CAPEX = {capex_2025 - capex_2025_h1 + capex_2026_h1:.2f}亿')
print(f'  TTM FCF = {fcf_ttm:.2f}亿')
print(f'  当前 EV = {cur_mv_yi:.2f}(市值) + {cur_int_debt:.2f}(有息债) - {cur_cash:.2f}(现金) = {cur_ev:.2f}亿')
print(f'  当前 FCF/EV = {cur_fcf_ev:.2f}%')

# 2025 EPS & BVPS for valuation verification
eps_2025 = main['fina_indicator']['2025']['eps']
bps_2025 = main['fina_indicator']['2025']['bps']
print(f'\n=== 2025 验算 ===')
print(f'  2025 EPS: {eps_2025}')
print(f'  2025 BVPS: {bps_2025}')
print(f'  PE(按2025 EPS) = {cur_price}/{eps_2025} = {cur_price/eps_2025:.2f}x')
print(f'  PB(按2025 BVPS) = {cur_price}/{bps_2025} = {cur_price/bps_2025:.2f}x')

# TTM EPS verification
# TTM 净利 = 2025全年 - 2025H1 + 2026H1
np_2025 = float(main['annual']['2025']['income']['n_income_attr_p']) / 1e8
np_2025_h1 = float(main['quarterly']['2025Q2']['income']['n_income_attr_p']) / 1e8
np_2026_h1 = float(main['quarterly']['2026Q2']['income']['n_income_attr_p']) / 1e8
np_ttm = np_2025 - np_2025_h1 + np_2026_h1
eps_ttm = np_ttm / shares_yi
print(f'  TTM 归母 = 2025({np_2025:.2f}) - 2025H1({np_2025_h1:.2f}) + 2026H1({np_2026_h1:.2f}) = {np_ttm:.2f}亿')
print(f'  TTM EPS = {eps_ttm:.3f} (Tushare PE隐含EPS = {cur_price/pct["latest"]["pe_ttm"]:.3f})')

# Save
result = {
    'current': {'price': cur_price, 'shares_yi': shares_yi, 'mv_yi': cur_mv_yi,
                'ev_yi': cur_ev, 'pe_ttm': pct['latest']['pe_ttm'], 'pb': pct['latest']['pb'],
                'fcf_ttm': round(fcf_ttm, 2), 'fcf_ev_cur': round(cur_fcf_ev, 2),
                'eps_2025': eps_2025, 'bps_2025': bps_2025, 'eps_ttm': round(eps_ttm, 3)},
    'fcf_ev_history': {y: {k: round(v, 2) if isinstance(v, (int, float)) else v 
                            for k, v in r.items()} for y, r in fcf_ev_results.items()},
    'avg_fcf_ev_5y': round(avg_fcf_ev, 2),
    'ttm_detail': {'np_2025': round(np_2025, 2), 'np_2025_h1': round(np_2025_h1, 2),
                   'np_2026_h1': round(np_2026_h1, 2), 'np_ttm': round(np_ttm, 2),
                   'ocf_ttm': round(ocf_2025 - ocf_2025_h1 + ocf_2026_h1, 2),
                   'capex_ttm': round(capex_2025 - capex_2025_h1 + capex_2026_h1, 2)},
}
with open(CACHE / '688300_SH_fcf_ev.json', 'w') as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
print(f'\n💾 saved to cache/688300_SH_fcf_ev.json')
