#!/usr/bin/env python3
"""华域汽车 600741.SH 数据拉取（本地 a_quant PostgreSQL + interest_debt_panel.parquet）"""
import psycopg2, json, datetime
from decimal import Decimal
from pathlib import Path
import pandas as pd

CS = '600741.SH'
c = psycopg2.connect(host='localhost', port=5432, dbname='a_quant', user='luzilong')
cur = c.cursor()

def _f(v):
    return float(v) if isinstance(v, Decimal) else v

def q(sql, args=()):
    cur.execute(sql, args)
    cols = [d[0] for d in cur.description]
    return [{k: _f(v) for k, v in zip(cols, r)} for r in cur.fetchall()]

out = {}
years = list(range(2016, 2026))
ydates = tuple(f'{y}-12-31' for y in years)

# ---------- 1. 年度利润表 ----------
print('=' * 110)
print('【一】年度利润表 (income_pit)  单位: 亿元')
inc = q("""select end_date, total_revenue, revenue, oper_cost, sell_exp, admin_exp, fin_exp,
                  operate_profit, total_profit, n_income, n_income_attr_p, invest_income
           from income_pit where ts_code=%s and report_type='1'
           and end_date in %s order by end_date""", (CS, ydates))
print(f"{'年度':<6}{'营收':>10}{'成本':>10}{'毛利率%':>9}{'营业利润':>10}{'投资收益':>9}{'净利润':>9}{'归母净利':>9}{'净利率%':>9}")
for r in inc:
    rev = r['revenue'] or r['total_revenue']
    gm = (1 - (r['oper_cost'] or 0) / rev) * 100
    nm = (r['n_income_attr_p'] or 0) / rev * 100
    f = lambda v: f"{v/1e8:>10.2f}"
    print(f"{str(r['end_date'])[:4]:<6}{f(rev)}{f(r['oper_cost'])}{gm:>9.2f}{f(r['operate_profit'])}"
          f"{f(r['invest_income'])}{f(r['n_income'])}{f(r['n_income_attr_p'])}{nm:>9.2f}")
out['annual_income'] = inc

# ---------- 2. 年度现金流 ----------
print()
print('【二】年度现金流 (cashflow_pit)  单位: 亿元')
cf = q("""select end_date, n_cashflow_act, c_pay_acq_const_fiolta, n_caash_flows_inv_act,
                 n_cash_flows_fnc_act, depr_fa_coga_dpba, amort_intang_assets
          from cashflow_pit where ts_code=%s and report_type='1'
          and end_date in %s order by end_date""", (CS, ydates))
print(f"{'年度':<6}{'经营现金流':>11}{'资本开支':>10}{'FCF':>10}{'投资净流':>10}{'筹资净流':>10}{'D&A':>9}{'FCF/净利':>10}")
for r in cf:
    ocf = r['n_cashflow_act'] or 0
    capex = r['c_pay_acq_const_fiolta'] or 0
    da = (r['depr_fa_coga_dpba'] or 0) + (r['amort_intang_assets'] or 0)
    print(f"{str(r['end_date'])[:4]:<6}{ocf/1e8:>11.2f}{capex/1e8:>10.2f}{(ocf-capex)/1e8:>10.2f}"
          f"{(r['n_caash_flows_inv_act'] or 0)/1e8:>10.2f}{(r['n_cash_flows_fnc_act'] or 0)/1e8:>10.2f}"
          f"{da/1e8:>9.2f}")

# ---------- 3. 资产负债表明细（parquet 全字段） ----------
pnl = pd.read_parquet('/Users/luzilong/Work/a-quant/output/cache/interest_debt_panel.parquet')
s = pnl[pnl.ts_code == CS].copy()
s['ed'] = pd.to_datetime(s.end_date)
s = s.sort_values(['ed', 'ann_date']).drop_duplicates('ed', keep='last')
s = s[s.ed >= '2015-12-01']
NUM = ['st_borr', 'lt_borr', 'bond_payable', 'non_cur_liab_due_1y', 'st_bonds_payable',
       'money_cap', 'trad_asset', 'debt_invest', 'oth_debt_invest', 'time_deposits',
       'notes_payable', 'acct_payable', 'contract_liab', 'total_liab', 'total_assets',
       'total_hldr_eqy_exc_min_int', 'minority_int', 'fix_assets', 'cip', 'intan_assets',
       'goodwill', 'lt_eqt_invest', 'notes_receiv', 'accounts_receiv', 'inventories',
       'total_cur_assets', 'total_cur_liab']
