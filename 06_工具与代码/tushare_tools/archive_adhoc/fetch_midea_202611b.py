#!/usr/bin/env python3
"""美的集团 2026Q3 利润质量与现金流拆解 + 同业对比"""
import sys
import json
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro

CACHE = Path(__file__).parent / 'cache'
TS = '000333.SZ'
pro = init_pro()
out = {}


def wait():
    time.sleep(0.45)


# ---------- 1. 完整利润表（找一次性收益来源） ----------
print('=' * 78)
print('【1】利润表全科目对比（2025Q3累计 vs 2026Q3累计）')
INC_FULL = ('ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,sell_exp,admin_exp,fin_exp,rd_exp,'
            'operate_profit,total_profit,n_income_attr_p,minority_gain,income_tax,'
            'invest_income,fv_value_chg_gain,oth_income,assets_impair_loss,credit_impa_loss,'
            'non_oper_income,non_oper_exp,asset_disp_income,basic_eps')
rows = {}
for p in ['20250930', '20260930', '20251231']:
    wait()
    df = pro.income(ts_code=TS, period=p, fields=INC_FULL)
    if df is None or df.empty:
        continue
    r = df.sort_values('ann_date').iloc[-1]
    rows[p] = {k: float(r.get(k) or 0) / 1e8 for k in INC_FULL.split(',') if k not in ('ts_code', 'ann_date', 'end_date')}
    print(f'  {p} 拉取成功')

a, b = rows.get('20250930'), rows.get('20260930')
if a and b:
    keys = ['revenue', 'oper_cost', 'sell_exp', 'admin_exp', 'rd_exp', 'fin_exp',
            'invest_income', 'fv_value_chg_gain', 'oth_income', 'assets_impair_loss',
            'credit_impa_loss', 'operate_profit', 'total_profit', 'n_income_attr_p',
            'minority_gain', 'income_tax']
    print(f'\n  {"科目":<20}{"2025Q3累计":>12}{"2026Q3累计":>12}{"差额":>10}')
    for k in keys:
        print(f'  {k:<20}{a[k]:>12.2f}{b[k]:>12.2f}{b[k]-a[k]:>+10.2f}')
    # 毛利
    gp_a = a['revenue'] - a['oper_cost']
    gp_b = b['revenue'] - b['oper_cost']
    print(f'\n  毛利: {gp_a:.1f} → {gp_b:.1f} ({gp_b-gp_a:+.1f}) 毛利率 {gp_a/a["revenue"]*100:.2f}% → {gp_b/b["revenue"]*100:.2f}%')
out['income_full'] = rows

# ---------- 2. 现金流量表全字段（营运资本） ----------
print('\n' + '=' * 78)
print('【2】现金流量表（营运资本变动，找 OCF 下滑原因）')
wait()
df = pro.cashflow(ts_code=TS, period='20260930')
wait()
df25 = pro.cashflow(ts_code=TS, period='20250930')
if df is not None and not df.empty:
    r26 = df.sort_values('ann_date').iloc[-1]
    r25 = df25.sort_values('ann_date').iloc[-1]
    cand = ['n_cashflow_act', 'c_fr_sale_sg', 'c_paid_goods_s', 'c_paid_to_for_empl',
            'c_paid_for_taxes', 'net_profit', 'assets_impairment', 'depr_fa_coga_dpba',
            'amort_intang_assets', 'decr_inventories', 'decr_oper_reci',
            'incr_oper_payable', 'im_net_cashflow_act', 'n_cashflow_inv_act',
            'c_pay_acq_const_fiolta', 'n_cash_flows_fnc_act', 'c_pay_dist_dpcp_int_exp']
    print(f'  {"科目":<26}{"2025Q3":>12}{"2026Q3":>12}{"差额":>10}')
    cf_cmp = {}
    for k in cand:
        if k in df.columns:
            v25 = float(r25.get(k) or 0) / 1e8
            v26 = float(r26.get(k) or 0) / 1e8
            cf_cmp[k] = {'2025q3': v25, '2026q3': v26}
            print(f'  {k:<26}{v25:>12.2f}{v26:>12.2f}{v26-v25:>+10.2f}')
    out['cashflow_cmp'] = cf_cmp

