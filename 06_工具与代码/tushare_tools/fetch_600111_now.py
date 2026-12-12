#!/usr/bin/env python3
import sys
from pathlib import Path
_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro
print("START", flush=True)
pro = init_pro()
ts_code='600111.SH'

print("=== 历史 PB (2016-2026) ===", flush=True)
df = pro.daily_basic(ts_code=ts_code, start_date='20160101', end_date='20260722',
                     fields='ts_code,trade_date,close,pb,total_mv')
df['pb']=df['pb'].astype(float); df['trade_date']=df['trade_date'].astype(str); df['year']=df['trade_date'].str[:4]
yr=df.groupby('year')['pb'].agg(['min','mean','max']).round(3)
print(yr.to_string(), flush=True)
all_pb=df['pb']
print(f"2016-2026 PB min={all_pb.min():.3f} max={all_pb.max():.3f} median={all_pb.median():.3f}", flush=True)
last=df.iloc[-1]
print(f"最新 {last['trade_date']}: close={last['close']} PB={last['pb']:.3f} 市值(亿)={last['total_mv']/1e4:.0f}", flush=True)
print(f"当前PB={last['pb']:.3f} 全样本分位={(all_pb<=last['pb']).mean()*100:.1f}%", flush=True)
# 近1年最低PB
d1=df[df['year']=='2025']; d2=df[df['year']=='2026']
print(f"2025 PB min={d1['pb'].min():.3f} 2026 YTD min={d2['pb'].min():.3f}", flush=True)

print("\n=== 最新资产负债表 2025-12-31 ===", flush=True)
FIELDS=('ts_code,ann_date,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,'
        'money_cap,trad_asset,st_borr,non_cur_liab_due_1y,lt_borr,bond_payable,'
        'notes_payable,acct_payable,fix_assets,fix_assets_total,goodwill,intan_assets,'
        'defer_tax_assets')
b=pro.balancesheet(ts_code=ts_code, period='20251231', fields=FIELDS)
print(b.to_string(), flush=True)

print("\n=== 2026Q1 资产负债表 ===", flush=True)
b1=pro.balancesheet(ts_code=ts_code, period='20260331', fields=FIELDS)
print(b1.to_string(), flush=True)

print("\n=== OCF 趋势 ===", flush=True)
for per in ['20211231','20221231','20231231','20241231','20251231','20260331']:
    cf=pro.cashflow(ts_code=ts_code, period=per, fields='ts_code,end_date,n_cashflow_act,c_pay_acq_const_fiolta')
    if cf is not None and not cf.empty:
        r=cf.iloc[0]
        ocf=float(r['n_cashflow_act'])/1e8; cx=float(r['c_pay_acq_const_fiolta'] or 0)/1e8
        print(f"{per}: OCF={ocf:.1f}亿 CapEx={cx:.1f}亿", flush=True)
print("END", flush=True)
