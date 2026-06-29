#!/usr/bin/env python3
"""
北大荒 (600598.SH) 完整财务数据获取
"""
import sys
import json
import time
from pathlib import Path
from datetime import datetime

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))

import pandas as pd
import tushare as ts
from config import tushare_cfg

pro = ts.pro_api(tushare_cfg.token)

TS_CODE = "600598.SH"
OUT_DIR = _PROJ / "cache"
OUT_DIR.mkdir(parents=True, exist_ok=True)

def wait():
    time.sleep(60 / tushare_cfg.requests_per_minute)

# ===================== 1. 基本信息 =====================
print("1. 获取基本信息...")
basic_df = pro.stock_basic(ts_code=TS_CODE, fields='ts_code,symbol,name,area,industry,list_date,market,list_status')
basic_info = basic_df.iloc[0].to_dict() if not basic_df.empty else {}
wait()

# 最新估值（回溯最近7天）
for offset in range(7):
    check_date = (datetime.now() - pd.Timedelta(days=offset)).strftime('%Y%m%d')
    daily_df = pro.daily_basic(ts_code=TS_CODE, trade_date=check_date,
        fields='ts_code,trade_date,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,circ_mv')
    if not daily_df.empty:
        basic_info.update(daily_df.iloc[0].to_dict())
        break
wait()

print(f"   基本信息: {basic_info}")

# ===================== 2. 年度财务数据 (2020-2025) =====================
print("2. 获取年度财务数据...")
years = range(2020, 2026)
financial_data = {}

for year in years:
    start_date = f"{year}0101"
    end_date = f"{year+1}1231"
    
    # 利润表
    income_df = pro.income(ts_code=TS_CODE, start_date=start_date, end_date=end_date,
        fields='ts_code,ann_date,f_ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,n_income_attr_p')
    wait()
    
    # 按 end_date 筛选年报
    income_row = None
    if not income_df.empty:
        income_df = income_df.copy()
        income_df['end_date_str'] = income_df['end_date'].astype(str).str[:8]
        annual = income_df[income_df['end_date_str'] == f"{year}1231"]
        if not annual.empty:
            annual = annual.sort_values('ann_date', ascending=False)
            income_row = annual.iloc[0]
    
    # 现金流量表
    cf_df = pro.cashflow(ts_code=TS_CODE, start_date=start_date, end_date=end_date,
        fields='ts_code,ann_date,f_ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta')
    wait()
    cf_row = None
    if not cf_df.empty:
        cf_df = cf_df.copy()
        cf_df['end_date_str'] = cf_df['end_date'].astype(str).str[:8]
        annual = cf_df[cf_df['end_date_str'] == f"{year}1231"]
        if not annual.empty:
            annual = annual.sort_values('ann_date', ascending=False)
            cf_row = annual.iloc[0]
    
    # 资产负债表
    bs_df = pro.balancesheet(ts_code=TS_CODE, start_date=start_date, end_date=end_date,
        fields='ts_code,ann_date,f_ann_date,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int')
    wait()
    bs_row = None
    if not bs_df.empty:
        bs_df = bs_df.copy()
        bs_df['end_date_str'] = bs_df['end_date'].astype(str).str[:8]
        annual = bs_df[bs_df['end_date_str'] == f"{year}1231"]
        if not annual.empty:
            annual = annual.sort_values('ann_date', ascending=False)
            bs_row = annual.iloc[0]
    
    revenue = float(income_row['total_revenue']) / 1e8 if income_row is not None and 'total_revenue' in income_row else None
    net_profit = float(income_row['n_income_attr_p']) / 1e8 if income_row is not None and 'n_income_attr_p' in income_row else None
    operate_profit = float(income_row['operate_profit']) / 1e8 if income_row is not None and 'operate_profit' in income_row else None
    ocf = float(cf_row['n_cashflow_act']) / 1e8 if cf_row is not None and 'n_cashflow_act' in cf_row else None
    capex = float(cf_row['c_pay_acq_const_fiolta']) / 1e8 if cf_row is not None and 'c_pay_acq_const_fiolta' in cf_row else None
    total_assets = float(bs_row['total_assets']) / 1e8 if bs_row is not None and 'total_assets' in bs_row else None
    total_liab = float(bs_row['total_liab']) / 1e8 if bs_row is not None and 'total_liab' in bs_row else None
    equity = float(bs_row['total_hldr_eqy_inc_min_int']) / 1e8 if bs_row is not None and 'total_hldr_eqy_inc_min_int' in bs_row else None
    
    fcf = (ocf - capex) if ocf is not None and capex is not None else None
    roe = (net_profit / equity * 100) if net_profit and equity else None
    debt_ratio = (total_liab / total_assets * 100) if total_liab and total_assets else None
    net_margin = (net_profit / revenue * 100) if net_profit and revenue else None
    
    financial_data[str(year)] = {
        "revenue_亿": round(revenue, 2) if revenue else None,
        "operate_profit_亿": round(operate_profit, 2) if operate_profit else None,
        "net_profit_亿": round(net_profit, 2) if net_profit else None,
        "ocf_亿": round(ocf, 2) if ocf else None,
        "capex_亿": round(capex, 2) if capex else None,
        "fcf_亿": round(fcf, 2) if fcf else None,
        "total_assets_亿": round(total_assets, 2) if total_assets else None,
        "total_liab_亿": round(total_liab, 2) if total_liab else None,
        "equity_亿": round(equity, 2) if equity else None,
        "roe": round(roe, 2) if roe else None,
        "debt_ratio": round(debt_ratio, 2) if debt_ratio else None,
        "net_margin": round(net_margin, 2) if net_margin else None,
    }
    print(f"   {year}: 营收={revenue}, 净利={net_profit}, ROE={roe}, FCF={fcf}")

