#!/usr/bin/env python3
"""同花顺业绩 vs A股成交额 传导关系验证 + 关键财务派生指标"""
import sys, json
from pathlib import Path
import pandas as pd
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro, rate_limit_wait

pro = init_pro()
TS = '300033.SZ'
BASE = Path('/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache')

# ---------- 1. 沪深两市成交额（月度日均）----------
print('=== 1. 沪深两市月度日均成交额 ===')
frames = []
for code in ['000001.SH', '399001.SZ']:
    rate_limit_wait()
    d = pro.index_daily(ts_code=code, start_date='20200101', end_date='20261115',
                        fields='ts_code,trade_date,amount,close')
    if d is not None and not d.empty:
        frames.append(d)
amt = pd.concat(frames)
# index_daily.amount 单位：千元 -> 亿元
amt['amt_yi'] = amt['amount'] / 1e5
amt['ym'] = amt['trade_date'].str[:6]
mon = amt.groupby('ym').agg(amt_yi=('amt_yi','sum'), days=('trade_date','count'))
mon['daily_avg_yi'] = mon['amt_yi'] / mon['days']
print('  近24个月：')
for ym, r in mon.tail(24).iterrows():
    print(f"    {ym}: 日均 {r['daily_avg_yi']:,.0f} 亿  (交易日 {int(r['days'])})")

