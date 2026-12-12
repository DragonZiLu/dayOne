#!/usr/bin/env python3
"""北京人力: 季度利润拆解 + 估值历史分位"""
import sys, json
from pathlib import Path
_PROJ = Path("/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools")
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro
import tushare as ts

pro = init_pro()
ts_code = "600861.SH"
cache_dir = _PROJ / "cache"

# 1. 详细利润表: Q1 2024/2025/2026 对比
fields = ('ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,'
          'total_profit,net_profit,n_income_attr_p,sell_exp,admin_exp,fin_exp,'
          'other_income,invest_income,ep_num, credit_impair_loss,oth_gain_loss')
print("=== 季度利润拆解 (Q1) ===")
for p in ['20240331','20250331','20260331']:
    df = pro.income(ts_code=ts_code, period=p, fields=fields)
    if df is not None and not df.empty:
        r = df.iloc[0]
        print(f"\n--- {p} ---")
        for k in ['revenue','oper_cost','operate_profit','total_profit','n_income_attr_p',
                  'sell_exp','admin_exp','fin_exp','other_income','invest_income','credit_impair_loss']:
            print(f"  {k}: {r.get(k)}")
    else:
        print(f"{p} 无数据")

# 2. 估值历史分位 (2023-01 ~ 2026-07)
print("\n=== 估值历史分位 ===")
cal = pro.trade_cal(exchange='SSE', start_date='20230101', end_date='20260717', is_open='1')
dates = cal['cal_date'].tolist()
import numpy as np
pe_list, pb_list, dv_list = [], [], []
# 分批取 daily_basic
step = 300
for i in range(0, len(dates), step):
    chunk = dates[i:i+step]
    df = pro.daily_basic(ts_code=ts_code, trade_date=chunk[0],
                         fields='ts_code,trade_date,pe_ttm,pb,dv_ttm')
    # 用 trade_date list 不行, 改为逐段用 start/end
# 改为按月采样
import pandas as pd
months = pd.period_range('2023-01','2026-07', freq='M').astype(str).str.replace('-','')
for m in months:
    sd = m+'01'; ed = m+'31'
    df = pro.daily_basic(ts_code=ts_code, start_date=sd, end_date=ed,
                         fields='ts_code,trade_date,pe_ttm,pb,dv_ttm')
    if df is not None and not df.empty:
        last = df.sort_values('trade_date').iloc[-1]
        if last['pe_ttm']: pe_list.append(float(last['pe_ttm']))
        if last['pb']: pb_list.append(float(last['pb']))
        if last['dv_ttm']: dv_list.append(float(last['dv_ttm']))

def stats(name, arr):
    a = np.array(arr)
    print(f"\n{name}: n={len(a)}")
    print(f"  min={a.min():.2f} p25={np.percentile(a,25):.2f} median={np.percentile(a,50):.2f} p75={np.percentile(a,75):.2f} max={a.max():.2f}")
    cur = a[-1]
    pct = (a < cur).mean()*100
    print(f"  最新={cur:.2f} 历史分位(越低越便宜)={pct:.1f}%")
    return a

stats("PE(TTM)", pe_list)
stats("PB", pb_list)
stats("股息率%", dv_list)

# 保存
json.dump({
    "pe_list":[float(x) for x in pe_list],
    "pb_list":[float(x) for x in pb_list],
    "dv_list":[float(x) for x in dv_list],
}, open(cache_dir/"600861_val_history.json","w"), indent=2)
print("\n✅ 估值历史已保存")
