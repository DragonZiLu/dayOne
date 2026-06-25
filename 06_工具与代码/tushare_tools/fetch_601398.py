#!/usr/bin/env python3
"""
获取工商银行 (601398.SH) 全量研究数据
包括：基本信息、2020-2025年报 + Q1 2026、分红历史、同行对比
"""
import sys
import json
import time
from pathlib import Path
from datetime import datetime

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))

from tushare_helper import init_pro, get_stock_basic_info, get_financial_data, get_dividend_data, rate_limit_wait

OUTPUT_DIR = _PROJ / "cache" / "601398.SH"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def fetch_yearly_data(pro, ts_code, year):
    """获取单年财务数据（年报 + Q1）"""
    rate_limit_wait()
    result = get_financial_data(pro, ts_code, year)
    
    # Also try to get Q1 data (end_date = year+1 0331)
    # For latest year, get Q1 separately
    return result

def fetch_quarterly(pro, ts_code, year, quarter_end):
    """获取季报数据"""
    start_date = f"{year}0101"
    end_date = f"{year+1}1231"
    
    # 利润表
    income_df = pro.income(ts_code=ts_code, start_date=start_date, end_date=end_date,
                           fields='ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,net_profit,n_income_attr_p')
    income_data = None
    if income_df is not None and not income_df.empty:
        income_df['end_date_str'] = income_df['end_date'].astype(str).str[:8]
        q_rows = income_df[income_df['end_date_str'] == quarter_end]
        if not q_rows.empty:
            q_rows = q_rows.sort_values('ann_date', ascending=False)
            income_data = q_rows.iloc[0].to_dict()
    
    # 现金流量表
    cf_df = pro.cashflow(ts_code=ts_code, start_date=start_date, end_date=end_date,
                         fields='ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta')
    cf_data = None
    if cf_df is not None and not cf_df.empty:
        cf_df['end_date_str'] = cf_df['end_date'].astype(str).str[:8]
        q_rows = cf_df[cf_df['end_date_str'] == quarter_end]
        if not q_rows.empty:
            q_rows = q_rows.sort_values('ann_date', ascending=False)
            cf_data = q_rows.iloc[0].to_dict()
    
    # 资产负债表
    bs_df = pro.balancesheet(ts_code=ts_code, start_date=start_date, end_date=end_date,
                             fields='ts_code,ann_date,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int')
    bs_data = None
    if bs_df is not None and not bs_df.empty:
        bs_df['end_date_str'] = bs_df['end_date'].astype(str).str[:8]
        q_rows = bs_df[bs_df['end_date_str'] == quarter_end]
        if not q_rows.empty:
            q_rows = q_rows.sort_values('ann_date', ascending=False)
            bs_data = q_rows.iloc[0].to_dict()
    
    return {'income': income_data, 'cashflow': cf_data, 'balance': bs_data}

def fetch_fina_indicator(pro, ts_code, year):
    """获取财务指标（ROE等）"""
    start_date = f"{year}0101"
    end_date = f"{year+1}1231"
    df = pro.fina_indicator(ts_code=ts_code, start_date=start_date, end_date=end_date,
                           fields='ts_code,ann_date,end_date,roe,roe_dt,eps,netprofit_yoy,debt_to_assets,'
                                  'current_ratio,quick_ratio,ebit_interest_cover')
    if df is not None and not df.empty:
        df['end_date_str'] = df['end_date'].astype(str).str[:8]
        annual = df[df['end_date_str'] == f"{year}1231"]
        if not annual.empty:
            annual = annual.sort_values('ann_date', ascending=False)
            return annual.iloc[0].to_dict()
    return {}

def fetch_bank_specific(pro, ts_code):
    """获取银行专项指标"""
    from datetime import timedelta
    daily = None
    for offset in range(7):
        check_date = (datetime.now() - timedelta(days=offset)).strftime('%Y%m%d')
        daily_df = pro.daily_basic(ts_code=ts_code, trade_date=check_date,
                                    fields='ts_code,trade_date,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,circ_mv')
        if daily_df is not None and not daily_df.empty:
            daily = daily_df.iloc[0].to_dict()
            break
    return daily

