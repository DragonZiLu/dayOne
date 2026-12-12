#!/usr/bin/env python3
"""宏发股份：少数股东/分红率/权益变动时点/十大股东/质押"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro, rate_limit_wait

TS = '600885.SH'
pro = init_pro()

print("=== 归母权益 vs 含少数 (逐期, 定位股本跳变) ===")
for ed in ['20231231', '20240630', '20241231', '20250331', '20250630', '20250930', '20251231',
           '20260331', '20260630']:
    rate_limit_wait()
    b = pro.balancesheet(ts_code=TS, period=ed,
                         fields='ts_code,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,'
                                'total_hldr_eqy_exc_min_int,total_share,cap_rese,undistr_porfit,money_cap')
    i = pro.income(ts_code=TS, period=ed, fields='ts_code,end_date,revenue,n_income,n_income_attr_p')
    if b is None or b.empty: continue
    r = b.iloc[0]
    exc = float(r['total_hldr_eqy_exc_min_int']) / 1e8
    inc = float(r['total_hldr_eqy_inc_min_int']) / 1e8
    sh = float(r.get('total_share') or 0) / 1e8
    line = (f"  {ed}: 股本={sh:.2f}亿股 归母权益={exc:.1f}亿 含少数={inc:.1f}亿 少数权益={inc-exc:.1f}亿({(inc-exc)/inc:.0%}) "
            f"资本公积={float(r.get('cap_rese') or 0)/1e8:.2f}亿 未分配={float(r.get('undistr_porfit') or 0)/1e8:.1f}亿 现金={float(r.get('money_cap') or 0)/1e8:.1f}亿")
    if i is not None and not i.empty:
        ni = float(i.iloc[0]['n_income_attr_p']); npt = float(i.iloc[0]['n_income'])
        if npt:
            line += f" | 归母净利={ni/1e8:.2f}亿 少数损益占比={1-ni/npt:.0%}"
    print(line)

print("\n=== 分红率(按年度) ===")
rows = [('2021', 0.429, 7.4477, 10.63), ('2022', 0.36, 10.4267, 12.47), ('2023', 0.439, 10.4268, 13.93),
        ('2024', 0.515, 10.4268, 16.31), ('2025', 0.347, 15.4759, 17.58)]
tot = {}
for y, dps, sh, ni in rows:
    pay = dps * sh
    tot[y] = pay
    print(f"  {y}: DPS(税前)={dps} 股本={sh:.2f}亿 分红总额={pay:.2f}亿 归母净利={ni}亿 分红率={pay/ni:.1%}")
print(f"  分红总额CAGR 2021->2025: {((tot['2025']/tot['2021'])**0.25-1)*100:.1f}%")

print("\n=== 十大股东(2026-06-30) ===")
rate_limit_wait()
try:
    t = pro.top10_holders(ts_code=TS, period='20260630', fields='ts_code,holder_name,hold_amount,hold_ratio')
    if t is not None and not t.empty:
        for _, r in t.iterrows():
            print(f"  {str(r['holder_name'])[:36]:<38}{float(r['hold_ratio']):>7.2f}%")
    else:
        print("  空")
except Exception as e:
    print("  err:", e)

print("\n=== 质押统计 ===")
for ed in ['20251231', '20260630']:
    rate_limit_wait()
    try:
        p = pro.pledge_stat(ts_code=TS, end_date=ed)
        if p is not None and not p.empty:
            r = p.iloc[0]
            print(f"  {ed}: 质押比例={r.get('pledge_ratio')}% 质押股数={float(r.get('pledge_count') or 0)/1e4:.0f}万股 股东数={r.get('pledgor_count')}")
        else:
            print(f"  {ed}: 无")
    except Exception as e:
        print("  err:", e)

print("\n=== 十大流通股东(2026-06-30) ===")
rate_limit_wait()
try:
    t = pro.top10_floatholders(ts_code=TS, period='20260630', fields='ts_code,holder_name,hold_amount,hold_ratio')
    if t is not None and not t.empty:
        for _, r in t.iterrows():
            print(f"  {str(r['holder_name'])[:36]:<38}{float(r['hold_ratio']):>7.2f}%")
except Exception as e:
    print("  err:", e)
