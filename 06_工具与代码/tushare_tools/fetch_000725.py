#!/usr/bin/env python3
"""
获取京东方 (000725.SZ) 研究数据
"""
import sys
import json
from pathlib import Path

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))

from tushare_helper import init_pro, get_stock_basic_info, get_financial_data, get_dividend_data

def fetch_boe_data():
    pro = init_pro()
    ts_code = "000725.SZ"
    
    result = {
        'ts_code': ts_code,
        'basic_info': {},
        'financial_data': {},
        'dividend_data': None
    }
    
    # 1. 基本信息
    print("\n1️⃣ 获取基本信息...")
    basic_info = get_stock_basic_info(pro, ts_code)
    if basic_info:
        result['basic_info'] = basic_info
        print(f"   名称: {basic_info.get('name', 'N/A')}")
        print(f"   行业: {basic_info.get('industry', 'N/A')}")
        print(f"   上市日期: {basic_info.get('list_date', 'N/A')}")
        print(f"   PE(TTM): {basic_info.get('pe_ttm', 'N/A')}")
        print(f"   PB: {basic_info.get('pb', 'N/A')}")
        print(f"   PS(TTM): {basic_info.get('ps_ttm', 'N/A')}")
        print(f"   股息率: {basic_info.get('dv_ttm', 'N/A')}%")
        print(f"   总市值: {basic_info.get('total_mv', 'N/A')} 万元")
        print(f"   流通市值: {basic_info.get('circ_mv', 'N/A')} 万元")
    
    # 2. 财务数据 (2020-2025 年报)
    print("\n2️⃣ 获取年报数据 (2020-2025)...")
    for year in range(2020, 2026):
        print(f"   📅 {year}年...")
        data = get_financial_data(pro, ts_code, year)
        if data:
            result['financial_data'][str(year)] = data
            income = data.get('income', {})
            cf = data.get('cashflow', {})
            bs = data.get('balance', {})
            rev = income.get('revenue', 0) or 0
            np_attr = income.get('n_income_attr_p', 0) or 0
            ocf = cf.get('n_cashflow_act', 0) or 0
            capex = cf.get('c_pay_acq_const_fiolta', 0) or 0
            ta = bs.get('total_assets', 0) or 0
            eq = bs.get('total_hldr_eqy_inc_min_int', 0) or 0
            print(f"      营收: {rev/1e8:.1f}亿, 归母净利: {np_attr/1e8:.1f}亿, 经营CF: {ocf/1e8:.1f}亿, CAPEX: {capex/1e8:.1f}亿")
            print(f"      总资产: {ta/1e8:.1f}亿, 股东权益: {eq/1e8:.1f}亿")
        else:
            print(f"      ⚠️ 数据获取失败")
    
    # 3. 最新季度数据 (2026 Q1)
    print("\n3️⃣ 获取最新季度数据 (2026 Q1)...")
    try:
        from tushare_helper import get_financial_data as gfd
        import tushare as ts
        # 直接获取 Q1 报告
        q1_income = pro.income(ts_code=ts_code, start_date='20260101', end_date='20260630',
                               fields='ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,net_profit,n_income_attr_p')
        if q1_income is not None and not q1_income.empty:
            q1_income['end_date_str'] = q1_income['end_date'].astype(str).str[:8]
            q1_rows = q1_income[q1_income['end_date_str'].str.endswith('0331')]
            if not q1_rows.empty:
                q1_rows = q1_rows.sort_values('ann_date', ascending=False)
                q1_data = q1_rows.iloc[0].to_dict()
                result['q1_2026_income'] = q1_data
                print(f"   营收: {(q1_data.get('revenue', 0) or 0)/1e8:.1f}亿")
                print(f"   归母净利: {(q1_data.get('n_income_attr_p', 0) or 0)/1e8:.1f}亿")
        
        q1_cf = pro.cashflow(ts_code=ts_code, start_date='20260101', end_date='20260630',
                             fields='ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta')
        if q1_cf is not None and not q1_cf.empty:
            q1_cf['end_date_str'] = q1_cf['end_date'].astype(str).str[:8]
            q1_cf_rows = q1_cf[q1_cf['end_date_str'].str.endswith('0331')]
            if not q1_cf_rows.empty:
                q1_cf_rows = q1_cf_rows.sort_values('ann_date', ascending=False)
                result['q1_2026_cashflow'] = q1_cf_rows.iloc[0].to_dict()
                print(f"   经营CF: {(q1_cf_rows.iloc[0].get('n_cashflow_act', 0) or 0)/1e8:.1f}亿")
                print(f"   CAPEX: {(q1_cf_rows.iloc[0].get('c_pay_acq_const_fiolta', 0) or 0)/1e8:.1f}亿")
        
        print("   ✅ Q1 2026 数据获取完成")
    except Exception as e:
        print(f"   ⚠️ Q1 数据获取失败: {e}")
    
    # 4. 分红数据
    print("\n4️⃣ 获取分红数据...")
    dividend_df = get_dividend_data(pro, ts_code, start_year=2015)
    if dividend_df is not None and not dividend_df.empty:
        result['dividend_data'] = dividend_df.to_dict('records')
        print(f"   ✅ {len(result['dividend_data'])} 条分红记录")
        for d in result['dividend_data']:
            print(f"      {d.get('end_date', 'N/A')}: 每股{d.get('stk_bo_rate', 0)}股, 派息{d.get('div_proc', 'N/A')}")
    
    # 5. 保存缓存
    cache_dir = _PROJ / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"{ts_code}_research_data.json"
    
    with open(cache_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)
    
    print(f"\n💾 数据已缓存到: {cache_file}")
    return result

if __name__ == "__main__":
    fetch_boe_data()
