#!/usr/bin/env python3
"""中信特钢(000708.SZ) 指标计算：年度/季度表、FCF-EV、杜邦、分红、估值区间。"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro, rate_limit_wait

BASE = Path(__file__).parent / 'cache'
main = json.load(open(BASE / '000708.SZ_research_data.json'))
supp = json.load(open(BASE / '000708_supp.json'))
pro = init_pro()
TS = '000708.SZ'
Y = 1e8

print('=' * 78)
print('1) 年度经营表 (亿元)')
print(f"{'年份':<6}{'营收':>9}{'营业利润':>10}{'归母':>9}{'扣非':>9}{'OCF':>9}{'CAPEX':>8}{'FCF':>9}{'毛利率':>8}{'净利率':>8}{'ROE':>7}")
print('-' * 78)
rows = []
for y in ['2020', '2021', '2022', '2023', '2024', '2025']:
    a = main['annual'][y]
    inc, cf = a['income'], a['cashflow']
    f = main['fina_indicator'][y]
    rev = inc['revenue'] / Y
    ocf = cf['n_cashflow_act'] / Y
    capex = cf['c_pay_acq_const_fiolta'] / Y
    nm = inc['n_income_attr_p'] / Y
    rows.append(dict(y=y, rev=rev, op=inc['operate_profit'] / Y, ni=nm, ocf=ocf, capex=capex,
                     fcf=ocf - capex, gm=f['grossprofit_margin'], nmargin=f['netprofit_margin'],
                     roe=f['roe'], eps=f['eps'], bps=f['bps']))
    print(f"{y:<6}{rev:>9.1f}{inc['operate_profit']/Y:>10.1f}{nm:>9.1f}{'-':>9}{ocf:>9.1f}{capex:>8.1f}"
          f"{ocf-capex:>9.1f}{f['grossprofit_margin']:>8.2f}{f['netprofit_margin']:>8.2f}{f['roe']:>7.2f}")

print('\n2) 扣非净利 (fina_indicator profit_dedt, 亿元)')
for y in ['2020', '2021', '2022', '2023', '2024', '2025']:
    rate_limit_wait()
    df = pro.fina_indicator(ts_code=TS, period=f'{y}1231',
                            fields='end_date,profit_dedt,roe_dt,ocf_to_revenue,ocf_to_profit,current_ratio,quick_ratio,debt_to_assets')
    if df is not None and not df.empty:
        r = df.iloc[0]
        print(f"  {y}: 扣非={r['profit_dedt']/Y:.2f}亿 扣非ROE={r['roe_dt']}% 负债率={r['debt_to_assets']}% "
              f"流动比={r.get('current_ratio')} 速动={r.get('quick_ratio')}")
        for x in rows:
            if x['y'] == y:
                x['dt'] = r['profit_dedt'] / Y
                x['ocf_rev'] = r.get('ocf_to_revenue')

print('\n3) FCF / EV 五年表')
print(f"{'年份':<6}{'FCF':>9}{'年末市值':>11}{'有息负债':>10}{'现金':>8}{'EV':>10}{'FCF/EV':>9}")
fcf_ev = []
for x in rows:
    y = x['y']
    d = supp['debt'][f'{y}1231']
    m = supp['mv'][f'{y}1231']
    ib = sum((d.get(k) or 0) for k in ('st_borr', 'lt_borr', 'bond_payable', 'non_current_liab_due_1y', 'lease_liab')) / Y
    cash = d['money_cap'] / Y
    mv = m['total_mv'] / 1e4
    ev = mv + ib - cash
    ratio = x['fcf'] / ev * 100
    fcf_ev.append(dict(y=y, fcf=x['fcf'], mv=mv, ib=ib, cash=cash, ev=ev, r=ratio))
    print(f"{y:<6}{x['fcf']:>9.1f}{mv:>11.0f}{ib:>10.1f}{cash:>8.1f}{ev:>10.0f}{ratio:>9.2f}")
avg = sum(r['r'] for r in fcf_ev) / len(fcf_ev)
print(f"  5年平均 FCF/EV = {avg:.2f}%")

print('\n4) 最新 EV / FCF-TTM (2026Q3)')
d = supp['debt']['20260930']
ib = sum((d.get(k) or 0) for k in ('st_borr', 'lt_borr', 'bond_payable', 'non_current_liab_due_1y', 'lease_liab')) / Y
cash = d['money_cap'] / Y
mv = supp['mv']['20261130']['total_mv'] / 1e4
ev = mv + ib - cash
print(f'  有息负债={ib:.2f} 现金={cash:.2f} 市值={mv:.0f} EV={ev:.0f}')
q = main['quarterly']
ocf_ttm = q['2026Q3']['cashflow']['n_cashflow_act'] / Y - q['2025Q3']['cashflow']['n_cashflow_act'] / Y + main['annual']['2025']['cashflow']['n_cashflow_act'] / Y
capex_ttm = q['2026Q3']['cashflow']['c_pay_acq_const_fiolta'] / Y - q['2025Q3']['cashflow']['c_pay_acq_const_fiolta'] / Y + main['annual']['2025']['cashflow']['c_pay_acq_const_fiolta'] / Y
fcf_ttm = ocf_ttm - capex_ttm
print(f'  OCF-TTM={ocf_ttm:.2f} CAPEX-TTM={capex_ttm:.2f} FCF-TTM={fcf_ttm:.2f}')
print(f'  当前 FCF/EV = {fcf_ttm/ev*100:.2f}%')
ni_ttm = q['2026Q3']['income']['n_income_attr_p'] / Y - q['2025Q3']['income']['n_income_attr_p'] / Y + main['annual']['2025']['income']['n_income_attr_p'] / Y
print(f'  归母-TTM={ni_ttm:.2f}亿  市值/归母TTM(PE)={mv/ni_ttm:.2f}')

print('\n5) 单季趋势 (由累计值反算单季)')
seq = ['2025Q1', '2025Q2', '2025Q3', '2026Q1', '2026Q2', '2026Q3']
print(f"{'季度':<9}{'单季营收':>10}{'单季归母':>10}{'单季净利率':>11}{'归母同比':>10}{'归母环比':>10}")
cum = {(lab, k): q[lab][k] for lab in seq for k in ('income', 'cashflow')}
singles = []
for lab in seq:
    yr, qn = lab[:4], lab[-2:]
    prev = {'Q1': None, 'Q2': 'Q1', 'Q3': 'Q2'}[qn]
    rev = cum[(lab, 'income')]['revenue']
    ni = cum[(lab, 'income')]['n_income_attr_p']
    if prev:
        rev -= cum[(f'{yr}{prev}', 'income')]['revenue']
        ni -= cum[(f'{yr}{prev}', 'income')]['n_income_attr_p']
    singles.append(dict(lab=lab, rev=rev / Y, ni=ni / Y))
for i, s in enumerate(singles):
    yoy = mom = None
    if s['lab'].startswith('2026'):
        ref = [x for x in singles if x['lab'] == '2025' + s['lab'][-2:]]
        if ref:
            yoy = (s['ni'] / ref[0]['ni'] - 1) * 100
    if i > 0 and s['lab'][:4] == singles[i - 1]['lab'][:4]:
        mom = (s['ni'] / singles[i - 1]['ni'] - 1) * 100
    print(f"{s['lab']:<9}{s['rev']:>10.1f}{s['ni']:>10.2f}{s['ni']/s['rev']*100:>10.2f}%"
          f"{(f'{yoy:.1f}%' if yoy is not None else '-'):>10}{(f'{mom:.1f}%' if mom is not None else '-'):>10}")

print('\n5b) 季度累计现金流 (亿元)')
for lab in ['2026Q3', '2025Q3']:
    cf = q[lab]['cashflow']
    print(f"  {lab}: OCF={cf['n_cashflow_act']/Y:.2f} CAPEX={cf['c_pay_acq_const_fiolta']/Y:.2f} "
          f"FCF={cf['n_cashflow_act']/Y - cf['c_pay_acq_const_fiolta']/Y:.2f}")

print('\n6) 分红 (cash_div 每股税前, 元)')
div = [x for x in supp['dividend'] if x.get('cash_div')]
by_year = {}
for x in div:
    ed = str(x['end_date'])
    if ed.endswith('1231') and x.get('div_proc') == '实施':
        by_year[ed[:4]] = by_year.get(ed[:4], 0) + float(x['cash_div'])
for y in sorted(by_year):
    print(f'  {y}: {by_year[y]:.3f} 元/股')
print('\n7) 近5年 EPS/BPS/ROE (fina_indicator)')
for x in rows:
    print(f"  {x['y']}: EPS={x['eps']} BPS={x['bps']} ROE={x['roe']}%")
