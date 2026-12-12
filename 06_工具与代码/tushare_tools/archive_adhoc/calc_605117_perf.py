#!/usr/bin/env python3
"""德业股份(605117.SH) 股价表现与相对基准（消费 cache/605117.SH_deye_detail.json）"""
import json
from pathlib import Path

CACHE = Path(__file__).parent / 'cache'
TS = '605117.SH'


def load(p):
    with open(CACHE / p, encoding='utf-8') as f:
        return json.load(f)


def num(v):
    try:
        f = float(v)
        return None if f != f else f
    except (TypeError, ValueError):
        return None


det = load(f'{TS}_deye_detail.json')
db = det['daily_basic']
idx = det.get('index', {})

# 股价区间（用不复权 close 不合适，用 total_mv 无法做收益；改用 close 复权缺失 → 用 pe/pb 反推不方便
# 这里用 close 仅做区间参考，并计算"复权收益"用 total_mv 变化不可行（股数变）
# 简化：用 close + 已知分红送转，只做近似区间描述
print('=' * 76)
print('股价与市值区间（后复权收益未计，仅列关键时点收盘价与市值）')
print('=' * 76)
for label, cond in [('上市首日', lambda d: True), ('2022年末', lambda d: d.startswith('2022')),
                    ('2023年末', lambda d: d.startswith('2023')), ('2024年末', lambda d: d.startswith('2024')),
                    ('2025年末', lambda d: d.startswith('2025')), ('2026年至今', lambda d: d.startswith('2026'))]:
    rows = [r for r in db if cond(str(r['trade_date']))]
    if not rows:
        continue
    a, b = rows[0], rows[-1]
    print(f"  {label:<10} {a['trade_date']}→{b['trade_date']}  收盘 {num(a['close']):.2f}→{num(b['close']):.2f}  "
          f"PE {num(a['pe_ttm'])}→{num(b['pe_ttm'])}  市值 {(num(a['total_mv']) or 0)/1e4:.0f}→{(num(b['total_mv']) or 0)/1e4:.0f}亿")

print()
print('=' * 76)
print('近一年关键节点')
print('=' * 76)
db1y = [r for r in db if str(r['trade_date']) >= '20250919']
for r in db1y[::20]:
    print(f"  {r['trade_date']}  收盘 {num(r['close']):6.2f}  PE {num(r['pe_ttm']):6.2f}  PB {num(r['pb']):5.2f}  "
          f"市值 {(num(r['total_mv']) or 0)/1e4:7.1f}亿")

print()
print('=' * 76)
print('年内高低点（2026）')
print('=' * 76)
y26 = [r for r in db if str(r['trade_date']).startswith('2026')]
if y26:
    hi = max(y26, key=lambda r: num(r['close']))
    lo = min(y26, key=lambda r: num(r['close']))
    print(f"  最高 {hi['trade_date']} {num(hi['close']):.2f} 元  最低 {lo['trade_date']} {num(lo['close']):.2f} 元  "
          f"最新 {num(y26[-1]['close']):.2f} 元")
    mvh = max(y26, key=lambda r: num(r['total_mv']))
    print(f"  最高市值 {mvh['trade_date']} {(num(mvh['total_mv']) or 0)/1e4:.0f} 亿  "
          f"当前 {(num(y26[-1]['total_mv']) or 0)/1e4:.0f} 亿")

print()
print('=' * 76)
print('PS(TTM) 与市值/营收')
print('=' * 76)
last = db[-1]
print(f"  最新 PS(TTM) = {num(last.get('ps_ttm')):.2f}  (TTM营收 ≈ {(num(last['total_mv'])/1e4)/num(last['ps_ttm']):.1f} 亿)")
