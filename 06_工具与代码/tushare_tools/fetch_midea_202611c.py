#!/usr/bin/env python3
"""美的集团 营运资本 / 金融资产 / 分红 / 5年FCF-EV 计算"""
import sys
import json
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro

CACHE = Path(__file__).parent / 'cache'
TS = '000333.SZ'
pro = init_pro()

def wait():
    time.sleep(0.45)

print('=' * 78)
print('【1】营运资本与金融资产明细')
BS = ('ts_code,ann_date,end_date,inventories,accounts_receiv,notes_receiv,'
      'accounts_payable,notes_payable,contract_liab,adv_receipts,'
      'trad_asset,oth_cur_assets,other_assets,lt_eqt_invest,oth_eq_invest,'
      'oth_illiquid_fin_assets,money_cap,total_assets,total_liab,'
      'total_hldr_eqy_exc_min_int,minority_int,goodwill,'
      'st_borr,lt_borr,bond_payable,non_cur_liab_due_1y,lease_liab')
res = {}
for p in ['20250930', '20251231', '20260630', '20260930']:
    wait()
    try:
        df = pro.balancesheet(ts_code=TS, period=p, fields=BS)
        r = df.sort_values('ann_date').iloc[-1]
        d = {}
        for k in BS.split(',')[3:]:
            try:
                d[k] = float(r.get(k) or 0) / 1e8
            except (TypeError, ValueError):
                d[k] = None
        res[p] = d
    except Exception as e:
        print(f'  {p} 失败 {e}')

if '20250930' in res and '20260930' in res:
    a, b = res['20250930'], res['20260930']
    print(f'  {"科目":<26}{"2025Q3":>10}{"2026Q3":>10}{"变化":>10}')
    for k in ['money_cap', 'trad_asset', 'oth_cur_assets', 'inventories',
              'accounts_receiv', 'notes_receiv', 'accounts_payable', 'notes_payable',
              'contract_liab', 'lt_eqt_invest', 'oth_eq_invest', 'oth_illiquid_fin_assets',
              'goodwill', 'total_assets', 'total_liab']:
        va, vb = a.get(k) or 0, b.get(k) or 0
        print(f'  {k:<26}{va:>10.1f}{vb:>10.1f}{vb-va:>+10.1f}')
    wc_a = (a['inventories'] + a['accounts_receiv'] + a['notes_receiv']) - (a['accounts_payable'] + a['notes_payable'])
    wc_b = (b['inventories'] + b['accounts_receiv'] + b['notes_receiv']) - (b['accounts_payable'] + b['notes_payable'])
    print(f'\n  营运资本占用(存货+应收-应付): {wc_a:.1f} → {wc_b:.1f} ({wc_b-wc_a:+.1f})')

# 5年FCF/EV
print('\n' + '=' * 78)
print('【2】5年 FCF/EV 计算')
extra = json.load(open(CACHE / '000333.SZ_extra_202611.json'))
cf = extra['cashflow']
bs = extra['balance']
ye = extra['valuation']['year_end']
rows = []
for p, yr in [('20211231', '2021'), ('20221231', '2022'), ('20231231', '2023'),
              ('20241231', '2024'), ('20251231', '2025')]:
    fcf = cf[p]['fcf_yi']
    mv = ye[yr]['mv_yi']
    ib = bs[p]['ib_debt_yi']
    cash = (bs[p].get('money_cap') or 0) + (bs[p].get('trad_asset') or 0)
    ev = mv + ib - cash
    ratio = fcf / ev * 100
    rows.append((yr, fcf, mv, ib, cash, ev, ratio))
    print(f'  {yr}: FCF {fcf:7.1f} 市值 {mv:8.1f} 有息 {ib:6.1f} 现金 {cash:7.1f} EV {ev:8.1f} FCF/EV {ratio:6.2f}%')
mean5 = sum(r[6] for r in rows) / len(rows)
print(f'  5 年均值: {mean5:.2f}%')

# 当前 TTM
print('\n  当前 TTM（截至 2026-09-30, 市值 2026-11-13）:')
ocf_ttm = cf['20260930']['ocf_yi'] + cf['20251231']['ocf_yi'] - cf['20250930']['ocf_yi']
capex_ttm = cf['20260930']['capex_yi'] + cf['20251231']['capex_yi'] - cf['20250930']['capex_yi']
fcf_ttm = ocf_ttm - capex_ttm
ib_now = bs['20260930']['ib_debt_yi']
cash_now = (bs['20260930'].get('money_cap') or 0) + (bs['20260930'].get('trad_asset') or 0)
mv_now = extra['valuation']['total_mv_yi']
ev_now = mv_now + ib_now - cash_now
print(f'    TTM OCF {ocf_ttm:.1f}  CAPEX {capex_ttm:.1f}  FCF {fcf_ttm:.1f}')
print(f'    市值 {mv_now:.1f}  有息 {ib_now:.1f}  现金类 {cash_now:.1f}  EV {ev_now:.1f}')
print(f'    FCF/EV(TTM) = {fcf_ttm/ev_now*100:.2f}%   5年均值 {mean5:.2f}%')
print(f'    FCF Yield(市值) = {fcf_ttm/mv_now*100:.2f}%')

# TTM 利润
np_ttm = 413.93 + 439.45 - 378.83
rev_ttm = 3673.65 + 4564.52 - 3630.57
print(f'    TTM 营收 {rev_ttm:.1f} ({rev_ttm/(3630.57+4071.5-3630.57)*100-100:+.1f}% 口径待核)  TTM 归母 {np_ttm:.1f}')
print(f'    FCF/净利(TTM) = {fcf_ttm/np_ttm*100:.1f}%   OCF/净利 = {ocf_ttm/np_ttm*100:.1f}%')
print(f'    PE(TTM) = {mv_now/np_ttm:.2f}x')

# 分红
print('\n' + '=' * 78)
print('【3】分红明细（实施，按会计年度）')
try:
    div = pro.dividend(ts_code=TS)
    div = div[div.div_proc == '实施'].copy()
    div['cash_div_tax'] = div['cash_div_tax'].astype(float)
    agg = div.groupby('end_date')['cash_div_tax'].sum().sort_index()
    for ed, v in agg.tail(8).items():
        print(f'  {ed}: 每股税前合计 {v:.3f} 元')
    print('\n  最近明细:')
    for _, r in div.sort_values('end_date').tail(8).iterrows():
        print(f"    {r['end_date']} 方案每股 {r.get('cash_div_tax')} 元 除权日 {r.get('ex_date')} 支付日 {r.get('pay_date')}")
except Exception as e:
    print(f'  失败 {e}')

with open(CACHE / '000333.SZ_extra3_202611.json', 'w', encoding='utf-8') as f:
    json.dump({'working_capital': res, 'fcf_ev': rows, 'mean5': mean5,
               'ttm': {'ocf': ocf_ttm, 'capex': capex_ttm, 'fcf': fcf_ttm,
                       'ev': ev_now, 'mv': mv_now, 'fcf_ev_pct': fcf_ttm / ev_now * 100,
                       'np_ttm': np_ttm, 'rev_ttm': rev_ttm}}, f, ensure_ascii=False, indent=2, default=str)
print(f'\n✅ 已保存 {CACHE}/000333.SZ_extra3_202611.json')
