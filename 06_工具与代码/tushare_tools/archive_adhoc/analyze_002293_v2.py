#!/usr/bin/env python3
"""罗莱生活（002293.SZ）数据核验 v2：修正 ann_date 过滤 + 分红去重 + 有息负债 + 扣非"""
import sys
from pathlib import Path
import pandas as pd

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro

pd.set_option('display.width', 240)
pd.set_option('display.max_columns', 80)
pd.set_option('display.unicode.east_asian_width', True)

TS = '002293.SZ'
pro = init_pro()

print('\n' + '=' * 90)
print('1️⃣ 利润表（含 2025 年报与 2026Q1-Q3，按 end_date 去重取最新公告）')
print('=' * 90)
inc = pro.income(ts_code=TS, start_date='20180101', end_date='20261231',
                 fields='ts_code,ann_date,end_date,report_type,revenue,oper_cost,operate_profit,'
                        'total_profit,net_profit,n_income_attr_p,sell_exp,admin_exp,fin_exp,rd_exp')
inc = inc[inc['report_type'] == '1'].copy()
inc = inc.sort_values('ann_date').drop_duplicates('end_date', keep='last').sort_values('end_date')

rows = []
for _, r in inc.iterrows():
    rows.append({
        'end_date': r['end_date'], 'ann_date': r['ann_date'],
        '营收': round(r['revenue'] / 1e8, 2),
        '毛利率%': round((1 - r['oper_cost'] / r['revenue']) * 100, 2),
        '销售费用': round(r['sell_exp'] / 1e8, 2),
        '销售费率%': round(r['sell_exp'] / r['revenue'] * 100, 2),
        '管理+研发': round((r['admin_exp'] + (r['rd_exp'] if pd.notna(r['rd_exp']) else 0)) / 1e8, 2),
        '财务费用': round(r['fin_exp'] / 1e8, 2),
        '营业利润': round(r['operate_profit'] / 1e8, 2),
        '归母': round(r['n_income_attr_p'] / 1e8, 2),
        '净利率%': round(r['n_income_attr_p'] / r['revenue'] * 100, 2),
    })
df = pd.DataFrame(rows)
print(df.to_string(index=False))

print('\n--- 扣非归母（fina_indicator.profit_dedt）---')
for y in [2019, 2020, 2021, 2022, 2023, 2024, 2025]:
    try:
        fd = pro.fina_indicator(ts_code=TS, period=f'{y}1231',
                                fields='end_date,roe,roe_dt,profit_dedt,eps,bps,dividend,'
                                       'netprofit_margin,grossprofit_margin,debt_to_assets,'
                                       'ocf_to_or,current_ratio,q_sales_yoy,q_profit_yoy')
        if fd is not None and not fd.empty:
            r = fd.iloc[0]
            print(f"{y}: ROE={r['roe']} ROE扣非={r['roe_dt']} 扣非归母={r['profit_dedt']/1e8:.2f}亿 "
                  f"EPS={r['eps']} BPS={r['bps']} 净利率={r['netprofit_margin']} 毛利率={r['grossprofit_margin']} "
                  f"负债率={r['debt_to_assets']}")
    except Exception as e:
        print(f'{y}: {e}')

print('\n' + '=' * 90)
print('2️⃣ 单季拆分（2024Q1~2026Q3）')
print('=' * 90)
cummap = {r['end_date']: (r['revenue'] / 1e8, r['n_income_attr_p'] / 1e8) for _, r in inc.iterrows()}
def single(ed):
    y, m = ed[:4], ed[4:6]
    qmap = {'03': 1, '06': 2, '09': 3, '12': 4}
    q = qmap.get(m)
    r, n = cummap.get(ed, (None, None))
    if r is None or q is None:
        return None, None
    if q == 1:
        return r, n
    pe = f"{y}{['0331','0630','0930'][q-2]}"
    pr, pn = cummap.get(pe, (None, None))
    if pr is None:
        return None, None
    return r - pr, n - pn

rows = []
for ed in sorted(cummap):
    if ed < '20240331':
        continue
    sr, sn = single(ed)
    pr, pn = single(f"{int(ed[:4])-1}{ed[4:]}")
    rows.append({
        '期间': ed, '单季营收': round(sr, 2) if sr else None,
        'YoY%': round((sr / pr - 1) * 100, 1) if (sr and pr) else None,
        '单季归母': round(sn, 2) if sn else None,
        'YoY% ': round((sn / pn - 1) * 100, 1) if (sn and pn) else None,
        '单季净利率%': round(sn / sr * 100, 2) if (sr and sn) else None,
        '单季毛利率%': None,
    })