# 年度/季度日均
amt['year'] = amt['trade_date'].str[:4]
amt['q'] = amt['trade_date'].str[:4] + 'Q' + ((amt['trade_date'].str[4:6].astype(int)-1)//3+1).astype(str)
print('\n  年度日均成交额：')
yr = amt.groupby('year')['amt_yi'].agg(['sum','count'])
yr['daily_avg'] = yr['sum']/yr['count']
for y, r in yr.iterrows():
    print(f"    {y}: 日均 {r['daily_avg']:,.0f} 亿")
print('\n  季度日均成交额：')
qq = amt.groupby('q')['amt_yi'].agg(['sum','count'])
qq['daily_avg'] = qq['sum']/qq['count']
for q, r in qq.iterrows():
    print(f"    {q}: 日均 {r['daily_avg']:,.0f} 亿")

# ---------- 2. 同花顺季度营收 vs 成交额 ----------
print('\n=== 2. 同花顺单季营收 vs 同期市场日均成交额 ===')
single = {'2024Q1':6.19,'2024Q2':7.71,'2024Q3':9.45,'2024Q4':18.52,
          '2025Q1':7.48,'2025Q2':10.31,'2025Q3':14.81,'2025Q4':27.68,
          '2026Q1':10.53,'2026Q2':15.92,'2026Q3':21.48}
rows = []
for k, rev in single.items():
    if k in qq.index:
        rows.append({'q': k, 'rev_yi': rev, 'mkt_daily_yi': round(qq.loc[k,'daily_avg'],0)})
df = pd.DataFrame(rows)
print(df.to_string(index=False))
if len(df) >= 4:
    corr = df['rev_yi'].corr(df['mkt_daily_yi'])
    print(f"\n  Pearson 相关(单季营收 vs 季度日均成交额) = {corr:.3f}")
    # 营收/成交额 比值（弹性）
    df['ratio_bp'] = df['rev_yi'] / df['mkt_daily_yi'] * 10000
    print('  弹性（营收/日均成交额，万分之）：')
    print(df[['q','ratio_bp']].to_string(index=False))

# ---------- 3. 派生财务指标 ----------
print('\n=== 3. 关键派生指标 ===')
Y = {
 2019: dict(rev=17.42, ni=8.98, ocf=12.19, capex=1.29, eq=39.90, cash=40.12, ta=52.36, tl=12.46),
 2020: dict(rev=28.44, ni=17.24, ocf=20.66, capex=3.70, eq=52.24, cash=61.25, ta=71.56, tl=19.31),
 2021: dict(rev=35.10, ni=19.11, ocf=21.28, capex=2.36, eq=64.77, cash=72.75, ta=85.01, tl=20.25),
 2022: dict(rev=35.59, ni=16.91, ocf=17.50, capex=2.82, eq=72.45, cash=75.38, ta=90.28, tl=17.82),
 2023: dict(rev=35.64, ni=14.02, ocf=15.92, capex=2.01, eq=73.19, cash=81.70, ta=98.45, tl=25.26),
 2024: dict(rev=41.87, ni=18.23, ocf=23.16, capex=1.04, eq=79.74, cash=91.997, ta=109.77, tl=30.02),
 2025: dict(rev=60.29, ni=32.05, ocf=37.74, capex=1.42, eq=94.92, cash=140.36, ta=158.33, tl=63.41),
}
print(f"{'年':<6}{'营收':>8}{'YoY':>8}{'净利':>8}{'YoY':>9}{'净利率':>8}{'FCF':>8}{'FCF/净利':>9}{'ROE':>7}{'负债率':>8}")
prev = None
for y, d in Y.items():
    fcf = d['ocf'] - d['capex']
    yoy_r = f"{(d['rev']/prev['rev']-1)*100:+.1f}%" if prev else '—'
    yoy_n = f"{(d['ni']/prev['ni']-1)*100:+.1f}%" if prev else '—'
    print(f"{y:<6}{d['rev']:>8.2f}{yoy_r:>8}{d['ni']:>8.2f}{yoy_n:>9}"
          f"{d['ni']/d['rev']*100:>7.1f}%{fcf:>8.2f}{fcf/d['ni']*100:>8.0f}%"
          f"{d['ni']/d['eq']*100:>6.1f}%{d['tl']/d['ta']*100:>7.1f}%")
    prev = d

# TTM (2025A + 2026Q1-3 - 2025Q1-3)
rev_ttm = 60.29 + 47.94 - 32.61
ni_ttm = 32.05 + 20.37 - 12.06
ocf_ttm = 37.74 + 31.75 - 21.96
capex_ttm = 1.42 + 1.38 - 0.92
fcf_ttm = ocf_ttm - capex_ttm
mv = 1492.33
cash = 132.31
tl_q3 = 64.97
ev = mv + tl_q3 - cash
print(f"\n--- TTM (截至2026Q3) ---")
print(f"  营收TTM={rev_ttm:.2f}亿  净利TTM={ni_ttm:.2f}亿  净利率={ni_ttm/rev_ttm*100:.1f}%")
print(f"  OCF_TTM={ocf_ttm:.2f}亿  Capex_TTM={capex_ttm:.2f}亿  FCF_TTM={fcf_ttm:.2f}亿  FCF/净利={fcf_ttm/ni_ttm*100:.0f}%")
print(f"  总市值={mv:.0f}亿  净现金={cash-tl_q3:.1f}亿  EV={ev:.0f}亿")
print(f"  PE(TTM)={mv/ni_ttm:.1f}x  EV/OCF={ev/ocf_ttm:.1f}x  FCF/EV={fcf_ttm/ev*100:.2f}%")
print(f"  PS(TTM)={mv/rev_ttm:.1f}x")
print(f"  EV/FCF = {ev/fcf_ttm:.1f}x")

# 科创板/创业板? 分红
print(f"\n--- 分红 ---")
print(f"  2025年度: 10派51元(含税)+10转4 = 现金分红27.42亿 / 净利32.05 = 85.6%")
print(f"  2026中期: 10派2元 = 约1.51亿")
print(f"  当前股息率(TTM) = 1.94%")

# 情景估值
print('\n=== 4. 情景估值 ===')
print(f"  当前市值 {mv:.0f}亿 / 股价 198.28 / 股本 7.5264亿股")
for label, ni26, pe26, ni27, pe27 in [
    ('乐观(成交额维持,AI放量)', 46, 35, 58, 28),
    ('中性(机构一致)', 42, 30, 48, 24),
    ('偏冷(成交额回落至1.5万亿)', 38, 25, 34, 22),
    ('熊市(类似2022-23)', 33, 20, 25, 18),
]:
    m26 = ni26*pe26; m27 = ni27*pe27
    print(f"  {label:<26} 2026净利{ni26}亿×{pe26}x={m26}亿({(m26/mv-1)*100:+.0f}%)  "
          f"2027净利{ni27}亿×{pe27}x={m27}亿({(m27/mv-1)*100:+.0f}%)")
