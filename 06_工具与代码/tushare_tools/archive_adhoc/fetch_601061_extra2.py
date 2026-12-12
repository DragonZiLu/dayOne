#!/usr/bin/env python3
"""中信金属 601061.SH —— 2025分季度 + 西部超导股价联动 + 关键财务比率"""
import sys, json
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro, rate_limit_wait

pro = init_pro()
TS = '601061.SH'
OUT = Path('/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache/601061_SH_extra2.json')
res = {}

print('=== 1. 分季度归母净利 ===')
periods = ['20240331','20240630','20240930','20241231',
           '20250331','20250630','20250930','20251231',
           '20260331','20260630','20260930']
cum = {}
for p in periods:
    rate_limit_wait()
    d = pro.income(ts_code=TS, period=p, fields='ts_code,end_date,ann_date,total_revenue,operate_profit,n_income_attr_p,invest_income')
    if d is not None and not d.empty:
        r = d.sort_values('ann_date').iloc[-1].to_dict()
        cum[p] = {k:(float(v) if isinstance(v,(int,float)) or hasattr(v,'item') else v) for k,v in r.items() if k!='ts_code'}
print('  period     累计营收  累计归母  累计投资收益')
for p in periods:
    if p in cum:
        c = cum[p]
        print(f"  {p}: {c.get('total_revenue',0)/1e8:9.1f} {c.get('n_income_attr_p',0)/1e8:8.2f} {c.get('invest_income',0)/1e8:8.2f}")
# 单季
print('\n  单季归母:')
def q_single(p, prev):
    if p in cum and (prev is None or prev in cum):
        cur = cum[p].get('n_income_attr_p') or 0
        pv = cum[prev].get('n_income_attr_p') if prev else 0
        return (cur - pv)/1e8
    return None
pairs = [('20240930','20240630'),('20241231','20240930'),
         ('20250331',None),('20250630','20250331'),('20250930','20250630'),('20251231','20250930'),
         ('20260331',None),('20260630','20260331'),('20260930','20260630')]
qres = {}
for p, prev in pairs:
    v = q_single(p, prev)
    if v is not None:
        qres[p] = round(v,2)
        print(f"    {p}: {v:.2f}亿")
res['quarterly'] = {'cum': cum, 'single_ni': qres}

print('\n=== 2. 西部超导 688122 月度 ===')
try:
    d = pro.daily_basic(ts_code='688122.SH', start_date='20230410', end_date='20261101',
        fields='trade_date,close,pe_ttm,pb,total_mv')
    rows = sorted(d.to_dict('records'), key=lambda r: r['trade_date'])
    mm = {}
    for r in rows:
        mm[r['trade_date'][:6]] = r
    ws = {}
    for m in sorted(mm):
        r = mm[m]
        ws[m] = {'close': round(r['close'],2), 'mv_yi': round(r['total_mv']/1e4,1), 'pe': r['pe_ttm']}
    res['west_super_monthly'] = ws
    for m in sorted(ws):
        print(f"  {m}: close={ws[m]['close']:.2f} MV={ws[m]['mv_yi']:.0f}亿 PE={ws[m]['pe']}")
except Exception as e:
    print('  warn', e)

with open(OUT,'w') as f:
    json.dump(res, f, ensure_ascii=False, indent=2, default=str)
print(f'\n💾 saved: {OUT}')
