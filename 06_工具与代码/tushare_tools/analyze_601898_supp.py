#!/usr/bin/env python3
"""中煤能源 补充：含少数股东净利 / 分红明细 / 分部与经营数据"""
import sys, json
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro, rate_limit_wait

BASE = Path('/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache')
TS = '601898.SH'


def yi(v, nd=2):
    try:
        return round(float(v) / 1e8, nd)
    except (TypeError, ValueError):
        return None


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


d = json.loads((BASE / f'{TS}_research_data.json').read_text())
pro = init_pro()

print('=' * 96)
print('一、净利润拆解：归母 vs 少数股东损益（亿元）')
print('=' * 96)
for period in ['20191231', '20201231', '20211231', '20221231', '20231231', '20241231', '20251231',
               '20260930', '20250930', '20260630', '20260331']:
    rate_limit_wait()
    df = pro.income(ts_code=TS, period=period,
                    fields='ts_code,end_date,total_revenue,revenue,oper_cost,operate_profit,'
                           'total_profit,n_income,n_income_attr_p,minority_int,'
                           'sell_exp,admin_exp,fin_exp,rd_exp,assets_impair_loss')
    if df is None or df.empty:
        print(f'  {period}: 无数据')
        continue
    r = df.sort_values('end_date').iloc[-1]
    ni_t = num(r.get('n_income'))
    ni_p = num(r.get('n_income_attr_p'))
    mi = round(100 * (1 - ni_p / ni_t), 1) if (ni_t and ni_p) else None
    print(f"  {period}: 营收 {yi(r.get('revenue')):>9} 归母 {yi(ni_p):>9} 含少数 {yi(ni_t):>9} "
          f"少数占比 {mi if mi is not None else '-':>5}%  毛利率 "
          f"{round(100*(1-num(r.get('oper_cost'))/num(r.get('revenue'))),1) if r.get('oper_cost') else '-'}%  "
          f"减值 {yi(r.get('assets_impair_loss'))}")

print()
print('=' * 96)
print('二、分红明细（原始记录）')
print('=' * 96)
div = d.get('dividend_data') or []
print(f'  记录数 {len(div)}；样例键：{list(div[0].keys()) if div else "无"}')
seen = set()
for r in div[:80]:
    key = (r.get('end_date'), r.get('div_proc'))
    if key in seen:
        continue
    seen.add(key)
    print(f"  end_date={r.get('end_date')} proc={r.get('div_proc')} "
          f"cash_div={r.get('cash_div')} cash_div_tax={r.get('cash_div_tax')} stk_div={r.get('stk_div')} "
          f"paydate={r.get('div_paydate')}")

print()
print('=' * 96)
print('三、近5年股价/估值尾部数据')
print('=' * 96)
df = pro.daily_basic(ts_code=TS, start_date='20260101', end_date='20261030',
                     fields='trade_date,close,pe_ttm,pb,dv_ttm,total_mv')
df = df.sort_values('trade_date')
for _, r in df.tail(8).iterrows():
    print(f"  {r['trade_date']} close={r['close']} pe={r['pe_ttm']} pb={r['pb']} "
          f"dv={r['dv_ttm']}% mv={r['total_mv']/1e4:.0f}亿")
