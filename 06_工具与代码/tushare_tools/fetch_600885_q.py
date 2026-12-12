#!/usr/bin/env python3
"""宏发股份：季度序列 / 少数股东 / H1现金流 / 股东与质押"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro, rate_limit_wait

TS = '600885.SH'
pro = init_pro()

print("=== 单季归母/扣非/营收 (2023Q1~2026Q2) ===")
qs = ['20230331', '20230630', '20230930', '20231231', '20240331', '20240630', '20240930', '20241231',
      '20250331', '20250630', '20250930', '20251231', '20260331', '20260630']
cum = {}
for q in qs:
    rate_limit_wait()
    i = pro.income(ts_code=TS, period=q, fields='ts_code,end_date,revenue,n_income_attr_p,oper_cost')
    f = pro.fina_indicator(ts_code=TS, period=q, fields='ts_code,end_date,profit_dedt,grossprofit_margin,roe')
    if i is not None and not i.empty:
        cum[q] = dict(rev=float(i.iloc[0]['revenue']), ni=float(i.iloc[0]['n_income_attr_p']),
                      dedt=float(f.iloc[0]['profit_dedt']) if (f is not None and not f.empty and f.iloc[0]['profit_dedt'] == f.iloc[0]['profit_dedt']) else None,
                      gm=float(f.iloc[0]['grossprofit_margin']) if f is not None and not f.empty else None)

# 单季 = 累计差分
prev = {}
print(f"{'期':<14}{'营收(累计)':>12}{'营收(单季)':>12}{'归母(累计)':>12}{'归母(单季)':>12}{'单季同比':>10}{'毛利率':>8}")
for q in qs:
    if q not in cum: continue
    y, md = q[:4], q[4:]
    py = str(int(y) - 1) + md
    c = cum[q]
    # 单季营收/归母（上一季度累计差分）
    q_order = ['0331', '0630', '0930', '1231']
    idx = q_order.index(md)
    prev_q = y + q_order[idx - 1] if idx > 0 else None
    sq_rev = c['rev'] - (cum[prev_q]['rev'] if prev_q in cum else 0) if prev_q else c['rev']
    sq_ni = c['ni'] - (cum[prev_q]['ni'] if prev_q in cum else 0) if prev_q else c['ni']
    yoy = ''
    if py in cum:
        yc = cum[py]
        py_prev = (str(int(y) - 1) + q_order[idx - 1]) if idx > 0 else None
        y_sq_ni = yc['ni'] - (cum[py_prev]['ni'] if py_prev in cum else 0) if py_prev else yc['ni']
        if y_sq_ni:
            yoy = f"{(sq_ni / y_sq_ni - 1) * 100:+.1f}%"
    print(f"{q:<14}{c['rev']/1e8:>12.2f}{sq_rev/1e8:>12.2f}{c['ni']/1e8:>12.2f}{sq_ni/1e8:>12.2f}{yoy:>10}{c['gm'] or 0:>8.2f}")

print("\n=== 少数股东权益 / 分红率 ===")
for ed, dps, share in [('20211231', 0.429, 7.4477), ('20221231', 0.36, 10.4267), ('20231231', 0.439, 10.4268),
                       ('20241231', 0.515, 10.4268), ('20251231', 0.347, 15.4759)]:
    rate_limit_wait()
    b = pro.balancesheet(ts_code=TS, period=ed, fields='ts_code,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,total_hldr_eqy_exc_min_int')
    i = pro.income(ts_code=TS, period=ed, fields='ts_code,end_date,revenue,net_profit,n_income_attr_p')
    r = b.iloc[0]; ii = i.iloc[0]
    exc = float(r['total_hldr_eqy_exc_min_int']) / 1e8
    inc = float(r['total_hldr_eqy_inc_min_int']) / 1e8
    ni = float(ii['n_income_attr_p']); npt = float(ii['net_profit'])
    pay = dps * share / 1e8
    print(f"  {ed}: 归母权益={exc:.1f}亿 含少数={inc:.1f}亿 少数占比=(1-{exc/inc:.1%}) | 归母净利={ni/1e8:.2f}亿 净利(含少数)={npt/1e8:.2f}亿 少数损益占比={1-ni/npt:.1%} "
          f"| 分红={pay:.2f}亿 分红率={pay/ni:.1%}")

print("\n=== 半年现金流对比 ===")
for ed in ['20240630', '20250630', '20260630']:
    rate_limit_wait()
    d = pro.cashflow(ts_code=TS, period=ed, fields='ts_code,end_date,n_cashflow_act,c_pay_acq_const_fiolta,c_pay_dist_dpcp_int_exp')
    r = d.iloc[0]
    ocf = float(r['n_cashflow_act']) / 1e8; capex = float(r['c_pay_acq_const_fiolta']) / 1e8
    print(f"  {ed}: OCF={ocf:.2f}亿 CAPEX={capex:.2f}亿 FCF={ocf-capex:.2f}亿 分红付现={float(r['c_pay_dist_dpcp_int_exp'])/1e8:.2f}亿")

print("\n=== 十大股东(最新) ===")
rate_limit_wait()
try:
    t = pro.top10_holders(ts_code=TS, period='20260630', fields='ts_code,end_date,holder_name,hold_amount,hold_ratio')
    if t is not None and not t.empty:
        for _, r in t.iterrows():
            print(f"  {r['holder_name'][:34]:<36}{float(r['hold_ratio']):>7.2f}%  {float(r['hold_amount'])/1e8:.2f}亿股")
except Exception as e:
    print("  top10_holders:", e)

print("\n=== 质押(若有) ===")
rate_limit_wait()
try:
    p = pro.pledge_stat(ts_code=TS, end_date='20260630')
    print(p.to_string() if p is not None and not p.empty else "  无")
except Exception as e:
    print("  pledge_stat:", e)
