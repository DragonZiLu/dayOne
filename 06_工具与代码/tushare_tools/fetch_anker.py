#!/usr/bin/env python3
"""
获取安克创新 (300866.SZ) 深度调研所需的财务数据
"""
import sys
import json
import time
from pathlib import Path

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))

import tushare as ts
from config import tushare_cfg
from tushare_helper import init_pro, get_stock_basic_info, get_dividend_data

TS_CODE = "300866.SZ"

def rate_limit():
    time.sleep(60 / tushare_cfg.requests_per_minute)

def get_fina_indicator(pro, ts_code, year):
    """获取年度财务指标（ROE、毛利率、净利率、资产负债率等）"""
    try:
        df = pro.fina_indicator(ts_code=ts_code, start_date=f"{year}0101", end_date=f"{year}1231")
        if df is None or df.empty:
            return None
        df['end_date_str'] = df['end_date'].astype(str).str[:8]
        annual = df[df['end_date_str'] == f"{year}1231"]
        if annual.empty:
            return None
        annual = annual.sort_values('ann_date', ascending=False)
        return annual.iloc[0].to_dict()
    except Exception as e:
        print(f"  ❌ fina_indicator {year} 失败: {e}")
        return None

def get_period_data(pro, ts_code, end_date, fields):
    """获取指定报告期的数据（如 20260331 为一季报）"""
    try:
        df = pro.query('income', ts_code=ts_code, period=end_date,
                       fields=fields)
        if df is None or df.empty:
            return None
        return df.iloc[0].to_dict()
    except Exception as e:
        print(f"  ❌ period income {end_date} 失败: {e}")
        return None

def get_period_cashflow(pro, ts_code, end_date):
    try:
        df = pro.cashflow(ts_code=ts_code, period=end_date,
                          fields='ts_code,end_date,ann_date,n_cashflow_act,c_pay_acq_const_fiolta')
        if df is None or df.empty:
            return None
        return df.iloc[0].to_dict()
    except Exception as e:
        print(f"  ❌ period cashflow {end_date} 失败: {e}")
        return None

def main():
    pro = init_pro()
    cache_dir = _PROJ / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    result = {
        'ts_code': TS_CODE,
        'name': '安克创新',
        'basic_info': {},
        'annual': {},          # 年: fina_indicator + raw
        'raw_financials': {},  # 年: {income, cashflow, balance}
        'q1_2026': {},
        'q1_2025': {},
        'dividend_data': None,
    }

    # 1. 基本信息
    print("1️⃣  基本信息...")
    result['basic_info'] = get_stock_basic_info(pro, TS_CODE) or {}
    rate_limit()

    # 2. 年度财务 (2020-2025)
    years = list(range(2020, 2026))
    for year in years:
        print(f"2️⃣  {year} 年财务...")
        from tushare_helper import get_financial_data
        fin = get_financial_data(pro, TS_CODE, year)
        if fin:
            result['raw_financials'][year] = {
                'income': fin.get('income'),
                'cashflow': fin.get('cashflow'),
                'balance': fin.get('balance'),
            }
        ind = get_fina_indicator(pro, TS_CODE, year)
        if ind:
            result['annual'][year] = ind
        rate_limit()

    # 3. 最新季报 Q1 2026（end_date 20260331）
    print("3️⃣  Q1 2026 季报...")
    result['q1_2026']['income'] = get_period_data(
        pro, TS_CODE, '20260331',
        'ts_code,end_date,ann_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,net_profit,n_income_attr_p,n_income')
    result['q1_2026']['cashflow'] = get_period_cashflow(pro, TS_CODE, '20260331')
    rate_limit()

    # 4. Q1 2025（用于同比）
    print("4️⃣  Q1 2025 季报（同比基准）...")
    result['q1_2025']['income'] = get_period_data(
        pro, TS_CODE, '20250331',
        'ts_code,end_date,ann_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,net_profit,n_income_attr_p')
    rate_limit()

    # 5. 分红
    print("5️⃣  分红数据...")
    div = get_dividend_data(pro, TS_CODE, start_year=2020)
    if div is not None and not div.empty:
        result['dividend_data'] = div.to_dict('records')
    rate_limit()

    # 保存
    cache_file = cache_dir / f"{TS_CODE}_research_data.json"
    with open(cache_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)
    print(f"\n💾 缓存到: {cache_file}")

    # 打印汇总
    print("\n📋 汇总:")
    bi = result['basic_info']
    print(f"  名称: {bi.get('name')} | 行业: {bi.get('industry')} | 上市: {bi.get('list_date')}")
    print(f"  PE(TTM): {bi.get('pe_ttm')} | PB: {bi.get('pb')} | 股息率: {bi.get('dv_ttm')}% | 总市值(万元): {bi.get('total_mv')}")
    print(f"  年报年份: {list(result['annual'].keys())}")
    for y in years:
        ind = result['annual'].get(str(y) or y)
        if ind:
            print(f"    {y}: ROE={ind.get('roe')} 毛利率={ind.get('grossprofit_margin')} 净利率={ind.get('netprofit_margin')} 负债率={ind.get('debt_to_assets')}")

if __name__ == "__main__":
    main()
