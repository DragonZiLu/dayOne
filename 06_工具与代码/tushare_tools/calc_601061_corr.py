#!/usr/bin/env python3
"""中信金属 vs 西部超导 / 紫金矿业 / 洛阳钼业 / 五矿资源(A) 月度收益相关性"""
import sys, json, math
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro, rate_limit_wait

pro = init_pro()
CODES = {'601061.SH':'中信金属','688122.SH':'西部超导','601899.SH':'紫金矿业',
         '603993.SH':'洛阳钼业','600362.SH':'江西铜业','000630.SZ':'铜陵有色'}
START, END = '20230410', '20261101'

monthly = {}
for c in CODES:
    rate_limit_wait()
    d = pro.daily_basic(ts_code=c, start_date=START, end_date=END, fields='trade_date,close')
    if d is None or d.empty:
        continue
    rows = sorted(d.to_dict('records'), key=lambda r: r['trade_date'])
    m = {}
    for r in rows:
        m[r['trade_date'][:6]] = float(r['close'])
    monthly[c] = m

months = sorted(set.intersection(*[set(v) for v in monthly.values()]))
print(f'共同月份: {len(months)}  {months[0]}~{months[-1]}')

rets = {}
for c, m in monthly.items():
    rs = []
    for i in range(1, len(months)):
        rs.append(m[months[i]]/m[months[i-1]] - 1)
    rets[c] = rs

def corr(a, b):
    n = len(a); ma = sum(a)/n; mb = sum(b)/n
    va = sum((x-ma)**2 for x in a); vb = sum((x-mb)**2 for x in b)
    cov = sum((a[i]-ma)*(b[i]-mb) for i in range(n))
    return cov/math.sqrt(va*vb)

print('\n月度收益相关性（vs 中信金属）')
for c, name in CODES.items():
    if c in rets:
        print(f'  {name:8s} {c}: ρ={corr(rets["601061.SH"], rets[c]):+.3f}')
print('\n年化波动率:')
for c, name in CODES.items():
    if c in rets:
        r = rets[c]; mu = sum(r)/len(r)
        sd = math.sqrt(sum((x-mu)**2 for x in r)/(len(r)-1))
        print(f'  {name:8s}: {sd*math.sqrt(12)*100:.1f}%')
print('\n累计涨幅:')
for c, name in CODES.items():
    if c in rets:
        tot = 1.0
        for x in rets[c]: tot *= (1+x)
        print(f'  {name:8s}: {(tot-1)*100:+.1f}%')
