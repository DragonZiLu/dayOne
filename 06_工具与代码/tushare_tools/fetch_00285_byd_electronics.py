#!/usr/bin/env python3
"""比亚迪电子(00285.HK) 深度调研数据拉取

Tushare 港股接口：
  hk_basic / hk_daily（行情）
  hk_income / hk_balancesheet / hk_cashflow（三表，CNY 计价）
  hk_fina_indicator（财务指标，含 pe_ttm/pb_ttm 快照——不可靠，仅参考）

用法: python3 fetch_00285_byd_electronics.py
输出: cache/00285.HK_research_data.json
"""
import sys
import json
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import tushare_cfg
import tushare as ts

PRO = ts.pro_api(tushare_cfg.token)
TS_CODE = '00285.HK'
CACHE = Path(__file__).resolve().parent / 'cache'
if not CACHE.is_dir():
    CACHE.mkdir(parents=True)

START, END = '20070101', '20261231'


def to_wide(df, value_col='ind_value'):
    if df is None or df.empty:
        return pd.DataFrame()
    d = df.copy()
    d['end_date'] = d['end_date'].astype(str)
    p = d.pivot_table(index='end_date', columns='ind_name', values=value_col, aggfunc='first')
    return p.sort_index()


def main():
    out = {'ts_code': TS_CODE, 'name': '比亚迪电子', 'generated_at': pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}

    print('1) 基本信息')
    basic = PRO.hk_basic()
    out['basic'] = basic[basic.ts_code == TS_CODE].to_dict('records')

    print('2) 财务指标')
    fi = PRO.hk_fina_indicator(ts_code=TS_CODE, start_date=START, end_date=END)
    fi = fi.sort_values('end_date')
    out['fina_indicator'] = fi.to_dict('records')
    fi[['end_date', 'operate_income', 'holder_profit', 'roe_avg', 'gross_profit_ratio',
        'net_profit_ratio', 'debt_asset_ratio', 'netcash_operate', 'ocf_sales',
        'divi_ratio', 'current_ratio', 'equity_multiplier', 'bps', 'basic_eps',
        'issued_common_shares']].to_csv(CACHE / '00285_fina_indicator.csv', index=False)

    print('3) 利润表')
    inc = to_wide(PRO.hk_income(ts_code=TS_CODE, start_date=START, end_date=END))
    out['income_wide'] = inc.to_dict()
    inc.to_csv(CACHE / '00285_income_wide.csv')

    print('4) 资产负债表')
    bs = to_wide(PRO.hk_balancesheet(ts_code=TS_CODE, start_date=START, end_date=END))
    out['balancesheet_wide'] = bs.to_dict()
    bs.to_csv(CACHE / '00285_balancesheet_wide.csv')

    print('5) 现金流量表')
    cf = to_wide(PRO.hk_cashflow(ts_code=TS_CODE, start_date=START, end_date=END))
    out['cashflow_wide'] = cf.to_dict()
    cf.to_csv(CACHE / '00285_cashflow_wide.csv')

    print('6) 日线')
    px = PRO.hk_daily(ts_code=TS_CODE, start_date='20100101', end_date='20261231')
    px = px.sort_values('trade_date')
    out['daily_last'] = px.tail(10).to_dict('records')
    px.to_csv(CACHE / '00285_daily.csv', index=False)

    print('7) 分红')
    try:
        dv = PRO.hk_dividend(ts_code=TS_CODE)
        out['dividend'] = dv.to_dict('records')
    except Exception as e:
        print('  分红接口失败:', str(e)[:120])

    outpath = CACHE / f'{TS_CODE}_research_data.json'
    outpath.write_text(json.dumps(out, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    print(f'✅ 已保存 {outpath}')
    print(f'   年报期数: {len(inc)}  最新: {inc.index[-1]}')
    print(f'   股价区间: {px.trade_date.iloc[0]} ~ {px.trade_date.iloc[-1]}, 最新收盘 {px.close.iloc[-1]}')


if __name__ == '__main__':
    main()
