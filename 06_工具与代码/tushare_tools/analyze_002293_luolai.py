#!/usr/bin/env python3
"""罗莱生活（002293.SZ）深度调研数据补充：现金流/负债结构/估值分位/分红/FCF-EV"""
import sys
from pathlib import Path
import pandas as pd

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro

pd.set_option('display.width', 220)
pd.set_option('display.max_columns', 60)
pd.set_option('display.unicode.east_asian_width', True)

TS = '002293.SZ'
pro = init_pro()

YEARS = [2019, 2020, 2021, 2022, 2023, 2024, 2025]
print('\n' + '=' * 78)
print('1️⃣ 利润表关键项（年报，亿元）')
print('=' * 78)
inc_all = pro.income(ts_code=TS, start_date='20190101', end_date='20251231',
                     fields='ts_code,ann_date,end_date,report_type,total_revenue,revenue,oper_cost,'
                            'operate_profit,total_profit,net_profit,n_income_attr_p,sell_exp,admin_exp,'
                            'fin_exp,rd_exp,income_tax,assets_impair_loss,credit_impa_loss')
inc_all = inc_all[inc_all['report_type'] == '1']
inc = inc_all[inc_all['end_date'].str.endswith('1231')].drop_duplicates('end_date').sort_values('end_date')
rows = []
for _, r in inc.iterrows():
    rev = r['revenue'] / 1e8
    gm = (1 - r['oper_cost'] / r['revenue']) * 100 if r['revenue'] else None
    rows.append({
        '年度': r['end_date'][:4], '营收': round(rev, 2),
        '毛利率%': round(gm, 2) if gm else None,
        '销售费用': round(r['sell_exp'] / 1e8, 2),
        '销售费率%': round(r['sell_exp'] / r['revenue'] * 100, 2),
        '管理+研发': round((r['admin_exp'] + (r['rd_exp'] if pd.notna(r['rd_exp']) else 0)) / 1e8, 2),
        '财务费用': round(r['fin_exp'] / 1e8, 2),
        '营业利润': round(r['operate_profit'] / 1e8, 2),
        '归母净利': round(r['n_income_attr_p'] / 1e8, 2),
        '净利率%': round(r['n_income_attr_p'] / r['revenue'] * 100, 2),
        '资产减值': round((r['assets_impair_loss'] + r['credit_impa_loss']) / 1e8, 2) if pd.notna(r['assets_impair_loss']) else None,
    })
df_inc = pd.DataFrame(rows)
print(df_inc.to_string(index=False))
print('\n同比%：')
print(df_inc[['年度', '营收', '归母净利']].assign(
    营收同比=df_inc['营收'].pct_change().mul(100).round(1),
    净利同比=df_inc['归母净利'].pct_change().mul(100).round(1)).to_string(index=False))

print('\n' + '=' * 78)
print('2️⃣ 现金流量表 + FCF（亿元）')
print('=' * 78)
cf = pro.cashflow(ts_code=TS, start_date='20190101', end_date='20251231',
                  fields='ts_code,end_date,report_type,n_cashflow_act,n_cashflow_inv_act,'
                         'c_pay_acq_const_fiolta,depr_fa_coga_dpba,amort_intang_assets,'
                         'c_fr_sale_sg,n_cashflow_fin_act')
cf = cf[cf['report_type'] == '1']
cfy = cf[cf['end_date'].str.endswith('1231')].drop_duplicates('end_date').sort_values('end_date')
bal = pro.balancesheet(ts_code=TS, start_date='20190101', end_date='20251231',
                       fields='ts_code,end_date,report_type,total_assets,total_liab,total_hldr_eqy_exc_min_int,'
                              'money_cap,accounts_receiv,inventories,fix_assets,st_borr,lt_borr,'
                              'bond_payable,notes_payable,acct_payable,contract_liab,total_cur_liab,total_cur_assets')
bal = bal[bal['report_type'] == '1']
baly = bal[bal['end_date'].str.endswith('1231')].drop_duplicates('end_date').sort_values('end_date')

