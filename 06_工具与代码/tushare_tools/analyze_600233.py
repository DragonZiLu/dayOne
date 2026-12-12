#!/usr/bin/env python3
"""圆通速递财务指标计算：毛利率/费用率/单季拆解/现金流/估值分位。"""
import json
from pathlib import Path
import pandas as pd

p = Path(__file__).parent / 'cache' / '600233.SH_extra.json'
d = json.loads(p.read_text(encoding='utf-8'))


def g(tbl, per, k):
    v = (d[tbl].get(per) or {}).get(k)
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


rows = []
for per in ['20201231', '20211231', '20221231', '20231231', '20241231',
            '20250331', '20250630', '20250930', '20251231',
            '20260331', '20260630', '20260930']:
    rev = g('income', per, 'revenue')
    cost = g('income', per, 'oper_cost')
    ni = g('income', per, 'n_income_attr_p')
    if not rev:
        continue
    ocf = g('cashflow', per, 'n_cashflow_act')
    capex = g('cashflow', per, 'c_pay_acq_const_fiolta')
    rows.append({
        'period': per,
        '营收亿': round(rev / 1e8, 1),
        '营业成本亿': round(cost / 1e8, 1) if cost else None,
        '毛利亿': round((rev - cost) / 1e8, 1) if cost else None,
        '毛利率%': round((rev - cost) / rev * 100, 2) if cost else None,
        '销售费用率%': round((g('income', per, 'sell_exp') or 0) / rev * 100, 2),
        '管理费用率%': round((g('income', per, 'admin_exp') or 0) / rev * 100, 2),
        '研发费用率%': round((g('income', per, 'rd_exp') or 0) / rev * 100, 2),
        '营业利润亿': round((g('income', per, 'operate_profit') or 0) / 1e8, 2),
        '营业利润率%': round((g('income', per, 'operate_profit') or 0) / rev * 100, 2),
        '归母净利亿': round(ni / 1e8, 2) if ni else None,
        '净利率%': round(ni / rev * 100, 2) if ni else None,
        '经营现金流亿': round(ocf / 1e8, 2) if ocf else None,
        '资本开支亿': round(capex / 1e8, 2) if capex else None,
        'FCF亿': round((ocf - capex) / 1e8, 2) if (ocf and capex) else None,
    })
df = pd.DataFrame(rows)
print('=== 利润表与现金流（累计口径，亿元/%）===')
print(df.to_string(index=False))

print('\n=== 单季拆解（营收/归母/净利率）===')
pairs = [('20250331', '2025Q1'), ('20250630', '2025Q2'), ('20250930', '2025Q3'),
         ('20251231', '2025Q4'), ('20260331', '2026Q1'), ('20260630', '2026Q2'),
         ('20260930', '2026Q3')]
prev = {'2025Q1': None, '2025Q2': '20250331', '2025Q3': '20250630', '2025Q4': '20250930',
        '2026Q1': None, '2026Q2': '20260331', '2026Q3': '20260630'}
for per, lab in pairs:
    rev = g('income', per, 'revenue')
    ni = g('income', per, 'n_income_attr_p')
    pr = prev[lab]
    if pr:
        rev_s = rev - g('income', pr, 'revenue')
        ni_s = ni - g('income', pr, 'n_income_attr_p')
    else:
        rev_s, ni_s = rev, ni
    print(f"{lab}: 单季营收 {rev_s/1e8:7.1f}亿  单季归母 {ni_s/1e8:6.2f}亿  单季净利率 {ni_s/rev_s*100:5.2f}%")

print('\n=== 资产负债表（亿元）===')
for per in ['20241231', '20251231', '20260930', '20250930']:
    ta = g('balance', per, 'total_assets')
    tl = g('balance', per, 'total_liab')
    eq = g('balance', per, 'total_hldr_eqy_exc_min_int')
    cash = g('balance', per, 'money_cap')
    st = g('balance', per, 'st_borr')
    lt = g('balance', per, 'lt_borr')
    bond = g('balance', per, 'bond_payable')
    print(f"{per}: 总资产 {ta/1e8:.1f} 总负债 {tl/1e8:.1f} 负债率 {tl/ta*100:.2f}% "
          f"归母权益 {eq/1e8:.1f} 货币资金 {cash/1e8:.1f} 短期借款 {(st or 0)/1e8:.1f} "
          f"长期借款 {(lt or 0)/1e8:.1f} 应付债券 {(bond or 0)/1e8:.1f} 商誉 {(g('balance',per,'goodwill') or 0)/1e8:.2f}")

print('\n=== 估值分位（近5年 daily_basic）===')
db = pd.DataFrame(d['daily_basic'])
for col in ['pe_ttm', 'pb', 'ps_ttm', 'dv_ttm']:
    db[col] = pd.to_numeric(db[col], errors='coerce')
db['total_mv'] = pd.to_numeric(db['total_mv'], errors='coerce')
last = db.iloc[-1]
print(f"最新交易日 {last['trade_date']} 收盘 {last['close']} PE_TTM {last['pe_ttm']:.2f} "
      f"PB {last['pb']:.2f} PS {last['ps_ttm']:.2f} 股息率 {last['dv_ttm']:.2f}% 总市值 {last['total_mv']/1e4:.0f}亿")
for col in ['pe_ttm', 'pb', 'dv_ttm']:
    s = db[col].dropna()
    s = s[s > 0]
    cur = float(last[col])
    print(f"{col}: 当前 {cur:.2f} | 5年分位 {(s < cur).mean()*100:.1f}% | 中位 {s.median():.2f} "
          f"| 均值 {s.mean():.2f} | 最低 {s.min():.2f} | 最高 {s.max():.2f}")

print('\n=== 分红（近10年现金分红，元/股税前）===')
div = pd.DataFrame(d['dividend'])
div = div[div['div_proc'].astype(str).str.contains('实施')]
div['end_date'] = div['end_date'].astype(str)
div['cash_div_tax'] = pd.to_numeric(div['cash_div_tax'], errors='coerce')
agg = div.groupby(div['end_date'].str[:4]).agg(
    现金分红合计=('cash_div_tax', 'sum'), 实施次数=('cash_div_tax', 'size')).reset_index()
agg.columns = ['会计年度', '每股现金分红(税前,元)', '实施次数']
print(agg.tail(12).to_string(index=False))
