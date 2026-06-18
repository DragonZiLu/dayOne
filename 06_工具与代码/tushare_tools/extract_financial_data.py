#!/usr/bin/env python3
"""
从 Tushare API 缓存数据中提取财务数据，生成 Markdown 表格
用于更新深度调研报告
"""
import sys
import json
from pathlib import Path

# 添加项目路径
_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))

def load_cached_data(cache_dir: Path, ts_code: str) -> dict:
    """加载缓存的研究数据"""
    cache_file = cache_dir / f"{ts_code}_research_data.json"
    if not cache_file.exists():
        print(f"❌ 缓存文件不存在: {cache_file}")
        return None
    
    with open(cache_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    print(f"✅ 已加载缓存数据: {cache_file}")
    return data

def extract_financial_data(data: dict, years: list) -> dict:
    """
    提取财务数据
    :param data: 研究数据字典
    :param years: 年份列表
    :return: 结构化的财务数据字典
    """
    result = {
        'years': years,
        'revenue': {},  # 营收
        'net_profit': {},  # 净利润
        'oper_cashflow': {},  # 经营现金流
        'free_cashflow': {},  # 自由现金流 = OCF - CapEx（手动计算）
        'capex': {},  # 资本开支
        'total_assets': {},  # 总资产
        'total_equity': {}  # 股东权益
    }
    
    # JSON 中的年份键是字符串格式
    financial_data = data.get('financial_data', {})
    
    for year in years:
        year_str = str(year)  # 转换为字符串
        if year_str not in financial_data:
            continue
        
        year_data = financial_data[year_str]
        
        # 利润表
        if year_data.get('income'):
            income = year_data['income']
            result['revenue'][year] = income.get('total_revenue', income.get('revenue', None))
            result['net_profit'][year] = income.get('n_income_attr_p', income.get('net_profit', None))
        
        # 现金流量表
        if year_data.get('cashflow'):
            cashflow = year_data['cashflow']
            ocf = cashflow.get('n_cashflow_act', None)
            capex = cashflow.get('c_pay_acq_const_fiolta', None)
            result['oper_cashflow'][year] = ocf
            result['capex'][year] = capex
            # FCF = OCF - CapEx（CapEx为正数表示支出）
            if ocf is not None and capex is not None:
                result['free_cashflow'][year] = float(ocf) - float(capex)
            else:
                result['free_cashflow'][year] = None
        
        # 资产负债表
        if year_data.get('balance'):
            balance = year_data['balance']
            result['total_assets'][year] = balance.get('total_assets', None)
            result['total_equity'][year] = balance.get('total_hldr_eqy_inc_min_int', None)
    
    return result

def format_financial_table_markdown(data: dict) -> str:
    """
    格式化财务数据为 Markdown 表格
    :param data: 结构化的财务数据字典
    :return: Markdown 表格字符串
    """
    years = data['years']
    
    # 构建 Markdown 表格
    # 表头
    table = "| 指标 |"
    for year in years:
        table += f" {year} |"
    table += "\n|------|"
    for _ in years:
        table += "---------|"
    table += "\n"
    
    # 营收(亿)
    table += "| 营收(亿) |"
    for year in years:
        val = data['revenue'].get(year, None)
        if val and val != 'NaN':
            val = float(val) / 100000000  # 转换为亿
            table += f" {val:.2f} |"
        else:
            table += " N/A |"
    table += "\n"
    
    # 净利润(亿)
    table += "| 净利润(亿) |"
    for year in years:
        val = data['net_profit'].get(year, None)
        if val and val != 'NaN':
            val = float(val) / 100000000  # 转换为亿
            table += f" {val:.2f} |"
        else:
            table += " N/A |"
    table += "\n"
    
    # 经营现金流(亿)
    table += "| 经营现金流(亿) |"
    for year in years:
        val = data['oper_cashflow'].get(year, None)
        if val and val != 'NaN':
            val = float(val) / 100000000  # 转换为亿
            table += f" {val:.2f} |"
        else:
            table += " N/A |"
    table += "\n"
    
    # 自由现金流(亿)
    table += "| 自由现金流(亿) |"
    for year in years:
        val = data['free_cashflow'].get(year, None)
        if val and val != 'NaN':
            val = float(val) / 100000000  # 转换为亿
            table += f" {val:.2f} |"
        else:
            table += " N/A |"
    table += "\n"
    
    # 总资产(亿)
    table += "| 总资产(亿) |"
    for year in years:
        val = data['total_assets'].get(year, None)
        if val and val != 'NaN':
            val = float(val) / 100000000  # 转换为亿
            table += f" {val:.2f} |"
        else:
            table += " N/A |"
    table += "\n"
    
    # 股东权益(亿)
    table += "| 股东权益(亿) |"
    for year in years:
        val = data['total_equity'].get(year, None)
        if val and val != 'NaN':
            val = float(val) / 100000000  # 转换为亿
            table += f" {val:.2f} |"
        else:
            table += " N/A |"
    table += "\n"
    
    return table

def main():
    """主函数：提取财务数据并生成 Markdown 表格"""
    print("="*60)
    print("📊 提取 Tushare API 财务数据 - 生成 Markdown 表格")
    print("="*60)
    
    # 缓存目录
    cache_dir = _PROJ / "cache"
    if not cache_dir.exists():
        print(f"❌ 缓存目录不存在: {cache_dir}")
        return False
    
    # 定义要处理的股票
    stocks = [
        ("600519.SH", "贵州茅台"),
        ("600941.SH", "中国移动")
    ]
    
    # 处理每只股票
    for ts_code, name in stocks:
        print(f"\n{'='*60}")
        print(f"📊 处理: {name} ({ts_code})")
        print(f"{'='*60}")
        
        # 加载缓存数据
        data = load_cached_data(cache_dir, ts_code)
        if not data:
            print(f"⚠️  跳过 {name}")
            continue
        
        # 提取财务数据（2020-2025）
        years = list(range(2020, 2026))
        financial_data = extract_financial_data(data, years)
        
        # 生成 Markdown 表格
        markdown_table = format_financial_table_markdown(financial_data)
        
        # 保存到文件
        output_file = cache_dir / f"{ts_code}_financial_table.md"
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(markdown_table)
        
        print(f"✅ Markdown 表格已生成: {output_file}")
        print(f"\n{markdown_table}")
    
    print(f"\n{'='*60}")
    print("🎉 财务数据提取完成！")
    print(f"{'='*60}")
    print(f"\n📂 输出文件:")
    print(f"  1. {cache_dir / '600519.SH_financial_table.md'}")
    print(f"  2. {cache_dir / '600941.SH_financial_table.md'}")
    print(f"\n📝 下一步: 将 Markdown 表格复制到深度调研报告中")

if __name__ == "__main__":
    main()
