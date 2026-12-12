#!/usr/bin/env python3
"""华能国际(600011.SH) 最新数据更新脚本 —— 2026-07-19 时点"""
import sys, json
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro
import tushare as ts
from config import tushare_cfg

pro = init_pro()
ts_code = "600011.SH"

# 1) 最新估值水位（今年以来的 daily_basic）
df = pro.daily_basic(ts_code=ts_code, start_date='20260601', end_date='20260719',
                     fields='ts_code,trade_date,close,pe_ttm,pb,dv_ttm,total_mv,circ_mv')
df = df.sort_values('trade_date')
print("=== LATEST daily_basic (last 5) ===")
print(df.tail(5).to_string(index=False))
latest = df.iloc[-1]
print("\nLATEST_DICT:", json.dumps(latest.to_dict(), ensure_ascii=False))

# 2) 近期日线走势（收盘）
d = pro.daily(ts_code=ts_code, start_date='20260601', end_date='20260719',
              fields='trade_date,close,open,high,low,vol')
d = d.sort_values('trade_date')
print("\n=== RECENT daily (last 15) ===")
print(d.tail(15).to_string(index=False))

# 3) H股 00902.HK 最新估值
try:
    h = pro.hk_daily_basic(ts_code='00902.HK', start_date='20260601', end_date='20260719',
                           fields='trade_date,close,pe_ttm,turnover_rate,total_mv')
    h = h.sort_values('trade_date')
    print("\n=== HK 00902 daily_basic (last 3) ===")
    print(h.tail(3).to_string(index=False))
except Exception as e:
    print("HK err:", e)

# 4) 2026Q1 季报关键数据回溯校验（income/cashflow）
print("\n=== 2026Q1 quarterly (end_date 20260331) ===")
inc = pro.income(ts_code=ts_code, period='20260331',
                 fields='ts_code,end_date,revenue,operate_profit,n_income_attr_p')
print(inc.to_string(index=False) if inc is not None and not inc.empty else "NO Q1 data")
cf = pro.cashflow(ts_code=ts_code, period='20260331',
                  fields='ts_code,end_date,n_cashflow_act,c_pay_acq_const_fiolta')
print("CASHFLOW:")
print(cf.to_string(index=False) if cf is not None and not cf.empty else "NO Q1 cf")

# 5) 最新分红（2025年度）
print("\n=== Dividend 2025 ===")
dv = pro.dividend(ts_code=ts_code, start_date='20250101',
                  fields='ts_code,end_date,div_proc,stk_bo_rate,net_profit,div_paydate')
print(dv.to_string(index=False) if dv is not None and not dv.empty else "NO div")
