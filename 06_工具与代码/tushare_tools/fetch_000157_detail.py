#!/usr/bin/env python3
"""中联重科 000157.SZ 深度调研补充数据：5年估值分位 / 有息负债 / 订单前瞻 / 分红明细 / 单季拆分"""
import sys, json
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro
import pandas as pd

pro = init_pro()
TS = '000157.SZ'
OUT = Path('/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache/000157_detail.json')
res = {}

# ---------- 1. 5年估值分位 ----------
df = pro.daily_basic(ts_code=TS, start_date='20210101', end_date='20261127',
                     fields='ts_code,trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv')
df = df.sort_values('trade_date')
def pct(vals, cur):
    s = sorted(vals); n = len(s)
    return round(100.0 * sum(1 for v in s if v <= cur) / n, 2)
pe = [v for v in df['pe_ttm'] if v and v > 0]
pb = [v for v in df['pb'] if v and v > 0]
dv = [v for v in df['dv_ttm'] if v and v > 0]
last = df.iloc[-1]
res['valuation'] = {
    'trade_date': last['trade_date'], 'close': float(last['close']),
    'pe_ttm': float(last['pe_ttm']), 'pb': float(last['pb']),
    'ps_ttm': float(last['ps_ttm']), 'dv_ttm': float(last['dv_ttm']),
    'total_mv_yi': round(float(last['total_mv']) / 1e4, 2),
    'pe_pct5y': pct(pe, last['pe_ttm']), 'pb_pct5y': pct(pb, last['pb']),
    'dv_pct5y': pct(dv, last['dv_ttm']) if last['dv_ttm'] > 0 else None,
    'pe_mean5y': round(sum(pe) / len(pe), 2), 'pe_med5y': round(pd.Series(pe).median(), 2),
    'pe_min5y': round(min(pe), 2), 'pe_max5y': round(max(pe), 2),
    'pb_mean5y': round(sum(pb) / len(pb), 3), 'pb_med5y': round(pd.Series(pb).median(), 3),
    'pb_min5y': round(min(pb), 3), 'pb_max5y': round(max(pb), 3),
    'n_days': len(df), 'pe_mean3y': round(df[df['trade_date'] >= '20231127']['pe_ttm'].mean(), 2),
    'pb_mean3y': round(df[df['trade_date'] >= '20231127']['pb'].mean(), 3),
}
# 年度末快照
ye = {}
for y in [2021, 2022, 2023, 2024, 2025]:
    m = df[df['trade_date'].str.startswith(str(y) + '12')]
    if len(m):
        r = m.iloc[-1]
        ye[str(y)] = {'date': r['trade_date'], 'close': float(r['close']),
                      'pe': float(r['pe_ttm']), 'pb': float(r['pb']), 'mv_yi': round(float(r['total_mv']) / 1e4, 1)}
res['year_end'] = ye
print('[1] valuation done', json.dumps(res['valuation'], ensure_ascii=False))

# ---------- 2. 资产负债表细项（有息负债/库存/合同负债/应收） ----------
bs_fields = ('ts_code,end_date,short_loan,long_loan,bond_payable,non_current_liab_due_in_1y,'
             'inventories,contract_liab,accounts_receiv,notes_receiv,goodwill,'
             'total_assets,total_liab,money_cap,fixed_assets,cip,total_hldr_eqy_exc_min_int')
bs = pro.balancesheet(ts_code=TS, start_date='20201231', end_date='20260930', fields=bs_fields)
bs['end_date'] = bs['end_date'].astype(str)
bs = bs.drop_duplicates('end_date').sort_values('end_date')
res['balance_detail'] = bs.fillna(0).to_dict('records')
print('[2] balance detail rows', len(bs))

# ---------- 3. 利润表细项（毛利率/费用/减值/投资收益/汇兑） ----------
inc_fields = ('ts_code,end_date,revenue,oper_cost,operate_profit,total_profit,n_income_attr_p,'
              'sell_exp,admin_exp,fin_exp,rd_exp,assets_impair_loss,credit_impair_loss,'
              'invest_income,fair_value_change_inc,other_income,minority_int,income_tax')
inc = pro.income(ts_code=TS, start_date='20201231', end_date='20260930', fields=inc_fields)
inc['end_date'] = inc['end_date'].astype(str)
inc = inc[inc['end_date'].str.endswith(('0331', '0630', '0930', '1231'))]
inc = inc.drop_duplicates('end_date').sort_values('end_date')
res['income_detail'] = inc.fillna(0).to_dict('records')
print('[3] income detail rows', len(inc))

# ---------- 4. 现金流细项 ----------
cf_fields = 'ts_code,end_date,n_cashflow_act,c_pay_acq_const_fiolta,depr_fa_coga_dpba,amort_intang_assets'
cf = pro.cashflow(ts_code=TS, start_date='20201231', end_date='20260930', fields=cf_fields)
cf['end_date'] = cf['end_date'].astype(str)
cf = cf.drop_duplicates('end_date').sort_values('end_date')
res['cashflow_detail'] = cf.fillna(0).to_dict('records')
print('[4] cashflow rows', len(cf))

# ---------- 5. 分红明细 ----------
div = pro.dividend(ts_code=TS, fields='ts_code,end_date,ann_date,div_proc,stk_div,cash_div_tax,base_share,div_rat')
div = div[div['div_proc'] == '实施'].sort_values('end_date')
res['dividend'] = div.fillna(0).to_dict('records')
print('[5] dividend implemented rows', len(div))

# ---------- 6. 十大股东/股东数（可选，跳过） ----------
OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str))
print('saved', OUT)
