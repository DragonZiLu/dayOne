#!/usr/bin/env python3
import sys, json
from pathlib import Path
_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
print("START", flush=True)
from tushare_helper import init_pro
print("imported", flush=True)
pro = init_pro()
print("pro ready", flush=True)

ts_code = '601919.SH'
try:
    print("=== 历史 PB (2011-2020) ===", flush=True)
    df = pro.daily_basic(ts_code=ts_code, start_date='20110101', end_date='20201231',
                         fields='ts_code,trade_date,close,pb,total_mv')
    print("got daily_basic rows:", len(df), flush=True)
    df['pb'] = df['pb'].astype(float)
    df['trade_date'] = df['trade_date'].astype(str)
    df['year'] = df['trade_date'].str[:4]
    yr = df.groupby('year')['pb'].agg(['min','mean','max']).round(3)
    print(yr.to_string(), flush=True)
    all_pb = df['pb']
    print(f"2011-2020 PB: min={all_pb.min():.3f} max={all_pb.max():.3f} median={all_pb.median():.3f}", flush=True)
    d2020 = df[df['year']=='2020']
    print(f"2020 PB min={d2020['pb'].min():.3f}@{d2020.loc[d2020['pb'].idxmin(),'trade_date']} "
          f"max={d2020['pb'].max():.3f} year-end={d2020.iloc[-1]['pb']:.3f}", flush=True)
    bottom_pb = d2020['pb'].min()
    print(f"2020底部PB={bottom_pb:.3f} 分位={(all_pb<=bottom_pb).mean()*100:.1f}%", flush=True)
    ye_pb = d2020.iloc[-1]['pb']
    print(f"2020年末PB={ye_pb:.3f} 分位={(all_pb<=ye_pb).mean()*100:.1f}%", flush=True)
    print(f"2020 close min={d2020['close'].min()} max={d2020['close'].max()} ye={d2020.iloc[-1]['close']}", flush=True)
    print(f"2020 mv(万) min={d2020['total_mv'].min()/1e4:.0f} ye={d2020.iloc[-1]['total_mv']/1e4:.0f}", flush=True)
except Exception as e:
    import traceback; traceback.print_exc()

try:
    BAL_FIELDS = ('ts_code,ann_date,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,'
                 'money_cap,trad_asset,st_borr,non_current_liab_due,long_borr,'
                 'fix_assets,const_materials,fix_assets_total,goodwill,intan_assets')
    print("\n=== 2020 balancesheet ===", flush=True)
    b = pro.balancesheet(ts_code=ts_code, period='20201231', fields=BAL_FIELDS)
    print(b.to_string(), flush=True)
    print("\n=== 2019 balancesheet ===", flush=True)
    b19 = pro.balancesheet(ts_code=ts_code, period='20191231', fields=BAL_FIELDS)
    print(b19.to_string(), flush=True)
    print("\n=== fina_indicator 2020 ===", flush=True)
    fina = pro.fina_indicator(ts_code=ts_code, period='20201231', fields='ts_code,end_date,bps,eps,roe,roe_dt')
    print(fina.to_string(), flush=True)
except Exception as e:
    import traceback; traceback.print_exc()
print("END", flush=True)
