#!/usr/bin/env python3
"""圆通速递 5 年 FCF/EV 与分红率历史。"""
import sys
import json
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro, rate_limit_wait  # noqa: E402

PROJ = Path(__file__).parent
d = json.loads((PROJ / 'cache' / '600233.SH_extra.json').read_text(encoding='utf-8'))
basic = json.loads((PROJ / 'cache' / '600233.SH_research_data.json').read_text(encoding='utf-8'))

YEARS = ['2020', '2021', '2022', '2023', '2024', '2025']


def g(tbl, per, k):
    try:
        return float((d[tbl].get(per) or {}).get(k))
    except (TypeError, ValueError):
        return None


pro = init_pro()
print(f"{'年份':<6}{'市值亿':>10}{'净负债亿':>10}{'EV亿':>10}{'OCF亿':>9}{'CAPEX亿':>9}"
      f"{'FCF亿':>9}{'FCF/EV':>9}{'分红亿':>9}{'派息率':>8}")
# 分红：2024 年度 12.31 亿已知，2025 年度 8.56 亿已知（官方公告）
DIV = {'2020': 0.15 * 34.25, '2021': 0.15 * 34.25, '2022': 0.25 * 34.25,
       '2023': 0.35 * 34.25, '2024': 12.31, '2025': 8.56}
for y in YEARS:
    rate_limit_wait()
    db = pro.daily_basic(ts_code='600233.SH', start_date=f'{y}1220', end_date=f'{y}1231',
                         fields='trade_date,total_mv')
    mv = float(db.sort_values('trade_date').iloc[-1]['total_mv']) / 1e4 if db is not None and not db.empty else None
    per = f'{y}1231'
    ocf = g('cashflow', per, 'n_cashflow_act')
    capex = g('cashflow', per, 'c_pay_acq_const_fiolta')
    cash = g('balance', per, 'money_cap') or 0
    st = g('balance', per, 'st_borr') or 0
    lt = g('balance', per, 'lt_borr') or 0
    bond = g('balance', per, 'bond_payable') or 0
    ni = g('income', per, 'n_income_attr_p')
    nd = (st + lt + bond - cash) / 1e8
    ev = mv + nd
    fcf = (ocf - capex) / 1e8 if (ocf and capex) else None
    div = DIV[y]
    print(f"{y:<6}{mv:>10.0f}{nd:>10.1f}{ev:>10.0f}{ocf/1e8 if ocf else 0:>9.1f}"
          f"{capex/1e8 if capex else 0:>9.1f}{fcf if fcf else 0:>9.1f}"
          f"{fcf/ev*100 if fcf else 0:>8.1f}%{div:>9.2f}{div/(ni/1e8)*100:>7.1f}%")

print('\n=== 最新（2026-10-30）===')
mv = 597.4
nd = 44.3 + 15.9 + 10.0 - 79.3
ev = mv + nd
fcf_ann = (66.30 - 49.85) * 4 / 3
print(f"市值 {mv:.0f} 亿 | 净负债 {nd:.1f} 亿 | EV {ev:.0f} 亿 | 年化FCF {fcf_ann:.1f} 亿 | FCF/EV {fcf_ann/ev*100:.2f}%")
print(f"注：2026 前三季 FCF {66.30-49.85:.2f} 亿，为 2020 年以来首次显著转正（CAPEX 同比 -21.2%）")

print('\n=== 分红历史（每股，含税）===')
for y in ['2019', '2020', '2021', '2022', '2023', '2024', '2025']:
    print(f"{y} 年度: {DIV.get(y, 0)/34.25:.3f} 元/股", end='')
    if y in ('2024', '2025'):
        print(f"（官方公告 {DIV[y]:.2f} 亿）")
    else:
        print()
