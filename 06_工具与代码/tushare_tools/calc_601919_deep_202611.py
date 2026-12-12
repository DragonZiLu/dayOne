#!/usr/bin/env python3
"""中远海控：有息负债/净现金/EV/FCF 精确计算 + 单季拆分（数据全部来自 Tushare）。"""
import sys
from pathlib import Path

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro, rate_limit_wait

pro = init_pro()
TS = '601919.SH'

BAL = 'ts_code,end_date,ann_date,total_assets,total_liab,total_hldr_eqy_exc_min_int,money_cap,trad_asset,st_borr,lt_borr,bond_payable,non_cur_liab_due_1y,lease_liab,fix_assets,cip,goodwill,intan_assets'
CF = 'ts_code,end_date,ann_date,n_cashflow_act,c_pay_acq_const_fiolta'
INC = 'ts_code,end_date,ann_date,revenue,total_revenue,oper_cost,n_income_attr_p,operate_profit'

PERIODS = ['20201231', '20211231', '20221231', '20231231', '20241231', '20251231',
           '20250630', '20250930', '20260331', '20260630', '20260930']


def get(table, per, fields):
    rate_limit_wait()
    df = getattr(pro, table)(ts_code=TS, period=per, fields=fields)
    if df is None or df.empty:
        return {}
    df = df.copy()
    df['ed'] = df['end_date'].astype(str).str.replace('-', '', regex=False).str[:8]
    df = df[df['ed'] == per].sort_values('ann_date', ascending=False)
    if df.empty:
        return {}
    return {k: (float(v) if isinstance(v, (int, float)) or hasattr(v, 'item') else v)
            for k, v in df.iloc[0].items()}


data = {}
for per in PERIODS:
    data[per] = {'bal': get('balancesheet', per, BAL), 'cf': get('cashflow', per, CF),
                 'inc': get('income', per, INC)}

# 年末总市值（万元）
YE_MV = {'2020': 14968885.19, '2021': 29930400.95, '2022': 16561423.69,
         '2023': 15396073.33, '2024': 24739281.36, '2025': 23513452.25}
LATEST_MV = 25916806.96  # 2026-11-13 total_mv（万元）


def yi(v):
    return None if v is None else round(v / 1e8, 2)


print('=== 有息负债 / 净现金 / EV（亿元）===')
print(f"{'期':<10}{'短借':>8}{'长借':>8}{'一年内到期':>10}{'有息负债':>10}{'现金':>9}{'净有息负债':>11}")
rows = {}
for per in PERIODS:
    b = data[per]['bal']
    if not b:
        continue
    st = b.get('st_borr') or 0
    lt = b.get('lt_borr') or 0
    bp = b.get('bond_payable') or 0
    due = b.get('non_cur_liab_due_1y') or 0
    lease = b.get('lease_liab') or 0
    ib = st + lt + bp + due + lease
    cash = (b.get('money_cap') or 0) + (b.get('trad_asset') or 0)
    rows[per] = {'ib': ib, 'cash': cash, 'net': ib - cash,
                 'eq': b.get('total_hldr_eqy_exc_min_int'), 'ta': b.get('total_assets'),
                 'tl': b.get('total_liab')}
    print(f"{per:<10}{yi(st):>8}{yi(lt):>8}{yi(due):>10}{yi(ib):>10}{yi(cash):>9}{yi(ib-cash):>11}")

print('\n=== FCF 与 FCF/EV（EV = 市值 + 净有息负债）===')
print(f"{'年':<6}{'OCF':>9}{'CAPEX':>9}{'FCF':>9}{'年末市值':>10}{'EV':>10}{'FCF/EV':>9}")
for per, y in [('20201231', '2020'), ('20211231', '2021'), ('20221231', '2022'),
               ('20231231', '2023'), ('20241231', '2024'), ('20251231', '2025')]:
    cf = data[per]['cf']
    ocf = cf.get('n_cashflow_act') or 0
    capex = cf.get('c_pay_acq_const_fiolta') or 0
    fcf = ocf - capex
    mv = YE_MV[y] * 1e4
    ev = mv + rows[per]['net']
    print(f"{y:<6}{yi(ocf):>9}{yi(capex):>9}{yi(fcf):>9}{yi(mv):>10}{yi(ev):>10}"
          f"{(fcf/ev*100 if ev > 0 else float('nan')):>8.2f}%")

