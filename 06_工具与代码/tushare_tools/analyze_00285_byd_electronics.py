#!/usr/bin/env python3
"""比亚迪电子(00285.HK) 财务/估值量化汇总

口径：
- 财报货币 CNY，港股股价 HKD；HKDCNY ≈ 0.852（2026-12-06，USDCNH 6.6742 / USDHKD 7.8333）
- 市值 = 收盘价 × 总股本 22.532 亿股
- FCF = 经营业务现金净额 - (购建固定资产 + 购建无形资产及其他资产)
- EV = 市值 + 有息负债(短期贷款+长期贷款+融资租赁负债) - 现金及等价物
"""
import pandas as pd
import numpy as np
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
C = Path(__file__).resolve().parent / 'cache'
pd.set_option('display.width', 260)

inc = pd.read_csv(C / '00285_income_wide.csv', index_col=0)
bs = pd.read_csv(C / '00285_balancesheet_wide.csv', index_col=0)
cf = pd.read_csv(C / '00285_cashflow_wide.csv', index_col=0)
px = pd.read_csv(C / '00285_daily.csv')
px['trade_date'] = px['trade_date'].astype(str)
px['dt'] = pd.to_datetime(px.trade_date, format='%Y%m%d')
J = json.load(open(C / '00285.HK_research_data.json'))
fi = pd.DataFrame(J['fina_indicator'])

SHARES = 22.53204
HKDCNY = 6.6742 / 7.8333
YI = 1e8


def g(df, d, col):
    try:
        v = df.loc[d, col]
        return float(v) / YI
    except Exception:
        return np.nan


def build(d):
    rev = g(inc, d, '营业额')
    gp = g(inc, d, '毛利')
    ni = g(inc, d, '股东应占溢利')
    ocf = g(cf, d, '经营业务现金净额')
    capex = abs(g(cf, d, '购建固定资产')) + abs(g(cf, d, '购建无形资产及其他资产'))
    fcf = ocf - capex
    cash = g(bs, d, '现金及等价物')
    cashish = np.nansum([cash, g(bs, d, '受限制存款及现金'), g(bs, d, '指定以公允价值记账之金融资产(流动)')])
    st, lt = g(bs, d, '短期贷款'), g(bs, d, '长期贷款')
    lease = np.nansum([g(bs, d, '融资租赁负债(流动)'), g(bs, d, '融资租赁负债(非流动)')])
    ib = np.nansum([st, lt, lease])
    return dict(rev=rev, gp=gp, gpm=gp / rev * 100 if rev else np.nan, ni=ni,
                npm=ni / rev * 100 if rev else np.nan, ocf=ocf, capex=capex, fcf=fcf,
                fcf_ni=fcf / ni if ni else np.nan, cash=cash, cashish=cashish,
                st=st, lt=lt, lease=lease, ib=ib)


rows = []
for y in range(2016, 2026):
    d = int(f'{y}1231')
    r = build(d)
    p = px[px.trade_date <= str(d)]
    close = float(p.close.iloc[-1]) if len(p) else np.nan
    mcap = close * SHARES * HKDCNY
    r.update(year=y, close=close, mcap_hkd=close * SHARES, mcap=mcap, ev=mcap + r['ib'] - r['cash'],
             fcf_ev=(r['fcf'] / (mcap + r['ib'] - r['cash']) * 100) if mcap > 0 else np.nan)
    r['div_paid'] = abs(g(cf, d, '已付股息(融资)'))
    rows.append(r)

ann = pd.DataFrame(rows)[['year', 'rev', 'gp', 'gpm', 'ni', 'npm', 'ocf', 'capex', 'fcf', 'fcf_ni',
                          'cash', 'ib', 'close', 'mcap_hkd', 'mcap', 'ev', 'fcf_ev', 'div_paid']]
ann['payout'] = ann.div_paid / ann.ni * 100
print('=== 年度核心（CNY 亿；市值按年末价×22.53亿股×HKDCNY）===')
print(ann.round(2).to_string(index=False))

