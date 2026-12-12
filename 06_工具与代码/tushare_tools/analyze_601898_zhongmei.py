#!/usr/bin/env python3
"""中煤能源 601898.SH 深度数据：年度财务/FCF/分红/估值分位/季度趋势/有息负债"""
import sys, json, statistics
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro, rate_limit_wait

BASE = Path('/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache')
TS = '601898.SH'
YEARS = [2019, 2020, 2021, 2022, 2023, 2024, 2025]


def yi(v, nd=2):
    try:
        return round(float(v) / 1e8, nd)
    except (TypeError, ValueError):
        return None


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


d = json.loads((BASE / f'{TS}_research_data.json').read_text())

print('=' * 100)
print('一、年度财务主表（亿元）')
print('=' * 100)
print(f"{'年份':<6}{'营收':>10}{'归母净利':>10}{'净利(含少数)':>13}{'少数占比':>9}"
      f"{'经营CF':>10}{'Capex':>10}{'FCF':>10}{'ROE%':>8}{'负债率%':>9}")
rows = []
for y in YEARS:
    a = d['annual'][str(y)]
    inc, cf, bal = a['income'], a['cashflow'], a['balance']
    fin = (d.get('fina_indicator') or {}).get(str(y), {})
    rev = yi(inc.get('revenue'))
    ni = yi(inc.get('n_income_attr_p'))
    nit = yi(inc.get('net_profit'))
    ocf = yi(cf.get('n_cashflow_act'))
    capex = yi(cf.get('c_pay_acq_const_fiolta'))
    fcf = round(ocf - capex, 2) if (ocf is not None and capex is not None) else None
    roe = fin.get('roe')
    dar = fin.get('debt_to_assets')
    minority = round(100 * (1 - ni / nit), 1) if (ni and nit) else None
    rows.append(dict(y=y, rev=rev, ni=ni, nit=nit, ocf=ocf, capex=capex, fcf=fcf,
                     roe=num(roe), dar=num(dar), minority=minority))
    def s(v, nd=2):
        return f'{v:.{nd}f}' if isinstance(v, (int, float)) else '-'

    print(f"{y:<6}{s(rev):>10}{s(ni):>10}{s(nit):>13}{s(minority, 1):>9}"
          f"{s(ocf):>10}{s(capex):>10}{s(fcf):>10}{s(num(roe)):>8}{s(num(dar)):>9}")

print()
print('=' * 100)
print('二、分红（每股现金分红，按会计年度汇总，取税前 cash_div_tax 最大值口径）')
print('=' * 100)
div = d.get('dividend_data') or []
by_year = {}
for r in div:
    ed = str(r.get('end_date') or '')
    if len(ed) < 4:
        continue
    yy = int(ed[:4])
    cd = num(r.get('cash_div_tax')) or 0
    if cd <= 0:
        continue
    if r.get('div_proc') not in ('实施', None):
        continue
    by_year[yy] = max(by_year.get(yy, 0), cd)
for y in sorted(by_year):
    if y >= 2018:
        print(f'  FY{y}: 每股税前分红 {by_year[y]:.4f} 元')

print()
print('=' * 100)
print('三、季度累计趋势（亿元）')
print('=' * 100)
qmap = d.get('quarterly') or {}
for k in sorted(qmap.keys()):
    q = qmap[k]
    inc = q.get('income') or {}
    cf = q.get('cashflow') or {}
    print(f"  {k:<8} 营收 {yi(inc.get('revenue')):>9} 归母净利 {yi(inc.get('n_income_attr_p')):>9} "
          f"净利(含少数) {yi(inc.get('net_profit')):>9} 经营CF {yi(cf.get('n_cashflow_act')):>9}")

print()
print('=' * 100)
print('四、估值分位（5年日频）+ 有息负债')
print('=' * 100)
pro = init_pro()
df = pro.daily_basic(ts_code=TS, start_date='20210101', end_date='20261030',
                     fields='ts_code,trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,turnover_rate')
df = df.sort_values('trade_date')
rec = df.to_dict('records')
last = rec[-1]
print(f"  最新交易日 {last['trade_date']}  收盘 {last['close']} 元  "
      f"总市值 {last['total_mv']/1e4:.0f} 亿  换手 {last['turnover_rate']}%")


def pct(vals, cur):
    s = sorted(vals)
    return round(100.0 * sum(1 for v in s if v <= cur) / len(s), 1)


for f in ['pe_ttm', 'pb', 'ps_ttm', 'dv_ttm']:
    vals = [r[f] for r in rec if r.get(f) and r[f] > 0]
    cur = last.get(f)
    if not vals or not cur:
        continue
    print(f'  {f}: 当前 {cur:.3f} | 5年均值 {statistics.mean(vals):.3f} | 中位 {statistics.median(vals):.3f} '
          f'| 区间 [{min(vals):.2f}, {max(vals):.2f}] | 分位 {pct(vals, cur)}%')

# 有息负债（最新报告期）
for period, label in [('20260930', '2026Q3'), ('20251231', '2025年报')]:
    rate_limit_wait()
    bs = pro.balancesheet(ts_code=TS, period=period,
                          fields='ts_code,end_date,st_borr,lt_borr,bond_payable,'
                                 'total_liab,total_hldr_eqy_inc_min_int,money_cap,total_assets,notes_payable')
    if bs is not None and not bs.empty:
        r = bs.iloc[0]
        ib = sum(num(r.get(x)) or 0 for x in ['st_borr', 'lt_borr', 'bond_payable'])
        print(f'  {label}: 短期借款 {yi(r.get("st_borr"))} 长期借款 {yi(r.get("lt_borr"))} '
              f'应付债券 {yi(r.get("bond_payable"))} → 有息负债合计 {yi(ib)} 亿 | '
              f'货币资金 {yi(r.get("money_cap"))} 亿 | 净有息负债 {yi(ib - (num(r.get("money_cap")) or 0))} 亿 | '
              f'总资产 {yi(r.get("total_assets"))} 亿 归母权益 {yi(r.get("total_hldr_eqy_inc_min_int"))} 亿')

print()
print('=' * 100)
print('五、股价与市值区间（近1年）')
print('=' * 100)
y1 = [r for r in rec if r['trade_date'] >= '20251030']
cl = [r['close'] for r in y1]
print(f'  近1年 收盘区间 [{min(cl):.2f}, {max(cl):.2f}]  当前 {cl[-1]:.2f}  '
      f'距高点 {100*(cl[-1]/max(cl)-1):.1f}%  距低点 {100*(cl[-1]/min(cl)-1):+.1f}%')
