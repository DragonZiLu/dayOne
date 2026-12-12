#!/usr/bin/env python3
"""广联达 002410.SZ 补充：2026Q3资产负债表明细 + 同行对比 + 股东增减持 + 现金流细项"""
import sys, json
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro, rate_limit_wait

pro = init_pro()
TS = '002410.SZ'
OUT = Path('/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache/002410_SZ_supp.json')
res = {}

def f(v):
    try:
        x = float(v)
        return None if x != x else x
    except Exception:
        return None

# ---------- 1. 2026Q3 / 2025 资产负债表明细 ----------
print('=== 1. 资产负债表明细 ===')
BAL = ('ts_code,end_date,total_assets,total_liab,total_hldr_eqy_exc_min_int,money_cap,accounts_receiv,notes_receiv,'
       'other_receiv,contract_liab,adv_receipts,goodwill,inventories,fix_assets,dev_exp,intang_assets,'
       'st_borr,lt_borr,st_fin_payable,bond_payable,lease_liab,acct_payable,staff_sal_payable,tax_payable,'
       'deferred_rev,total_cur_assets,total_cur_liab')
bal = {}
for p in ['20231231','20241231','20251231','20260331','20260630','20260930']:
    rate_limit_wait()
    try:
        d = pro.balancesheet(ts_code=TS, period=p, fields=BAL)
        if d is not None and not d.empty:
            r = d.sort_values('end_date').iloc[-1].to_dict()
            bal[p] = {k: f(v) for k, v in r.items()}
            b = bal[p]
            g = lambda k: (b.get(k) or 0)/1e8
            print(f"  {p}: 总资产={g('total_assets'):.2f} 货币={g('money_cap'):.2f} 应收={g('accounts_receiv'):.2f} "
                  f"合同负债={g('contract_liab'):.2f} 应付职工={g('staff_sal_payable'):.2f} 有息负债={(g('st_borr')+g('lt_borr')+g('st_fin_payable')+g('bond_payable')+g('lease_liab')):.2f} "
                  f"净资产={g('total_hldr_eqy_exc_min_int'):.2f} 负债率={(b.get('total_liab') or 0)/(b.get('total_assets') or 1)*100:.2f}%")
    except Exception as e:
        print(f'  warn {p}: {e}')
res['balance'] = bal

# ---------- 2. 现金流细项 ----------
print('\n=== 2. 现金流细项 ===')
CF = ('ts_code,end_date,n_cashflow_act,c_fr_sale_sg,c_pay_dist_dpcp_int_exp,c_pay_acq_const_fiolta,'
      'c_paid_goods_s,c_paid_to_for_empl,c_pay_all_taxes,n_cashflow_inv_act,n_cashflow_fin_act,c_pay_oth_act')
cf = {}
for p in ['20221231','20231231','20241231','20251231','20260930']:
    rate_limit_wait()
    try:
        d = pro.cashflow(ts_code=TS, period=p, fields=CF)
        if d is not None and not d.empty:
            r = d.sort_values('end_date').iloc[-1].to_dict()
            cf[p] = {k: f(v) for k, v in r.items()}
            c = cf[p]
            g = lambda k: (c.get(k) or 0)/1e8
            print(f"  {p}: OCF={g('n_cashflow_act'):.2f} 销售收现={g('c_fr_sale_sg'):.2f} 职工薪酬={g('c_paid_to_for_empl'):.2f} "
                  f"税费={g('c_pay_all_taxes'):.2f} Capex={g('c_pay_acq_const_fiolta'):.2f} 分红={g('c_pay_dist_dpcp_int_exp'):.2f}")
    except Exception as e:
        print(f'  warn {p}: {e}')
res['cashflow'] = cf

# ---------- 3. 同行对比 ----------
print('\n=== 3. 同行对比 ===')
peers = {'002410.SZ':'广联达', '301024.SZ':'盈建科', '688083.SH':'中望软件',
         '600588.SH':'用友网络', '300378.SZ':'鼎捷数智', '600570.SH':'恒生电子', '300344.SZ':'立方数科'}
