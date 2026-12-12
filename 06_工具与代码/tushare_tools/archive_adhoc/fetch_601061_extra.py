#!/usr/bin/env python3
"""中信金属 601061.SH —— 月度价格序列 + 十大股东 + 股东户数 + 近5年同行估值"""
import sys, json
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro, rate_limit_wait

pro = init_pro()
TS = '601061.SH'
OUT = Path('/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache/601061_SH_extra.json')
res = {}

# 1. 月末收盘 + 估值
print('=== 1. 月度序列 ===')
df = pro.daily_basic(ts_code=TS, start_date='20230410', end_date='20261101',
    fields='ts_code,trade_date,close,pe_ttm,pb,dv_ttm,total_mv')
rows = sorted(df.to_dict('records'), key=lambda r: r['trade_date'])
monthly = {}
for r in rows:
    monthly[r['trade_date'][:6]] = r
for m in sorted(monthly):
    r = monthly[m]
    print(f"  {m}: close={r['close']:.2f} PE={r['pe_ttm']} PB={r['pb']:.2f} MV={r['total_mv']/1e4:.0f}亿")
res['monthly'] = {m: {'date': r['trade_date'], 'close': round(r['close'],2), 'pe': r['pe_ttm'],
                      'pb': round(r['pb'],2), 'mv_yi': round(r['total_mv']/1e4,1)} for m, r in monthly.items()}

# 2. 十大股东
print('\n=== 2. top10 holders ===')
try:
    h = pro.top10_holders(ts_code=TS, end_date='20260630', fields='ts_code,end_date,holder_name,hold_amount,hold_ratio')
    if h is not None and not h.empty:
        res['top10'] = h.to_dict('records')
        for r in h.to_dict('records'):
            print(f"  {r['holder_name']}: {r['hold_amount']/1e8:.2f}亿股 {r['hold_ratio']}%")
except Exception as e:
    print('  warn', e)

# 3. 股东户数
print('\n=== 3. holder number ===')
try:
    hn = pro.stk_holdernumber(ts_code=TS, start_date='20230601', end_date='20261101')
    if hn is not None and not hn.empty:
        for r in hn.sort_values('end_date').to_dict('records'):
            print(f"  {r.get('end_date')}: {r.get('holder_num')}")
        res['holder_num'] = hn.to_dict('records')
except Exception as e:
    print('  warn', e)

# 4. 西部超导 持股（688122）
print('\n=== 4. 西部超导 stake ===')
try:
    h2 = pro.top10_holders(ts_code='688122.SH', end_date='20260630', fields='ts_code,end_date,holder_name,hold_amount,hold_ratio')
    if h2 is not None and not h2.empty:
        for r in h2.to_dict('records'):
            if '中信' in str(r.get('holder_name')):
                print(f"  {r['holder_name']}: {r['hold_amount']/1e8:.2f}亿股 {r['hold_ratio']}%")
                res.setdefault('west_super', []).append(r)
except Exception as e:
    print('  warn', e)

# 5. 艾芬豪/紫金等对照：铜价相关ETF? 略

with open(OUT,'w') as f:
    json.dump(res, f, ensure_ascii=False, indent=2, default=str)
print(f'\n💾 saved: {OUT}')