print(pd.DataFrame(rows).to_string(index=False))

print('\n' + '=' * 90)
print('3️⃣ 现金流 / 资产负债（修正有息负债，亿元）')
print('=' * 90)
cf = pro.cashflow(ts_code=TS, start_date='20180101', end_date='20261231',
                  fields='ts_code,ann_date,end_date,report_type,n_cashflow_act,c_pay_acq_const_fiolta,'
                         'depr_fa_coga_dpba,amort_intang_assets,c_fr_sale_sg,c_pay_staff_beh,'
                         'c_paid_goods_srv,c_pay_all_taxes')
cf = cf[cf['report_type'] == '1'].sort_values('ann_date').drop_duplicates('end_date', keep='last')
bal = pro.balancesheet(ts_code=TS, start_date='20180101', end_date='20261231',
                       fields='ts_code,ann_date,end_date,report_type,total_assets,total_liab,'
                              'total_hldr_eqy_exc_min_int,money_cap,accounts_receiv,inventories,'
                              'fix_assets,st_borr,lt_borr,bond_payable,noncurrent_liab_due_in1y,'
                              'acct_payable,contract_liab,total_cur_liab,total_cur_assets,notes_receiv,'
                              'goodwill,intangible_assets,right_use_asset,lease_liab')
bal = bal[bal['report_type'] == '1'].sort_values('ann_date').drop_duplicates('end_date', keep='last')
bfy = {r['end_date']: r for _, r in bal.iterrows()}

rows = []
for _, r in cf.iterrows():
    ed = r['end_date']
    b = bfy.get(ed)
    if b is None:
        continue
    def g(k):
        v = b.get(k)
        return 0 if pd.isna(v) else v
    interest_debt = (g('st_borr') + g('lt_borr') + g('bond_payable')
                     + g('noncurrent_liab_due_in1y') + g('lease_liab')) / 1e8
    ta = b['total_assets'] / 1e8
    cash = g('money_cap') / 1e8
    rows.append({
        'end_date': ed,
        'OCF': round(r['n_cashflow_act'] / 1e8, 2) if pd.notna(r['n_cashflow_act']) else None,
        'Capex': round(g('c_pay_acq_const_fiolta') / 1e8, 2),
        'FCF': round((g('n_cashflow_act') - g('c_pay_acq_const_fiolta')) / 1e8, 2),
        'D&A': round((g('depr_fa_coga_dpba') + g('amort_intang_assets')) / 1e8, 2),
        '销售收现': round(g('c_fr_sale_sg') / 1e8, 2),
        '员工薪酬': round(g('c_pay_staff_beh') / 1e8, 2),
        '总资产': round(ta, 2),
        '货币资金': round(cash, 2),
        '有息负债': round(interest_debt, 2),
        '净现金': round(cash - interest_debt, 2),
        '总负债': round(b['total_liab'] / 1e8, 2),
        '净资产': round(b['total_hldr_eqy_exc_min_int'] / 1e8, 2),
        '负债率%': round(b['total_liab'] / b['total_assets'] * 100, 2),
        '存货': round(g('inventories') / 1e8, 2),
        '应收': round(g('accounts_receiv') / 1e8, 2),
        '商誉': round(g('goodwill') / 1e8, 2),
        '流动比': round(b['total_cur_assets'] / b['total_cur_liab'], 2),
    })
print(pd.DataFrame(rows).to_string(index=False))

print('\n' + '=' * 90)
print('4️⃣ 分红（按 end_date 去重，取最进阶进度）')
print('=' * 90)
div = pro.dividend(ts_code=TS, fields='ts_code,end_date,ann_date,div_proc,stk_div,cash_div,'
                                      'cash_div_tax,base_share,div_paydate')
