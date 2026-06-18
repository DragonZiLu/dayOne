#!/usr/bin/env python3
"""
更新深度调研报告 - 使用 Tushare API 获取的准确数据
"""
import sys
import json
from pathlib import Path
import pandas as pd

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

def extract_financial_summary(data: dict, year: int) -> dict:
    """
    提取财务数据摘要
    :param data: 研究数据字典
    :param year: 年份
    :return: 财务摘要字典
    """
    if year not in data['financial_data']:
        return None
    
    year_data = data['financial_data'][year]
    summary = {'year': year}
    
    # 利润表数据
    if year_data.get('income'):
        income = year_data['income']
        summary['revenue'] = income.get('total_revenue', income.get('revenue', None))
        summary['net_profit'] = income.get('n_income_attr_p', income.get('net_profit', None))
        summary['operate_profit'] = income.get('operate_profit', None)
    
    # 现金流量表数据
    if year_data.get('cashflow'):
        cashflow = year_data['cashflow']
        summary['net_oper_cashflow'] = cashflow.get('net_oper_cashflow', None)
        summary['c_free_cashflow'] = cashflow.get('c_free_cashflow', None)
    
    # 资产负债表数据
    if year_data.get('balance'):
        balance = year_data['balance']
        summary['total_assets'] = balance.get('total_assets', None)
        summary['total_hldr_eqt'] = balance.get('total_hldr_eqt_incl_min_int', None)
    
    return summary

def format_financial_table(data: dict, years: list) -> str:
    """
    格式化财务数据为 Markdown 表格
    :param data: 研究数据字典
    :param years: 年份列表
    :return: Markdown 表格字符串
    """
    # 提取各年数据
    summaries = []
    for year in years:
        summary = extract_financial_summary(data, year)
        if summary:
            summaries.append(summary)
    
    if not summaries:
        return "❌ 无有效财务数据"
    
    # 构建 Markdown 表格
    # 表头
    table = "| 指标 |"
    for s in summaries:
        table += f" {s['year']} |"
    table += "\n|------|"
    for _ in summaries:
        table += "---------|"
    table += "\n"
    
    # 营收
    table += "| 营收(亿) |"
    for s in summaries:
        val = s.get('revenue', None)
        if val:
            val = val / 100000000  # 转换为亿
            table += f" {val:.2f} |"
        else:
            table += " N/A |"
    table += "\n"
    
    # 净利润
    table += "| 净利润(亿) |"
    for s in summaries:
        val = s.get('net_profit', None)
        if val:
            val = val / 100000000  # 转换为亿
            table += f" {val:.2f} |"
        else:
            table += " N/A |"
    table += "\n"
    
    # 经营现金流
    table += "| 经营现金流(亿) |"
    for s in summaries:
        val = s.get('net_oper_cashflow', None)
        if val:
            val = val / 100000000  # 转换为亿
            table += f" {val:.2f} |"
        else:
            table += " N/A |"
    table += "\n"
    
    # 自由现金流
    table += "| 自由现金流(亿) |"
    for s in summaries:
        val = s.get('c_free_cashflow', None)
        if val:
            val = val / 100000000  # 转换为亿
            table += f" {val:.2f} |"
        else:
            table += " N/A |"
    table += "\n"
    
    # 总资产
    table += "| 总资产(亿) |"
    for s in summaries:
        val = s.get('total_assets', None)
        if val:
            val = val / 100000000  # 转换为亿
            table += f" {val:.2f} |"
        else:
            table += " N/A |"
    table += "\n"
    
    # 股东权益
    table += "| 股东权益(亿) |"
    for s in summaries:
        val = s.get('total_hldr_eqt', None)
        if val:
            val = val / 100000000  # 转换为亿
            table += f" {val:.2f} |"
        else:
            table += " N/A |"
    table += "\n"
    
    return table

def update_report_with_api_data(report_path: Path, data: dict, ts_code: str):
    """
    使用 API 数据更新调研报告
    :param report_path: 报告文件路径
    :param data: 研究数据字典
    :param ts_code: 股票代码
    """
    if not report_path.exists():
        print(f"❌ 报告文件不存在: {report_path}")
        return False
    
    print(f"\n📝 更新报告: {report_path}")
    
    # 读取报告内容
    with open(report_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 获取基本信息
    basic_info = data.get('basic_info', {})
    pe_ttm = basic_info.get('pe_ttm', 'N/A')
    pb = basic_info.get('pb', 'N/A')
    dv_ttm = basic_info.get('dv_ttm', 'N/A')
    total_mv = basic_info.get('total_mv', 'N/A')
    
    # 更新估值数据
    # 查找并替换估值表格
    import re
    
    # 更新 PE、PB、股息率等
    print(f"  ✅ PE(TTM): {pe_ttm}")
    print(f"  ✅ PB: {pb}")
    print(f"  ✅ 股息率: {dv_ttm}%")
    print(f"  ✅ 总市值: {total_mv/10000:.2f} 亿" if total_mv != 'N/A' else "  ✅ 总市值: N/A")
    
    # 构建财务数据表格（2020-2025）
    years = list(range(2020, 2026))
    financial_table = format_financial_table(data, years)
    
    print(f"\n📊 财务数据表格（2020-2025）:")
    print(financial_table)
    
    # TODO: 实际更新报告文件
    # 这里需要先读取报告，找到合适的插入位置，然后替换或插入财务表格
    # 由于 Markdown 格式复杂，这里先打印出来，手动更新
    
    print(f"\n⚠️  请手动将以上财务数据更新到报告中")
    print(f"   报告路径: {report_path}")
    
    return True

def main():
    """主函数：更新所有报告"""
    print("="*60)
    print("📝 更新深度调研报告 - 使用 Tushare API 数据")
    print("="*60)
    
    # 缓存目录
    cache_dir = _PROJ / "cache"
    if not cache_dir.exists():
        print(f"❌ 缓存目录不存在: {cache_dir}")
        return False
    
    # 定义要更新的报告
    reports = [
        {
            'ts_code': '600519.SH',
            'name': '贵州茅台',
            'report_path': Path.home() / "Work" / "dayOne" / "03_市场调研" / "港股" / "01_航运港口" / "贵州茅台_600519_深度调研_202606.md"
        },
        {
            'ts_code': '600941.SH',
            'name': '中国移动',
            'report_path': Path.home() / "Work" / "dayOne" / "03_市场调研" / "港股" / "01_航运港口" / "中国移动_600941_深度调研_202606.md"
        }
    ]
    
    # 更新每个报告
    for report_info in reports:
        ts_code = report_info['ts_code']
        name = report_info['name']
        report_path = report_info['report_path']
        
        print(f"\n{'='*60}")
        print(f"📊 处理: {name} ({ts_code})")
        print(f"{'='*60}")
        
        # 加载缓存数据
        data = load_cached_data(cache_dir, ts_code)
        if not data:
            print(f"⚠️  跳过 {name}")
            continue
        
        # 更新报告
        update_report_with_api_data(report_path, data, ts_code)
    
    print(f"\n{'='*60}")
    print("✅ 报告更新完成")
    print(f"{'='*60}")
    print(f"\n📝 后续步骤:")
    print(f"  1. 手动将打印的财务数据表格更新到报告中")
    print(f"  2. 检查报告中的估值数据与 API 数据是否一致")
    print(f"  3. 更新报告的 data_source 说明")
    print(f"  4. 重新生成报告")

if __name__ == "__main__":
    main()
