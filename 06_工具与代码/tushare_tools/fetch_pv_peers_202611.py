#!/usr/bin/env python3
"""光伏板块同行 2026Q3 对比数据。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro  # noqa: E402
import pandas as pd  # noqa: E402

pd.set_option('display.width', 250)
pro = init_pro()
CODES = ['601012.SH', '600438.SH', '688223.SH', '688599.SH', '002459.SZ', '002129.SZ', '300274.SZ']
rows = []
for c in CODES:
    b = pro.stock_basic(ts_code=c, fields='ts_code,name,industry')
    db = pro.daily_basic(ts_code=c, trade_date='20261113',
                         fields='ts_code,trade_date,close,pb,pe_ttm,ps_ttm,total_mv')
    inc = pro.income(ts_code=c, period='20260930', fields='end_date,ann_date,total_revenue,n_income_attr_p')
    incp = pro.income(ts_code=c, period='20250930', fields='end_date,total_revenue,n_income_attr_p')
    bs = pro.balancesheet(ts_code=c, period='20260930',
                          fields='end_date,total_hldr_eqy_exc_min_int,total_assets,total_liab,money_cap')
    rows.append({
        'code': c,
        'name': b.name.iloc[0] if len(b) else '',
        'date': db.trade_date.iloc[0] if len(db) else 'NA',
        'close': db.close.iloc[0] if len(db) else None,
        'pb': db.pb.iloc[0] if len(db) else None,
        'ps': db.ps_ttm.iloc[0] if len(db) else None,
        'mv': db.total_mv.iloc[0] / 1e4 if len(db) else None,
        'rev': inc.total_revenue.iloc[0] / 1e8 if len(inc) else None,
        'ni': inc.n_income_attr_p.iloc[0] / 1e8 if len(inc) else None,
        'rev_ly': incp.total_revenue.iloc[0] / 1e8 if len(incp) else None,
        'ni_ly': incp.n_income_attr_p.iloc[0] / 1e8 if len(incp) else None,
        'eq': bs.total_hldr_eqy_exc_min_int.iloc[0] / 1e8 if len(bs) else None,
        'assets': bs.total_assets.iloc[0] / 1e8 if len(bs) else None,
        'liab': bs.total_liab.iloc[0] / 1e8 if len(bs) else None,
        'cash': bs.money_cap.iloc[0] / 1e8 if len(bs) else None,
    })

df = pd.DataFrame(rows)
for c in ['pb', 'ps', 'mv', 'rev', 'ni', 'rev_ly', 'ni_ly', 'eq', 'assets', 'liab', 'cash']:
    df[c] = pd.to_numeric(df[c], errors='coerce').round(2)
df['负债率%'] = (df['liab'] / df['assets'] * 100).round(1)
df['营收增速%'] = ((df['rev'] / df['rev_ly'] - 1) * 100).round(1)
df['PB(自算)'] = (df['mv'] / df['eq']).round(2)
print(df[['code', 'name', 'date', 'close', 'pb', 'PB(自算)', 'ps', 'mv', 'rev', '营收增速%', 'ni', 'ni_ly',
          'eq', '负债率%', 'cash']].to_string(index=False))
