#!/usr/bin/env python3
"""科达利(002850.SZ) 核心指标计算：成长性/ROE杜邦/FCF-EV/估值分位/同行对比。

数据源：cache/002850.SZ_research_data.json + cache/002850_extra.json（均为 Tushare API）
"""
import json
from pathlib import Path

_PROJ = Path(__file__).parent
base = json.load(open(_PROJ / 'cache' / '002850.SZ_research_data.json'))
ext = json.load(open(_PROJ / 'cache' / '002850_extra.json'))

Y = 1e8
ann = base['annual']
fina = base['fina_indicator']
bal = ext['balance_detail']
yend = ext['year_end_mv']

print('=' * 78)
print('【1】成长性：营收 / 归母净利（亿元）')
print('=' * 78)
print(f"{'年份':<6}{'营收':>10}{'yoy':>10}{'归母':>10}{'yoy':>10}{'毛利率':>9}{'净利率':>9}{'ROE':>8}{'负债率':>8}")
prev_r = prev_n = None
for y in ['2020', '2021', '2022', '2023', '2024', '2025']:
    inc = ann[y]['income']
    r = inc['revenue'] / Y
    n = inc['n_income_attr_p'] / Y
    gp = (inc['revenue'] - inc['oper_cost']) / inc['revenue'] * 100
    nm = n / r * 100
    ry = f'{(r/prev_r-1)*100:+.1f}%' if prev_r else '-'
    ny = f'{(n/prev_n-1)*100:+.1f}%' if prev_n else '-'
    f = fina[y]
    print(f"{y:<6}{r:>10.2f}{ry:>10}{n:>10.2f}{ny:>10}{gp:>8.1f}%{nm:>8.1f}%{f['roe']:>7.2f}%{f['debt_to_assets']:>7.1f}%")
    prev_r, prev_n = r, n
cagr_r = (ann['2025']['income']['revenue'] / ann['2020']['income']['revenue']) ** (1 / 5) - 1
cagr_n = (ann['2025']['income']['n_income_attr_p'] / ann['2020']['income']['n_income_attr_p']) ** (1 / 5) - 1
print(f"2020→2025 CAGR: 营收 {cagr_r*100:.1f}% / 归母 {cagr_n*100:.1f}%")

print()
print('=' * 78)
print('【2】FCF / EV（亿元）')
print('=' * 78)
print(f"{'年份':<6}{'OCF':>9}{'CAPEX':>9}{'FCF':>9}{'市值':>9}{'有息负债':>9}{'现金类':>9}{'EV':>9}{'FCF/EV':>9}")
rows = []
for y in ['2021', '2022', '2023', '2024', '2025']:
    cf = ann[y]['cashflow']
    ocf = cf['n_cashflow_act'] / Y
    cap = cf['c_pay_acq_const_fiolta'] / Y
    fcf = ocf - cap
    b = bal[f'{y}1231']
    ib = (b.get('st_borr') or 0) + (b.get('lt_borr') or 0) + (b.get('bond_payable') or 0) + (b.get('non_cur_liab_due_in1y') or 0)
    ib /= Y
    cash = ((b.get('money_cap') or 0) + (b.get('trad_asset') or 0)) / Y
    mv = yend[y]['total_mv_wan'] / 1e4
    ev = mv + ib - cash
    ratio = fcf / ev * 100
    rows.append((y, fcf, mv, ib, cash, ev, ratio))
    print(f"{y:<6}{ocf:>9.2f}{cap:>9.2f}{fcf:>9.2f}{mv:>9.1f}{ib:>9.2f}{cash:>9.2f}{ev:>9.1f}{ratio:>8.2f}%")
neg = sum(1 for r in rows if r[1] < 0)
print(f"5年中 FCF 为负年数: {neg}（≥2 年则 FCF/EV 需改用累计口径）")
cum_fcf = sum(r[1] for r in rows)
avg_ev = sum(r[5] for r in rows) / len(rows)
print(f"5年累计 FCF = {cum_fcf:.2f} 亿 / 平均 EV = {avg_ev:.1f} 亿 → 年均 FCF/平均EV = {cum_fcf/5/avg_ev*100:.2f}%")

# 当前口径
cur_mv = base['basic_info']['total_mv'] / 1e4
b25 = bal['20251231']
ib25 = ((b25.get('st_borr') or 0) + (b25.get('lt_borr') or 0) + (b25.get('bond_payable') or 0)) / Y
cash25 = ((b25.get('money_cap') or 0) + (b25.get('trad_asset') or 0)) / Y
ev_now = cur_mv + ib25 - cash25
fcf25 = rows[-1][1]
print(f"\n当前: 市值 {cur_mv:.1f}亿 有息负债 {ib25:.2f}亿 现金类 {cash25:.2f}亿 → EV {ev_now:.1f}亿")
print(f"  2025年 FCF {fcf25:.2f}亿 / 当前 EV = {fcf25/ev_now*100:.2f}%")
print(f"  净现金(现金类-有息负债) = {cash25-ib25:.2f} 亿")

