#!/usr/bin/env python3
"""云南白药(000538.SZ)补充取数：季报明细 / 估值历史分位 / 分红明细 / 季度指标。"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro, rate_limit_wait
import pandas as pd

pro = init_pro()
TS = '000538.SZ'
OUT = Path(__file__).parent / 'output' / '000538'
OUT.mkdir(parents=True, exist_ok=True)

# 1) 季度利润/现金流/资产负债（近3年单季）
INC = 'ts_code,ann_date,end_date,total_revenue,oper_cost,operate_profit,n_income_attr_p,sell_exp,admin_exp,fin_exp,rd_exp'
CF = 'ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta'
BAL = 'ts_code,ann_date,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,money_cap,accounts_receiv,accounts_payable,inventories,total_cur_assets,total_cur_liab'
for name, f in [('inc', INC), ('cf', CF), ('bal', BAL)]:
    rate_limit_wait()
    df = pro.query({'inc': 'income', 'cf': 'cashflow', 'bal': 'balancesheet'}[name],
                   ts_code=TS, start_date='20230101', end_date='20261231', fields=f)
    df = df.drop_duplicates(subset=['end_date'], keep='first').sort_values('end_date')
    df.to_csv(OUT / f'{name}.csv', index=False)
    print(f'{name}: {len(df)} 期, {df.end_date.min()} ~ {df.end_date.max()}')

# 2) 季度财务指标
rate_limit_wait()
fi = pro.fina_indicator(ts_code=TS, start_date='20240101', end_date='20261231',
    fields='ts_code,ann_date,end_date,roe,roe_dt,roa,eps,bps,netprofit_yoy,dt_netprofit_yoy,netprofit_margin,grossprofit_margin,debt_to_assets,current_ratio,ocf_to_revenue,ocf_to_or')
fi = fi.drop_duplicates(subset=['end_date'], keep='first').sort_values('end_date')
fi.to_csv(OUT / 'fina_q.csv', index=False)
print('\n=== 季度指标 ===')
print(fi[['end_date','roe','roe_dt','eps','netprofit_yoy','dt_netprofit_yoy','netprofit_margin','grossprofit_margin','debt_to_assets']].to_string(index=False))

# 3) 估值历史（近11年 daily_basic 月末采样 + 全样本统计）
rate_limit_wait()
db = pro.daily_basic(ts_code=TS, start_date='20150101', end_date='20261231',
                     fields='trade_date,close,pe_ttm,pb,dv_ttm,total_mv,total_share,ps_ttm')
db['trade_date'] = pd.to_datetime(db['trade_date'])
db = db.sort_values('trade_date')
db.to_csv(OUT / 'daily_basic.csv', index=False)
print(f'\ndaily_basic: {len(db)} 行, {db.trade_date.min().date()} ~ {db.trade_date.max().date()}')
last = db.iloc[-1]
print(f'最新 {last.trade_date.date()}: close={last.close} pe_ttm={last.pe_ttm} pb={last.pb} dv={last.dv_ttm} mv={last.total_mv/1e4:.0f}亿 share={last.total_share}')


def pct(s, v, label):
    s = s.dropna()
    if len(s) == 0:
        return
    p = (s < v).sum() / len(s) * 100
    print(f'  {label} 当前 {v:.2f} | 分位 {p:.1f}% | 中位 {s.median():.2f} | min {s.min():.2f} | max {s.max():.2f} | 样本 {len(s)}')


print('\n=== 估值分位 ===')
for y in [2016, 2019, 2021]:
    sub = db[db.trade_date >= f'{y}-01-01']
    print(f'-- 自 {y} 起 --')
    pct(sub.pe_ttm, last.pe_ttm, 'PE_TTM')
    pct(sub.pb, last.pb, 'PB')
    pct(sub.dv_ttm, last.dv_ttm, '股息率')
    pct(sub.ps_ttm, last.ps_ttm, 'PS_TTM')

# 4) 年均估值（PE/PB 年度均值）
db['year'] = db.trade_date.dt.year
ann = db.groupby('year').agg(pe=('pe_ttm', 'mean'), pb=('pb', 'mean'), dv=('dv_ttm', 'mean'),
                             close=('close', 'mean'), mv=('total_mv', 'mean')).round(2)
print('\n=== 年度均值估值 ===')
print(ann.to_string())
ann.to_csv(OUT / 'annual_val.csv')

# 5) 分红明细（按会计年度汇总，实施口径）
rate_limit_wait()
div = pro.dividend(ts_code=TS, fields='ts_code,ann_date,end_date,div_proc,stk_div,cash_div,cash_div_tax,record_date,pay_date')
if div is not None and not div.empty:
    div = div[div.div_proc == '实施'].copy()
    div['year'] = div['end_date'].astype(str).str[:4]
    g = div.groupby('year').agg(cash_div=('cash_div', 'sum'), cash_div_tax=('cash_div_tax', 'sum'),
                                stk_div=('stk_div', 'sum'), n=('cash_div', 'size')).reset_index()
    g = g[g.year.astype(int) >= 2018]
    g.to_csv(OUT / 'div_by_year.csv', index=False)
    print('\n=== 分红（实施口径，按会计年度汇总）===')
    print(g.to_string(index=False))
print(f'\n保存目录: {OUT}')