# ===================== 3. 最新季度数据 (最新两个季度) =====================
print("3. 获取最新季度数据...")
# 尝试获取所有可用季度
quarters = []
for y in [2025, 2026]:
    for q in ["0331", "0630", "0930", "1231"]:
        period = f"{y}{q}"
        quarters.append(period)

quarterly_data = {}
for period in quarters:
    year_start = period[:4]
    start_date = f"{year_start}0101"
    end_date = f"{int(year_start)+1}1231"
    
    # 利润表
    income_df = pro.income(ts_code=TS_CODE, start_date=start_date, end_date=end_date,
        fields='ts_code,ann_date,f_ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,n_income_attr_p')
    wait()
    
    income_row = None
    if not income_df.empty:
        income_df = income_df.copy()
        income_df['end_date_str'] = income_df['end_date'].astype(str).str[:8]
        match = income_df[income_df['end_date_str'] == period]
        if not match.empty:
            match = match.sort_values('ann_date', ascending=False)
            income_row = match.iloc[0]
    
    # 现金流
    cf_df = pro.cashflow(ts_code=TS_CODE, start_date=start_date, end_date=end_date,
        fields='ts_code,ann_date,f_ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta')
    wait()
    cf_row = None
    if not cf_df.empty:
        cf_df = cf_df.copy()
        cf_df['end_date_str'] = cf_df['end_date'].astype(str).str[:8]
        match = cf_df[cf_df['end_date_str'] == period]
        if not match.empty:
            match = match.sort_values('ann_date', ascending=False)
            cf_row = match.iloc[0]
    
    if income_row is None:
        continue
    
    revenue = float(income_row['total_revenue']) / 1e8 if 'total_revenue' in income_row else None
    net_profit = float(income_row['n_income_attr_p']) / 1e8 if 'n_income_attr_p' in income_row else None
    ocf = float(cf_row['n_cashflow_act']) / 1e8 if cf_row is not None and 'n_cashflow_act' in cf_row else None
    capex = float(cf_row['c_pay_acq_const_fiolta']) / 1e8 if cf_row is not None and 'c_pay_acq_const_fiolta' in cf_row else None
    fcf = (ocf - capex) if ocf is not None and capex is not None else None
    
    quarterly_data[period] = {
        "revenue_亿": round(revenue, 2) if revenue else None,
        "net_profit_亿": round(net_profit, 2) if net_profit else None,
        "ocf_亿": round(ocf, 2) if ocf else None,
        "capex_亿": round(capex, 2) if capex else None,
        "fcf_亿": round(fcf, 2) if fcf else None,
    }
    print(f"   {period}: 营收={revenue}, 净利={net_profit}, OCF={ocf}")