div['end_date'] = div['end_date'].astype(str)
div['rank'] = div['div_proc'].map({'预案': 1, '股东大会通过': 2, '实施': 3}).fillna(0)
div = div.sort_values(['end_date', 'rank']).drop_duplicates('end_date', keep='last')
div = div[div['rank'] > 0]
shares = pro.daily_basic(ts_code=TS, trade_date='20261030', fields='total_share,total_mv,close')
ts_sh = shares['total_share'].iloc[0] / 1e4
print(f"总股本 {ts_sh:.3f} 亿股, 2026-10-30 收盘 {shares['close'].iloc[0]} 元, 市值 {shares['total_mv'].iloc[0]/1e4:.1f} 亿")
ni_map = {}
for y in range(2015, 2027):
    try:
        i2 = pro.income(ts_code=TS, period=f'{y}1231', fields='end_date,n_income_attr_p')
        if i2 is not None and not i2.empty and pd.notna(i2.iloc[0]['n_income_attr_p']):
            ni_map[str(y)] = i2.iloc[0]['n_income_attr_p'] / 1e8
    except Exception:
        pass
# 2025 年报、2026 三期
for p in ['20251231', '20260930']:
    i2 = pro.income(ts_code=TS, period=p, fields='end_date,n_income_attr_p')
    if i2 is not None and not i2.empty:
        ni_map[p[:4]] = i2.iloc[0]['n_income_attr_p'] / 1e8

rows = []
for _, r in div.iterrows():
    y = r['end_date'][:4]
    dps = r['cash_div_tax'] if pd.notna(r['cash_div_tax']) else r['cash_div']
    base = r['base_share'] / 1e4 if pd.notna(r['base_share']) else ts_sh
    total = dps * base if pd.notna(dps) else None
    ni = ni_map.get(y)
    rows.append({
        '会计年度': y, 'end_date': r['end_date'], '进度': r['div_proc'],
        '每股分红(税前)': round(dps, 4) if pd.notna(dps) else None,
        '送转': r['stk_div'],
        '分红总额(亿)': round(total, 2) if total else None,
        '归母净利(亿)': round(ni, 2) if ni else None,
        '派息率%': round(total / ni * 100, 1) if (total and ni) else None,
        '按当前价股息率%': round(dps / shares['close'].iloc[0] * 100, 2) if pd.notna(dps) else None,
    })
dd = pd.DataFrame(rows)
print(dd.tail(14).to_string(index=False))
print('\n最近 3 个完整年度 DPS 合计（同一年度多次分红）:')
print(dd[dd['会计年度'].astype(int) >= 2022].groupby('会计年度')['每股分红(税前)'].sum().to_string())

print('\n' + '=' * 90)
print('5️⃣ FCF/EV、EV/EBITDA（当前市值 101.7 亿口径）')
print('=' * 90)
mv = shares['total_mv'].iloc[0] / 1e4
for r in rows:
    pass
cfdf = pd.DataFrame(rows=[r for r in []]) if False else None
# 用第3节数据
for ed in ['20211231', '20221231', '20231231', '20241231', '20251231']:
    cfrow = cf[cf['end_date'] == ed]
    brow = bfy.get(ed)
    if cfrow.empty or brow is None:
        continue
    ocf = cfrow.iloc[0]['n_cashflow_act'] / 1e8
    capex = (cfrow.iloc[0]['c_pay_acq_const_fiolta'] or 0) / 1e8
    fcf = ocf - capex
    debt = sum(0 if pd.isna(brow.get(k)) else brow.get(k) for k in
               ['st_borr', 'lt_borr', 'bond_payable', 'noncurrent_liab_due_in1y', 'lease_liab']) / 1e8
    cash = (brow['money_cap'] or 0) / 1e8
    ev = mv + debt - cash
    da = ((brow.get('depr_fa_coga_dpba') or 0))  # placeholder
    ebitda = (cfrow.iloc[0]['n_cashflow_act'] or 0)
    print(f"{ed[:4]}: OCF={ocf:.2f} Capex={capex:.2f} FCF={fcf:.2f} 有息债={debt:.2f} 现金={cash:.2f} "
          f"EV={ev:.1f} FCF/EV={fcf/ev*100:.2f}%")

print('\n' + '=' * 90)
print('6️⃣ 股东回报（分红+回购）与股本变化')
print('=' * 90)
for y in [2020, 2021, 2022, 2023, 2024, 2025]:
    sh = pro.daily_basic(ts_code=TS, trade_date=f'{y}1230', fields='total_share,total_mv,pe_ttm,pb,dv_ttm')
    if sh is not None and not sh.empty and pd.notna(sh.iloc[0]['total_share']):
        print(f"{y}年末: 总股本 {sh.iloc[0]['total_share']/1e4:.3f}亿股 市值 {sh.iloc[0]['total_mv']/1e4:.1f}亿 "
              f"PE {sh.iloc[0]['pe_ttm']} PB {sh.iloc[0]['pb']}")
