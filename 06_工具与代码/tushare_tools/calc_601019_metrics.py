#!/usr/bin/env python3
"""山东出版 601019.SH：十年财务汇总 + FCF/EV + 分红历史 + 同业2025财务"""
import sys, json
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro, rate_limit_wait

CACHE = Path('/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache')
d = json.load(open(CACHE / '601019.SH_research_data.json'))
det = json.load(open(CACHE / '601019_SH_detail.json'))

print('=== 1. 十年财务（亿元）===')
print(f"{'年':<6}{'营收':>8}{'营业利润':>9}{'归母':>8}{'OCF':>8}{'CAPEX':>8}{'FCF':>8}{'总资产':>9}{'净资产':>9}{'负债率':>8}")
rows = {}
for y in sorted(d['annual'].keys()):
    a = d['annual'][y]
    inc, cf, bal = a.get('income'), a.get('cashflow'), a.get('balance')
    if not inc:
        continue
    rev = inc['revenue'] / 1e8
    op = inc['operate_profit'] / 1e8
    ni = inc['n_income_attr_p'] / 1e8
    ocf = cf['n_cashflow_act'] / 1e8 if cf else None
    capex = cf['c_pay_acq_const_fiolta'] / 1e8 if cf else None
    fcf = (ocf - capex) if (ocf is not None and capex is not None) else None
    ta = bal['total_assets'] / 1e8 if bal else None
    eq = bal['total_hldr_eqy_inc_min_int'] / 1e8 if bal else None
    lev = (bal['total_liab'] / bal['total_assets'] * 100) if bal else None
    rows[y] = dict(rev=rev, op=op, ni=ni, ocf=ocf, capex=capex, fcf=fcf, ta=ta, eq=eq, lev=lev)
    print(f"{y:<6}{rev:>8.2f}{op:>9.2f}{ni:>8.2f}{ocf:>8.2f}{capex:>8.2f}{fcf:>8.2f}{ta:>9.2f}{eq:>9.2f}{lev:>8.2f}")

print('\n=== 2. 年报 fina_indicator ===')
for y in sorted((d.get('fina_indicator') or {}).keys()):
    f = d['fina_indicator'][y]
    print(f"  {y}: ROE={f.get('roe')} ROE扣非={f.get('roe_dt')} 净利率={f.get('netprofit_margin')} 毛利率={f.get('grossprofit_margin')} EPS={f.get('eps')} BPS={f.get('bps')}")

print('\n=== 3. 分红历史（按会计年度汇总 实施口径）===')
divs = {}
for r in (det.get('dividend') or []):
    if r.get('div_proc') != '实施':
        continue
    ed = str(r.get('end_date'))
    yr = int(ed[:4])
    cd = r.get('cash_div') or 0
    if not cd or cd != cd:
        continue
    divs.setdefault(yr, 0.0)
    divs[yr] += float(cd)
shares = 20.87
for yr in sorted(divs):
    dps = divs[yr]
    print(f"  FY{yr}: DPS={dps:.3f}元  分红总额≈{dps*shares:.2f}亿")
print('\n  DPS CAGR 2020->2025:', end=' ')
if 2020 in divs and 2025 in divs:
    print(f"{((divs[2025]/divs[2020])**(1/5)-1)*100:+.1f}%  ({divs[2020]:.3f} -> {divs[2025]:.3f})")

