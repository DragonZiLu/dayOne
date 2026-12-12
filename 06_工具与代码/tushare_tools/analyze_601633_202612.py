#!/usr/bin/env python3
"""长城汽车 601633.SH / 2333.HK —— 2026Q3 更新取数与指标计算"""
import sys, json
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro

PRO = init_pro()
CACHE = Path(__file__).parent / 'cache' / '601633.SH_research_data.json'
d = json.load(open(CACHE))

print('=' * 70)
print('【1】年度（2019-2025）')
print('=' * 70)
rows = []
for y in range(2019, 2026):
    a = d['annual'][str(y)]
    inc, cf, bal, fi = a['income'], a['cashflow'], a['balance'], d['fina_indicator'][str(y)]
    rev = inc['revenue'] / 1e8
    ni = inc['n_income_attr_p'] / 1e8
    ocf = cf['n_cashflow_act'] / 1e8
    capex = cf['c_pay_acq_const_fiolta'] / 1e8
    rows.append(dict(year=y, rev=round(rev, 2), ni=round(ni, 2), ocf=round(ocf, 2),
                     capex=round(capex, 2), fcf=round(ocf - capex, 2),
                     roe=fi.get('roe'), gpm=fi.get('grossprofit_margin'),
                     eps=fi.get('eps'), bps=fi.get('bps'),
                     debt=bal['total_liab'] / 1e8, assets=bal['total_assets'] / 1e8,
                     cash=bal['money_cap'] / 1e8, equity=bal['total_hldr_eqy_inc_min_int'] / 1e8,
                     ar=bal['accounts_receiv'] / 1e8,
                     sell=inc['sell_exp'] / 1e8, admin=inc['admin_exp'] / 1e8, fin=inc['fin_exp'] / 1e8,
                     op=inc['operate_profit'] / 1e8, tp=inc['total_profit'] / 1e8))
df = pd.DataFrame(rows)
pd.set_option('display.width', 200)
print(df.to_string(index=False))

print()
print('=' * 70)
print('【2】季度：累计 vs 单季')
print('=' * 70)
q = {}
for lab in ['2026Q1', '2026Q2', '2026Q3', '2025Q3']:
    inc, cf, bal = d['quarterly'][lab]['income'], d['quarterly'][lab]['cashflow'], d['quarterly'][lab]['balance']
    q[lab] = dict(rev=inc['revenue'] / 1e8, ni=inc['n_income_attr_p'] / 1e8,
                  cost=inc['oper_cost'] / 1e8, op=inc['operate_profit'] / 1e8,
                  sell=inc['sell_exp'] / 1e8, admin=inc['admin_exp'] / 1e8, fin=inc['fin_exp'] / 1e8,
                  ocf=cf['n_cashflow_act'] / 1e8, capex=cf['c_pay_acq_const_fiolta'] / 1e8,
                  cash=bal['money_cap'] / 1e8, assets=bal['total_assets'] / 1e8,
                  liab=bal['total_liab'] / 1e8, eq=bal['total_hldr_eqy_inc_min_int'] / 1e8,
                  ar=bal['accounts_receiv'] / 1e8)
for k, v in q.items():
    v['gpm'] = (1 - v['cost'] / v['rev']) * 100
    print(k, {kk: round(vv, 2) for kk, vv in v.items()})

# 单季
def single(q_lab, prev_lab):
    return {k: q[q_lab][k] - q[prev_lab][k] for k in ['rev', 'ni', 'op', 'ocf', 'capex', 'sell', 'admin', 'fin']}

s26q3 = single('2026Q3', '2026Q2')
s26q2 = single('2026Q2', '2026Q1')
print('\n单季 2026Q3:', {k: round(v, 2) for k, v in s26q3.items()})
print('单季 2026Q2:', {k: round(v, 2) for k, v in s26q2.items()})
print('单季 2026Q1:', {k: round(v, 2) for k, v in q['2026Q1'].items()})
print('单季 2025Q3 (累计Q3-Q2):', {k: round(v, 2) for k, v in single('2025Q3', '2026Q2').items()})

print()
print('=' * 70)
print('【3】有息负债（balancesheet 明细）')
print('=' * 70)
for per in ['20251231', '20260930', '20241231', '20231231', '20221231']:
    dfb = PRO.balancesheet(ts_code='601633.SH', period=per,
                           fields='end_date,short_borrow,long_borrow,bond_payable,non_current_liab_due_1year,lease_liab,money_cap,notes_payable,acct_payable,total_assets,total_liab')
    if dfb is not None and not dfb.empty:
        r = dfb.iloc[0]
        ib = sum(float(r.get(x) or 0) for x in ['short_borrow', 'long_borrow', 'bond_payable', 'non_current_liab_due_1year', 'lease_liab']) / 1e8
        print(per, '有息负债(亿)=%.1f' % ib, '| 现金=%.1f' % (r['money_cap'] / 1e8),
              '| 应付票据=%.1f' % (float(r.get('notes_payable') or 0) / 1e8),
              '| 应付账款=%.1f' % (float(r.get('acct_payable') or 0) / 1e8),
              '| 负债率=%.1f%%' % (r['total_liab'] / r['total_assets'] * 100))

print()
print('=' * 70)
print('【4】估值分位（近5年 daily_basic）')
print('=' * 70)
db = PRO.daily_basic(ts_code='601633.SH', start_date='20211209', end_date='20261208',
                     fields='trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,turnover_rate')
db = db.sort_values('trade_date')
for col in ['pe_ttm', 'pb', 'ps_ttm', 'dv_ttm']:
    s = pd.to_numeric(db[col], errors='coerce').dropna()
    s = s[s > 0] if col != 'dv_ttm' else s
    cur = s.iloc[-1]
    print(f'{col}: 当前={cur:.2f} | 5年均值={s.mean():.2f} | 中位={s.median():.2f} | 分位={100*(s<cur).mean():.1f}% | 区间[{s.min():.2f},{s.max():.2f}]')
print('最新行情:', db.iloc[-1].to_dict())
print('2025年末:', db[db.trade_date <= '20251231'].iloc[-1][['trade_date', 'close', 'pe_ttm', 'pb', 'total_mv']].to_dict())
for y in ['2021', '2022', '2023', '2024']:
    sub = db[db.trade_date <= y + '1231']
    if len(sub):
        print(y + '年末:', sub.iloc[-1][['trade_date', 'close', 'pe_ttm', 'pb', 'total_mv']].to_dict())

print()
print('=' * 70)
print('【5】H 股（2333.HK）')
print('=' * 70)
try:
    hk = PRO.hk_daily(ts_code='02333.HK', start_date='20251201', end_date='20261208')
    hk = hk.sort_values('trade_date')
    print(hk.tail(3).to_string(index=False))
except Exception as e:
    print('hk_daily 失败:', e)

print()
print('=' * 70)
print('【6】分红（实施）')
print('=' * 70)
div = PRO.dividend(ts_code='601633.SH', fields='end_date,div_proc,cash_div,cash_div_tax,stk_div,div_paydate')
if div is not None and not div.empty:
    dv = div[div.div_proc == '实施'].sort_values('end_date')
    print(dv.tail(14).to_string(index=False))

print()
print('=' * 70)
print('【7】股本')
print('=' * 70)
sc = PRO.daily_basic(ts_code='601633.SH', trade_date='20261208',
                     fields='trade_date,close,total_share,float_share,pe_ttm,pb,total_mv')
print(sc.to_string(index=False))
