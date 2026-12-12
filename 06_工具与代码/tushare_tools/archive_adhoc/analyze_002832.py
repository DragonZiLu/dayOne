#!/usr/bin/env python3
"""比音勒芬（002832.SZ）核心指标计算与打印。"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

CACHE = Path(__file__).parent / 'cache'
pd.set_option('display.width', 250)
pd.set_option('display.max_columns', 60)
pd.set_option('display.unicode.east_asian_width', True)


def load(name):
    with open(CACHE / name, encoding='utf-8') as f:
        return json.load(f)


main = load('002832.SZ_research_data.json')
det = load('002832.SZ_detail.json')


def df(key):
    d = det.get(key) or []
    if not d:
        return pd.DataFrame()
    x = pd.DataFrame(d)
    if 'end_date' in x:
        x = x.drop_duplicates('end_date').sort_values('end_date')
    return x


inc, bal, cf, fi = df('income'), df('balance'), df('cashflow'), df('fina')
db = pd.DataFrame(det['daily_basic'])
db['trade_date'] = pd.to_datetime(db['trade_date'], format='%Y%m%d')
db = db.sort_values('trade_date').reset_index(drop=True)

print('=== fina 列 ===')
print(list(fi.columns))

# ---------- 年度主表 ----------
print('\n=== 1. 年度主表（亿元） ===')
rows = []
for _, r in inc[inc.end_date.str.endswith('1231')].iterrows():
    ed = r.end_date
    if ed < '20180101':
        continue
    b = bal[bal.end_date == ed]
    c = cf[cf.end_date == ed]
    f = fi[fi.end_date == ed]
    b = b.iloc[0] if len(b) else None
    c = c.iloc[0] if len(c) else None
    f = f.iloc[0] if len(f) else None
    rev = r.revenue / 1e8
    ni = r.n_income_attr_p / 1e8
    ocf = (c.n_cashflow_act / 1e8) if c is not None else np.nan
    capex = (c.c_pay_acq_const_fiolta / 1e8) if c is not None else np.nan
    rows.append(dict(
        year=int(ed[:4]), rev=rev, ni=ni,
        gm=(1 - r.oper_cost / r.revenue) * 100,
        nm=ni / rev * 100,
        sell_pct=r.sell_exp / 1e8 / rev * 100,
        admin_pct=r.admin_exp / 1e8 / rev * 100,
        rd_pct=(r.rd_exp / 1e8 / rev * 100) if pd.notna(r.get('rd_exp')) else np.nan,
        rd=(r.rd_exp / 1e8) if pd.notna(r.get('rd_exp')) else np.nan,
        roe=f.roe if f is not None else np.nan,
        roe_dt=f.get('roe_dt') if f is not None else np.nan,
        debt_pct=b.total_liab / b.total_assets * 100 if b is not None else np.nan,
        equity=(b.total_hldr_eqy_exc_min_int / 1e8) if b is not None else np.nan,
        assets=(b.total_assets / 1e8) if b is not None else np.nan,
        money=(b.money_cap / 1e8) if b is not None else np.nan,
        invent=(b.inventories / 1e8) if b is not None else np.nan,
        ar=((b.accounts_receiv + (b.notes_receiv if pd.notna(b.notes_receiv) else 0)) / 1e8) if b is not None else np.nan,
        ap=(((b.get('acct_payable') or 0) + (b.get('notes_payable') or 0)) / 1e8) if b is not None else np.nan,
        ocf=ocf, capex=capex, fcf=ocf - capex,
        dps=f.get('dividend') if f is not None else np.nan,
        eps=f.get('eps') if f is not None else np.nan,
        bps=f.get('bps') if f is not None else np.nan,
    ))
t = pd.DataFrame(rows)
for c in ['rev', 'ni', 'gm', 'nm', 'sell_pct', 'admin_pct', 'rd_pct', 'rd', 'roe', 'debt_pct',
          'equity', 'money', 'invent', 'ar', 'ap', 'ocf', 'capex', 'fcf', 'dps']:
    t[c] = t[c].astype(float).round(2)
t['rev_yoy'] = t.rev.pct_change() * 100
t['ni_yoy'] = t.ni.pct_change() * 100
print(t.to_string(index=False))

# ---------- 季度 ----------
print('\n=== 2. 报告期数据（累计，亿元） ===')
qr = []
for _, r in inc.iterrows():
    ed = r.end_date
    if ed < '20240101':
        continue
    c = cf[cf.end_date == ed]
    c = c.iloc[0] if len(c) else None
    qr.append(dict(period=ed, rev=round(r.revenue / 1e8, 2), ni=round(r.n_income_attr_p / 1e8, 2),
                   gm=round((1 - r.oper_cost / r.revenue) * 100, 2),
                   sell=round(r.sell_exp / 1e8, 2),
                   sell_pct=round(r.sell_exp / r.revenue * 100, 2),
                   rd=(round(r.rd_exp / 1e8, 3) if pd.notna(r.get('rd_exp')) else None),
                   ocf=(round(c.n_cashflow_act / 1e8, 2) if c is not None else None),
                   capex=(round(c.c_pay_acq_const_fiolta / 1e8, 2) if c is not None else None)))
print(pd.DataFrame(qr).to_string(index=False))

# 单季（累计差分）
print('\n=== 3. 单季拆分（亿元） ===')
inc2 = inc.copy()
inc2 = inc2[inc2.end_date >= '20240101']
piv = {}
for _, r in inc2.iterrows():
    y, m = int(r.end_date[:4]), int(r.end_date[4:6])
    piv.setdefault(y, {})[m] = r
out = []
for y in sorted(piv):
    prev_rev = prev_ni = prev_sell = 0.0
    for m in [3, 6, 9, 12]:
        if m not in piv[y]:
            continue
        r = piv[y][m]
        out.append(dict(q=f'{y}Q{m // 3}',
                        rev=round((r.revenue - prev_rev) / 1e8, 2),
                        ni=round((r.n_income_attr_p - prev_ni) / 1e8, 2),
                        gm=round((1 - r.oper_cost / r.revenue) * 100, 2),
                        sell=round((r.sell_exp - prev_sell) / 1e8, 2)))
        prev_rev, prev_ni, prev_sell = r.revenue, r.n_income_attr_p, r.sell_exp
print(pd.DataFrame(out).to_string(index=False))

# ---------- 有息负债 ----------
print('\n=== 4. 有息负债 / 净现金（亿元） ===')
for _, b in bal[bal.end_date >= '20231231'].iterrows():
    st = b.get('st_borr') or 0
    lt = b.get('lt_borr') or 0
    bp = b.get('bond_payable') or 0
    nd = b.get('non_cur_liab_due_1y') or 0
    ll = b.get('lease_liab') or 0
    ib_x = (st + lt + bp) / 1e8          # 狭义有息（短借+长借+债券）
    ib = (st + lt + bp + ll) / 1e8       # 含租赁负债
    print(f"{b.end_date} 短借{st/1e8:5.2f} 长借{lt/1e8:5.2f} 债券{bp/1e8:5.2f} 一年内到期{nd/1e8:5.2f} "
          f"租赁{ll/1e8:5.2f} | 有息(含租赁){ib:6.2f} 现金{b.money_cap/1e8:7.2f} 净现金{(b.money_cap/1e8-ib):7.2f} "
          f"总资产{b.total_assets/1e8:7.2f} 归母权益{b.total_hldr_eqy_exc_min_int/1e8:7.2f}")

# ---------- 估值 ----------
print('\n=== 5. 估值分位（2016-12 上市至今） ===')
cur = db.iloc[-1]
print(f"最新 {cur.trade_date.date()} 收盘 {cur.close} PE {cur.pe_ttm} PB {cur.pb} PS {cur.ps_ttm} "
      f"股息率 {cur.dv_ttm}% 总市值 {cur.total_mv/1e4:.1f}亿 流通市值 {cur.circ_mv/1e4:.1f}亿")
for col in ['pe_ttm', 'pb', 'ps_ttm', 'dv_ttm', 'total_mv']:
    s = pd.to_numeric(db[col], errors='coerce').dropna()
    v = float(cur[col])
    pct = (s <= v).mean() * 100
    print(f"  {col:10s} 当前{v:9.2f} 均值{s.mean():9.2f} 中位{s.median():9.2f} "
          f"min{s.min():8.2f} max{s.max():9.2f} 分位{pct:5.1f}%")

# 近5年分位
d5 = db[db.trade_date >= '2021-11-05']
print('  --- 近5年 ---')
for col in ['pe_ttm', 'pb', 'dv_ttm']:
    s = pd.to_numeric(d5[col], errors='coerce').dropna()
    v = float(cur[col])
    print(f"  {col:10s} 当前{v:8.2f} 均值{s.mean():8.2f} min{s.min():8.2f} max{s.max():8.2f} "
          f"分位{(s <= v).mean()*100:5.1f}%")

# 年末快照
print('\n=== 6. 年末估值快照 ===')
db['yr'] = db.trade_date.dt.year
for y, g in db.groupby('yr'):
    r = g.iloc[-1]
    print(f"{y} 收盘{r.close:6.2f} PE{r.pe_ttm:7.2f} PB{r.pb:5.2f} 股息率{r.dv_ttm:5.2f}% 市值{r.total_mv/1e4:6.1f}亿")

# ---------- FCF/EV ----------
print('\n=== 7. FCF/EV（年末） ===')
for y in range(2019, 2026):
    b = bal[bal.end_date == f'{y}1231']
    c = cf[cf.end_date == f'{y}1231']
    r = inc[inc.end_date == f'{y}1231']
    snap = db[db.yr == y]
    if b.empty or c.empty or snap.empty:
        continue
    b, c = b.iloc[0], c.iloc[0]
    mv = snap.iloc[-1].total_mv / 1e4
    fcf = (c.n_cashflow_act - c.c_pay_acq_const_fiolta) / 1e8
    ib = ((b.get('st_borr') or 0) + (b.get('lt_borr') or 0) + (b.get('bond_payable') or 0)) / 1e8
    cash = b.money_cap / 1e8
    ev = mv + ib - cash
    print(f"{y} FCF{fcf:7.2f} 市值{mv:7.1f} 有息{ib:5.2f} 现金{cash:6.2f} EV{ev:7.1f} FCF/EV={fcf/ev*100:6.2f}%")

# ---------- 分红 ----------
print('\n=== 8. 分红明细（实施完成） ===')
dv = pd.DataFrame(det['dividend'])
dv = dv[dv.div_proc.astype(str).str.contains('实施')]
dv = dv.drop_duplicates('end_date').sort_values('end_date')
for _, r in dv.iterrows():
    print(f"{r.end_date} 每股现金(税前){r.cash_div_tax} 每股现金{r.cash_div} 送转{r.stk_div} "
          f"除权日{r.ex_date} 基准股本{(r.base_share or 0)/1e4:.0f}万股")

# ---------- 股东 ----------
print('\n=== 9. 十大股东（2026Q3） ===')
th = pd.DataFrame(det['top10_holders'])
if not th.empty:
    print(th[['holder_name', 'hold_amount', 'hold_ratio']].to_string(index=False))
print('\n=== 10. 十大流通股东（2026Q3） ===')
tf = pd.DataFrame(det['top10_floatholders'])
if not tf.empty:
    print(tf[['holder_name', 'hold_amount', 'hold_ratio']].to_string(index=False))

print('\n=== 11. 股东户数 ===')
hn = pd.DataFrame(det['holder_number'])
if not hn.empty:
    hn['end_date'] = hn['end_date'].astype(str)
    cols = [c for c in ['end_date', 'holder_nums', 'holder_num'] if c in hn.columns]
    print(hn.sort_values('end_date').tail(10)[cols].to_string(index=False))

print('\n=== 12. 质押 ===')
pl = pd.DataFrame(det['pledge'])
if not pl.empty:
    print(pl.tail(6).to_string(index=False))

print('\n=== 13. 解禁 ===')
sf = pd.DataFrame(det['share_float'])
if not sf.empty:
    print(sf.to_string(index=False))
