#!/usr/bin/env python3
"""太阳纸业 002078.SZ 指标重算（2026-11-20）：TTM 财务、净负债/有息负债、EBITDA、估值验算、股本变化。"""
import sys, json
from pathlib import Path
import pandas as pd

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro

PRO = init_pro()
TS = '002078.SZ'

# ---------- 1. 单季拆分（累计 -> 单季）----------
PERIODS = ['20241231', '20250331', '20250630', '20250930', '20251231',
           '20260331', '20260630', '20260930']
inc = PRO.income(ts_code=TS, start_date='20240101', end_date='20261231',
                 fields='ts_code,end_date,ann_date,total_revenue,oper_cost,operate_profit,total_profit,n_income_attr_p,fin_exp,admin_exp,sell_exp')
inc = inc[inc.end_date.isin(PERIODS)].sort_values('ann_date').drop_duplicates('end_date', keep='last')
inc = inc.sort_values('end_date').set_index('end_date')

cf = PRO.cashflow(ts_code=TS, start_date='20240101', end_date='20261231',
                  fields='ts_code,end_date,ann_date,n_cashflow_act,c_pay_acq_const_fiolta,depr_fa_coga_dpba,amort_intang_assets,lt_amort_deferred_exp')
cf = cf[cf.end_date.isin(PERIODS)].sort_values('ann_date').drop_duplicates('end_date', keep='last')
cf = cf.sort_values('end_date').set_index('end_date')

bs = PRO.balancesheet(ts_code=TS, start_date='20240101', end_date='20261231',
                      fields='ts_code,end_date,ann_date,total_assets,total_liab,total_hldr_eqy_exc_min_int,money_cap,'
                             'st_borr,lt_borr,bond_payable,st_fin_payable,noncur_liab_due_1year,lease_liab,'
                             'notes_payable,accounts_payable,total_share')
bs = bs[bs.end_date.isin(PERIODS)].sort_values('ann_date').drop_duplicates('end_date', keep='last')
bs = bs.sort_values('end_date').set_index('end_date')

def quarterize(df, cols):
    """累计值差分 -> 单季（Q1 直接取）"""
    out = pd.DataFrame(index=df.index, columns=cols, dtype=float)
    prev_year_last = {}
    for d in df.index:
        y, q = d[:4], d[4:6]
        for c in cols:
            v = df.loc[d, c]
            if pd.isna(v):
                out.loc[d, c] = None
                continue
            if q == '03':
                out.loc[d, c] = v
            else:
                key = y
                # 上一个报告期（同年上一季）
                prevs = {'06': y + '0331', '09': y + '0630', '12': y + '0930'}
                pd_ = prevs[q]
                pv = df.loc[pd_, c] if pd_ in df.index else None
                out.loc[d, c] = v - pv if pv is not None and not pd.isna(pv) else None
    return out

inc_q = quarterize(inc, ['total_revenue', 'oper_cost', 'operate_profit', 'n_income_attr_p'])
cf_q = quarterize(cf, ['n_cashflow_act', 'c_pay_acq_const_fiolta'])

print("\n=== 单季（亿元）===")
tab = pd.DataFrame({
    '营收': inc_q['total_revenue'] / 1e8,
    '营业利润': inc_q['operate_profit'] / 1e8,
    '归母净利': inc_q['n_income_attr_p'] / 1e8,
    'OCF': cf_q['n_cashflow_act'] / 1e8,
    'Capex': cf_q['c_pay_acq_const_fiolta'] / 1e8,
})
tab['FCF'] = tab['OCF'] - tab['Capex']
tab['毛利率%'] = (1 - inc_q['oper_cost'] / inc_q['total_revenue']) * 100
tab['净利率%'] = inc_q['n_income_attr_p'] / inc_q['total_revenue'] * 100
print(tab.round(2).to_string())

# ---------- 2. TTM ----------
last4 = ['20251231', '20260331', '20260630', '20260930']
ttm_rev = inc_q.loc[last4, 'total_revenue'].sum() / 1e8
ttm_np = inc_q.loc[last4, 'n_income_attr_p'].sum() / 1e8
ttm_ocf = cf_q.loc[last4, 'n_cashflow_act'].sum() / 1e8
ttm_capex = cf_q.loc[last4, 'c_pay_acq_const_fiolta'].sum() / 1e8
ttm_fcf = ttm_ocf - ttm_capex
print(f"\n=== TTM(2025Q4+2026Q1-Q3) ===\n营收 {ttm_rev:.2f} 亿 | 归母 {ttm_np:.2f} 亿 | OCF {ttm_ocf:.2f} | Capex {ttm_capex:.2f} | FCF {ttm_fcf:.2f} 亿")

# ---------- 3. 净负债 / 有息负债 ----------
def nz(v):
    return 0.0 if v is None or pd.isna(v) else float(v)