rows = []
for i, r in cfy.iterrows():
    ed = r['end_date']
    b = baly[baly['end_date'] == ed]
    ta = b['total_assets'].iloc[0] / 1e8 if len(b) else None
    cash = b['money_cap'].iloc[0] / 1e8 if len(b) else None
    tl = b['total_liab'].iloc[0] / 1e8 if len(b) else None
    eq = b['total_hldr_eqy_exc_min_int'].iloc[0] / 1e8 if len(b) else None
    debt = sum((b[c].iloc[0] if c in b else 0) or 0 for c in ['st_borr', 'lt_borr', 'bond_payable']) / 1e8 if len(b) else None
    rows.append({
        '年度': ed[:4],
        'OCF': round(r['n_cashflow_act'] / 1e8, 2),
        '资本开支': round(r['c_pay_acq_const_fiolta'] / 1e8, 2) if pd.notna(r['c_pay_acq_const_fiolta']) else None,
        'FCF': round((r['n_cashflow_act'] - (r['c_pay_acq_const_fiolta'] or 0)) / 1e8, 2) if pd.notna(r['c_pay_acq_const_fiolta']) else None,
        '折旧摊销': round(((r['depr_fa_coga_dpba'] or 0) + (r['amort_intang_assets'] or 0)) / 1e8, 2),
        '销售收现': round(r['c_fr_sale_sg'] / 1e8, 2),
        '总资产': round(ta, 2), '货币资金': round(cash, 2), '有息负债': round(debt, 2),
        '总负债': round(tl, 2), '净资产': round(eq, 2),
        '负债率%': round(tl / ta * 100, 2),
        '净现金': round(cash - debt, 2),
    })
df_cf = pd.DataFrame(rows)
print(df_cf.to_string(index=False))

print('\n' + '=' * 78)
print('3️⃣ 资产负债表结构（年报末，亿元）')
print('=' * 78)
rows = []
for _, r in baly.iterrows():
    rows.append({
        '年度': r['end_date'][:4],
        '存货': round(r['inventories'] / 1e8, 2),
        '应收账款': round(r['accounts_receiv'] / 1e8, 2),
        '固定资产': round(r['fix_assets'] / 1e8, 2),
        '应付账款': round(r['acct_payable'] / 1e8, 2),
        '合同负债': round((r['contract_liab'] or 0) / 1e8, 2),
        '流动比率': round(r['total_cur_assets'] / r['total_cur_liab'], 2),
    })
print(pd.DataFrame(rows).to_string(index=False))

print('\n' + '=' * 78)
print('4️⃣ 近 8 季单季数据（亿元，差分）')
print('=' * 78)
qs = inc_all[inc_all['end_date'] >= '20240930'].drop_duplicates('end_date').sort_values('end_date')
cum = {r['end_date']: (r['revenue'] / 1e8, r['n_income_attr_p'] / 1e8) for _, r in qs.iterrows()}
prev_year_cum = {}
inc_all2 = pro.income(ts_code=TS, start_date='20230101', end_date='20251231',
                      fields='ts_code,end_date,report_type,revenue,n_income_attr_p')
inc_all2 = inc_all2[inc_all2['report_type'] == '1']
cum2 = {r['end_date']: (r['revenue'] / 1e8, r['n_income_attr_p'] / 1e8) for _, r in inc_all2.drop_duplicates('end_date').iterrows()}
def single(ed):
    y, m = ed[:4], ed[4:6]
    qmap = {'03': 1, '06': 2, '09': 3, '12': 4}
    q = qmap.get(m)
    if q is None:
        return None, None
    r, n = cum2.get(ed, (None, None))
    if r is None:
        return None, None
    if q == 1:
        return r, n
    pe = f"{y}{['0331','0630','0930'][q-2]}"
    pr, pn = cum2.get(pe, (None, None))
    if pr is None:
        return None, None
    return r - pr, n - pn

rows = []
eds = [e for e in sorted(cum2.keys()) if e >= '20240331']
for ed in eds:
    sr, sn = single(ed)
    yoy_r = yoy_n = None
    py_ed = f"{int(ed[:4])-1}{ed[4:]}"
    pr, pn = single(py_ed)
    if pr and sr:
        yoy_r = (sr / pr - 1) * 100
    if pn and sn:
        yoy_n = (sn / pn - 1) * 100
    rows.append({'期间': ed, '单季营收': round(sr, 2) if sr else None, '单季营收YoY%': round(yoy_r, 1) if yoy_r else None,
                 '单季归母': round(sn, 2) if sn else None, '单季归母YoY%': round(yoy_n, 1) if yoy_n else None,
                 '单季净利率%': round(sn / sr * 100, 2) if sr and sn else None})
