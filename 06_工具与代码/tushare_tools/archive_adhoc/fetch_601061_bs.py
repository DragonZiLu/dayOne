#!/usr/bin/env python3
"""中信金属 601061.SH —— 资产负债表关键科目（长期股权投资/交易性金融资产/有息负债）+ 现金流"""
import sys, json
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro, rate_limit_wait

pro = init_pro()
TS = '601061.SH'
OUT = Path('/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache/601061_SH_bs.json')
res = {}
FIELDS = ('ts_code,end_date,total_assets,total_liab,total_hldr_eqy_exc_min_int,'
          'lt_eqt_invest,trad_asset,other_eq_ur_invest,notes_receiv,accounts_receiv,'
          'inventories,total_cur_assets,total_cur_liab,st_borr,lt_borr,bond_payable,'
          'st_fin_payable,money_cap,acct_payable,notes_payable,adv_receipts,minority_int')
bs = {}
for p in ['20221231','20231231','20241231','20251231','20260630','20260930']:
    rate_limit_wait()
    try:
        d = pro.balancesheet(ts_code=TS, period=p, fields=FIELDS)
        if d is not None and not d.empty:
            r = d.sort_values('end_date').iloc[0].to_dict()
            r = {k:(None if v is None or (isinstance(v,float) and v!=v) else (float(v) if hasattr(v,'item') or isinstance(v,(int,float)) else v)) for k,v in r.items()}
            bs[p] = r
            g = lambda k: (r.get(k) or 0)/1e8
            print(f"  {p}: 总资产{g('total_assets'):7.1f} 净资产{g('total_hldr_eqy_exc_min_int'):6.1f} 长期股权投资{g('lt_eqt_invest'):6.1f} 交易性金融资产{g('trad_asset'):5.1f} 其他权益工具{g('other_eq_ur_invest'):5.1f} 有息负债{g('st_borr')+g('lt_borr')+g('bond_payable')+g('st_fin_payable'):6.1f} 现金{g('money_cap'):6.1f} 存货{g('inventories'):6.1f}")
    except Exception as e:
        print(f'  warn {p}: {e}')
res['bs'] = bs

print('\n=== 现金流 ===')
cf = {}
for p in ['20241231','20251231','20260930']:
    rate_limit_wait()
    try:
        d = pro.cashflow(ts_code=TS, period=p, fields='ts_code,end_date,n_cashflow_act,n_cashflow_inv_act,n_cash_flows_fnc_act,c_pay_acq_const_fiolta,depr_fa_coga_dpba,amort_intang_assets')
        if d is not None and not d.empty:
            r = {k:(None if v is None or (isinstance(v,float) and v!=v) else (float(v) if hasattr(v,'item') or isinstance(v,(int,float)) else v)) for k,v in d.iloc[0].to_dict().items()}
            cf[p] = r
            print(f"  {p}: OCF={r.get('n_cashflow_act',0)/1e8:.1f} 投资={r.get('n_cashflow_inv_act',0)/1e8:.1f} 筹资={r.get('n_cash_flows_fnc_act',0)/1e8:.1f} Capex={r.get('c_pay_acq_const_fiolta',0)/1e8:.1f} 折旧摊销={(r.get('depr_fa_coga_dpba') or 0)/1e8:.1f}")
    except Exception as e:
        print(f'  warn {p}: {e}')
res['cf'] = cf

with open(OUT,'w') as f:
    json.dump(res, f, ensure_ascii=False, indent=2, default=str)
print(f'\n💾 saved: {OUT}')
