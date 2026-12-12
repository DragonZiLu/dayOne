#!/usr/bin/env python3
"""华润三九 数据体检：年度/季度/FCF-EV/分红/估值分位。"""
import json
from pathlib import Path

PROJ = Path(__file__).parent
D = json.loads((PROJ / 'cache' / '000999.SZ_huarun.json').read_text(encoding='utf-8'))
YI = 1e8


def v(sec, per, k):
    try:
        x = (D[sec].get(per) or {})
        x = x.get(k) if sec == 'annual' else x
        return float(x) if x not in (None, '', 'None') else None
    except (TypeError, ValueError):
        return None


def g(per, table, k):
    tbl = (D['annual'].get(per) or {}).get(table) or {}
    x = tbl.get(k)
    try:
        return float(x) if x is not None else 0.0
    except (TypeError, ValueError):
        return 0.0


print('=== 基本信息 ===')
for k in ('name', 'industry', 'list_date', 'pe_ttm', 'pb', 'ps_ttm', 'dv_ttm', 'total_mv', 'circ_mv', 'trade_date'):
    print(f'  {k}: {D["basic"].get(k)}')

print('\n=== 年度损益 (亿) ===')
print(f"{'年':<6}{'营收':>9}{'YoY%':>8}{'毛利':>9}{'毛利率%':>9}{'归母':>9}{'YoY%':>8}"
      f"{'扣非':>9}{'销售费':>9}{'管理费':>8}{'研发':>8}{'财务费':>8}{'净利率%':>9}")
prev = None
for y in ['2020', '2021', '2022', '2023', '2024', '2025']:
    per = f'{y}1231'
    rev = g(per, 'income', 'revenue')
    cost = g(per, 'income', 'oper_cost')
    ni = g(per, 'income', 'n_income_attr_p')
    yoy = (rev / prev - 1) * 100 if prev else None
    fin = D['fina'].get(per) or {}
    dedt = float(fin.get('profit_dedt') or 0) / YI
    print(f"{y:<6}{rev/YI:>9.1f}{(yoy if yoy else 0):>8.1f}{(rev-cost)/YI:>9.1f}"
          f"{(rev-cost)/rev*100:>9.1f}{ni/YI:>9.1f}"
          f"{(float(fin.get('netprofit_yoy') or 0)):>8.1f}{dedt:>9.1f}"
          f"{g(per,'income','sell_exp')/YI:>9.1f}{g(per,'income','admin_exp')/YI:>8.1f}"
          f"{g(per,'income','rd_exp')/YI:>8.1f}{g(per,'income','fin_exp')/YI:>8.1f}"
          f"{ni/rev*100:>9.1f}")
    prev = rev

print('\n=== 现金流 / FCF / EV ===')
print(f"{'年':<6}{'OCF':>9}{'CAPEX':>8}{'FCF':>9}{'净利':>9}{'净现比':>8}{'年末市值':>10}"
      f"{'有息负债':>10}{'现金':>8}{'EV':>9}{'FCF/EV%':>9}{'分红亿':>8}{'派息率%':>8}")
DIV = {'2020': 0.50 * 9.789, '2021': 0.8528 * 9.8714, '2022': 1.00 * 9.88346,
       '2023': 1.50 * 9.88184, '2024': (1.00 * 12.84299 + 0.32 * 12.84299),
       '2025': (0.45 * 16.64254 + 0.59 * 16.64218)}
for y in ['2020', '2021', '2022', '2023', '2024', '2025']:
    per = f'{y}1231'
    ocf = g(per, 'cashflow', 'n_cashflow_act')
    capex = g(per, 'cashflow', 'c_pay_acq_const_fiolta')
    fcf = (ocf - capex) / YI
    ni = g(per, 'income', 'n_income_attr_p') / YI
    cash = g(per, 'balance', 'money_cap')
    st = g(per, 'balance', 'st_borr')
    lt = g(per, 'balance', 'lt_borr')
    bond = g(per, 'balance', 'bond_payable')
    due1y = g(per, 'balance', 'non_cur_liab_due_1y')
    lease = g(per, 'balance', 'lease_liab')
    mv = float((D['year_end_mv'].get(y) or {}).get('total_mv') or 0) / 1e4
    nd = (st + lt + bond + due1y + lease - cash) / YI
    ev = mv + nd
    div = DIV[y]
    print(f"{y:<6}{ocf/YI:>9.1f}{capex/YI:>8.1f}{fcf:>9.1f}{ni:>9.1f}{ocf/YI/ni:>8.2f}"
          f"{mv:>10.0f}{nd:>10.1f}{cash/YI:>8.1f}{ev:>9.0f}{fcf/ev*100:>9.2f}{div:>8.2f}{div/ni*100:>8.1f}")