print()
print('=' * 78)
print('【3】2025年末杜邦拆解')
print('=' * 78)
inc = ann['2025']['income']
b = bal['20251231']
rev = inc['revenue'] / Y
ni = inc['n_income_attr_p'] / Y
ta = b['total_assets'] / Y
eq = b['total_hldr_eqy_exc_min_int'] / Y
print(f"净利率 {ni/rev*100:.2f}% × 总资产周转 {rev/ta:.3f} × 权益乘数 {ta/eq:.3f} = ROE {ni/rev*rev/ta*ta/eq*100:.2f}%")
print(f"（fina_indicator 口径 ROE={fina['2025']['roe']}%，权益含少数股东时略有差异）")
for y in ['2023', '2024', '2025']:
    i2 = ann[y]['income']; b2 = bal[f'{y}1231']
    r2 = i2['revenue'] / Y; n2 = i2['n_income_attr_p'] / Y
    ta2 = b2['total_assets'] / Y; eq2 = b2['total_hldr_eqy_exc_min_int'] / Y
    print(f"  {y}: 净利率 {n2/r2*100:.2f}% × 周转 {r2/ta2:.3f} × 权益乘数 {ta2/eq2:.3f} = {n2/eq2*100:.2f}%")

print()
print('=' * 78)
print('【4】最新季报 2026Q3 vs 2025Q3（累计口径）')
print('=' * 78)
q = base['quarterly']
q3, q3p = q['2026Q3'], q['2025Q3']
q2, q2p = q['2026Q2'], q['2025Q2']


def _v(d, k):
    return (d.get(k) or 0) / Y


print(f"{'指标':<12}{'2026Q3':>10}{'2025Q3':>10}{'同比':>10}")
for lbl, k, tbl in [('营收', 'revenue', 'income'), ('归母净利', 'n_income_attr_p', 'income'),
                    ('经营现金流', 'n_cashflow_act', 'cashflow'), ('CAPEX', 'c_pay_acq_const_fiolta', 'cashflow')]:
    a, b_ = _v(q3[tbl], k), _v(q3p[tbl], k)
    print(f"{lbl:<12}{a:>10.2f}{b_:>10.2f}{(a/b_-1)*100:>9.1f}%")
i3, i3p = q3['income'], q3p['income']
print(f"{'毛利率':<12}{(i3['revenue']-i3['oper_cost'])/i3['revenue']*100:>9.1f}%"
      f"{(i3p['revenue']-i3p['oper_cost'])/i3p['revenue']*100:>9.1f}%"
      f"{((i3['revenue']-i3['oper_cost'])/i3['revenue'] - (i3p['revenue']-i3p['oper_cost'])/i3p['revenue'])*100:>9.1f}pp")
print(f"{'净利率':<12}{i3['n_income_attr_p']/i3['revenue']*100:>9.2f}%"
      f"{i3p['n_income_attr_p']/i3p['revenue']*100:>9.2f}%"
      f"{(i3['n_income_attr_p']/i3['revenue']-i3p['n_income_attr_p']/i3p['revenue'])*100:>9.2f}pp")
# 单季推算
print('\n单季推算（Q3单季 = 前三季累计 - 上半年累计）：')
for lbl, tbl, k in [('营收', 'income', 'revenue'), ('归母净利', 'income', 'n_income_attr_p')]:
    s26 = _v(q3[tbl], k) - _v(q2[tbl], k)
    s25 = _v(q3p[tbl], k) - _v(q2p[tbl], k)
    print(f"  {lbl}: 2026Q3单季 {s26:.2f}亿 vs 2025Q3单季 {s25:.2f}亿 → {(s26/s25-1)*100:+.1f}%")
# 应收/存货/合同负债
print('\n资产负债结构（亿元）：')
for lbl, k in [('总资产', 'total_assets'), ('总负债', 'total_liab'), ('净资产', 'total_hldr_eqy_inc_min_int'),
               ('货币资金', 'money_cap'), ('应收账款', 'accounts_receiv')]:
    print(f"  {lbl}: 2026Q3 {_v(q3['balance'], k):.2f} / 2025年末 {_v(bal['20251231'], k):.2f}")