for col in NUM:
    if col in s.columns:
        s[col] = pd.to_numeric(s[col], errors='coerce').fillna(0) / 1e8
idebt = s[['st_borr', 'lt_borr', 'bond_payable', 'non_cur_liab_due_1y', 'st_bonds_payable']].sum(axis=1)
s['interest_debt'] = idebt
s['net_cash'] = s['money_cap'] + s['trad_asset'] + s['debt_invest'].fillna(0) - s['interest_debt']

ann = s[s.ed.dt.month == 12]
print()
print('【三】年度资产负债 + 有息负债/净现金  单位: 亿元')
print(f"{'年度':<6}{'总资产':>9}{'总负债':>9}{'归母权益':>9}{'货币资金':>9}{'有息负债':>9}{'净现金*':>9}{'资产负债率%':>10}{'应收+票据':>10}{'存货':>8}{'合同负债':>9}")
for _, r in ann.iterrows():
    alr = (r['total_liab'] or 0) / (r['total_assets'] or 1) * 100
    print(f"{str(r['end_date'])[:4]:<6}{r['total_assets']:>9.1f}{r['total_liab']:>9.1f}{r['total_hldr_eqy_exc_min_int']:>9.1f}"
          f"{r['money_cap']:>9.1f}{r['interest_debt']:>9.1f}{r['net_cash']:>9.1f}{alr:>10.2f}"
          f"{r['accounts_receiv']+r['notes_receiv']:>10.1f}{r['inventories']:>8.1f}{r['contract_liab']:>9.1f}")
print('* 净现金 = 货币资金 + 交易性金融资产 + 债权投资 - 有息负债')

# ---------- 4. 财务指标 ----------
print()
print('【四】年度指标 (financial_indicator_pit)')
fi = q("""select end_date, roe, roe_waa, gross_profit_margin, net_profit_margin, revenue_yoy, netprofit_yoy,
                 debt_to_assets, assets_turn, ar_turn, inv_turn, ocfps, eps, bps, current_ratio
          from financial_indicator_pit where ts_code=%s and end_date in %s order by end_date""", (CS, ydates))
print(f"{'年度':<6}{'ROE':>7}{'ROE摊薄':>8}{'毛利率':>8}{'净利率':>8}{'营收YoY':>9}{'净利YoY':>9}{'负债率':>8}{'资产周转':>9}{'应收周转':>9}{'存货周转':>9}{'流动比':>8}")
for r in fi:
    g = lambda v, d=2: f"{v:>9.{d}f}" if v is not None else f"{'—':>9}"
    print(f"{str(r['end_date'])[:4]:<6}{g(r['roe'])}{g(r['roe_waa'])}{g(r['gross_profit_margin'])}{g(r['net_profit_margin'])}"
          f"{g(r['revenue_yoy'])}{g(r['netprofit_yoy'])}{g(r['debt_to_assets'])}{g(r['assets_turn'],3)}"
          f"{g(r['ar_turn'])}{g(r['inv_turn'])}{g(r['current_ratio'])}")
out['annual_indicator'] = fi

print()
print('【四b】扣非 ROE / 扣非净利 (fina_indicator_vip)')
fiv = q("""select end_date, roe, roe_dt, profit_dedt, dt_netprofit_yoy, gross_margin, netprofit_margin,
                  or_yoy, netprofit_yoy, debt_to_assets, eps, bps
           from fina_indicator_vip where ts_code=%s and end_date in %s order by end_date""", (CS, ydates))
print(f"{'年度':<6}{'ROE':>7}{'ROE扣非':>8}{'扣非净利':>10}{'扣非YoY':>9}{'营收YoY':>9}{'EPS':>7}{'BPS':>7}")
for r in fiv:
    g = lambda v, d=2: f"{v:>9.{d}f}" if v is not None else f"{'—':>9}"
    print(f"{str(r['end_date'])[:4]:<6}{g(r['roe'])}{g(r['roe_dt'])}{g((r['profit_dedt'] or 0)/1e8)}"
          f"{g(r['dt_netprofit_yoy'])}{g(r['or_yoy'])}{g(r['eps'])}{g(r['bps'])}")