print('\n=== 资产负债 (亿) ===')
print(f"{'年':<6}{'总资产':>9}{'总负债':>9}{'负债率%':>9}{'归母权益':>10}{'商誉':>8}{'无形':>8}"
      f"{'应收':>8}{'存货':>8}{'合同负债':>10}{'流动比':>8}")
for y in ['2020', '2021', '2022', '2023', '2024', '2025']:
    per = f'{y}1231'
    ta = g(per, 'balance', 'total_assets')
    tl = g(per, 'balance', 'total_liab')
    eq = g(per, 'balance', 'total_hldr_eqy_exc_min_int')
    ca = g(per, 'balance', 'total_cur_assets')
    cl = g(per, 'balance', 'total_cur_liab')
    print(f"{y:<6}{ta/YI:>9.1f}{tl/YI:>9.1f}{tl/ta*100:>9.1f}{eq/YI:>10.1f}"
          f"{g(per,'balance','goodwill')/YI:>8.1f}{g(per,'balance','intang_assets')/YI:>8.1f}"
          f"{g(per,'balance','accounts_receiv')/YI:>8.1f}{g(per,'balance','inventories')/YI:>8.1f}"
          f"{g(per,'balance','contract_liab')/YI:>10.1f}{(ca/cl if cl else 0):>8.2f}")

print('\n=== ROE / 指标 ===')
for per in ['20201231', '20211231', '20221231', '20231231', '20241231', '20251231', '20260930']:
    f = D['fina'].get(per) or {}
    if f:
        print(f"  {per}: ROE={f.get('roe')} ROE扣非={f.get('roe_dt')} EPS={f.get('eps')} "
              f"BPS={f.get('bps')} 毛利率={f.get('grossprofit_margin')} "
              f"净利率={f.get('netprofit_margin')} 负债率={f.get('debt_to_assets')} "
              f"OCF/营收={f.get('ocf_to_or')}")

print('\n=== 季度 (累计→单季, 亿) ===')
qs = ['20250331', '20250630', '20250930', '20251231', '20260331', '20260630', '20260930']


def qget(per, table, k):
    src = D['quarterly'].get(per) or D['annual'].get(per) or {}
    x = (src.get(table) or {}).get(k)
    try:
        return float(x) if x is not None else 0.0
    except (TypeError, ValueError):
        return 0.0


for i, per in enumerate(qs):
    rev = qget(per, 'income', 'revenue')
    ni = qget(per, 'income', 'n_income_attr_p')
    ocf = qget(per, 'cashflow', 'n_cashflow_act')
    # 单季 = 本期累计 - 上期累计（同一年内）
    if per[4:6] == '03':
        q_rev, q_ni, q_ocf = rev, ni, ocf
    else:
        prev_map = {'0630': '0331', '0930': '0630', '1231': '0930'}
        prev = per[:4] + prev_map[per[4:]]
        q_rev = rev - qget(prev, 'income', 'revenue')
        q_ni = ni - qget(prev, 'income', 'n_income_attr_p')
        q_ocf = ocf - qget(prev, 'cashflow', 'n_cashflow_act')
    print(f"  {per}: 累计营收={rev/YI:.2f} 累计归母={ni/YI:.2f} | "
          f"单季营收={q_rev/YI:.2f} 单季归母={q_ni/YI:.2f} 单季OCF={q_ocf/YI:.2f}")

print('\n=== 估值分位（2020-01 起 82 个月末） ===')
mv = D['monthly_val']
import statistics as st


def pct(series, cur):
    s = [x for x in series if x is not None]
    if not s:
        return None
    return sum(1 for x in s if x <= cur) / len(s) * 100


for k in ('pe_ttm', 'pb', 'dv_ttm', 'ps_ttm'):
    ser = []
    for r in mv:
        try:
            ser.append(float(r[k]))
        except (TypeError, ValueError):
            ser.append(None)
    valid = [x for x in ser if x is not None]
    cur = valid[-1] if valid else None
    print(f"  {k}: 当前={cur:.4f} 均值={st.mean(valid):.2f} 中位={st.median(valid):.2f} "
          f"最低={min(valid):.2f} 最高={max(valid):.2f} 分位={pct(valid, cur):.1f}%")

print('\n=== 近 24 个月末估值 ===')
for r in mv[-24:]:
    print(f"  {r['trade_date']} close={r['close']} PE={r['pe_ttm']} PB={r['pb']} "
          f"股息率={r['dv_ttm']} 市值={float(r['total_mv'])/1e4:.0f}亿")