print(pd.DataFrame(rows).to_string(index=False))

print('\n' + '=' * 78)
print('5️⃣ 估值分位（daily_basic，近 5 年 / 近 10 年）')
print('=' * 78)
db = pro.daily_basic(ts_code=TS, start_date='20160101', end_date='20261031',
                     fields='trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,circ_mv,turnover_rate')
db['trade_date'] = pd.to_datetime(db['trade_date'])
db = db.sort_values('trade_date')
last = db.iloc[-1]
print(f"最新 {last['trade_date'].date()}: close={last['close']} PE_TTM={last['pe_ttm']} PB={last['pb']} "
      f"PS={last['ps_ttm']} 股息率={last['dv_ttm']}% 总市值={last['total_mv']/1e4:.1f}亿 流通市值={last['circ_mv']/1e4:.1f}亿")
for col, name in [('pe_ttm', 'PE_TTM'), ('pb', 'PB'), ('ps_ttm', 'PS'), ('dv_ttm', '股息率')]:
    s = db[col].dropna()
    s5 = db[db['trade_date'] >= '2021-11-01'][col].dropna()
    cur = last[col]
    pct5 = (s5 < cur).mean() * 100
    pct10 = (s < cur).mean() * 100
    print(f"{name}: 当前 {cur:.2f} | 5年区间 {s5.min():.2f}~{s5.max():.2f} 中位 {s5.median():.2f} "
          f"分位 {pct5:.1f}% | 10年区间 {s.min():.2f}~{s.max():.2f} 中位 {s.median():.2f} 分位 {pct10:.1f}%")

print('\n' + '=' * 78)
print('6️⃣ 分红历史（按会计年度汇总）')
print('=' * 78)
div = pro.dividend(ts_code=TS, fields='ts_code,end_date,ann_date,div_proc,stk_div,cash_div,'
                                      'cash_div_tax,base_share,div_paydate')
div = div[div['div_proc'].isin(['实施', '股东大会通过', '预案'])]
div['end_date'] = div['end_date'].astype(str)
gy = div.groupby(div['end_date'].str[:4]).agg(
    dps=('cash_div_tax', 'sum'), 送转=('stk_div', 'sum')).reset_index()
shares = pro.daily_basic(ts_code=TS, trade_date='20261030', fields='total_share,total_mv,close')
ts_total = shares['total_share'].iloc[0] / 1e4  # 亿股
print(f"当前总股本 {ts_total:.2f} 亿股, 收盘 {shares['close'].iloc[0]}, 总市值 {shares['total_mv'].iloc[0]/1e4:.1f}亿")
ni_map = {str(y): v / 1e8 for y, v in zip(inc['end_date'].str[:4], inc['n_income_attr_p'])}
rows = []
for _, r in gy.iterrows():
    y = r['end_date']
    ni = ni_map.get(y)
    rows.append({'年度': y, '每股分红(元)': round(r['dps'], 4), '送转': round(r['送转'], 3),
                 '分红总额(亿,按当前股本估)': round(r['dps'] * ts_total, 2) if r['dps'] else 0,
                 '归母净利(亿)': round(ni, 2) if ni else None,
                 '派息率%': round(r['dps'] * ts_total / ni * 100, 1) if ni and r['dps'] else None})
print(pd.DataFrame(rows).tail(12).to_string(index=False))

print('\n' + '=' * 78)
print('7️⃣ FCF/EV 与股东回报（近 5 年）')
print('=' * 78)
mv = last['total_mv'] / 1e4
print(f"当前总市值 {mv:.1f} 亿")
for _, r in df_cf.tail(6).iterrows():
    ev = mv + r['有息负债'] - r['货币资金']
    print(f"{r['年度']}: FCF={r['FCF']}亿 EV={ev:.1f}亿 FCF/EV={r['FCF']/ev*100:.2f}% | "
          f"EV/EBITDA={(ev)/(r['折旧摊销']+ (r['FCF'] or 0)+0):.1f}?")

print('\n' + '=' * 78)
print('8️⃣ 股东结构（最新一期 top10_holders）')
print('=' * 78)
h = pro.top10_holders(ts_code=TS, start_date='20260101', end_date='20260930')
if h is not None and not h.empty:
    h = h.sort_values('end_date').iloc[-10:]
    print(h[['end_date', 'holder_name', 'hold_amount', 'hold_ratio']].to_string(index=False))
