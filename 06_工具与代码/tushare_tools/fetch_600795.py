#!/usr/bin/env python3
"""
获取国电电力 (600795.SH) 的研究数据
包括：基本信息、2020-2025年报、2026Q1季报、分红数据
"""
import sys
import json
from pathlib import Path
from datetime import datetime

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))

import tushare as ts
from config import tushare_cfg
from tushare_helper import init_pro, get_stock_basic_info, get_dividend_data

def get_quarterly_data(pro, ts_code: str, year: int, quarter: int):
    """获取单季度财务数据"""
    try:
        # 计算 end_date
        end_month = quarter * 3
        end_date = f"{year}{end_month:02d}31"
        start_date = f"{year}0101"
        
        # 利润表
        income_df = pro.income(ts_code=ts_code, start_date=start_date, end_date=f"{year+1}0101",
                               fields='ts_code,ann_date,f_ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,net_profit,n_income_attr_p')
        
        q_income = None
        if income_df is not None and not income_df.empty:
            income_df['end_date_str'] = income_df['end_date'].astype(str)[:8]
            q_rows = income_df[income_df['end_date_str'] == end_date]
            if not q_rows.empty:
                q_rows = q_rows.sort_values('ann_date', ascending=False)
                q_income = q_rows.iloc[0].to_dict()
        
        # 现金流量表
        cashflow_df = pro.cashflow(ts_code=ts_code, start_date=start_date, end_date=f"{year+1}0101",
                                   fields='ts_code,ann_date,f_ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta')
        
        q_cashflow = None
        if cashflow_df is not None and not cashflow_df.empty:
            cashflow_df['end_date_str'] = cashflow_df['end_date'].astype(str)[:8]
            q_rows = cashflow_df[cashflow_df['end_date_str'] == end_date]
            if not q_rows.empty:
                q_rows = q_rows.sort_values('ann_date', ascending=False)
                q_cashflow = q_rows.iloc[0].to_dict()
        
        # 资产负债表
        balance_df = pro.balancesheet(ts_code=ts_code, start_date=start_date, end_date=f"{year+1}0101",
                                      fields='ts_code,ann_date,f_ann_date,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,cap_rese')
        
        q_balance = None
        if balance_df is not None and not balance_df.empty:
            balance_df['end_date_str'] = balance_df['end_date'].astype(str)[:8]
            q_rows = balance_df[balance_df['end_date_str'] == end_date]
            if not q_rows.empty:
                q_rows = q_rows.sort_values('ann_date', ascending=False)
                q_balance = q_rows.iloc[0].to_dict()
        
        return {
            'year': year, 'quarter': quarter, 'end_date': end_date,
            'income': q_income, 'cashflow': q_cashflow, 'balance': q_balance
        }
    except Exception as e:
        print(f"  ⚠️ 获取 {year}Q{quarter} 季度数据失败: {e}")
        return None

