#!/usr/bin/env python3
"""用 2026Q3（9M）口径重算政策冲击，规避 2025 年报周期底部的失真。"""
import sys
import time
from pathlib import Path

import pandas as pd

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro  # noqa: E402

OUT = _PROJ / 'output' / 'policy_2027'
base = pd.read_csv(OUT / 'policy_2027_impact.csv')
pro = init_pro()

rows = []
for _, r in base.iterrows():
    code, name = r['ts_code'], r['name']
    time.sleep(0.3)
    try:
        inc = pro.income(ts_code=code, period='20260930',
                         fields='ts_code,end_date,total_revenue,n_income_attr_p')
        if inc is None or inc.empty:
            print(f'  skip {name}: no 9M data')
            continue
        inc = inc.drop_duplicates('end_date').iloc[0]
        rev9 = float(inc['total_revenue']) / 1e8
        np9 = float(inc['n_income_attr_p']) / 1e8
        rev_ann = rev9 * 4 / 3
        nm9 = np9 / rev9 * 100 if rev9 else None
        ovs_pct = r.get('overseas_pct')

        reb = exc = None
        if pd.notna(ovs_pct) and rev9 > 0:
            ovs_ann = rev_ann * float(ovs_pct) / 100
            reb = ovs_ann * 0.06 * 0.85            # 退税 6%→0，税后
            exc = rev_ann * 0.02 * (4 / 12) * 0.85  # 消费税 2%→4%，仅 9-12 月
        tot = (reb or 0) + (exc or 0)
        rows.append({
            'name': name, 'sector': r['sector'],
            'rev9_yi': round(rev9, 1), 'np9_yi': round(np9, 1),
            'nm9_pct': round(nm9, 1) if nm9 is not None else None,
            'ovs_pct': ovs_pct,
            'rebate_yi': round(reb, 1) if reb is not None else None,
            'excise_yi': round(exc, 1) if exc is not None else None,
            # 分子为「全年化冲击」，分母必须同为「全年化净利」（np9×4/3）
            'hit_vs_np_pct': round(tot / (np9 * 4 / 3) * 100, 1) if np9 > 0 else None,
            'pe_ttm': r.get('pe_ttm'),
        })
    except Exception as e:
        print(f'  ERR {name}: {e}')

d = pd.DataFrame(rows)
d.to_csv(OUT / 'policy_2027_impact_q3.csv', index=False, encoding='utf-8-sig')
pd.set_option('display.width', 200)
print('\n' + '=' * 110)
print(d.sort_values('hit_vs_np_pct', ascending=False, na_position='last').to_string(index=False))
print('=' * 110)
valid = d.dropna(subset=['hit_vs_np_pct'])
print(f'样本 {len(valid)} 家 | 中位冲击 {valid["hit_vs_np_pct"].median():.1f}% | '
      f'>50%: {(valid["hit_vs_np_pct"] > 50).sum()} 家 | >100%: {(valid["hit_vs_np_pct"] > 100).sum()} 家 | '
      f'<15%: {(valid["hit_vs_np_pct"] < 15).sum()} 家')
