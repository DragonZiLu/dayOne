#!/usr/bin/env python3
import sys
from pathlib import Path
_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro
pro = init_pro()
ts_code='601919.SH'

FIELDS=('ts_code,ann_date,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,'
        'money_cap,trad_asset,bill_receiv,notes_receiv,accounts_receiv,'
        'st_borr,non_current_liab_due,long_borr,notes_payable,epuipt_lease_liab,'
        'fix_assets,fix_assets_total,goodwill,intan_assets,defer_tax_assets')
for per in ['20201231','20191231']:
    print(f"\n=== {per} ===")
    b=pro.balancesheet(ts_code=ts_code, period=per, fields=FIELDS)
    if b is not None and not b.empty:
        for k,v in b.iloc[0].items():
            print(f"{k}: {v}")

# 股本与市值校验
print("\n=== stock_basic ===")
sb=pro.stock_basic(ts_code=ts_code, fields='ts_code,name,total_share,float_share,total_mv,float_mv,list_date')
print(sb.to_string())
# H股价格近似用港股 01919
try:
    h=pro.hk_basic(ts_code='01919.HK', fields='ts_code,name,total_share,float_share')
    print(h.to_string())
except Exception as e:
    print("hk_basic err", e)
