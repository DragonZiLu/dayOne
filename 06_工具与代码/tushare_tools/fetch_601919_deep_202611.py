#!/usr/bin/env python3
"""中远海控(601919.SH) 2026-11 深度调研专用取数：有息负债/现金流/估值序列/分红。

输出 cache/601919_deep_202611.json
"""
import sys
import json
from pathlib import Path

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))

from tushare_helper import init_pro, rate_limit_wait

pro = init_pro()
TS = '601919.SH'

BAL_FIELDS = ('ts_code,ann_date,end_date,total_assets,total_liab,total_hldr_eqy_exc_min_int,'
              'total_hldr_eqy_inc_min_int,money_cap,trad_asset,accounts_receiv,inventories,'
              'st_borr,lt_borr,bond_payable,non_current_liab_due,lease_liab,'
              'fix_assets,cip,goodwill,intan_assets,total_cur_assets,total_cur_liab')
CF_FIELDS = 'ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta,free_cashflow,n_cashflow_inv_act,n_cashflow_fin_act'
INC_FIELDS = ('ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,'
              'n_income,n_income_attr_p,fin_exp')
FINA_FIELDS = ('ts_code,ann_date,end_date,roe,roe_dt,roa,eps,bps,netprofit_yoy,profit_dedt,'
               'netprofit_margin,grossprofit_margin,debt_to_assets,current_ratio,quick_ratio,'
               'ocf_to_revenue,ocf_to_profit')

PERIODS = ['20201231', '20211231', '20221231', '20231231', '20241231', '20251231', '20260930']
out = {'ts_code': TS, 'bal': {}, 'cf': {}, 'inc': {}, 'fina': {}}


def _one(df, per):
    if df is None or df.empty:
        return None
    d = df.copy()
    d['ed'] = d['end_date'].astype(str).str.replace('-', '', regex=False).str[:8]
    r = d[d['ed'] == per]
    if r.empty:
        return None
    r = r.sort_values('ann_date', ascending=False)
    return {k: (None if v is None else (v.item() if hasattr(v, 'item') else v)) for k, v in r.iloc[0].items()}


for per in PERIODS:
    rate_limit_wait()
    try:
        out['bal'][per] = _one(pro.balancesheet(ts_code=TS, period=per, fields=BAL_FIELDS), per)
    except Exception as e:
        print(f'bal {per} err {e}')
    rate_limit_wait()
    try:
        out['cf'][per] = _one(pro.cashflow(ts_code=TS, period=per, fields=CF_FIELDS), per)
    except Exception as e:
        print(f'cf {per} err {e}')
    rate_limit_wait()
    try:
        out['inc'][per] = _one(pro.income(ts_code=TS, period=per, fields=INC_FIELDS), per)
    except Exception as e:
        print(f'inc {per} err {e}')
    rate_limit_wait()
    try:
        df = pro.fina_indicator(ts_code=TS, period=per, fields=FINA_FIELDS)
        out['fina'][per] = _one(df, per)
    except Exception as e:
        print(f'fina {per} err {e}')

# --- 最新行情 ---
rate_limit_wait()
db = pro.daily_basic(ts_code=TS, start_date='20261101', end_date='20261116',
                     fields='ts_code,trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,circ_mv,total_share,turnover_rate')
out['daily_recent'] = db.sort_values('trade_date').to_dict('records') if db is not None and not db.empty else []

# --- 年末估值序列 2020-2025 ---
out['year_end_val'] = {}
for y in range(2020, 2026):
    rate_limit_wait()
    d = pro.daily_basic(ts_code=TS, start_date=f'{y}1201', end_date=f'{y}1231',
                        fields='ts_code,trade_date,close,pe_ttm,pb,dv_ttm,total_mv,total_share')
    if d is not None and not d.empty:
        d = d.sort_values('trade_date')
        out['year_end_val'][str(y)] = d.iloc[-1].to_dict()

# --- 长序列估值（PB/PE 分位）---
rate_limit_wait()
hist = pro.daily_basic(ts_code=TS, start_date='20100101', end_date='20261116',
                       fields='ts_code,trade_date,close,pe_ttm,pb,dv_ttm,total_mv,total_share')