# ===================== 4. 分红数据 =====================
print("4. 获取分红数据...")
dividend_df = pro.dividend(ts_code=TS_CODE, start_date="20150101",
    fields='ts_code,end_date,div_proc,stk_bo_rate,stk_bo_price,cash_div,net_profit,div_paydate')
wait()

dividend_list = []
if not dividend_df.empty:
    for _, row in dividend_df.iterrows():
        dividend_list.append({
            "end_date": str(row['end_date']),
            "div_proc": row.get('div_proc'),
            "cash_div": float(row['cash_div']) if row.get('cash_div') else None,
            "stk_bo_rate": float(row['stk_bo_rate']) if row.get('stk_bo_rate') else None,
            "net_profit": float(row['net_profit']) / 1e8 if row.get('net_profit') else None,
            "div_paydate": str(row.get('div_paydate')) if row.get('div_paydate') else None,
        })
    print(f"   分红记录数: {len(dividend_list)}")

# ===================== 5. 财务指标 (ROE等) =====================
print("5. 获取财务指标...")
fina_list = []
for year in range(2020, 2026):
    period = f"{year}1231"
    fina_df = pro.fina_indicator(ts_code=TS_CODE, period=period,
        fields='ts_code,ann_date,end_date,roe,roe_dt,eps,netprofit_yoy,debt_to_assets,or_yoy,grossprofit_margin,current_ratio,quick_ratio')
    wait()
    if not fina_df.empty:
        row = fina_df.sort_values('ann_date', ascending=False).iloc[0]
        fina_list.append({
            "year": year,
            "roe": float(row['roe']) if row.get('roe') else None,
            "roe_dt": float(row['roe_dt']) if row.get('roe_dt') else None,
            "eps": float(row['eps']) if row.get('eps') else None,
            "netprofit_yoy": float(row['netprofit_yoy']) if row.get('netprofit_yoy') else None,
            "debt_to_assets": float(row['debt_to_assets']) if row.get('debt_to_assets') else None,
            "or_yoy": float(row['or_yoy']) if row.get('or_yoy') else None,
            "grossprofit_margin": float(row['grossprofit_margin']) if row.get('grossprofit_margin') else None,
            "current_ratio": float(row['current_ratio']) if row.get('current_ratio') else None,
            "quick_ratio": float(row['quick_ratio']) if row.get('quick_ratio') else None,
        })
        print(f"   {year}: ROE={row.get('roe')}, EPS={row.get('eps')}, 负债率={row.get('debt_to_assets')}")

# ===================== 6. PE历史分位 (日线估值) =====================
print("6. 获取PE历史数据...")
pe_history = []
# 按月采样，减少请求
for year in range(2016, 2027):
    for month in range(1, 13):
        # 每月取一个交易日作为采样
        trade_date = f"{year}{month:02d}20"  # 每月20号
        try:
            daily_df = pro.daily_basic(ts_code=TS_CODE, trade_date=trade_date,
                fields='ts_code,trade_date,pe_ttm,pb,close')
            if not daily_df.empty:
                row = daily_df.iloc[0]
                pe_history.append({
                    "trade_date": str(row['trade_date']),
                    "pe_ttm": float(row['pe_ttm']) if row.get('pe_ttm') else None,
                    "pb": float(row['pb']) if row.get('pb') else None,
                })
            wait()
        except:
            pass  # 非交易日会返回空

print(f"   PE历史采样: {len(pe_history)} 条")

# ===================== 保存所有数据 =====================
output = {
    "ts_code": TS_CODE,
    "name": basic_info.get("name", "北大荒"),
    "fetch_time": datetime.now().isoformat(),
    "basic_info": basic_info,
    "financial_data": financial_data,
    "quarterly_data": quarterly_data,
    "dividend_data": dividend_list,
    "fina_indicators": fina_list,
    "pe_history": pe_history,
}

out_file = OUT_DIR / f"{TS_CODE}_research_data.json"
with open(out_file, 'w', encoding='utf-8') as f:
    json.dump(output, f, ensure_ascii=False, indent=2)

print(f"\n✅ 数据已保存到: {out_file}")
print(f"   共 {len(financial_data)} 年年报 + {len(quarterly_data)} 个季度 + {len(dividend_list)} 条分红 + {len(pe_history)} 条PE历史")
