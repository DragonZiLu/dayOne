#!/usr/bin/env python3
"""电投能源 002128 指标计算：年度序列/FCF-EV/股息/股价表现"""
import sys, json
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro, rate_limit_wait

pro = init_pro()
C = '002128.SZ'
res = {}

# ---------- 1. 年度数据 ----------
years = [2020, 2021, 2022, 2023, 2024, 2025]
rows = []
for y in years:
    rate_limit_wait()
    inc = pro.income(ts_code=C, period=f'{y}1231',
                     fields='end_date,total_revenue,operate_profit,total_profit,n_income_attr_p')
    rate_limit_wait()
    cf = pro.cashflow(ts_code=C, period=f'{y}1231',
                      fields='end_date,n_cashflow_act,c_pay_acq_const_fiolta,c_pay_dist_dpcp_int_exp')
    rate_limit_wait()
    bs = pro.balancesheet(ts_code=C, period=f'{y}1231',
                          fields='end_date,st_borr,lt_borr,bond_payable,lease_liab,non_cur_liab_due_1y,'
                                 'money_cap,total_assets,total_liab,total_hldr_eqy_inc_min_int,'
                                 'total_cur_assets,total_cur_liab')
    rate_limit_wait()
    db = pro.daily_basic(ts_code=C, trade_date=f'{y}1231', fields='trade_date,close,total_mv,pe_ttm,pb,dv_ttm')
    if db is None or db.empty:
        rate_limit_wait()
        db = pro.daily_basic(ts_code=C, trade_date=f'{y}1230', fields='trade_date,close,total_mv,pe_ttm,pb,dv_ttm')
    rate_limit_wait()
    fi = pro.fina_indicator(ts_code=C, period=f'{y}1231',
                           fields='end_date,roe,roe_waa,eps,bps,netprofit_margin,grossprofit_margin,'
                                  'debt_to_assets,profit_dedt,netprofit_yoy')
    r = {'year': y}
    if inc is not None and not inc.empty:
        i = inc.iloc[0]
        r.update(rev=i['total_revenue'] / 1e8, np=i['n_income_attr_p'] / 1e8)
    if cf is not None and not cf.empty:
        c = cf.iloc[0]
        r.update(ocf=c['n_cashflow_act'] / 1e8, capex=c['c_pay_acq_const_fiolta'] / 1e8,
                 fcf=(c['n_cashflow_act'] - c['c_pay_acq_const_fiolta']) / 1e8,
                 divpaid=(c['c_pay_dist_dpcp_int_exp'] or 0) / 1e8)
    if bs is not None and not bs.empty:
        b = bs.iloc[0]
        ib = sum(x for x in [b['st_borr'], b['lt_borr'], b['bond_payable'], b['lease_liab'],
                             b['non_cur_liab_due_1y']] if x)
        r.update(ib=ib / 1e8, cash=b['money_cap'] / 1e8, ta=b['total_assets'] / 1e8,
                 tl=b['total_liab'] / 1e8, eq=b['total_hldr_eqy_inc_min_int'] / 1e8,
                 ca=b['total_cur_assets'] / 1e8, cl=b['total_cur_liab'] / 1e8)
    if db is not None and not db.empty:
        d = db.iloc[0]
        r.update(mv=d['total_mv'] / 1e4, pe=d['pe_ttm'], pb=d['pb'], dv=d['dv_ttm'], close=d['close'])
    if fi is not None and not fi.empty:
        f = fi.iloc[0]
        r.update(roe=f['roe'], roe_waa=f['roe_waa'], eps=f['eps'], bps=f['bps'],
                 npm=f['netprofit_margin'], gpm=f['grossprofit_margin'],
                 dedt=(f['profit_dedt'] / 1e8 if f['profit_dedt'] == f['profit_dedt'] else None))
    if 'fcf' in r and 'mv' in r and 'ib' in r:
        r['ev'] = r['mv'] + r['ib'] - r['cash']
        r['fcf_ev'] = r['fcf'] / r['ev'] * 100
    rows.append(r)
df = pd.DataFrame(rows)
res['annual'] = df.to_dict('records')
pd.set_option('display.width', 250)
print(df[['year', 'rev', 'np', 'dedt', 'ocf', 'capex', 'fcf', 'mv', 'ib', 'cash', 'ev', 'fcf_ev',
          'roe', 'debt' if 'debt' in df else 'year']].round(2).to_string())

