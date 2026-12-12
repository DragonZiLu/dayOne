#!/usr/bin/env python3
"""电投能源 002128 补充数据：估值分位/有息负债/年末市值/分红明细/多期报表"""
import sys, json
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro, rate_limit_wait

pro = init_pro()
CODE = '002128.SZ'
out = {}

# ---- 1. 当前行情 ----
rate_limit_wait()
db = pro.daily_basic(ts_code=CODE, start_date='20261020', end_date='20261031',
                     fields='trade_date,close,pe_ttm,pb,dv_ttm,total_mv,circ_mv,total_share,float_share')
db = db.sort_values('trade_date')
out['quote'] = db.iloc[-1].to_dict()
print('最新行情:', out['quote'])

# ---- 2. 5年估值分位 (2021-01-01 ~ 最新) ----
rate_limit_wait()
hist = pro.daily_basic(ts_code=CODE, start_date='20210101', end_date='20261031',
                       fields='trade_date,close,pe_ttm,pb,dv_ttm,total_mv')
hist = hist.drop_duplicates('trade_date').sort_values('trade_date')
pct = {}
for c in ['pe_ttm', 'pb', 'dv_ttm']:
    s = hist[c].dropna()
    cur = out['quote'][c]
    pct[c] = {'cur': cur, 'mean': round(s.mean(), 4), 'median': round(s.median(), 4),
              'pct': round((s < cur).mean() * 100, 1), 'n': len(s),
              'min': round(s.min(), 4), 'max': round(s.max(), 4)}
out['valuation_pct'] = pct
print('5年分位:', json.dumps(pct, ensure_ascii=False))

# ---- 3. 有息负债明细 (多期) ----
bs_fields = ('ts_code,end_date,st_borr,lt_borr,bond_payable,lease_liab,non_cur_liab_due_1y,'
             'money_cap,total_assets,total_liab,total_hldr_eqy_inc_min_int,'
             'total_hldr_eqy_exc_min_int,total_cur_assets,total_cur_liab,notes_payable,'
             'accounts_payable,inventories')
periods = ['20211231', '20221231', '20231231', '20241231', '20251231', '20260630', '20260930']
rows = []
for p in periods:
    rate_limit_wait()
    df = pro.balancesheet(ts_code=CODE, period=p, fields=bs_fields)
    if df is None or df.empty:
        print('无数据', p); continue
    df = df.sort_values('end_date')
    r = df.iloc[0].to_dict()
    r['end_date'] = p
    rows.append(r)
out['balance_detail'] = rows
for r in rows:
    ib = sum(x for x in [r.get('st_borr'), r.get('lt_borr'), r.get('bond_payable'),
                         r.get('lease_liab'), r.get('non_cur_liab_due_1y')] if x)
    print(f"{r['end_date']} 有息={ib/1e8:.2f}亿 货币={r.get('money_cap',0)/1e8:.2f}亿 "
          f"总资产={r.get('total_assets',0)/1e8:.2f} 总负债={r.get('total_liab',0)/1e8:.2f}")

# ---- 4. 年末市值 (FCF/EV 需要) ----
mv = {}
for y, d in [('2021', '20211231'), ('2022', '20221231'), ('2023', '20231231'),
             ('2024', '20241231'), ('2025', '20251231')]:
    rate_limit_wait()
    df = pro.daily_basic(ts_code=CODE, trade_date=d, fields='trade_date,close,total_mv,pe_ttm,pb,dv_ttm')
    if df is not None and not df.empty:
        mv[y] = df.iloc[0].to_dict()
        print(y, '年末市值', round(df.iloc[0]['total_mv'] / 1e4, 1), '亿, close', df.iloc[0]['close'])
out['year_end_mv'] = mv

# ---- 5. 现金流量表 5年 (FCF) ----
cf_fields = 'ts_code,end_date,n_cashflow_act,c_pay_acq_const_fiolta,c_pay_dist_dpcp_int_exp'
cf = {}
for p in ['20211231', '20221231', '20231231', '20241231', '20251231', '20260930']:
    rate_limit_wait()
    df = pro.cashflow(ts_code=CODE, period=p, fields=cf_fields)
    if df is not None and not df.empty:
        r = df.sort_values('end_date').iloc[0].to_dict()
        cf[p] = r
        print(p, 'OCF', round(r['n_cashflow_act'] / 1e8, 2), 'CAPEX', round(r['c_pay_acq_const_fiolta'] / 1e8, 2),
              'FCF', round((r['n_cashflow_act'] - r['c_pay_acq_const_fiolta']) / 1e8, 2),
              '分红付现', round((r.get('c_pay_dist_dpcp_int_exp') or 0) / 1e8, 2))
out['cashflow'] = cf

# ---- 6. 利润表多期 (含2025追溯检查) ----
inc_fields = 'ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,n_income_attr_p,n_income,update_flag'
inc = {}
for p in ['20200930', '20201231', '20210930', '20211231', '20240930', '20241231',
          '20250630', '20250930', '20251231', '20260331', '20260630', '20260930']:
    rate_limit_wait()
    df = pro.income(ts_code=CODE, period=p, fields=inc_fields)
    if df is not None and not df.empty:
        inc[p] = df.sort_values('ann_date').to_dict('records')
        for rec in df.sort_values('ann_date').to_dict('records'):
            print(p, 'ann', rec['ann_date'], 'upd', rec.get('update_flag'),
                  'rev', round((rec['total_revenue'] or 0) / 1e8, 2),
                  '归母', round((rec['n_income_attr_p'] or 0) / 1e8, 2))
out['income'] = inc

# ---- 7. fina_indicator 最新多期 ----
rate_limit_wait()
fi = pro.fina_indicator(ts_code=CODE, start_date='20250101', end_date='20261231',
                        fields='ts_code,ann_date,end_date,roe,roe_waa,roe_dt,roa,eps,bps,'
                               'netprofit_margin,grossprofit_margin,debt_to_assets,'
                               'current_ratio,quick_ratio,netprofit_yoy,dt_netprofit_yoy,'
                               'ocf_to_revenue,ocf_to_or')
fi = fi.sort_values('end_date')
out['fina_recent'] = fi.to_dict('records')
print(fi[['end_date', 'roe', 'eps', 'bps', 'netprofit_margin', 'grossprofit_margin',
          'debt_to_assets', 'netprofit_yoy', 'dt_netprofit_yoy']].to_string())

# ---- 8. 分红明细 (近年实施) ----
rate_limit_wait()
div = pro.dividend(ts_code=CODE, fields='ts_code,end_date,ann_date,div_proc,stk_div,'
                                        'cash_div,cash_div_tax,record_date,pay_date,base_share')
div = div.sort_values('end_date')
out['dividend'] = div.to_dict('records')
recent = div[div['end_date'] >= '20200101']
print(recent[['end_date', 'div_proc', 'cash_div', 'cash_div_tax', 'base_share']].to_string())

# ---- 9. 十大股东 ----
rate_limit_wait()
h = pro.top10_holders(ts_code=CODE, period='20260930')
if h is None or h.empty:
    h = pro.top10_holders(ts_code=CODE, period='20260630')
out['top10'] = h.to_dict('records') if h is not None else None
if h is not None and not h.empty:
    print(h[['holder_name', 'hold_ratio', 'end_date']].head(12).to_string())

Path('cache/002128_supplement.json').write_text(
    json.dumps(out, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
print('\n💾 cache/002128_supplement.json')
