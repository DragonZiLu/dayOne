#!/usr/bin/env python3
"""北京人力(600861.SH) 财务数据获取 — 深度调研"""
import sys, os, json
from pathlib import Path
from datetime import datetime, timedelta

_PROJ = Path("/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools")
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro, get_stock_basic_info
import tushare as ts

pro = init_pro()
ts_code = "600861.SH"
cache_dir = _PROJ / "cache"
cache_dir.mkdir(parents=True, exist_ok=True)

out = {}

# 1. 基本信息 + 当前估值
print("=== 基本信息 ===")
basic = get_stock_basic_info(pro, ts_code)
print(basic)
out["basic"] = basic

# 2. 年度财务数据 (2021-2025) + 最新季报
annual_periods = ['20211231', '20221231', '20231231', '20241231', '20251231']
quarter_periods = ['20250331', '20260331']

def get_period(end_point):
    """拉取指定报告期的利润表/现金流/资产负债表/财务指标"""
    income = pro.income(ts_code=ts_code, period=end_point,
                        fields='ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,net_profit,n_income_attr_p,sell_exp,admin_exp,fin_exp')
    cash = pro.cashflow(ts_code=ts_code, period=end_point,
                        fields='ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta')
    bal = pro.balancesheet(ts_code=ts_code, period=end_point,
                        fields='ts_code,ann_date,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,money_cap,short_liab,long_liab,notes_payable,accounts_payable')
    ind = pro.fina_indicator(ts_code=ts_code, period=end_point,
                        fields='ts_code,ann_date,end_date,roe,roe_dt,roa,netprofit_yoy,eps,bps,debt_to_assets,current_ratio,quick_ratio,op_yoy,ebt_yoy,ocfps')
    def first(df):
        if df is not None and not df.empty:
            return df.iloc[0].to_dict()
        return None
    return {
        "income": first(income),
        "cashflow": first(cash),
        "balance": first(bal),
        "indicator": first(ind),
    }

out["periods"] = {}
for p in annual_periods:
    print(f"\n=== 年度 {p} ===")
    d = get_period(p)
    out["periods"][p] = d
    if d["indicator"]:
        print("ROE:", d["indicator"].get("roe"), "净利率yoy:", d["indicator"].get("netprofit_yoy"),
              "负债率:", d["indicator"].get("debt_to_assets"))
    if d["income"]:
        print("营收:", d["income"].get("revenue"), "归母净利:", d["income"].get("n_income_attr_p"))

for p in quarter_periods:
    print(f"\n=== 季报 {p} ===")
    d = get_period(p)
    out["periods"][p] = d
    if d["income"]:
        print("营收:", d["income"].get("revenue"), "归母净利:", d["income"].get("n_income_attr_p"))
    if d["indicator"]:
        print("ROE(累计):", d["indicator"].get("roe"), "净利率yoy:", d["indicator"].get("netprofit_yoy"))

# 3. 分红数据
print("\n=== 分红 ===")
div = pro.dividend(ts_code=ts_code, start_date='20180101',
                   fields='ts_code,end_date,div_proc,stk_bo_rate,stk_bo_price,cash_div,net_profit,div_paydate,deliver_date')
out["dividend"] = div.to_dict(orient='records') if div is not None and not div.empty else []
print(div.to_string() if div is not None and not div.empty else "无分红数据")

# 4. 申万行业
print("\n=== 行业 ===")
try:
    sw = pro.sw_industry(ts_code=ts_code, fields='ts_code,industry_name,industry_code,l1,l2,l3')
    out["sw_industry"] = sw.to_dict(orient='records') if sw is not None and not sw.empty else []
    print(sw.to_string() if sw is not None and not sw.empty else "无")
except Exception as e:
    print("sw_industry err:", e)
    out["sw_industry"] = []

# 保存
with open(cache_dir / "600861_bjrl_data.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2, default=str)
print("\n✅ 已保存至 cache/600861_bjrl_data.json")