out['annual_dedt'] = fiv

# ---------- 5. 季度 ----------
print()
print('=' * 110)
qs = ['2024-03-31', '2024-06-30', '2024-09-30', '2024-12-31',
      '2025-03-31', '2025-06-30', '2025-09-30', '2025-12-31',
      '2026-03-31', '2026-06-30', '2026-09-30']
rows = q("""select end_date, revenue, total_revenue, oper_cost, operate_profit, n_income_attr_p, invest_income
            from income_pit where ts_code=%s and report_type='1' and end_date in %s order by end_date""", (CS, tuple(qs)))
cq = {r['end_date']: r for r in rows}
qcf = {r['end_date']: r for r in q("""select end_date, n_cashflow_act, c_pay_acq_const_fiolta
        from cashflow_pit where ts_code=%s and report_type='1' and end_date in %s order by end_date""", (CS, tuple(qs)))}
print('【五】季度单季拆解  单位: 亿元   (* 单季=本期累计−上期累计)')
print(f"{'季度':<8}{'累计营收':>10}{'单季营收':>10}{'单季营收YoY':>11}{'单季毛利率%':>11}{'累计归母':>10}{'单季归母':>10}{'单季归母YoY':>11}{'单季OCF':>10}")
prev_map = {6: 3, 9: 6, 12: 9}
cum_prev_year = {}
for d in qs:
    key = datetime.date(*map(int, d.split('-')))
    r = cq.get(key)
    if not r: continue
    y, m = key.year, key.month
    pk = datetime.date(y, prev_map[m], {3: 31, 6: 30, 9: 30}[prev_map[m]]) if m != 3 else None
    prev = cq.get(pk)
    ly = datetime.date(y - 1, m, key.day)
    lr = cq.get(ly)
    lpk = datetime.date(y - 1, prev_map[m], {3: 31, 6: 30, 9: 30}[prev_map[m]]) if m != 3 else None
    lprev = cq.get(lpk)
    if not (lr and (lprev or m == 3)):
        continue  # 缺上年同期则跳过，避免假 YoY
    rev = r['revenue'] or r['total_revenue']
    s_rev = rev - ((prev['revenue'] or prev['total_revenue']) if prev else 0)
    s_cost = (r['oper_cost'] or 0) - ((prev['oper_cost'] or 0) if prev else 0)
    s_np = (r['n_income_attr_p'] or 0) - ((prev['n_income_attr_p'] or 0) if prev else 0)
    if lr:
        l_rev = (lr['revenue'] or lr['total_revenue']) - ((lprev['revenue'] or lprev['total_revenue']) if lprev else 0)
        l_np = (lr['n_income_attr_p'] or 0) - ((lprev['n_income_attr_p'] or 0) if lprev else 0)
    else:
        l_rev = l_np = None
    cfv = qcf.get(key)
    s_ocf = (cfv['n_cashflow_act'] or 0) - ((qcf[pk]['n_cashflow_act'] or 0) if (pk and pk in qcf) else 0) if cfv else 0
    yoy_r = (s_rev / l_rev - 1) * 100 if l_rev else None
    yoy_n = (s_np / l_np - 1) * 100 if l_np else None
    gm = (1 - s_cost / s_rev) * 100 if s_rev else 0
    fmt = lambda v: f"{v:>11.2f}" if v is not None else f"{'—':>11}"
    print(f"{y}Q{m//3:<6}{rev/1e8:>10.2f}{s_rev/1e8:>10.2f}{fmt(yoy_r)}{gm:>11.2f}"
          f"{(r['n_income_attr_p'] or 0)/1e8:>10.2f}{s_np/1e8:>10.2f}{fmt(yoy_n)}{s_ocf/1e8:>10.2f}")
out['quarterly_income'] = [{**r, 'end_date': str(r['end_date'])} for r in rows]

# ---------- 6. 估值 ----------
print()
print('=' * 110)
print('【六】最新估值 (daily_basic)')
db = q("""select trade_date, close, pe, pe_ttm, pb, ps_ttm, dv_ratio, dv_ttm, total_share, total_mv, circ_mv
          from daily_basic where ts_code=%s order by trade_date desc limit 3""", (CS,))