def get_annual_financial_data(pro, ts_code: str, year: int):
    """获取年度财务数据"""
    try:
        start_date = f"{year}0101"
        end_date = f"{year+1}0101"
        
        # 利润表
        income_df = pro.income(ts_code=ts_code, start_date=start_date, end_date=end_date,
                               fields='ts_code,ann_date,f_ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,net_profit,n_income_attr_p')
        income_data = None
        if income_df is not None and not income_df.empty:
            income_df['end_date_str'] = income_df['end_date'].astype(str)[:8]
            annual_rows = income_df[income_df['end_date_str'] == f"{year}1231"]
            if not annual_rows.empty:
                annual_rows = annual_rows.sort_values('ann_date', ascending=False)
                income_data = annual_rows.iloc[0].to_dict()
        
        # 现金流量表
        cashflow_df = pro.cashflow(ts_code=ts_code, start_date=start_date, end_date=end_date,
                                   fields='ts_code,ann_date,f_ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta')
        cashflow_data = None
        if cashflow_df is not None and not cashflow_df.empty:
            cashflow_df['end_date_str'] = cashflow_df['end_date'].astype(str)[:8]
            annual_rows = cashflow_df[cashflow_df['end_date_str'] == f"{year}1231"]
            if not annual_rows.empty:
                annual_rows = annual_rows.sort_values('ann_date', ascending=False)
                cashflow_data = annual_rows.iloc[0].to_dict()
        
        # 资产负债表
        balance_df = pro.balancesheet(ts_code=ts_code, start_date=start_date, end_date=end_date,
                                      fields='ts_code,ann_date,f_ann_date,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,cap_rese')
        balance_data = None
        if balance_df is not None and not balance_df.empty:
            balance_df['end_date_str'] = balance_df['end_date'].astype(str)[:8]
            annual_rows = balance_df[balance_df['end_date_str'] == f"{year}1231"]
            if not annual_rows.empty:
                annual_rows = annual_rows.sort_values('ann_date', ascending=False)
                balance_data = annual_rows.iloc[0].to_dict()
        
        # 财务指标（ROE等）
        fina_df = pro.fina_indicator(ts_code=ts_code, start_date=start_date, end_date=end_date)
        fina_data = None
        if fina_df is not None and not fina_df.empty:
            fina_data = fina_df.iloc[0].to_dict()
        
        return {
            'year': year,
            'income': income_data,
            'cashflow': cashflow_data,
            'balance': balance_data,
            'fina_indicator': fina_data
        }
    except Exception as e:
        print(f"  ⚠️ 获取 {year} 年报数据失败: {e}")
        import traceback
        traceback.print_exc()
        return None

