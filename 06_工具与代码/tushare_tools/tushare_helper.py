#!/usr/bin/env python3
"""
Tushare Pro A股数据获取工具
参考 weekly_harness 项目的数据获取模式
功能：获取A股公司财务数据、财报、估值指标等
"""
import sys
import time
import pandas as pd
from pathlib import Path
from typing import Optional, Dict, Any

# 添加项目路径
_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))

try:
    import tushare as ts
    from config import tushare_cfg
except ImportError as e:
    print(f"❌ 导入失败: {e}")
    print("请先安装依赖: pip install tushare pandas")
    sys.exit(1)

# 初始化 Tushare Pro API
def init_pro():
    """初始化 Tushare Pro API"""
    if not tushare_cfg.token:
        print("❌ 错误: TUSHARE_TOKEN 未配置")
        print("请编辑 dayOne/.env 文件，设置正确的 Tushare Pro token")
        print("Token 获取地址: https://tushare.pro/register")
        sys.exit(1)
    
    try:
        pro = ts.pro_api(tushare_cfg.token)
        # 测试连接
        test_df = pro.trade_cal(exchange='SSE', start_date='20260101', end_date='20260105')
        if test_df is not None and not test_df.empty:
            print("✅ Tushare Pro API 连接成功")
            return pro
        else:
            print("❌ Tushare Pro API 连接失败: 无法获取数据")
            sys.exit(1)
    except Exception as e:
        print(f"❌ Tushare Pro API 初始化失败: {e}")
        sys.exit(1)


def rate_limit_wait():
    """简单的速率限制"""
    time.sleep(60 / tushare_cfg.requests_per_minute)


def get_stock_basic_info(pro, ts_code: str) -> Optional[Dict[str, Any]]:
    """
    获取股票基本信息
    :param pro: Tushare Pro API 实例
    :param ts_code: 股票代码（如 600519.SH, 000858.SZ）
    :return: 股票基本信息字典
    """
    try:
        # 获取股票基本信息
        basic_df = pro.stock_basic(ts_code=ts_code, fields='ts_code,symbol,name,area,industry,list_date,market,list_status')
        if basic_df is None or basic_df.empty:
            print(f"⚠️  未找到股票: {ts_code}")
            return None
        
        basic_info = basic_df.iloc[0].to_dict()
        
        # 获取最新估值指标（自动回溯到最近交易日）
        from datetime import datetime, timedelta
        daily_basic_df = None
        for offset in range(7):  # 回溯最多7天
            check_date = (datetime.now() - timedelta(days=offset)).strftime('%Y%m%d')
            daily_basic_df = pro.daily_basic(ts_code=ts_code, trade_date=check_date,
                                              fields='ts_code,trade_date,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,circ_mv')
            if daily_basic_df is not None and not daily_basic_df.empty:
                break
        
        if daily_basic_df is not None and not daily_basic_df.empty:
            basic_info.update(daily_basic_df.iloc[0].to_dict())
        
        return basic_info
    except Exception as e:
        print(f"❌ 获取股票基本信息失败: {e}")
        return None


def get_financial_data(pro, ts_code: str, year: int, report_type: str = 'annual') -> Optional[Dict[str, Any]]:
    """
    获取财务指标数据
    :param pro: Tushare Pro API 实例
    :param ts_code: 股票代码
    :param year: 年份（如 2025）
    :param report_type: 'annual' 年报 或 'quarterly' 季报
    :return: 财务指标字典
    """
    try:
        start_date = f"{year}0101"
        end_date = f"{year+1}1231"  # 扩展到下一年，确保能获取到年报
        
        # 获取利润表（指定字段）
        income_df = pro.income(ts_code=ts_code, start_date=start_date, end_date=end_date,
                               fields='ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,net_profit,n_income_attr_p')
        income_data = None
        if income_df is not None and not income_df.empty:
            # 取年报数据（end_date 为 YYYY1231）
            income_df['end_date_str'] = income_df['end_date'].astype(str).str[:8]
            annual_rows = income_df[income_df['end_date_str'] == f"{year}1231"]
            if not annual_rows.empty:
                # 如果有多个公告，取最新的（ann_date 最大的）
                annual_rows = annual_rows.sort_values('ann_date', ascending=False)
                income_data = annual_rows.iloc[0].to_dict()
        
        # 获取现金流量表（指定字段：OCF + CapEx，自行计算FCF）
        cashflow_df = pro.cashflow(ts_code=ts_code, start_date=start_date, end_date=end_date,
                                   fields='ts_code,ann_date,f_ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta')
        cashflow_data = None
        if cashflow_df is not None and not cashflow_df.empty:
            cashflow_df['end_date_str'] = cashflow_df['end_date'].astype(str).str[:8]
            annual_rows = cashflow_df[cashflow_df['end_date_str'] == f"{year}1231"]
            if not annual_rows.empty:
                annual_rows = annual_rows.sort_values('ann_date', ascending=False)
                cashflow_data = annual_rows.iloc[0].to_dict()
        
        # 获取资产负债表（指定字段）
        balance_df = pro.balancesheet(ts_code=ts_code, start_date=start_date, end_date=end_date,
                                     fields='ts_code,ann_date,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,cap_rese')
        balance_data = None
        if balance_df is not None and not balance_df.empty:
            balance_df['end_date_str'] = balance_df['end_date'].astype(str).str[:8]
            annual_rows = balance_df[balance_df['end_date_str'] == f"{year}1231"]
            if not annual_rows.empty:
                annual_rows = annual_rows.sort_values('ann_date', ascending=False)
                balance_data = annual_rows.iloc[0].to_dict()
        
        # 合并数据
        result = {
            'ts_code': ts_code,
            'year': year,
            'income': income_data,
            'cashflow': cashflow_data,
            'balance': balance_data
        }
        
        return result
    except Exception as e:
        print(f"❌ 获取财务数据失败 ({ts_code}, {year}): {e}")
        import traceback
        traceback.print_exc()
        return None