print(f"  2026Q3 资产负债率 = {_v(q3['balance'],'total_liab')/_v(q3['balance'],'total_assets')*100:.1f}%")

print()
print('=' * 78)
print('【5】分红')
print('=' * 78)
divs = ext.get('dividend', [])
seen = {}
for r in divs:
    if r.get('div_proc') == '实施' and r.get('cash_div_tax'):
        bs = r.get('base_share')
        try:
            bs = float(bs)
        except (TypeError, ValueError):
            continue
        seen[str(r['end_date'])[:4]] = (float(r['cash_div_tax']), bs)
print(f"{'年度':<6}{'每股派息(元)':>14}{'分红总额(亿)':>14}{'当年归母(亿)':>14}{'分红率':>10}")
for y in sorted(seen):
    dps, bs = seen[y]
    tot = dps * bs * 1e4 / 1e8
    ni_y = ann[y]['income']['n_income_attr_p'] / Y if y in ann else None
    pr = f'{tot/ni_y*100:.1f}%' if ni_y else '-'
    print(f"{y:<6}{dps:>14.2f}{tot:>14.2f}{(ni_y or 0):>14.2f}{pr:>10}")
print('（股息率校验：2025年度每股2.5元 ÷ 现价 ≈ %.2f%%，与 daily_basic dv_ttm=%.2f%% 比对）'
      % (2.5 / (base['basic_info']['total_mv'] / 1e4 * 1e8 / 2.76e8) * 100, base['basic_info']['dv_ttm']))

print()
print('=' * 78)
print('【6】估值分位（近 5 年：2021-10-27 ~ 2026-10-27）')
print('=' * 78)
db = ext['daily_basic']
cut = [r for r in db if str(r['trade_date']) >= '20211027']
import statistics as st
for fld in ['pe_ttm', 'pb', 'ps_ttm', 'dv_ttm']:
    vals = [float(r[fld]) for r in cut if r.get(fld) is not None and f'{float(r[fld])}' != 'nan']
    if not vals:
        continue
    cur = float(cut[-1][fld]) if cut[-1].get(fld) is not None else None
    vals_s = sorted(vals)
    pct = sum(1 for v in vals_s if v <= cur) / len(vals_s) * 100 if cur else None
    print(f"{fld:<8} 当前 {cur} | 5年中位 {st.median(vals):.2f} | 均值 {st.mean(vals):.2f} | "
          f"最低 {min(vals):.2f} 最高 {max(vals):.2f} | 分位 {pct:.1f}%")
print(f"样本 {len(cut)} 个交易日，当前收盘 {cut[-1]['close']}，总股本 {float(cut[-1]['total_share'])/1e4:.4f} 亿股")

print()
print('=' * 78)
print('【7】同行对比（2025年报）')
print('=' * 78)
print(f"{'公司':<12}{'营收(亿)':>10}{'归母(亿)':>10}{'净利率':>9}{'ROE':>8}{'PE':>8}{'PB':>7}{'市值(亿)':>10}")
pb_map = dict(zip(['300953.SZ', '300382.SZ', '301587.SZ', '301210.SZ', '002600.SZ'], ['震裕科技', '斯莱克', '中瑞股份', '金杨股份', '领益智造']))
peers = base.get('peers') or {}
pn = {'300953.SZ': '震裕科技', '300382.SZ': '斯莱克', '301587.SZ': '中瑞股份', '301210.SZ': '金杨股份', '002600.SZ': '领益智造'}
inc25 = ann['2025']['income']
print(f"{'科达利':<12}{inc25['revenue']/Y:>10.2f}{inc25['n_income_attr_p']/Y:>10.2f}"
      f"{inc25['n_income_attr_p']/inc25['revenue']*100:>8.1f}%{fina['2025']['roe']:>7.2f}%"
      f"{base['basic_info']['pe_ttm']:>8.1f}{base['basic_info']['pb']:>7.2f}{base['basic_info']['total_mv']/1e4:>10.0f}")
for c, nm in pn.items():
    pf = ext['peers_fin'].get(c, {}).get('2025', {})
    i, f, b_ = pf.get('income'), pf.get('fina'), peers.get(c, {})
    if not i:
        continue
    r_ = float(i['revenue']) / Y
    n_ = float(i['n_income_attr_p']) / Y
    print(f"{nm:<12}{r_:>10.2f}{n_:>10.2f}{n_/r_*100:>8.1f}%{float(f['roe']):>7.2f}%"
          f"{(b_.get('pe_ttm') or 0):>8.1f}{(b_.get('pb') or 0):>7.2f}{(b_.get('total_mv') or 0)/1e4:>10.0f}")