# 最新 TTM
cf26 = data['20260930']['cf']; cf25 = data['20251231']['cf']; cf25q3 = data['20250930']['cf']
fcf_26_9m = (cf26.get('n_cashflow_act') or 0) - (cf26.get('c_pay_acq_const_fiolta') or 0)
fcf_25 = (cf25.get('n_cashflow_act') or 0) - (cf25.get('c_pay_acq_const_fiolta') or 0)
fcf_25_9m = (cf25q3.get('n_cashflow_act') or 0) - (cf25q3.get('c_pay_acq_const_fiolta') or 0)
ttm_fcf = fcf_26_9m + (fcf_25 - fcf_25_9m)
ev_now = LATEST_MV * 1e4 + rows['20260930']['net']
print(f"\n2026 前三季 FCF={yi(fcf_26_9m)} 亿；2025 全年 FCF={yi(fcf_25)}；2025 前三季 FCF={yi(fcf_25_9m)}")
print(f"TTM FCF={yi(ttm_fcf)} 亿；最新 EV={yi(ev_now)} 亿；TTM FCF/EV={ttm_fcf/ev_now*100:.2f}%")
print(f"净现金/市值 = {-rows['20260930']['net']/(LATEST_MV*1e4)*100:.2f}%")

# 单季拆分
print('\n=== 单季拆分（亿元）===')
def d(per):
    i = data[per]['inc']; c = data[per]['cf']
    return (i.get('revenue'), i.get('n_income_attr_p'),
            (c.get('n_cashflow_act') or 0) - (c.get('c_pay_acq_const_fiolta') or 0))
for per in ['20250630', '20250930', '20260331', '20260630', '20260930']:
    r, n, f = d(per)
    print(f"{per} 累计营收 {yi(r)} 累计归母 {yi(n)} 累计FCF {yi(f)}")

q3_25_rev = d('20250930')[0] - d('20250630')[0]
q3_25_n = d('20250930')[1] - d('20250630')[1]
q3_25_f = d('20250930')[2] - d('20250630')[2]
q3_26_rev = d('20260930')[0] - d('20260630')[0]
q3_26_n = d('20260930')[1] - d('20260630')[1]
q3_26_f = d('20260930')[2] - d('20260630')[2]
print(f"\n2025Q3 单季: 营收 {yi(q3_25_rev)} 归母 {yi(q3_25_n)} FCF {yi(q3_25_f)}")
print(f"2026Q3 单季: 营收 {yi(q3_26_rev)} 归母 {yi(q3_26_n)} FCF {yi(q3_26_f)}")
print(f"2026Q3 同比: 营收 {q3_26_rev/q3_25_rev*100-100:+.2f}% 归母 {q3_26_n/q3_25_n*100-100:+.2f}%")
print(f"2026Q3 环比(vs 26Q2 单季 {yi(d('20260630')[1]-d('20260331')[1])}): "
      f"{q3_26_n/(d('20260630')[1]-d('20260331')[1])*100-100:+.2f}%")
print(f"2026 前三季同比: 营收 {d('20260930')[0]/d('20250930')[0]*100-100:+.2f}% "
      f"归母 {d('20260930')[1]/d('20250930')[1]*100-100:+.2f}%")

# 杜邦（2025 年报 + 2026Q3 年化）
for per, label in [('20251231', '2025年报'), ('20260930', '2026Q3累计')]:
    i = data[per]['inc']; b = data[per]['bal']
    rev = i.get('revenue'); ni = i.get('n_income_attr_p')
    ta = b.get('total_assets'); eq = b.get('total_hldr_eqy_exc_min_int')
    nm = ni / rev * 100
    turn = rev / ta
    mult = ta / eq
    print(f"{label}: 净利率 {nm:.2f}% × 周转 {turn:.3f} × 权益乘数 {mult:.3f} = ROE {nm*turn*mult:.2f}%")
