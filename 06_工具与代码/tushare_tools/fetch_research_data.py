#!/usr/bin/env python3
"""
获取深度调研报告所需的财务数据
用于更新 dayOne/03_市场调研/ 下的报告
"""
import sys
import json
from pathlib import Path
import pandas as pd

# 添加项目路径
_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))

try:
    import tushare as ts
    from config import tushare_cfg
    from tushare_helper import (
        init_pro, 
        get_stock_basic_info, 
        get_financial_data, 
        get_dividend_data,
        format_financial_report
    )
except ImportError as e:
    print(f"❌ 导入失败: {e}")
    sys.exit(1)

def fetch_stock_research_data(pro, ts_code: str, years: list = None) -> dict:
    """
    获取单只股票的研究数据
    :param pro: Tushare Pro API 实例
    :param ts_code: 股票代码
    :param years: 需要获取的年份列表，默认 2020-2025
    :return: 结构化的研究数据字典
    """
    if years is None:
        years = list(range(2020, 2026))
    
    print(f"\n{'='*60}")
    print(f"📊 获取 {ts_code} 的研究数据")
    print(f"{'='*60}")
    
    result = {
        'ts_code': ts_code,
        'basic_info': {},
        'financial_data': {},
        'dividend_data': None
    }
    
    # 1. 获取基本信息
    print(f"\n1️⃣  获取基本信息...")
    basic_info = get_stock_basic_info(pro, ts_code)
    if basic_info:
        result['basic_info'] = basic_info
        print(f"  ✅ 基本信息获取成功")
        print(f"     股票名称: {basic_info.get('name', 'N/A')}")
        print(f"     行业: {basic_info.get('industry', 'N/A')}")
        print(f"     PE(TTM): {basic_info.get('pe_ttm', 'N/A')}")
        print(f"     PB: {basic_info.get('pb', 'N/A')}")
        print(f"     股息率: {basic_info.get('dv_ttm', 'N/A')}%")
    
    # 2. 获取多年财务数据
    print(f"\n2️⃣  获取财务数据 ({years[0]}-{years[-1]})...")
    for year in years:
        print(f"   📅 获取 {year} 年数据...")
        data = get_financial_data(pro, ts_code, year)
        if data:
            result['financial_data'][year] = data
            print(f"      ✅ {year} 年数据获取成功")
        else:
            print(f"      ⚠️  {year} 年数据获取失败")
    
    # 3. 获取分红数据
    print(f"\n3️⃣  获取分红数据 (2020-2026)...")
    dividend_df = get_dividend_data(pro, ts_code, start_year=2020)
    if dividend_df is not None and not dividend_df.empty:
        result['dividend_data'] = dividend_df.to_dict('records')
        print(f"  ✅ 分红数据获取成功 ({len(result['dividend_data'])} 条记录)")
    else:
        print(f"  ⚠️  分红数据获取失败")
    
    print(f"\n{'='*60}")
    print(f"✅ {ts_code} 数据获取完成")
    print(f"{'='*60}\n")
    
    return result

def save_to_cache(data: dict, cache_dir: Path):
    """
    将获取的数据保存到缓存文件
    :param data: 研究数据字典
    :param cache_dir: 缓存目录
    """
    cache_dir.mkdir(parents=True, exist_ok=True)
    ts_code = data['ts_code']
    cache_file = cache_dir / f"{ts_code}_research_data.json"
    
    # 转换 DataFrame 为可序列化的格式
    if 'dividend_data' in data and data['dividend_data'] is not None:
        if isinstance(data['dividend_data'], list):
            pass  # 已经是列表格式
        else:
            data['dividend_data'] = data['dividend_data'].to_dict('records')
    
    with open(cache_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)
    
    print(f"💾 数据已缓存到: {cache_file}")

def main():
    """主函数：获取贵州茅台和中国移动的研究数据"""
    print("="*60)
    print("📊 Tushare Pro 研究数据获取工具")
    print("="*60)
    
    # 初始化 API
    pro = init_pro()
    
    # 创建缓存目录
    cache_dir = _PROJ / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    
    # 定义要获取的股票
    stocks = [
        ("600519.SH", "贵州茅台"),
        ("600941.SH", "中国移动")
    ]
    
    # 获取每只股票的数据
    for ts_code, name in stocks:
        print(f"\n📊 开始获取 {name} ({ts_code}) 的数据...")
        data = fetch_stock_research_data(pro, ts_code, years=list(range(2020, 2026)))
        
        # 保存到缓存
        save_to_cache(data, cache_dir)
        
        # 打印汇总信息
        print(f"\n📋 {name} 数据汇总:")
        print(f"  基本信息: {'✅' if data['basic_info'] else '❌'}")
        print(f"  财务数据: {len(data['financial_data'])} 年")
        print(f"  分红数据: {'✅' if data['dividend_data'] else '❌'}")
    
    print(f"\n{'='*60}")
    print("🎉 所有数据获取完成！")
    print(f"{'='*60}")
    print(f"\n📂 缓存目录: {cache_dir}")
    print(f"📝 下一步: 运行 update_reports.py 更新调研报告\n")

if __name__ == "__main__":
    main()