b = bs.loc['20260930']
interest = sum(nz(b.get(k)) for k in ['st_borr', 'lt_borr', 'bond_payable', 'st_fin_payable',
                                      'noncur_liab_due_1year', 'lease_liab'])
cash = nz(b.get('money_cap'))
print(f"\n=== 负债结构 2026Q3（亿元）===")
print(f"短借 {nz(b.get('st_borr'))/1e8:.2f} | 长借 {nz(b.get('lt_borr'))/1e8:.2f} | "
      f"应付债券 {nz(b.get('bond_payable'))/1e8:.2f} | 一年内到期 {nz(b.get('noncur_liab_due_1year'))/1e8:.2f} | "
      f"租赁 {nz(b.get('lease_liab'))/1e8:.2f}")
print(f"有息负债合计 {interest/1e8:.2f} 亿 | 货币资金 {cash/1e8:.2f} 亿 | 净负债 {(interest-cash)/1e8:.2f} 亿")
print(f"总负债 {nz(b.get('total_liab'))/1e8:.2f} 亿 | 总资产 {nz(b.get('total_assets'))/1e8:.2f} 亿 | "
      f"资产负债率 {nz(b.get('total_liab'))/nz(b.get('total_assets'))*100:.2f}%")
print(f"归母净资产 {nz(b.get('total_hldr_eqy_exc_min_int'))/1e8:.2f} 亿 | 总股本 {nz(b.get('total_share'))/1e4:.4f} 亿股")

# ---------- 4. EBITDA / 估值 ----------
# D&A 用 2025 年报绝对值（季度未披露完整 D&A）
cf25 = PRO.cashflow(ts_code=TS, period='20251231',
                    fields='ts_code,end_date,n_cashflow_act,c_pay_acq_const_fiolta,depr_fa_coga_dpba,amort_intang_assets,lt_amort_deferred_exp')
r = cf25.iloc[0]
da = sum(nz(r.get(k)) for k in ['depr_fa_coga_dpba', 'amort_intang_assets', 'lt_amort_deferred_exp'])
print(f"\n2025 年 D&A 合计 {da/1e8:.2f} 亿")
ttm_ebitda = (inc_q.loc[last4, 'operate_profit'].sum() / 1e8) + da / 1e8
print(f"TTM EBITDA(营业利润+2025D&A) ≈ {ttm_ebitda:.2f} 亿")

close = 13.90
shares = nz(b.get('total_share')) / 1e4  # 万股 -> 亿股
mv = close * shares
ev = mv + (interest - cash) / 1e8
print(f"\n=== 估值（收盘 {close}，股本 {shares:.4f} 亿股）===")
print(f"市值 {mv:.2f} 亿 | 净负债 {(interest-cash)/1e8:.2f} 亿 | EV {ev:.2f} 亿")
print(f"PE(TTM) {mv/ttm_np:.2f}x | PB {mv/(nz(b.get('total_hldr_eqy_exc_min_int'))/1e8):.2f}x | "
      f"PS {mv/ttm_rev:.2f}x | EV/EBITDA {ev/ttm_ebitda:.2f}x | FCF Yield {ttm_fcf/mv*100:.2f}%")
print(f"净负债/EBITDA {(interest-cash)/1e8/ttm_ebitda:.2f}x")
bps = nz(b.get('total_hldr_eqy_exc_min_int')) / 1e8 / shares
print(f"BVPS {bps:.2f} 元 | TTM EPS {ttm_np/shares:.3f} 元 | TTM ROE {ttm_np/(nz(b.get('total_hldr_eqy_exc_min_int'))/1e8)*100:.2f}%(期末)")
print(f"2026 前三季累计 ROE(期末) {inc.loc['20260930','n_income_attr_p']/1e8/(nz(b.get('total_hldr_eqy_exc_min_int'))/1e8)*100:.2f}%")

# ---------- 5. 股本变化 ----------
print("\n=== 总股本历史（万股）===")
ts_hist = PRO.balancesheet(ts_code=TS, start_date='20230101', end_date='20261231', fields='ts_code,end_date,total_share')
ts_hist = ts_hist.sort_values('end_date').drop_duplicates('end_date', keep='last')
print(ts_hist.tail(10).to_string(index=False))

json.dump({'ttm_rev': ttm_rev, 'ttm_np': ttm_np, 'ttm_ocf': ttm_ocf, 'ttm_capex': ttm_capex,
           'ttm_fcf': ttm_fcf, 'interest_debt': interest/1e8, 'cash': cash/1e8,
           'net_debt': (interest-cash)/1e8, 'ttm_ebitda': ttm_ebitda, 'mv': mv, 'ev': ev,
           'shares': shares, 'bps': bps}, open(_PROJ/'cache'/'002078.SZ_metrics_20261120.json', 'w'), indent=2)
print("\n💾 已保存 metrics json")
