#!/usr/bin/env python3
"""获取分众传媒(002027.SZ)研究数据：年报2020-2025 + 2026Q1季报 + 估值 + 分红"""
import sys, json
from pathlib import Path
_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from config import tushare_cfg
from tushare_helper import init_pro, get_stock_basic_info, get_dividend_data

def yi(v):
    """元转亿，空值处理"""
    try:
        return round(float(v) / 1e8, 2)
    except (TypeError, ValueError):
        return 'N/A'

def get_all_periods(pro, ts_code):
    sd, ed = '20190101', '20261231'
    inc = pro.income(ts_code=ts_code, start_date=sd, end_date=ed,
        fields='ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,net_profit,n_income_attr_p,sell_exp,admin_exp,fin_exp')
    cf = pro.cashflow(ts_code=ts_code, start_date=sd, end_date=ed,
        fields='ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta')
    bal = pro.balancesheet(ts_code=ts_code, start_date=sd, end_date=ed,
        fields='ts_code,ann_date,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,money_cap,accounts_receiv,debt_to_assets')
    return inc, cf, bal

def pick(df, end_date):
    if df is None or df.empty:
        return None
    d = df.copy()
    d['ed'] = d['end_date'].astype(str).str.replace('-', '', regex=False).str[:8]
    row = d[d['ed'] == end_date].sort_values('ann_date', ascending=False)
    return row.iloc[0].to_dict() if not row.empty else None

pro = init_pro()
ts_code = '002027.SZ'
basic = get_stock_basic_info(pro, ts_code)
print('=== BASIC INFO ===')
for k in ['name','industry','pe_ttm','pb','ps_ttm','dv_ttm','total_mv','circ_mv','trade_date']:
    print(f'  {k}: {basic.get(k)}')

inc_all, cf_all, bal_all = get_all_periods(pro, ts_code)
print(f'\n[raw] income rows={len(inc_all)} cashflow rows={len(cf_all)} balance rows={len(bal_all)}')
if inc_all is not None and not inc_all.empty:
    print('  income end_dates:', sorted(inc_all['end_date'].astype(str).str.replace('-','',regex=False).str[:8].tolist()))

data = {'ts_code': ts_code, 'basic_info': basic, 'annual': {}, 'quarterly': {}, 'dividend_data': None}

print('\n=== ANNUAL (2020-2025) ===')
print(f'{"year":<6}{"revenue":>10}{"oper_profit":>12}{"ni_attr":>10}{"OCF":>10}{"CAPEX":>10}')
for y in range(2020, 2026):
    ed = f'{y}1231'
    inc = pick(inc_all, ed)
    cf = pick(cf_all, ed)
    bal = pick(bal_all, ed)
    d = {'income': inc, 'cashflow': cf, 'balance': bal}
    data['annual'][y] = d
    print(f'{y:<6}{yi(inc.get("revenue") if inc else None):>10}{yi(inc.get("operate_profit") if inc else None):>12}{yi(inc.get("n_income_attr_p") if inc else None):>10}{yi(cf.get("n_cashflow_act") if cf else None):>10}{yi(cf.get("c_pay_acq_const_fiolta") if cf else None):>10}')
    print(f'     total_assets={yi(bal.get("total_assets") if bal else None)}  liab={yi(bal.get("total_liab") if bal else None)}  eqy={yi(bal.get("total_hldr_eqy_inc_min_int") if bal else None)}  money_cap={yi(bal.get("money_cap") if bal else None)}  ar={yi(bal.get("accounts_receiv") if bal else None)}  debt_ratio={bal.get("debt_to_assets") if bal else None}')

print('\n=== 2026 Q1 ===')
ed = '20260331'
inc = pick(inc_all, ed)
cf = pick(cf_all, ed)
bal = pick(bal_all, ed)
data['quarterly']['2026Q1'] = {'income': inc, 'cashflow': cf, 'balance': bal}
print(f'  revenue={yi(inc.get("revenue") if inc else None)}  operate_profit={yi(inc.get("operate_profit") if inc else None)}  ni_attr={yi(inc.get("n_income_attr_p") if inc else None)}')
print(f'  OCF={yi(cf.get("n_cashflow_act") if cf else None)}  CAPEX={yi(cf.get("c_pay_acq_const_fiolta") if cf else None)}')
print(f'  total_assets={yi(bal.get("total_assets") if bal else None)}  liab={yi(bal.get("total_liab") if bal else None)}  eqy={yi(bal.get("total_hldr_eqy_inc_min_int") if bal else None)}  money_cap={yi(bal.get("money_cap") if bal else None)}  ar={yi(bal.get("accounts_receiv") if bal else None)}')

print('\n=== DIVIDEND (2020-2026) ===')
div = get_dividend_data(pro, ts_code, start_year=2020)
if div is not None and not div.empty:
    data['dividend_data'] = div.to_dict('records')
    print(div.to_string())
else:
    print('  无分红数据')

cache_dir = _PROJ / 'cache'
cache_dir.mkdir(parents=True, exist_ok=True)
cache_file = cache_dir / f'{ts_code}_research_data.json'
with open(cache_file, 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=2, default=str)
print(f'\nSAVED -> {cache_file}')