# 工具函数：将 numpy 类型转换为 Python 原生类型
def convert_to_native(obj):
    import numpy as np
    if isinstance(obj, dict):
        return {k: convert_to_native(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_to_native(i) for i in obj]
    elif isinstance(obj, (np.integer,)):
        return int(obj)
    elif isinstance(obj, (np.floating,)):
        return float(obj)
    elif isinstance(obj, np.bool_):
        return bool(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    return obj

def main():
    print("="*60)
    print("📊 获取国电电力 (600795.SH) 研究数据")
    print("="*60)
    
    # 初始化 API
    pro = init_pro()
    
    ts_code = "600795.SH"
    cache_dir = _PROJ / "cache" / "600795"
    cache_dir.mkdir(parents=True, exist_ok=True)
    
    result = {
        'ts_code': ts_code,
        'fetch_time': datetime.now().isoformat(),
        'basic_info': {},
        'annual_data': {},
        'quarterly_data': {},
        'dividend_data': [],
        'peers_basic': {}  # 同行基本信息
    }
    
    # 1. 基本信息
    print("\n1️⃣  获取基本信息...")
    basic_info = get_stock_basic_info(pro, ts_code)
    if basic_info:
        result['basic_info'] = convert_to_native(basic_info)
        print(f"  ✅ 名称: {basic_info.get('name')}")
        print(f"  ✅ 行业: {basic_info.get('industry')}")
        print(f"  ✅ PE(TTM): {basic_info.get('pe_ttm')}")
        print(f"  ✅ PB: {basic_info.get('pb')}")
        print(f"  ✅ 股息率: {basic_info.get('dv_ttm')}%")
        print(f"  ✅ 总市值: {basic_info.get('total_mv')} 万")
    
    # 2. 多年年报数据
    print("\n2️⃣  获取年报数据 (2020-2025)...")
    for year in range(2020, 2026):
        print(f"   📅 {year} 年...", end=" ")
        data = get_annual_financial_data(pro, ts_code, year)
        if data:
            result['annual_data'][str(year)] = convert_to_native(data)
            print("✅")
        else:
            print("❌")
    
    # 3. 最新季报 (2026Q1)
    print("\n3️⃣  获取最新季报 (2026Q1)...")
    # Try Q1 2026
    q1_data = get_quarterly_data(pro, ts_code, 2026, 1)
    if q1_data:
        result['quarterly_data']['2026Q1'] = convert_to_native(q1_data)
        print("  ✅ 2026Q1 获取成功")
    
    # Also try Q2 2026 (just in case)
    q2_data = get_quarterly_data(pro, ts_code, 2026, 2)
    if q2_data:
        result['quarterly_data']['2026Q2'] = convert_to_native(q2_data)
        print("  ✅ 2026Q2 获取成功")
    
    # 4. 分红数据
    print("\n4️⃣  获取分红数据...")
    dividend_df = get_dividend_data(pro, ts_code, start_year=2018)
    if dividend_df is not None and not dividend_df.empty:
        result['dividend_data'] = convert_to_native(dividend_df.to_dict('records'))
        print(f"  ✅ {len(result['dividend_data'])} 条分红记录")
        for d in result['dividend_data']:
            print(f"     {d.get('end_date', 'N/A')}: 每股 {d.get('cash_div', 'N/A')} 元" if 'cash_div' in d else f"     {d}")
    
    # 5. 同行基本信息（华电国际、大唐发电）
    print("\n5️⃣  获取同行基本信息...")
    peers = {
        "600011.SH": "华能国际",
        "600027.SH": "华电国际", 
        "601991.SH": "大唐发电",
        "600023.SH": "浙能电力"
    }
    for peer_code, peer_name in peers.items():
        peer_info = get_stock_basic_info(pro, peer_code)
        if peer_info:
            result['peers_basic'][peer_code] = convert_to_native(peer_info)
            print(f"  ✅ {peer_name}: PE={peer_info.get('pe_ttm')}, PB={peer_info.get('pb')}, 股息率={peer_info.get('dv_ttm')}%")
    
    # 6. 获取 600795 的 ROE 历史
    print("\n6️⃣  获取 ROE 历史数据...")
    try:
        fina_df = pro.fina_indicator(ts_code=ts_code, start_date='20200101', end_date='20261231',
                                     fields='ts_code,ann_date,end_date,roe,roe_dt,roa,current_ratio,quick_ratio,debt_to_assets,assets_turn,profit_dedt')
        if fina_df is not None and not fina_df.empty:
            fina_df = fina_df.sort_values('end_date')
            # 只保留年报
            fina_df['end_date_str'] = fina_df['end_date'].astype(str)[:8]
            annual_roe = fina_df[fina_df['end_date_str'].str.endswith('1231')]
            result['roe_history'] = convert_to_native(annual_roe.to_dict('records'))
            print(f"  ✅ 获取到 {len(annual_roe)} 年 ROE 记录")
            for _, row in annual_roe.iterrows():
                print(f"     {row['end_date_str'][:4]}: ROE={row.get('roe')}, 负债率={row.get('debt_to_assets')}")
    except Exception as e:
        print(f"  ⚠️ ROE 获取失败: {e}")
    
    # 7. 获取历史估值数据 (PE/PB 分位)
    print("\n7️⃣  获取历史估值数据...")
    try:
        db_df = pro.daily_basic(ts_code=ts_code, start_date='20210101', end_date='20260710',
                                fields='ts_code,trade_date,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,circ_mv')
        if db_df is not None and not db_df.empty:
            db_df = db_df.sort_values('trade_date')
            # 只保留月末数据以减小文件
            db_df['trade_date_str'] = db_df['trade_date'].astype(str)
            db_df['month'] = db_df['trade_date_str'].str[:6]
            monthly_last = db_df.groupby('month').last().reset_index()
            result['valuation_history'] = convert_to_native(monthly_last.to_dict('records'))
            print(f"  ✅ 获取到 {len(monthly_last)} 个月估值记录")
            
            # 计算分位
            pe_values = monthly_last['pe_ttm'].dropna()
            if len(pe_values) > 0:
                current_pe = basic_info.get('pe_ttm') if basic_info else None
                if current_pe:
                    percentile = (pe_values < current_pe).sum() / len(pe_values) * 100
                    print(f"  📊 当前 PE({current_pe}) 处于历史 {percentile:.1f}% 分位")
                    print(f"  📊 PE 中位数: {pe_values.median():.2f}, 最低: {pe_values.min():.2f}, 最高: {pe_values.max():.2f}")
    except Exception as e:
        print(f"  ⚠️ 估值历史获取失败: {e}")
    
    # 保存
    cache_file = cache_dir / "research_data.json"
    with open(cache_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)
    
    print(f"\n{'='*60}")
    print(f"✅ 数据已保存到: {cache_file}")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()