for r in db:
    print(f"{r['trade_date']} 收盘={r['close']} PE={r['pe']} PE_TTM={r['pe_ttm']} PB={r['pb']} PS_TTM={r['ps_ttm']} "
          f"股息率TTM={r['dv_ttm']}% 总股本={r['total_share']/1e4:.2f}亿股 总市值={r['total_mv']/1e4:.1f}亿")
out['latest_valuation'] = [{**r, 'trade_date': str(r['trade_date'])} for r in db]
cur_pe, cur_pb = db[0]['pe_ttm'], db[0]['pb']

print()
print('【七】历史估值分位')
for span, start in [('近5年', '2021-11-29'), ('近10年', '2016-11-29'), ('上市以来', '1996-01-01')]:
    p = q("""select percentile_cont(0.5) within group (order by pe_ttm) pe50,
                    percentile_cont(0.2) within group (order by pe_ttm) pe20,
                    percentile_cont(0.8) within group (order by pe_ttm) pe80,
                    min(pe_ttm) pe_min, max(pe_ttm) pe_max,
                    percentile_cont(0.5) within group (order by pb) pb50,
                    percentile_cont(0.2) within group (order by pb) pb20,
                    percentile_cont(0.8) within group (order by pb) pb80,
                    min(pb) pb_min, max(pb) pb_max, count(*) n
             from daily_basic where ts_code=%s and trade_date>=%s and pe_ttm>0""", (CS, start))[0]
    pct = q("""select count(*) filter (where pe_ttm<%s)::float/count(*)*100 pe_pct,
                      count(*) filter (where pb<%s)::float/count(*)*100 pb_pct
               from daily_basic where ts_code=%s and trade_date>=%s and pe_ttm>0""",
            (cur_pe, cur_pb, CS, start))[0]
    print(f"{span}: PE 均值中位={p['pe50']:.2f} [20%={p['pe20']:.2f} 80%={p['pe80']:.2f}] 区间 {p['pe_min']:.2f}~{p['pe_max']:.2f}"
          f" | PB 中位={p['pb50']:.2f} [20%={p['pb20']:.2f} 80%={p['pb80']:.2f}] 区间 {p['pb_min']:.2f}~{p['pb_max']:.2f}"
          f" | 当前PE分位={pct['pe_pct']:.1f}% PB分位={pct['pb_pct']:.1f}% (n={p['n']})")
    out[f'val_{span}'] = {**p, **pct}

print()
print('【八】年度平均/年末 PE·PB (2016-2025)')
for y in years:
    r = q("""select avg(pe_ttm) pe_avg, avg(pb) pb_avg, avg(dv_ttm) dv_avg
             from daily_basic where ts_code=%s and trade_date between %s and %s and pe_ttm>0""",
          (CS, f'{y}-01-01', f'{y}-12-31'))[0]
    e = q("""select pe_ttm, pb, dv_ttm, close from daily_basic
             where ts_code=%s and trade_date<=%s order by trade_date desc limit 1""", (CS, f'{y}-12-31'))
    ee = e[0] if e else {}
    print(f"{y}: PE均值={r['pe_avg']:.2f} PB均值={r['pb_avg']:.2f} 股息率均值={r['dv_avg']:.2f}%"
          f" | 年末 PE={ee.get('pe_ttm')} PB={ee.get('pb')} 股息率={ee.get('dv_ttm')}% 收盘={ee.get('close')}")

print()
print('【九】分红历史')
dv = q("""select end_date, div_proc, cash_div, cash_div_tax, stk_div, ex_date
          from dividend where ts_code=%s order by end_date desc limit 14""", (CS,))
print(f"{'报告期':<12}{'进度':<8}{'每股税前':>9}{'每股税后':>9}{'送转':>7}{'除权日':>12}")
for r in dv:
    print(f"{str(r['end_date']):<12}{str(r['div_proc']):<8}{r['cash_div_tax'] if r['cash_div_tax'] is not None else 0:>9.3f}"
          f"{r['cash_div'] if r['cash_div'] is not None else 0:>9.3f}{r['stk_div'] if r['stk_div'] is not None else 0:>7.3f}{str(r['ex_date']):>12}")
