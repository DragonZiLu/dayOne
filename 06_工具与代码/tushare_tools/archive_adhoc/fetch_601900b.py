#!/usr/bin/env python3
"""南方传媒 601900.SH：资产负债明细 + 2026H1同比 + 2023/2024 利润拆解"""
import sys, json
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro, rate_limit_wait

pro = init_pro()
TS = '601900.SH'
CACHE = Path('/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache')
out = {}

# 1. 资产负债表全字段（2023/2024/2025）
print('=== 1. balancesheet detail 2023-2025 ===')
bal_rows = {}
for y in ['20231231', '20241231', '20251231']:
    rate_limit_wait()
    df = pro.balancesheet(ts_code=TS, period=y)
    if df is not None and not df.empty:
        df = df.sort_values('ann_date', ascending=False)
        r = df.iloc[0].to_dict()
        bal_rows[y] = {k: (round(v / 1e8, 2) if isinstance(v, (int, float)) and abs(v) > 1e5 else v)
                       for k, v in r.items()}
        print(f"\n--- {y} ---")
        for k in ['total_assets', 'total_liab', 'total_hldr_eqy_inc_min_int', 'money_cap',
                  'trad_asset', 'notes_receiv', 'accounts_receiv', 'oth_receiv', 'inventories',
                  'oth_cur_assets', 'total_cur_assets', 'lt_eqt_invest', 'fix_assets',
                  'intan_assets', 'goodwill', 'oth_nca', 'total_nca', 'st_borr', 'lt_borr',
                  'bond_payable', 'st_bonds_payable', 'accounts_payable', 'adv_receipts',
                  'oth_cur_liab', 'total_cur_liab', 'debt_to_assets', 'total_share', 'cap_rese']:
            if k in bal_rows[y]:
                print(f"  {k}: {bal_rows[y][k]}")
out['balance_detail'] = bal_rows

# 2. 利润表明细（2022-2025）看非经常性
print('\n=== 2. income detail 2022-2025 ===')
inc_rows = {}
for y in ['20221231', '20231231', '20241231', '20251231']:
    rate_limit_wait()
    df = pro.income(ts_code=TS, period=y)
    if df is not None and not df.empty:
        df = df.sort_values('ann_date', ascending=False)
        r = df.iloc[0].to_dict()
        inc_rows[y] = {k: (round(v / 1e8, 2) if isinstance(v, (int, float)) and abs(v) > 1e5 else v)
                       for k, v in r.items()}
        print(f"\n--- {y} ---")
        for k in ['total_revenue', 'revenue', 'oper_cost', 'operate_profit', 'total_profit',
                  'n_income_attr_p', 'n_income', 'non_oper_income', 'non_oper_exp',
                  'invest_income', 'f_value_chg_gain', 'credit_impa_loss', 'assets_impair_loss',
                  'asset_disp_income', 'oth_income', 'income_tax', 'sell_exp', 'admin_exp',
                  'rd_exp', 'fin_exp', 'ebit', 'ebitda', 'minority_gain', 'continued_net_profit']:
            if k in inc_rows[y]:
                print(f"  {k}: {inc_rows[y][k]}")
out['income_detail'] = inc_rows

# 3. 2026H1 vs 2025H1 同比
print('\n=== 3. 2026H1 vs 2025H1 ===')
q = {}
for p, lab in [('20260630', '2026H1'), ('20250630', '2025H1'), ('20260331', '2026Q1'), ('20250331', '2025Q1')]:
    rate_limit_wait()
    df = pro.income(ts_code=TS, period=p, fields='ts_code,end_date,ann_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,n_income_attr_p')
    rate_limit_wait()
    cf = pro.cashflow(ts_code=TS, period=p, fields='ts_code,end_date,n_cashflow_act,c_pay_acq_const_fiolta')
    if df is not None and not df.empty:
        df = df.sort_values('ann_date', ascending=False)
        r = df.iloc[0]
        ocf = cf.iloc[0]['n_cashflow_act'] / 1e8 if cf is not None and not cf.empty else None
        q[lab] = {'rev': r['revenue'] / 1e8, 'op': r['operate_profit'] / 1e8,
                  'ni': r['n_income_attr_p'] / 1e8, 'ocf': round(ocf, 2) if ocf else None,
                  'ann': r['ann_date']}
        print(f"  {lab}: 营收{r['revenue']/1e8:.2f} 营业利润{r['operate_profit']/1e8:.2f} 归母{r['n_income_attr_p']/1e8:.2f} OCF{q[lab]['ocf']} (公告{r['ann_date']})")
if '2026H1' in q and '2025H1' in q:
    a, b = q['2026H1'], q['2025H1']
    print(f"  H1同比: 营收{(a['rev']/b['rev']-1)*100:+.1f}% 归母{(a['ni']/b['ni']-1)*100:+.1f}%")
out['quarter_compare'] = q

# 4. 股本
rate_limit_wait()
print('\n=== 4. total_share ===')
db = pro.daily_basic(ts_code=TS, trade_date='20261027', fields='ts_code,close,total_share,float_share,total_mv,circ_mv,pe_ttm,pb,dv_ttm')
print(db.to_string())
out['share'] = db.to_dict('records') if db is not None else None

with open(CACHE / '601900_SH_detail.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2, default=str)
print(f"\n💾 saved {CACHE / '601900_SH_detail.json'}")
