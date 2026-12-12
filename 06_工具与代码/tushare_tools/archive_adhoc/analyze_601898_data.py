#!/usr/bin/env python3
"""中煤能源 601898.SH 数据汇总 v2：分红/估值分位/有息负债/净利拆解"""
import sys, statistics
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro, rate_limit_wait

TS = '601898.SH'
pro = init_pro()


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


print('=' * 100)
print('一、分红历史（每股税前现金分红，按会计年度汇总：中期+年度）')
print('=' * 100)
div = pro.dividend(ts_code=TS, fields='end_date,div_proc,cash_div,cash_div_tax,ex_date')
div = div[div['div_proc'] == '实施'].copy()
div['fy'] = div['end_date'].str[:4].astype(int)
div['is_mid'] = div['end_date'].str[4:8] == '0630'
g = div.groupby(['fy', 'is_mid'])['cash_div'].max().unstack()
for fy in sorted(g.index):
    if fy < 2018:
        continue
    mid = g.loc[fy].get(True)
    ann = g.loc[fy].get(False)
    mid = 0 if (mid is None or mid != mid) else mid
    ann = 0 if (ann is None or ann != ann) else ann
    print(f'  FY{fy}: 中期 {mid:.4f} + 年度 {ann:.4f} = 合计 {mid+ann:.4f} 元/股')

print()
print('=' * 100)
print('二、估值分位（5年日频，2021-01-01~2026-10-30）')
print('=' * 100)
df = pro.daily_basic(ts_code=TS, start_date='20210101', end_date='20261030',
                     fields='trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv')
df = df.sort_values('trade_date')
rec = df.to_dict('records')
last = rec[-1]
shares = last['total_mv'] / last['close'] / 1e4  # 亿股
print(f"  最新 {last['trade_date']}: 收盘 {last['close']} 元  总市值 {last['total_mv']/1e4:.0f} 亿  "
      f"总股本 {shares:.1f} 亿股")


def pct(vals, cur):
    s = sorted(vals)
    return round(100.0 * sum(1 for v in s if v <= cur) / len(s), 1)


for f, name in [('pe_ttm', 'PE(TTM)'), ('pb', 'PB'), ('ps_ttm', 'PS'), ('dv_ttm', '股息率%')]:
    vals = [r[f] for r in rec if r.get(f) and r[f] > 0]
    cur = last.get(f)
    if not vals or not cur:
        continue
    print(f'  {name:<8} 当前 {cur:>7.3f} | 5年均值 {statistics.mean(vals):>7.3f} | 中位 {statistics.median(vals):>7.3f} '
          f'| 区间 [{min(vals):.2f}, {max(vals):.2f}] | 分位 {pct(vals, cur)}%')

print(f"  近1年收盘区间 [{min(r['close'] for r in rec if r['trade_date']>='20251030'):.2f}, "
      f"{max(r['close'] for r in rec if r['trade_date']>='20251030'):.2f}] 元")

print()
print('=' * 100)
print('三、有息负债（亿元）')
print('=' * 100)
for period in ['20251231', '20260630', '20260930']:
    rate_limit_wait()
    bs = pro.balancesheet(ts_code=TS, period=period,
                          fields='end_date,st_borr,lt_borr,bond_payable,lease_liab,money_cap,'
                                 'total_liab,total_assets,total_hldr_eqy_inc_min_int,'
                                 'notes_payable,accounts_payable,fix_assets,cip')
    if bs is None or bs.empty:
        print(f'  {period}: 无数据')
        continue
    r = bs.iloc[0]
    ib = sum(num(r.get(x)) or 0 for x in ['st_borr', 'lt_borr', 'bond_payable', 'lease_liab'])
    print(f"  {period}: 短借 {yi(r.get('st_borr'))} 长借 {yi(r.get('lt_borr'))} 债券 {yi(r.get('bond_payable'))} "
          f"租赁 {yi(r.get('lease_liab'))} → 有息 {yi(ib)} | 现金 {yi(r.get('money_cap'))} | "
          f"净有息 {yi(ib - (num(r.get('money_cap')) or 0))} | 总资产 {yi(r.get('total_assets'))} | "
          f"总负债 {yi(r.get('total_liab'))}")

print()
print('=' * 100)
print('四、利润表关键项（亿元）与少数股东占比')
print('=' * 100)
for period, label in [('20221231', '2022年报'), ('20231231', '2023年报'), ('20241231', '2024年报'),
                      ('20251231', '2025年报'), ('20250930', '2025Q3'), ('20260930', '2026Q3')]:
    rate_limit_wait()
    d = pro.income(ts_code=TS, period=period,
                   fields='end_date,revenue,oper_cost,operate_profit,total_profit,n_income,n_income_attr_p,'
                          'rd_exp,sell_exp,admin_exp,fin_exp,assets_impair_loss,invest_income,'
                          'non_oper_income,non_oper_exp,income_tax')
    if d is None or d.empty:
        continue
    r = d.iloc[0]
    rev, cost = num(r.get('revenue')), num(r.get('oper_cost'))
    ni_t, ni_p = num(r.get('n_income')), num(r.get('n_income_attr_p'))
    gm = round(100 * (1 - cost / rev), 1) if rev and cost else None
    np_m = round(100 * ni_t / rev, 1) if rev and ni_t else None
    mi = round(100 * (1 - ni_p / ni_t), 1) if ni_t and ni_p else None
    print(f"  {label}: 营收 {yi(rev)} 毛利 {gm}% 营业利润 {yi(r.get('operate_profit'))} "
          f"利润总额 {yi(r.get('total_profit'))} 净利 {yi(ni_t)} 归母 {yi(ni_p)} 少数占比 {mi}% "
          f"净利率 {np_m}% | 减值 {yi(r.get('assets_impair_loss'))} 投资收益 {yi(r.get('invest_income'))} "
          f"研发 {yi(r.get('rd_exp'))}")