print('\n=== 4. FCF / EV ===')
last = det['valuation']['latest']
mv = last['total_mv'] / 1e4
money = det['balance_detail']['20260930']['money_cap']
trad = det['balance_detail']['20260930']['trad_asset']
debt = (det['balance_detail']['20260930'].get('st_borr') or 0) + (det['balance_detail']['20260930'].get('lt_borr') or 0) + (det['balance_detail']['20260930'].get('bond_payable') or 0)
cash = money + trad
net_cash = cash - debt
print(f"  市值={mv:.1f}亿  货币资金={money:.2f} 交易性金融资产={trad:.2f} 有息负债={debt:.2f}")
print(f"  净现金={net_cash:.2f}亿 (占市值 {net_cash/mv*100:.1f}%)")
ev = mv - net_cash
print(f"  EV(2026Q3口径)={ev:.2f}亿")
ev_ye = mv - (det['balance_detail']['20251231']['money_cap'] + det['balance_detail']['20251231']['trad_asset'] - 0.1)
print(f"  EV(2025年末口径)={ev_ye:.2f}亿")
for y in ['2021', '2022', '2023', '2024', '2025']:
    f = rows.get(y, {}).get('fcf')
    ye = det['valuation']['year_end'].get(y)
    if f and ye:
        mvy = ye['mv_yi']
        print(f"  {y}: FCF={f:.2f}亿 年末市值={mvy:.1f}亿 FCF/市值={f/mvy*100:.1f}%")
f25 = rows['2025']['fcf']
print(f"\n  当前 FCF(2025)={f25:.2f}亿 -> FCF/EV(Q3口径)={f25/ev*100:.1f}%  FCF/EV(年末口径)={f25/ev_ye*100:.1f}%")
avg5 = sum(rows[y]['fcf'] for y in ['2021', '2022', '2023', '2024', '2025']) / 5
print(f"  5年均值FCF={avg5:.2f}亿 -> FCF/EV(Q3口径)={avg5/ev*100:.1f}%")

print('\n=== 5. 2026Q3 vs 2025Q3 ===')
a = det['income_detail']['20260930']
b = det['income_detail']['20250930']
for k, lab in [('revenue', '营收'), ('oper_cost', '营业成本'), ('operate_profit', '营业利润'),
               ('total_profit', '利润总额'), ('n_income_attr_p', '归母净利'), ('income_tax', '所得税'),
               ('sell_exp', '销售费用'), ('admin_exp', '管理费用'), ('fin_exp', '财务费用')]:
    av, bv = a.get(k), b.get(k)
    if av is not None and bv:
        print(f"  {lab}: {av:.2f} vs {bv:.2f} ({(av/bv-1)*100:+.1f}%)")
gm_a = (a['revenue'] - a['oper_cost']) / a['revenue'] * 100
gm_b = (b['revenue'] - b['oper_cost']) / b['revenue'] * 100
print(f"  毛利率: {gm_a:.2f}% vs {gm_b:.2f}% ({gm_a-gm_b:+.2f}ppt)")

print('\n=== 6. 同业 2025 财务 ===')
pro = init_pro()
PEERS = ['601900.SH', '601098.SH', '600757.SH', '601811.SH', '601928.SH', '601801.SH', '600373.SH', '000719.SZ']
for c in PEERS:
    rate_limit_wait()
    try:
        inc = pro.income(ts_code=c, period='20251231', fields='ts_code,end_date,revenue,n_income_attr_p')
        rate_limit_wait()
        fi = pro.fina_indicator(ts_code=c, period='20251231', fields='ts_code,roe,netprofit_margin,grossprofit_margin')
        rate_limit_wait()
        db = pro.daily_basic(ts_code=c, trade_date='20261030', fields='ts_code,close,pe_ttm,pb,dv_ttm,total_mv')
        r1 = inc.iloc[0] if inc is not None and not inc.empty else None
        r2 = fi.iloc[0] if fi is not None and not fi.empty else None
        r3 = db.iloc[0] if db is not None and not db.empty else None
        if r1 is not None and r3 is not None:
            print(f"  {c}: 市值={r3['total_mv']/1e4:.0f}亿 PE={r3['pe_ttm']:.2f} PB={r3['pb']:.2f} DV={r3['dv_ttm']}% "
                  f"营收={r1['revenue']/1e8:.2f} 归母={r1['n_income_attr_p']/1e8:.2f} "
                  f"ROE={r2['roe'] if r2 is not None else 'N/A'} 净利率={r2['netprofit_margin'] if r2 is not None else 'N/A'}")
    except Exception as e:
        print(f'  ⚠️ {c}: {e}')