out['hist_rows'] = len(hist) if hist is not None else 0
if hist is not None and not hist.empty:
    hist = hist.sort_values('trade_date')
    out['hist_first'] = hist.iloc[0].to_dict()
    out['hist_last'] = hist.iloc[-1].to_dict()
    for col in ['pb', 'pe_ttm', 'close', 'total_mv']:
        s = hist[col].dropna()
        if len(s):
            out[f'hist_{col}_stats'] = {
                'n': int(len(s)), 'min': float(s.min()), 'max': float(s.max()),
                'median': float(s.median()), 'mean': float(s.mean()),
                'p10': float(s.quantile(0.10)), 'p20': float(s.quantile(0.20)),
                'p80': float(s.quantile(0.80)), 'p90': float(s.quantile(0.90)),
                'latest': float(s.iloc[-1]),
                'pct_rank_latest': float((s <= s.iloc[-1]).mean() * 100),
            }
    # 逐年 PB 区间
    hist['year'] = hist['trade_date'].astype(str).str[:4]
    out['pb_by_year'] = {y: {'min': float(g['pb'].min()), 'max': float(g['pb'].max()),
                             'median': float(g['pb'].median()), 'last': float(g['pb'].dropna().iloc[-1]) if g['pb'].notna().any() else None}
                         for y, g in hist.groupby('year') if g['pb'].notna().any()}

# --- 分红明细 ---
rate_limit_wait()
div = pro.dividend(ts_code=TS, fields='ts_code,end_date,ann_date,div_proc,stk_div,cash_div,cash_div_tax,'
                                      'record_date,ex_date,pay_date,div_paydate,base_share,total_div')
out['dividend'] = div.sort_values('end_date').to_dict('records') if div is not None and not div.empty else []

# --- 股本变动（回购注销跟踪）---
rate_limit_wait()
try:
    ds = pro.daily_basic(ts_code=TS, start_date='20240101', end_date='20261116',
                         fields='ts_code,trade_date,total_share,total_mv')
    ds = ds.sort_values('trade_date')
    out['share_first_2024'] = ds.iloc[0].to_dict() if not ds.empty else None
    out['share_last'] = ds.iloc[-1].to_dict() if not ds.empty else None
except Exception as e:
    print('share err', e)

p = _PROJ / 'cache' / '601919_deep_202611.json'
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(json.dumps(out, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
print(f'\n💾 saved {p}')


def yi(v):
    try:
        return round(float(v) / 1e8, 2)
    except (TypeError, ValueError):
        return None


print('\n=== 资产负债表明细（亿元）===')
for per in PERIODS:
    b = out['bal'].get(per) or {}
    print(per, '资产', yi(b.get('total_assets')), '负债', yi(b.get('total_liab')),
          '归母权益', yi(b.get('total_hldr_eqy_exc_min_int')),
          '现金', yi(b.get('money_cap')), '短借', yi(b.get('st_borr')),
          '长借', yi(b.get('lt_borr')), '债券', yi(b.get('bond_payable')),
          '一年内到期', yi(b.get('non_current_liab_due')))

print('\n=== 现金流（亿元）===')
for per in PERIODS:
    c = out['cf'].get(per) or {}
    print(per, 'OCF', yi(c.get('n_cashflow_act')), 'CAPEX', yi(c.get('c_pay_acq_const_fiolta')),
          'FCF(tushare)', yi(c.get('free_cashflow')))

print('\n=== 利润表（亿元）===')
for per in PERIODS:
    i = out['inc'].get(per) or {}
    print(per, '营收', yi(i.get('revenue')), '归母', yi(i.get('n_income_attr_p')), '营业成本', yi(i.get('oper_cost')))

print('\n=== 财务指标 ===')
for per in PERIODS:
    f = out['fina'].get(per) or {}
    print(per, 'ROE', f.get('roe'), '扣非ROE', f.get('roe_dt'), 'EPS', f.get('eps'), 'BPS', f.get('bps'),
          '扣非净利(亿)', yi(f.get('profit_dedt')), '净利率', f.get('netprofit_margin'),
          '毛利率', f.get('grossprofit_margin'), '负债率', f.get('debt_to_assets'),
          'OCF/营收', f.get('ocf_to_revenue'))

print('\n=== 估值统计 ===')
for k, v in out.items():
    if k.startswith('hist_') and k.endswith('stats'):
        print(k, v)
print('年末估值:', json.dumps(out['year_end_val'], ensure_ascii=False, default=str)[:1200])
print('近期行情:', json.dumps(out['daily_recent'][-3:], ensure_ascii=False, default=str))
print('股本:', out.get('share_first_2024'), out.get('share_last'))