peer = {}
for code, nm in peers.items():
    row = {'name': nm}
    try:
        d = pro.daily_basic(ts_code=code, trade_date='20261119',
                            fields='ts_code,trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv')
        if d is not None and not d.empty:
            r = d.iloc[0].to_dict()
            row.update({'close': f(r.get('close')), 'pe_ttm': f(r.get('pe_ttm')), 'pb': f(r.get('pb')),
                        'ps_ttm': f(r.get('ps_ttm')), 'dv_ttm': f(r.get('dv_ttm')),
                        'mv_yi': round((f(r.get('total_mv')) or 0)/1e4,1)})
    except Exception as e:
        print(f'  warn daily {nm}: {e}')
    # 最新报告期业绩
    try:
        rate_limit_wait()
        inc = pro.income(ts_code=code, period='20260930', fields='ts_code,end_date,total_revenue,n_income_attr_p')
        inc25 = pro.income(ts_code=code, period='20250930', fields='ts_code,end_date,total_revenue,n_income_attr_p')
        if inc is not None and not inc.empty and inc25 is not None and not inc25.empty:
            a = inc.sort_values('end_date').iloc[-1]; b = inc25.sort_values('end_date').iloc[-1]
            row['rev_9m'] = round((f(a.get('total_revenue')) or 0)/1e8,2)
            row['rev_yoy'] = round(((f(a.get('total_revenue')) or 0)/(f(b.get('total_revenue')) or 1)-1)*100,1)
            row['ni_9m'] = round((f(a.get('n_income_attr_p')) or 0)/1e8,2)
            row['ni_yoy'] = round(((f(a.get('n_income_attr_p')) or 0)/(f(b.get('n_income_attr_p')) or 1e-9)-1)*100,1)
    except Exception as e:
        print(f'  warn inc {nm}: {e}')
    try:
        rate_limit_wait()
        fi = pro.fina_indicator(ts_code=code, period='20260930', fields='ts_code,end_date,roe,grossprofit_margin,netprofit_margin,debt_to_assets')
        if fi is not None and not fi.empty:
            r = fi.sort_values('end_date').iloc[-1].to_dict()
            row.update({'roe': f(r.get('roe')), 'gm': f(r.get('grossprofit_margin')), 'npm': f(r.get('netprofit_margin')),
                        'debt': f(r.get('debt_to_assets'))})
    except Exception as e:
        print(f'  warn fina {nm}: {e}')
    peer[nm] = row
    print(f"  {nm}: PE={row.get('pe_ttm')} PB={row.get('pb')} PS={row.get('ps_ttm')} 市值={row.get('mv_yi')}亿 "
          f"营收9M={row.get('rev_9m')}亿({row.get('rev_yoy')}%) 净利9M={row.get('ni_9m')}亿({row.get('ni_yoy')}%) "
          f"ROE={row.get('roe')} 毛利={row.get('gm')} 净利率={row.get('npm')}")
res['peers'] = peer

# ---------- 4. 股东增减持 ----------
print('\n=== 4. 股东增减持 ===')
try:
    d = pro.stk_holdertrade(ts_code=TS, start_date='20240101', end_date='20261119')
    if d is not None and not d.empty:
        res['holdertrade'] = d.to_dict('records')
        print(d.to_string())
    else:
        print('  无记录')
except Exception as e:
    print(f'  warn: {e}')

# ---------- 5. 机构持仓 / 股东户数 ----------
print('\n=== 5. 股东户数 ===')
try:
    d = pro.stk_holdernumber(ts_code=TS, start_date='20240101', end_date='20261119')
    if d is not None and not d.empty:
        res['holdernum'] = d.sort_values('end_date').to_dict('records')
        for r in d.sort_values('end_date').to_dict('records'):
            print(f"  {r.get('end_date')}: 户数={r.get('holder_num')}")
except Exception as e:
    print(f'  warn: {e}')

# ---------- 6. 股权激励 / 限售解禁 ----------
print('\n=== 6. 股本变动/限售解禁 ===')
try:
    d = pro.share_float(ts_code=TS, start_date='20240101', end_date='20261231')
    if d is not None and not d.empty:
        res['share_float'] = d.to_dict('records')
        print(d.to_string())
except Exception as e:
    print(f'  warn: {e}')

# ---------- 7. 审计意见 ----------
print('\n=== 7. 审计意见 ===')
try:
    d = pro.fina_audit(ts_code=TS, start_date='20200101', end_date='20261231')
    if d is not None and not d.empty:
        res['audit'] = d.sort_values('end_date').to_dict('records')
        for r in d.sort_values('end_date').to_dict('records'):
            print(f"  {r.get('end_date')}: {r.get('audit_result')}")
except Exception as e:
    print(f'  warn: {e}')

with open(OUT, 'w') as fp:
    json.dump(res, fp, ensure_ascii=False, indent=2, default=str)
print(f'\n💾 saved: {OUT}')
