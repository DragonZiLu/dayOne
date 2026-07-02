#!/usr/bin/env python3
"""
获取中国海油(600938.SH)深度调研所需数据
"""
import sys
import json
from pathlib import Path
import pandas as pd

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))

from tushare_helper import init_pro, get_stock_basic_info, get_financial_data, get_dividend_data

def main():
    pro = init_pro()
    ts_code = "600938.SH"
    
    cache_dir = _PROJ / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"\n{'='*60}")
    print(f"📊 获取 {ts_code} 中国海油 研究数据")
    print(f"{'='*60}")
    
    # 1. 基本信息
    print("\n1️⃣ 基本信息...")
    basic = get_stock_basic_info(pro, ts_code)
    if basic:
        print(f"   名称: {basic.get('name')}")
        print(f"   行业: {basic.get('industry')}")
        print(f"   PE(TTM): {basic.get('pe_ttm')}")
        print(f"   PB: {basic.get('pb')}")
        print(f"   总市值: {basic.get('total_mv')}")
        print(f"   股息率: {basic.get('dv_ttm')}%")
    
    # 2. 财务数据 (2020-2025年报 + 2026Q1)
    print("\n2️⃣ 财务数据...")
    financials = {}
    for year in [2020, 2021, 2022, 2023, 2024, 2025]:
        print(f"   获取 {year} 年报...")
        data = get_financial_data(pro, ts_code, year)
        if data:
            financials[str(year)] = data
            print(f"     ✅ {year}: 营收={data.get('营收')}, 净利润={data.get('归母净利润')}")
    
    # 2026Q1
    print("   获取 2026Q1...")
    try:
        q1_data = get_financial_data(pro, ts_code, 2026, period='Q1')
        if q1_data:
            financials['2026Q1'] = q1_data
            print(f"     ✅ 2026Q1: 营收={q1_data.get('营收')}, 净利润={q1_data.get('归母净利润')}")
    except Exception as e:
        print(f"     ⚠️ 2026Q1 获取失败: {e}")
    
    # 3. 分红数据
    print("\n3️⃣ 分红数据...")
    dividend = get_dividend_data(pro, ts_code, start_year=2020)
    
    # 保存
    result = {
        'ts_code': ts_code,
        'basic_info': basic,
        'financials': financials,
        'dividend': dividend.to_dict('records') if dividend is not None and not dividend.empty else []
    }
    
    cache_file = cache_dir / f"{ts_code}_research_data.json"
    with open(cache_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)
    
    print(f"\n💾 已保存: {cache_file}")
    
    # 打印汇总
    print(f"\n{'='*60}")
    print("📋 数据汇总:")
    print(f"  基本信息: {'✅' if basic else '❌'}")
    print(f"  财务数据: {len(financials)} 期")
    print(f"  分红数据: {len(result['dividend'])} 条")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()