# 季度 OCF 轨迹
print('\n  季度 OCF / CAPEX 累计轨迹:')
ocf_traj = {}
for p in ['20250331', '20250630', '20250930', '20251231', '20260331', '20260630', '20260930']:
    wait()
    d = pro.cashflow(ts_code=TS, period=p,
                     fields='end_date,n_cashflow_act,c_pay_acq_const_fiolta,c_pay_dist_dpcp_int_exp')
    if d is None or d.empty:
        continue
    r = d.sort_values('end_date').iloc[-1]
    ocf = float(r.n_cashflow_act or 0) / 1e8
    cap = float(r.c_pay_acq_const_fiolta or 0) / 1e8
    ocf_traj[p] = {'ocf': ocf, 'capex': cap, 'fcf': ocf - cap}
    print(f'    {p}: OCF {ocf:>7.1f}  CAPEX {cap:>6.1f}  FCF {ocf-cap:>7.1f}')
out['ocf_traj'] = ocf_traj

# ---------- 3. 同业 2026Q3 对比 ----------
print('\n' + '=' * 78)
print('【3】同业 2026Q3 业绩对比')
peers = {'000333.SZ': '美的集团', '000651.SZ': '格力电器',
         '600690.SH': '海尔智家', '000921.SZ': '海信家电', '002032.SZ': '苏泊尔'}
peer_out = {}
for code, name in peers.items():
    wait()
    try:
        d26 = pro.income(ts_code=code, period='20260930',
                         fields='end_date,revenue,n_income_attr_p,operate_profit')
        d25 = pro.income(ts_code=code, period='20250930',
                         fields='end_date,revenue,n_income_attr_p,operate_profit')
        fin = pro.fina_indicator(ts_code=code, period='20260930',
                                 fields='end_date,roe,grossprofit_margin,netprofit_margin,debt_to_assets')
        if d26 is None or d26.empty:
            print(f'  {name}({code}): 无 2026Q3 数据')
            continue
        r26 = d26.sort_values('end_date').iloc[-1]
        rev26 = float(r26.revenue) / 1e8
        np26 = float(r26.n_income_attr_p) / 1e8
        rev25 = np25 = None
        if d25 is not None and not d25.empty:
            r25 = d25.sort_values('end_date').iloc[-1]
            rev25 = float(r25.revenue) / 1e8
            np25 = float(r25.n_income_attr_p) / 1e8
        roe = gpm = npm = debt = None
        if fin is not None and not fin.empty:
            fr = fin.sort_values('end_date').iloc[-1]
            roe, gpm, npm, debt = fr.get('roe'), fr.get('grossprofit_margin'), fr.get('netprofit_margin'), fr.get('debt_to_assets')
        peer_out[code] = {'name': name, 'rev_q3_yi': rev26, 'np_q3_yi': np26,
                          'rev_yoy_pct': (rev26 / rev25 - 1) * 100 if rev25 else None,
                          'np_yoy_pct': (np26 / np25 - 1) * 100 if np25 else None,
                          'roe_pct': roe, 'gpm_pct': gpm, 'npm_pct': npm, 'debt_pct': debt}
        print(f'  {name:<8} 营收{rev26:>8.1f}亿({(rev26/rev25-1)*100 if rev25 else 0:+.1f}%) '
              f'归母{np26:>7.2f}亿({(np26/np25-1)*100 if np25 else 0:+.1f}%) '
              f'ROE {roe if roe else 0:.2f}% 毛利率{gpm if gpm else 0:.2f}% 负债率{debt if debt else 0:.1f}%')
    except Exception as e:
        print(f'  {name}({code}): 失败 {e}')
out['peers'] = peer_out

# ---------- 4. 分红明细 ----------
print('\n' + '=' * 78)
print('【4】分红明细（实施）')
try:
    div = pro.dividend(ts_code=TS,
                       fields='ts_code,end_date,ann_date,div_proc,stk_div,cash_div,cash_div_tax,div_paydate')
    div = div[div.div_proc == '实施'].sort_values('end_date')
    recs = []
    for _, r in div.iterrows():
        recs.append({k: str(r[k]) for k in ['end_date', 'ann_date', 'cash_div_tax', 'div_paydate']})
        print(f"  {r['end_date']} 每股税前{r['cash_div_tax']} 元 支付日{r['div_paydate']}")
    out['dividend'] = recs
except Exception as e:
    print(f'  失败 {e}')

with open(CACHE / '000333.SZ_extra2_202611.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2, default=str)
print(f'\n✅ 已保存 {CACHE}/000333.SZ_extra2_202611.json')