def get_dividend_data(pro, ts_code: str, start_year: int = 2020) -> Optional[pd.DataFrame]:
    """
    获取分红数据
    :param pro: Tushare Pro API 实例
    :param ts_code: 股票代码
    :param start_year: 起始年份
    :return: 分红数据 DataFrame
    """
    try:
        start_date = f"{start_year}0101"
        dividend_df = pro.dividend(ts_code=ts_code, start_date=start_date,
                                   fields='ts_code,end_date,div_proc,stk_bo_rate,stk_bo_price,net_profit,div_paydate,deliver_date')
        return dividend_df
    except Exception as e:
        print(f"❌ 获取分红数据失败: {e}")
        return None


def format_financial_report(data: Dict[str, Any]) -> str:
    """格式化财务报告为 Markdown 格式的字符串"""
    if not data:
        return "❌ 无有效数据"
    
    ts_code = data.get('ts_code', 'N/A')
    year = data.get('year', 'N/A')
    
    report = f"# {ts_code} {year}年 财务数据\n\n"
    
    # 利润表
    income = data.get('income')
    if income:
        report += "## 利润表（关键指标）\n\n"
        report += f"- 营业收入: {income.get('revenue', 'N/A')} 元\n"
        report += f"- 营业成本: {income.get('oper_cost', 'N/A')} 元\n"
        report += f"- 营业总收入: {income.get('total_revenue', 'N/A')} 元\n"
        report += f"- 利润总额: {income.get('total_profit', 'N/A')} 元\n"
        report += f"- 净利润: {income.get('net_profit', 'N/A')} 元\n"
        report += f"- 归母净利润: {income.get('n_income_attr_p', 'N/A')} 元\n\n"
    
    # 现金流量表
    cashflow = data.get('cashflow')
    if cashflow:
        report += "## 现金流量表（关键指标）\n\n"
        report += f"- 经营活动现金流净额: {cashflow.get('n_cashflow_act', 'N/A')} 元\n"
        report += f"- 投资活动现金流净额: {cashflow.get('net_invest_cashflow', 'N/A')} 元\n"
        report += f"- 筹资活动现金流净额: {cashflow.get('net_fin_cashflow', 'N/A')} 元\n"
        report += f"- 自由现金流: {cashflow.get('free_cashflow', 'N/A')} 元\n\n"
    
    # 资产负债表
    balance = data.get('balance')
    if balance:
        report += "## 资产负债表（关键指标）\n\n"
        report += f"- 总资产: {balance.get('total_assets', 'N/A')} 元\n"
        report += f"- 总负债: {balance.get('total_liab', 'N/A')} 元\n"
        report += f"- 股东权益合计: {balance.get('total_hldr_eqy_inc_min_int', 'N/A')} 元\n"
        report += f"- 资本公积: {balance.get('cap_rese', 'N/A')} 元\n\n"
    
    return report


def main():
    """主函数：示例用法"""
    print("=" * 60)
    print("Tushare Pro A股数据获取工具")
    print("=" * 60)
    
    # 初始化 API
    pro = init_pro()
    
    # 示例：获取贵州茅台（600519.SH）的数据
    ts_code = "600519.SH"  # 贵州茅台
    print(f"\n📊 获取 {ts_code} 的数据...")
    
    # 1. 获取基本信息
    print("\n1️⃣  基本信息:")
    basic_info = get_stock_basic_info(pro, ts_code)
    if basic_info:
        for key, value in basic_info.items():
            print(f"  {key}: {value}")
    
    # 2. 获取2025年财务数据
    print(f"\n2️⃣  2025年财务数据:")
    financial_data = get_financial_data(pro, ts_code, 2025)
    if financial_data:
        print(format_financial_report(financial_data))
    
    # 3. 获取分红数据
    print(f"\n3️⃣  分红数据 (2020-2026):")
    dividend_df = get_dividend_data(pro, ts_code, start_year=2020)
    if dividend_df is not None and not dividend_df.empty:
        print(dividend_df.to_string())
    
    print("\n✅ 数据获取完成")


if __name__ == "__main__":
    main()
