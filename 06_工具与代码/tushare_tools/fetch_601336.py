#!/usr/bin/env python3
"""
获取新华保险(601336.SH)全量数据
"""
import json
import sys
import time
from pathlib import Path

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))

from tushare_helper import init_pro, get_stock_basic_info, get_financial_data, get_dividend_data, rate_limit_wait

# 输出目录
OUTPUT_DIR = _PROJ.parent / "cache" / "601336"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def save_json(data, filename):
    with open(OUTPUT_DIR / filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)
    print(f"  ✅ 保存: {filename}")


def fetch_all():
    pro = init_pro()
    ts_code = "601336.SH"

    # 1. 基本信息 + 最新估值
    print("\n📊 1. 获取基本信息...")
    basic = get_stock_basic_info(pro, ts_code)
    if basic:
        save_json(basic, "basic_info.json")
        print(f"   股票名: {basic.get('name')}, 行业: {basic.get('industry')}")
        print(f"   PE_TTM: {basic.get('pe_ttm')}, PB: {basic.get('pb')}, 股息率: {basic.get('dv_ttm')}")
        print(f"   总市值: {basic.get('total_mv')}, 流通市值: {basic.get('circ_mv')}")
    rate_limit_wait()

    # 2. 获取历年财务数据（2020-2025）
    for year in [2020, 2021, 2022, 2023, 2024, 2025]:
        print(f"\n📊 2. 获取 {year} 年财务数据...")
        data = get_financial_data(pro, ts_code, year)
        if data:
            save_json(data, f"financial_{year}.json")
            income = data.get('income', {})
            cf = data.get('cashflow', {})
            balance = data.get('balance', {})
            if income:
                print(f"   营收: {income.get('total_revenue')}, 归母净利: {income.get('n_income_attr_p')}")
            if cf:
                print(f"   OCF: {cf.get('n_cashflow_act')}")
            if balance:
                print(f"   总资产: {balance.get('total_assets')}, 净资产: {balance.get('total_hldr_eqy_inc_min_int')}")
        rate_limit_wait()

    # 3. 获取分红数据
    print(f"\n📊 3. 获取分红数据...")
    div_df = get_dividend_data(pro, ts_code, start_year=2015)
    if div_df is not None and not div_df.empty:
        div_data = div_df.to_dict(orient='records')
        save_json(div_data, "dividend.json")
        print(f"   分红记录数: {len(div_data)}")
        for d in div_data[-5:]:
            print(f"   {d.get('end_date')}: 每股 {d.get('stk_bo_rate')} 元, 支付日 {d.get('div_paydate')}")

    # 4. 获取历史PB/PE（通过 daily_basic 获取年末数据）
    print(f"\n📊 4. 获取历史年末估值数据...")
    valuation_history = []
    for year in [2019, 2020, 2021, 2022, 2023, 2024, 2025]:
        # 尝试获取每年12月最后几个交易日的估值数据
        for day in [31, 30, 29, 28, 27, 26, 25]:
            trade_date = f"{year}{12:02d}{day:02d}"
            try:
                val_df = pro.daily_basic(
                    ts_code=ts_code,
                    trade_date=trade_date,
                    fields='ts_code,trade_date,pe_ttm,pb,ps_ttm,dv_ttm,total_mv'
                )
                if val_df is not None and not val_df.empty:
                    record = val_df.iloc[0].to_dict()
                    valuation_history.append(record)
                    print(f"   {trade_date}: PE={record.get('pe_ttm')}, PB={record.get('pb')}, MV={record.get('total_mv')}")
                    break
            except:
                pass
        rate_limit_wait()

    if valuation_history:
        save_json(valuation_history, "valuation_history.json")

    print("\n✅ 全部数据获取完成！")


if __name__ == "__main__":
    fetch_all()
