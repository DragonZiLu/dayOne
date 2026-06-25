#!/usr/bin/env python3
"""获取长江电力(600900.SH)全量数据"""
import sys
import json
import time
from pathlib import Path
from datetime import datetime

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))

import pandas as pd
from tushare_helper import init_pro, get_stock_basic_info, get_financial_data, get_dividend_data, rate_limit_wait

CACHE_DIR = _PROJ.parent / "cache" / "600900"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

def cache_json(data, filename):
    with open(CACHE_DIR / filename, 'w') as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)

def main():
    pro = init_pro()
    ts_code = "600900.SH"
    
    # 1. 基本信息 + 最新估值
    print("📊 获取基本信息...")
    basic = get_stock_basic_info(pro, ts_code)
    if basic:
        cache_json(basic, "basic_info.json")
        print(f"  名称: {basic.get('name')}, PE: {basic.get('pe_ttm')}, PB: {basic.get('pb')}, 市值: {basic.get('total_mv')}, 股息率: {basic.get('dv_ttm')}")
    rate_limit_wait()
    
    # 2. 历年财务数据 (2020-2025)
    for year in [2020, 2021, 2022, 2023, 2024, 2025]:
        print(f"📊 获取{year}年财务数据...")
        fin = get_financial_data(pro, ts_code, year)
        if fin:
            serializable = {
                'ts_code': fin['ts_code'],
                'year': fin['year'],
                'income': {k: str(v) if isinstance(v, pd.Timestamp) else v for k, v in (fin['income'] or {}).items()},
                'cashflow': {k: str(v) if isinstance(v, pd.Timestamp) else v for k, v in (fin['cashflow'] or {}).items()},
                'balance': {k: str(v) if isinstance(v, pd.Timestamp) else v for k, v in (fin['balance'] or {}).items()},
            }
            cache_json(serializable, f"financial_{year}.json")
            if fin['income']:
                rev = fin['income'].get('revenue', 'N/A')
                profit = fin['income'].get('n_income_attr_p', 'N/A')
                print(f"  营收: {rev}, 归母净利: {profit}")
            if fin['cashflow']:
                ocf = fin['cashflow'].get('n_cashflow_act', 'N/A')
                capex = fin['cashflow'].get('c_pay_acq_const_fiolta', 'N/A')
                print(f"  OCF: {ocf}, CAPEX: {capex}")
            if fin['balance']:
                assets = fin['balance'].get('total_assets', 'N/A')
                liab = fin['balance'].get('total_liab', 'N/A')
                equity = fin['balance'].get('total_hldr_eqy_inc_min_int', 'N/A')
                print(f"  总资产: {assets}, 总负债: {liab}, 股东权益: {equity}")
        rate_limit_wait()
    
    # 3. 分红数据
    print("📊 获取分红数据...")
    div = get_dividend_data(pro, ts_code, start_year=2015)
    if div is not None and not div.empty:
        div_data = div.to_dict(orient='records')
        cache_json(div_data, "dividend.json")
        print(f"  共{len(div_data)}条分红记录")
        for d in div_data:
            end_date = d.get('end_date', '')
            dps = d.get('stk_bo_rate', 'N/A') if 'stk_bo_rate' in d else d.get('cash_div', 'N/A')
            print(f"    {end_date}: DPS={dps}")
    rate_limit_wait()
    
    # 4. 最新季度数据 - 获取2025Q4和2026Q1
    print("📊 获取最新季度数据(2025Q4/2026Q1)...")
    for period in ["20251231", "20260331"]:
        try:
            # 利润表
            income_df = pro.income(ts_code=ts_code, start_date=period[:4]+"0101", end_date=period,
                                   fields='ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,net_profit,n_income_attr_p')
            if income_df is not None and not income_df.empty:
                income_df['end_date_str'] = income_df['end_date'].astype(str).str[:8]
                target = income_df[income_df['end_date_str'] == period]
                if not target.empty:
                    target = target.sort_values('ann_date', ascending=False)
                    cache_json(target.iloc[0].to_dict(), f"income_{period}.json")
                    print(f"  利润表 {period}: 营收={target.iloc[0].get('revenue')}, 净利={target.iloc[0].get('n_income_attr_p')}")
        except Exception as e:
            print(f"  income {period}: {e}")
        rate_limit_wait()
        
        try:
            # 现金流
            cf_df = pro.cashflow(ts_code=ts_code, start_date=period[:4]+"0101", end_date=period,
                                 fields='ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta')
            if cf_df is not None and not cf_df.empty:
                cf_df['end_date_str'] = cf_df['end_date'].astype(str).str[:8]
                target = cf_df[cf_df['end_date_str'] == period]
                if not target.empty:
                    target = target.sort_values('ann_date', ascending=False)
                    cache_json(target.iloc[0].to_dict(), f"cashflow_{period}.json")
                    print(f"  现金流 {period}: OCF={target.iloc[0].get('n_cashflow_act')}, CAPEX={target.iloc[0].get('c_pay_acq_const_fiolta')}")
        except Exception as e:
            print(f"  cashflow {period}: {e}")
        rate_limit_wait()
    
    # 5. 同行业可比公司 - 水电+电力公用事业
    peers = {
        "600025.SH": "华能水电",
        "600886.SH": "国投电力",
        "600674.SH": "川投能源",
        "600023.SH": "浙能电力",
        "003816.SZ": "中国广核",
    }
    for code, name in peers.items():
        print(f"📊 获取可比公司 {name}({code}) 基本信息...")
        try:
            basic_info = get_stock_basic_info(pro, code)
            if basic_info:
                cache_json(basic_info, f"peer_{code}.json")
                print(f"  PE: {basic_info.get('pe_ttm')}, PB: {basic_info.get('pb')}, 市值: {basic_info.get('total_mv')}, 股息率: {basic_info.get('dv_ttm')}")
        except Exception as e:
            print(f"  {name}: {e}")
        rate_limit_wait()
    
    print(f"\n✅ 所有数据已保存到 {CACHE_DIR}")

if __name__ == "__main__":
    main()