out['dividend'] = [{**r, 'end_date': str(r['end_date'])} for r in dv]

# 年度现金分红总额估算
print()
print('【九b】年度现金分红（按报告期汇总，含税前每股）')
dv2 = q("""select end_date, sum(cash_div_tax) cash_tax, max(base_share) base_share
           from dividend where ts_code=%s and div_proc='实施' group by end_date order by end_date desc limit 12""", (CS,))
for r in dv2:
    amt = (r['cash_tax'] or 0) * (r['base_share'] or 0) / 1e4 if r['base_share'] else None
    print(f"{r['end_date']} 每股税前合计={r['cash_tax'] or 0:.3f} 股本={r['base_share']} 分红额≈{amt if amt else '—'}")

# ---------- 10. 同行 ----------
print()
print('=' * 110)
print('【十】同行对比 (daily_basic 最新 + 2025年报 + 2026Q3累计)')
peers = {
    '600741.SH': '华域汽车', '601689.SH': '拓普集团', '600699.SH': '均胜电子',
    '002048.SZ': '宁波华翔', '600742.SH': '一汽富维', '601799.SH': '星宇股份',
    '600660.SH': '福耀玻璃', '002050.SZ': '三花智控',
}
prow = []
for code, name in peers.items():
    v = q("""select trade_date, close, pe_ttm, pb, dv_ttm, total_mv from daily_basic
             where ts_code=%s order by trade_date desc limit 1""", (code,))
    a = q("""select fi.roe, fi.roe_waa, i.revenue, i.oper_cost, i.n_income_attr_p
             from financial_indicator_pit fi left join income_pit i
               on i.ts_code=fi.ts_code and i.end_date=fi.end_date and i.report_type='1'
             where fi.ts_code=%s and fi.end_date='2025-12-31'""", (code,))
    qq = q("""select i.end_date, i.revenue, i.n_income_attr_p from income_pit i
              where i.ts_code=%s and i.report_type='1' and i.end_date in ('2026-09-30','2025-09-30')""", (code,))
    rec = {'code': code, 'name': name}
    if v:
        rec.update({'close': v[0]['close'], 'pe': v[0]['pe_ttm'], 'pb': v[0]['pb'],
                    'dv': v[0]['dv_ttm'], 'mv': v[0]['total_mv'] / 1e4})
    if a:
        i0 = a[0]
        rec.update({'roe25': i0['roe'], 'rev25': (i0['revenue'] or 0) / 1e8,
                    'gm25': (1 - (i0['oper_cost'] or 0) / i0['revenue']) * 100 if i0['revenue'] else None,
                    'np25': (i0['n_income_attr_p'] or 0) / 1e8})
    d26 = next((x for x in qq if str(x['end_date']) == '2026-09-30'), None)
    d25 = next((x for x in qq if str(x['end_date']) == '2025-09-30'), None)
    if d26 and d25:
        rec['rev_yoy_q3'] = (d26['revenue'] / d25['revenue'] - 1) * 100
        rec['np_yoy_q3'] = (d26['n_income_attr_p'] / d25['n_income_attr_p'] - 1) * 100
    prow.append(rec)
print(f"{'公司':<10}{'PE_TTM':>8}{'PB':>7}{'股息率%':>8}{'总市值亿':>10}{'ROE25':>7}{'毛利率25':>9}{'营收25亿':>10}{'归母25亿':>10}{'26Q3营收YoY':>12}{'26Q3归母YoY':>12}")
for r in prow:
    g = lambda k, d=2: f"{r[k]:>8.{d}f}" if r.get(k) is not None else f"{'—':>8}"
    print(f"{r['name']:<10}{g('pe')}{g('pb',2)}{g('dv')}{g('mv',0)}{g('roe25')}{g('gm25')}{g('rev25',1)}{g('np25',1)}"
          f"{g('rev_yoy_q3',1)}{g('np_yoy_q3',1)}")
out['peers'] = prow

import os
os.makedirs('cache', exist_ok=True)
with open('cache/600741.SH_huayu_data.json', 'w') as f:
    json.dump(out, f, ensure_ascii=False, indent=2, default=str)
print('\n💾 cache/600741.SH_huayu_data.json')
