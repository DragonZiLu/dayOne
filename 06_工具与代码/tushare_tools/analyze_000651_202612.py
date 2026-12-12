#!/usr/bin/env python3
"""格力电器 000651.SZ 2026-12 深度调研辅助：年末市值/有息负债/FCF-EV/估值分位/分红。"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro, rate_limit_wait

pro = init_pro()
TS = '000651.SZ'

BAL_FIELDS = ('ts_code,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,'
              'money_cap,st_borr,lt_borr,bond_payable,non_cur_liab_due_1y,lease_liab,'
              'notes_payable,acct_payable,accounts_receiv,inventories')

print('\n=== 1) 有息负债拆解（年报）===')
for y in [2021, 2022, 2023, 2024, 2025]:
    rate_limit_wait()
    df = pro.balancesheet(ts_code=TS, period=f'{y}1231', fields=BAL_FIELDS)
    if df is None or df.empty:
        print(y, '无数据')
        continue
    r = df.sort_values('end_date').iloc[-1]
    ib = sum(float(r.get(k) or 0) for k in ['st_borr', 'lt_borr', 'bond_payable', 'non_cur_liab_due_1y', 'lease_liab'])
    print(f"{y}: 短借={r.get('st_borr')} 长借={r.get('lt_borr')} 债券={r.get('bond_payable')} "
          f"一年内到期={r.get('non_cur_liab_due_1y')} 租赁={r.get('lease_liab')} → 有息负债={ib/1e8:.1f}亿 "
          f"现金={float(r.get('money_cap'))/1e8:.1f}亿 应付票据={float(r.get('notes_payable') or 0)/1e8:.1f}亿 "
          f"应付账款={float(r.get('acct_payable') or 0)/1e8:.1f}亿 存货={float(r.get('inventories') or 0)/1e8:.1f}亿")

print('\n=== 2) 年末市值/PE/PB/股息率 ===')
for d in ['20211231', '20221231', '20231231', '20241231', '20251231', '20261204']:
    rate_limit_wait()
    df = pro.daily_basic(ts_code=TS, trade_date=d,
                         fields='ts_code,trade_date,close,pe_ttm,pb,dv_ttm,total_mv,total_share')
    if df is None or df.empty:
        print(d, '无数据')
        continue
    r = df.iloc[0]
    print(f"{d}: close={r.close} PE={r.pe_ttm} PB={r.pb} dv={r.dv_ttm}% 总市值={float(r.total_mv)/1e4:.0f}亿 总股本={float(r.total_share)/1e4:.2f}亿")

print('\n=== 3) 近5年估值分位（日频）===')
rate_limit_wait()
hist = pro.daily_basic(ts_code=TS, start_date='20211207', end_date='20261205',
                       fields='trade_date,close,pe_ttm,pb,dv_ttm')
hist = hist.sort_values('trade_date')
print(f'样本 {len(hist)} 个交易日 {hist.trade_date.min()}~{hist.trade_date.max()}')
cur = hist.iloc[-1]
for col, name in [('pe_ttm', 'PE'), ('pb', 'PB'), ('dv_ttm', '股息率')]:
    s = pd.to_numeric(hist[col], errors='coerce').dropna()
    if s.empty:
        continue
    v = float(cur[col])
    pct = (s < v).mean() * 100
    print(f'{name}: 当前={v:.2f} 均值={s.mean():.2f} 中位={s.median():.2f} 最低={s.min():.2f} 最高={s.max():.2f} 分位={pct:.1f}%')
print(f"当前收盘价={cur.close}")

print('\n=== 4) 分红历史（按年度汇总）===')
rate_limit_wait()
div = pro.dividend(ts_code=TS, fields='ts_code,end_date,ann_date,cash_div,cash_div_tax,stk_div,div_proc,div_paydate')
if div is not None and not div.empty:
    div['yr'] = div['end_date'].astype(str).str[:4]
    d = div[div.div_proc.astype(str).str.contains('实施')]
    g = d.groupby('yr').agg(dps_tax=('cash_div_tax', 'sum'), n=('cash_div_tax', 'size'))
    for yr, row in g.iterrows():
        print(f"{yr}: DPS(税前)={row.dps_tax:.3f}元  记录{int(row.n)}条")

print('\n=== 5) 营收分部（如可获取）===')
try:
    rate_limit_wait()
    mb = pro.fina_mainbz(ts_code=TS, period='20251231', type='P', fields='ts_code,end_date,bz_item,bz_sales,bz_profit')
    if mb is not None and not mb.empty:
        mb['sales_yi'] = mb.bz_sales / 1e8
        tot = mb.sales_yi.sum()
        for _, r in mb.sort_values('sales_yi', ascending=False).iterrows():
            print(f"{r.bz_item}: {r.sales_yi:.1f}亿 ({r.sales_yi/tot*100:.1f}%)")
except Exception as e:
    print('分部数据不可用:', e)
