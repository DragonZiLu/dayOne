#!/usr/bin/env python3
"""中煤能源 601898.SH：5年 FCF/EV 表 + 杜邦拆解 + 分红与净利润匹配"""
import sys
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro, rate_limit_wait

TS = '601898.SH'
pro = init_pro()


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def yi(v, nd=2):
    v = num(v)
    return round(v / 1e8, nd) if v is not None else None


print('=' * 104)
print('一、5年 FCF/EV（年末口径）')
print('=' * 104)
print(f"{'年份':<6}{'OCF':>9}{'Capex':>9}{'FCF':>9}{'年末市值':>10}{'有息负债':>10}{'现金':>9}"
      f"{'EV':>9}{'FCF/EV':>9}{'PE':>7}")
rows = []
for y in [2021, 2022, 2023, 2024, 2025]:
    rate_limit_wait()
    cf = pro.cashflow(ts_code=TS, period=f'{y}1231',
                      fields='end_date,n_cashflow_act,c_pay_acq_const_fiolta')
    bs = pro.balancesheet(ts_code=TS, period=f'{y}1231',
                          fields='end_date,st_borr,lt_borr,bond_payable,lease_liab,money_cap,'
                                 'total_assets,total_liab,total_hldr_eqy_exc_min_int')
    db = pro.daily_basic(ts_code=TS, start_date=f'{y}1215', end_date=f'{y}1231',
                         fields='trade_date,close,total_mv,pe_ttm,pb')
    if cf.empty or bs.empty or db.empty:
        print(f'  {y}: 数据缺失')
        continue
    c, b = cf.iloc[0], bs.iloc[0]
    d = db.sort_values('trade_date').iloc[-1]
    ocf, capex = yi(c['n_cashflow_act']), yi(c['c_pay_acq_const_fiolta'])
    fcf = round(ocf - capex, 2)
    ib = sum(num(b.get(x)) or 0 for x in ['st_borr', 'lt_borr', 'bond_payable', 'lease_liab'])
    ib, cash, mv = round(ib / 1e8, 2), yi(b['money_cap']), round(num(d['total_mv']) / 1e4, 2)
    ev = round(mv + ib - cash, 2)
    rows.append(dict(y=y, fcf=fcf, mv=mv, ev=ev, ratio=round(100 * fcf / ev, 2), pe=num(d['pe_ttm'])))
    print(f"{y:<6}{ocf:>9}{capex:>9}{fcf:>9}{mv:>10}{ib:>10}{cash:>9}{ev:>9}"
          f"{100*fcf/ev:>8.2f}%{num(d['pe_ttm']):>7.1f}")

avg = sum(r['ratio'] for r in rows) / len(rows)
print(f'\n  5年平均 FCF/EV = {avg:.2f}%')

print()
print('=' * 104)
print('二、杜邦拆解（2025年报 / 2026Q3 TTM）')
print('=' * 104)
for period, label in [('20251231', '2025年报'), ('20260930', '2026Q3累计')]:
    rate_limit_wait()
    inc = pro.income(ts_code=TS, period=period,
                     fields='end_date,revenue,total_revenue,n_income,n_income_attr_p')
    bs = pro.balancesheet(ts_code=TS, period=period,
                          fields='end_date,total_assets,total_liab,total_hldr_eqy_exc_min_int')
    if inc.empty or bs.empty:
        continue
    i, b = inc.iloc[0], bs.iloc[0]
    rev, ni = num(i['revenue']), num(i['n_income_attr_p'])
    ta, te = num(b['total_assets']), num(b['total_hldr_eqy_exc_min_int'])
    npm = ni / rev
    turnover = rev / ta
    em = ta / te
    print(f"  {label}: 净利率 {100*npm:.2f}% × 总资产周转 {turnover:.3f} × 权益乘数 {em:.2f} "
          f"= ROE {100*npm*turnover*em:.2f}%  （总资产 {ta/1e8:.0f}亿 归母权益 {te/1e8:.0f}亿）")

print()
print('=' * 104)
print('三、分红/净利润匹配（每股口径，股本 132.59 亿股）')
print('=' * 104)
SH = 132.5866
data = [(2021, 132.82, 0.3010), (2022, 182.41, 0.4130), (2023, 195.34, 0.5550),
        (2024, 193.23, 0.4790), (2025, 178.84, 0.3830)]
for y, ni, dps in data:
    cs = ni / SH
    print(f'  FY{y}: 归母 {ni}亿  每股收益 {cs:.3f}  每股分红 {dps:.4f}  分红率 {100*dps/cs:.1f}%  '
          f'合计 {dps*SH:.1f}亿')