# 2026H1
d = 20260630
r = build(d)
close = float(px.close.iloc[-1])
mcap = close * SHARES * HKDCNY
ev = mcap + r['ib'] - r['cash']
ev_ish = mcap + r['ib'] - r['cashish']
print('\n=== 2026H1 ===')
print(f"营收 {r['rev']:.1f} 亿 (+2.0%), 毛利 {r['gp']:.1f} 亿 ({r['gpm']:.2f}%), 归母净利 {r['ni']:.1f} 亿 ({r['npm']:.2f}%)")
print(f"OCF {r['ocf']:.1f}, CAPEX {r['capex']:.1f}, FCF {r['fcf']:.1f}")
print(f"现金 {r['cash']:.1f}, 类现金合计 {r['cashish']:.1f}, 有息负债 {r['ib']:.1f}")
print(f"最新价 {close} HKD, 市值 {mcap:.1f} 亿CNY / {close*SHARES:.1f} 亿HKD, EV {ev:.1f}, EV(扣类现金) {ev_ish:.1f}")
print(f"半年 FCF/EV {r['fcf']/ev*100:.2f}%, 年化 {r['fcf']*2/ev*100:.2f}%")

# 估值
l = fi[fi.end_date == '20260630'].iloc[0]
eps_ttm, bps = float(l.eps_ttm), float(l.bps)
print('\n=== 当前估值 ===')
print(f'EPS_TTM {eps_ttm:.4f} CNY, BPS {bps:.2f} CNY')
print(f'股价 {close} HKD = {close*HKDCNY:.2f} CNY')
print(f'PE(TTM) = {close*HKDCNY/eps_ttm:.1f}x, PB = {close*HKDCNY/bps:.2f}x')
print(f'2026H1 年化 EPS {float(l.basic_eps)*2:.3f} → 年化PE {close*HKDCNY/(float(l.basic_eps)*2):.1f}x')
print(f'2025 派息: 已付股息 {ann.loc[ann.year==2025,"div_paid"].iloc[0]:.1f} 亿, 派息率 {ann.loc[ann.year==2025,"payout"].iloc[0]:.1f}%, '
      f'股息率 {ann.loc[ann.year==2025,"div_paid"].iloc[0]/mcap*100:.2f}%')

# 历史 PE/PB 分位
f2 = fi[fi.end_date.str.endswith(('0630', '1231'))].copy()
f2 = f2.dropna(subset=['eps_ttm', 'bps'])
f2['ed'] = pd.to_datetime(f2.end_date, format='%Y%m%d')
fx_by_year = {2016: 0.855, 2017: 0.835, 2018: 0.875, 2019: 0.895, 2020: 0.845,
              2021: 0.818, 2022: 0.894, 2023: 0.906, 2024: 0.925, 2025: 0.912, 2026: 0.852}


def series(start='2016-01-01'):
    p = px[px.dt >= start].copy()
    p['eps'] = np.nan
    p['bps_'] = np.nan
    for _, rr in f2.iterrows():
        m = (p.dt >= rr.ed)
        p.loc[m, 'eps'] = float(rr.eps_ttm)
        p.loc[m, 'bps_'] = float(rr.bps)
    p['fx'] = p.dt.dt.year.map(fx_by_year).fillna(0.86)
    p['pe'] = p.close * p.fx / p.eps
    p['pb'] = p.close * p.fx / p.bps_
    return p.dropna(subset=['pe', 'pb'])


s = series()
s = s[(s.pe > 0) & (s.pe < 100)]
print(f'\n=== 历史估值分位（{s.dt.min().date()} ~ {s.dt.max().date()}, {len(s)} 交易日）===')
for col in ['pe', 'pb']:
    cur = s[col].iloc[-1]
    print(f'{col.upper()}: 当前 {cur:.1f}x, 分位 {(s[col] <= cur).mean()*100:.0f}%, 中位 {s[col].median():.1f}x, '
          f'10/90分位 {s[col].quantile(0.1):.1f}/{s[col].quantile(0.9):.1f}x')

last1y = px[px.dt >= px.dt.max() - pd.Timedelta(days=365)]
print(f"\n52周高低 {last1y.low.min():.2f} ~ {last1y.high.max():.2f} HKD, 现价分位 {(last1y.close <= close).mean()*100:.0f}%")
print(f"2021以来高低 {px[px.dt>='2021-01-01'].low.min():.2f} ~ {px[px.dt>='2021-01-01'].high.max():.2f} HKD")
print(f"历史最高 {px.high.max():.2f} ({px.loc[px.high.idxmax(),'trade_date']})")
print(f"\n近5年 ROE: {fi[fi.end_date.str.endswith('1231')].tail(5)[['end_date','roe_avg','gross_profit_ratio','net_profit_ratio']].to_string(index=False)}")

ann.to_csv(C / '00285_annual_metrics.csv', index=False)