def main():
    pro = init_pro()
    ts_code = "601398.SH"
    
    all_data = {}
    
    # 1. 基本信息
    print(f"\n📊 1. 获取 {ts_code} 基本信息...")
    basic = get_stock_basic_info(pro, ts_code)
    if basic:
        # Convert any non-serializable types
        for k, v in basic.items():
            if hasattr(v, 'item'):
                basic[k] = v.item()
        all_data['basic_info'] = basic
        print(f"   名称: {basic.get('name')}, 行业: {basic.get('industry')}")
        print(f"   PE: {basic.get('pe_ttm')}, PB: {basic.get('pb')}, 股息率: {basic.get('dv_ttm')}")
        print(f"   市值: {basic.get('total_mv')} 万 = {basic.get('total_mv', 0)/10000:.0f} 亿")
    
    # 2. 年度财务数据 (2020-2025)
    print(f"\n📊 2. 获取年度财务数据 (2020-2025)...")
    for year in range(2020, 2026):
        rate_limit_wait()
        print(f"   获取 {year} 年报...")
        data = get_financial_data(pro, ts_code, year)
        if data:
            # Convert numpy types
            for section in ['income', 'cashflow', 'balance']:
                if data.get(section):
                    for k, v in data[section].items():
                        if hasattr(v, 'item'):
                            data[section][k] = v.item()
            all_data[f'annual_{year}'] = data
            income = data.get('income', {})
            print(f"     营收: {income.get('total_revenue', 'N/A')}, 归母净利: {income.get('n_income_attr_p', 'N/A')}")
        
        # 财务指标
        rate_limit_wait()
        fina = fetch_fina_indicator(pro, ts_code, year)
        if fina:
            for k, v in fina.items():
                if hasattr(v, 'item'):
                    fina[k] = v.item()
            all_data[f'fina_{year}'] = fina
            print(f"     ROE: {fina.get('roe')}, 负债率: {fina.get('debt_to_assets')}")
    
    # 3. Q1 2026 数据
    print(f"\n📊 3. 获取 Q1 2026 季报...")
    rate_limit_wait()
    q1_2026 = fetch_quarterly(pro, ts_code, 2026, '20260331')
    if q1_2026:
        for section in ['income', 'cashflow', 'balance']:
            if q1_2026.get(section):
                for k, v in q1_2026[section].items():
                    if hasattr(v, 'item'):
                        q1_2026[section][k] = v.item()
        all_data['q1_2026'] = q1_2026
        inc = q1_2026.get('income', {})
        print(f"   营收: {inc.get('total_revenue')}, 归母净利: {inc.get('n_income_attr_p')}")
    
    # Also get Q1 2025 for YoY comparison
    rate_limit_wait()
    q1_2025 = fetch_quarterly(pro, ts_code, 2025, '20250331')
    if q1_2025:
        for section in ['income', 'cashflow', 'balance']:
            if q1_2025.get(section):
                for k, v in q1_2025[section].items():
                    if hasattr(v, 'item'):
                        q1_2025[section][k] = v.item()
        all_data['q1_2025'] = q1_2025
    
    # 4. 分红数据
    print(f"\n📊 4. 获取分红数据...")
    rate_limit_wait()
    div_df = get_dividend_data(pro, ts_code, start_year=2015)
    # Also fetch with cash_div field
    div_df2 = pro.dividend(ts_code=ts_code, start_date="20150101",
                           fields='ts_code,end_date,div_proc,cash_div,stk_bo_rate,stk_bo_price,net_profit,div_paydate')
    if div_df2 is not None and not div_df2.empty:
        div_df = div_df2
    if div_df is not None and not div_df.empty:
        div_records = div_df.to_dict(orient='records')
        all_data['dividends'] = div_records
        print(f"   共 {len(div_records)} 条分红记录")
        for r in div_records[-5:]:
            print(f"   {r.get('end_date')}: 每股 {r.get('cash_div', 'N/A')} 元, 进度: {r.get('div_proc')}")
    
    # 5. 同行对比数据
    peers = {
        "601939.SH": "建设银行",
        "601288.SH": "农业银行",
        "601988.SH": "中国银行",
        "600036.SH": "招商银行",
        "601166.SH": "兴业银行",
        "600000.SH": "浦发银行",
    }
    
    print(f"\n📊 5. 获取同行估值数据...")
    peers_data = {}
    for peer_code, peer_name in peers.items():
        rate_limit_wait()
        basic = get_stock_basic_info(pro, peer_code)
        if basic:
            for k, v in basic.items():
                if hasattr(v, 'item'):
                    basic[k] = v.item()
            peers_data[peer_code] = basic
            print(f"   {peer_name} ({peer_code}): PE={basic.get('pe_ttm')}, PB={basic.get('pb')}, "
                  f"股息率={basic.get('dv_ttm')}%, 市值={basic.get('total_mv', 0)/10000:.0f}亿")
    all_data['peers'] = peers_data
    
    # 6. 历史PE/PB（获取近5年估值分位）
    print(f"\n📊 6. 获取近5年估值历史...")
    rate_limit_wait()
    # Get monthly data points to estimate percentile
    try:
        # 先尝试获取最近几年的估值数据
        daily_vals = []
        for year in range(2021, 2027):
            for month in ['0630', '1231']:
                check_date = f"{year}{month}"
                daily_df = pro.daily_basic(ts_code=ts_code, trade_date=check_date,
                                           fields='ts_code,trade_date,pe_ttm,pb,dv_ttm')
                if daily_df is not None and not daily_df.empty:
                    row = daily_df.iloc[0].to_dict()
                    for k, v in row.items():
                        if hasattr(v, 'item'):
                            row[k] = v.item()
                    daily_vals.append(row)
        all_data['historical_valuation'] = daily_vals
        print(f"   获取到 {len(daily_vals)} 个历史估值点")
    except Exception as e:
        print(f"   ⚠️ 历史估值获取失败: {e}")
    
    # 保存结果
    output_file = OUTPUT_DIR / "research_data.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2, default=str)
    
    print(f"\n✅ 数据已保存至: {output_file}")
    return all_data

if __name__ == "__main__":
    main()