# ---------- 2. TTM ----------
# 2025 9M & 2026 9M
rate_limit_wait()
q25 = pro.cashflow(ts_code=C, period='20250930', fields='end_date,n_cashflow_act,c_pay_acq_const_fiolta')
rate_limit_wait()
q26 = pro.cashflow(ts_code=C, period='20260930', fields='end_date,n_cashflow_act,c_pay_acq_const_fiolta')
fcf25_9m = (q25.iloc[0]['n_cashflow_act'] - q25.iloc[0]['c_pay_acq_const_fiolta']) / 1e8
fcf26_9m = (q26.iloc[0]['n_cashflow_act'] - q26.iloc[0]['c_pay_acq_const_fiolta']) / 1e8
fcf25_fy = df[df.year == 2025].iloc[0]['fcf']
fcf_ttm = fcf25_fy - fcf25_9m + fcf26_9m
res['fcf_ttm'] = {'fcf25_fy': round(fcf25_fy, 2), 'fcf25_9m': round(fcf25_9m, 2),
                  'fcf26_9m': round(fcf26_9m, 2), 'fcf_ttm': round(fcf_ttm, 2)}
print('\nTTM FCF:', res['fcf_ttm'])

# ---------- 3. 当前估值与股价 ----------
rate_limit_wait()
q = pro.daily_basic(ts_code=C, trade_date='20261030',
                    fields='trade_date,close,pe_ttm,pb,dv_ttm,total_mv,total_share')
qq = q.iloc[0].to_dict()
qq['total_mv'] = qq['total_mv'] / 1e4
res['quote'] = qq

rate_limit_wait()
bs26 = pro.balancesheet(ts_code=C, period='20260930',
                        fields='end_date,st_borr,lt_borr,bond_payable,lease_liab,non_cur_liab_due_1y,'
                               'money_cap,total_assets,total_liab,total_hldr_eqy_inc_min_int,'
                               'total_cur_assets,total_cur_liab')
b = bs26.iloc[0]
ib_now = sum(x for x in [b['st_borr'], b['lt_borr'], b['bond_payable'], b['lease_liab'],
                         b['non_cur_liab_due_1y']] if x) / 1e8
ev_now = qq['total_mv'] + ib_now - b['money_cap'] / 1e8
res['now'] = {'ib': round(ib_now, 2), 'cash': round(b['money_cap'] / 1e8, 2),
              'ev': round(ev_now, 2), 'fcf_ev_ttm': round(fcf_ttm / ev_now * 100, 2),
              'debt_ratio': round(b['total_liab'] / b['total_assets'] * 100, 2),
              'net_debt': round(ib_now - b['money_cap'] / 1e8, 2),
              'cur_ratio': round(b['total_cur_assets'] / b['total_cur_liab'], 2)}
print('当前位置:', res['now'])

# ---------- 4. 股价表现 ----------
rate_limit_wait()
px = pro.daily(ts_code=C, start_date='20210101', end_date='20261031',
               fields='trade_date,close,pct_chg')
px = px.sort_values('trade_date')
px['dt'] = pd.to_datetime(px['trade_date'])
last = px.iloc[-1]
y1 = px[px.dt >= '20251031']
y52 = px[px.dt >= '20251030']
res['perf'] = {
    'last_date': last['trade_date'], 'last_close': last['close'],
    'ytd': round((last['close'] / px[px.dt <= '20251231'].iloc[-1]['close'] - 1) * 100, 2),
    'y1': round((last['close'] / y1.iloc[0]['close'] - 1) * 100, 2),
    'hi52': round(y52['close'].max(), 2), 'lo52': round(y52['close'].min(), 2),
    'y3': round((last['close'] / px[px.dt <= '20231231'].iloc[-1]['close'] - 1) * 100, 2),
    'since2021': round((last['close'] / px.iloc[0]['close'] - 1) * 100, 2),
    'drawdown_from_52w_high': round((last['close'] / y52['close'].max() - 1) * 100, 2),
}
print('股价表现:', res['perf'])

# ---------- 5. 分红 ----------
rate_limit_wait()
div = pro.dividend(ts_code=C, fields='end_date,div_proc,cash_div,cash_div_tax,base_share')
div = div[div['div_proc'] == '实施']
agg = div.groupby('end_date').apply(
    lambda g: pd.Series({'cash_div': g['cash_div'].sum(),
                         'base': g['base_share'].iloc[0] if g['base_share'].notna().any() else None}))
agg = agg[agg.index >= '20190101'].sort_index()
agg['total'] = agg['cash_div'] * agg['base'] / 1e4  # 万元
res['dividend'] = agg.reset_index().to_dict('records')
print('\n分红(实施):')
print(agg.round(4).to_string())

Path('cache/002128_calc.json').write_text(json.dumps(res, ensure_ascii=False, indent=2, default=str),
                                          encoding='utf-8')
print('\n💾 cache/002128_calc.json')
