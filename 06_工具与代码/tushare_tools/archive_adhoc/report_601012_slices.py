#!/usr/bin/env python3
"""隆基绿能数据切片：单季拆分 / 现金流 / 资产负债 / 估值分位。"""
import json
import pandas as pd

pd.set_option('display.width', 200)
pd.set_option('display.max_columns', 40)

D = json.load(open('/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache/601012.SH_detail_202611.json'))
Y = 1e8


def df(k):
    x = pd.DataFrame(D[k])
    x['end_date'] = x['end_date'].astype(str)
    for c in x.columns:
        if c not in ('ts_code', 'end_date', 'ann_date'):
            x[c] = pd.to_numeric(x[c], errors='coerce')
    x = x.sort_values('ann_date') if 'ann_date' in x.columns else x
    return x.drop_duplicates(subset=['end_date'], keep='last').sort_values('end_date').reset_index(drop=True)


inc, cf, bs, fina = df('income'), df('cashflow'), df('balance'), df('fina')


def single(x, cols):
    """累计 → 单季（Q4 = 全年 - 三季累计）"""
    x = x.copy()
    out = []
    for y, g in x.groupby(x['end_date'].str[:4]):
        g = g.sort_values('end_date')
        prev = {c: 0.0 for c in cols}
        for _, r in g.iterrows():
            row = {'end_date': r['end_date']}
            for c in cols:
                v = r[c]
                row[c] = None if pd.isna(v) else v - prev[c]
                if not pd.isna(v):
                    prev[c] = v
            out.append(row)
    return pd.DataFrame(out).sort_values('end_date').reset_index(drop=True)


QCOLS = ['total_revenue', 'oper_cost', 'sell_exp', 'admin_exp', 'rd_exp', 'fin_exp',
         'assets_impair_loss', 'oth_b_income', 'invest_income', 'operate_profit', 'n_income_attr_p']
q = single(inc, QCOLS)
q = q[q.end_date >= '20240101'].copy()
for c in QCOLS:
    q[c] = (q[c] / Y).round(2)
q['毛利率%'] = ((q['total_revenue'] - q['oper_cost']) / q['total_revenue'] * 100).round(2)
print('【单季·利润表(亿元)】')
print(q[['end_date', 'total_revenue', 'oper_cost', '毛利率%', 'sell_exp', 'admin_exp', 'rd_exp',
         'fin_exp', 'assets_impair_loss', 'invest_income', 'operate_profit', 'n_income_attr_p']].to_string(index=False))

QCF = ['n_cashflow_act', 'c_pay_acq_const_fiolta', 'n_cashflow_inv_act', 'n_cash_flows_fnc_act']
qcf = single(cf, QCF)
qcf = qcf[qcf.end_date >= '20241231'].copy()
for c in QCF:
    qcf[c] = (qcf[c] / Y).round(2)
qcf['FCF'] = (qcf['n_cashflow_act'] - qcf['c_pay_acq_const_fiolta']).round(2)
print('\n【单季·现金流(亿元)】')
print(qcf.to_string(index=False))

print('\n【累计·现金流(亿元)】')
cc = cf[['end_date', 'n_cashflow_act', 'c_pay_acq_const_fiolta', 'n_cashflow_inv_act', 'n_cash_flows_fnc_act', 'depr_fa_coga_dpba']].copy()
cc = cc[cc.end_date >= '20200101']
for c in cc.columns[1:]:
    cc[c] = (cc[c] / Y).round(2)
cc['FCF'] = (cc['n_cashflow_act'] - cc['c_pay_acq_const_fiolta']).round(2)
print(cc.to_string(index=False))

KEY = ['money_cap', 'trad_asset', 'notes_receiv', 'accounts_receiv', 'inventories', 'total_cur_assets',
       'fix_assets', 'cip', 'intan_assets', 'lt_eqt_invest', 'total_assets', 'total_cur_liab',
       'notes_payable', 'acct_payable', 'contract_liab', 'st_borr', 'lt_borr', 'bond_payable',
       'non_cur_liab_due_1y', 'total_ncl', 'total_liab', 'total_hldr_eqy_exc_min_int', 'minority_int']
b = bs[['end_date'] + KEY + ['total_share', 'total_hldr_eqy_inc_min_int']].copy()
b = b[b.end_date >= '20231231']
for c in KEY:
    b[c] = (b[c] / Y).round(2)
b['总股本亿股'] = (b['total_share'] / 1e4).round(2)
b['BVPS'] = (b['total_hldr_eqy_exc_min_int'] * Y / b['total_share']).round(2)
b['负债率%'] = (b['total_liab'] / b['total_assets'] * 100).round(1)
b['有息负债'] = (b[['st_borr', 'lt_borr', 'bond_payable', 'non_cur_liab_due_1y']].sum(axis=1)).round(2)
b['净现金'] = (b['money_cap'] + b['trad_asset'].fillna(0) - b['有息负债']).round(2)
print('\n【资产负债表(亿元)】')
print(b[['end_date', 'total_assets', 'total_liab', '负债率%', 'total_hldr_eqy_exc_min_int', '总股本亿股', 'BVPS',
         'money_cap', 'trad_asset', '有息负债', '净现金', 'inventories', 'accounts_receiv', 'notes_receiv',
         'fix_assets', 'cip', 'lt_eqt_invest']].to_string(index=False))
print(b[['end_date', 'notes_payable', 'acct_payable', 'contract_liab', 'st_borr', 'lt_borr', 'bond_payable',
         'non_cur_liab_due_1y', 'total_cur_liab', 'total_ncl', 'minority_int']].to_string(index=False))

print('\n【财务指标】')
have = [c for c in ['end_date', 'roe', 'roe_dt', 'roe_waa', 'grossprofit_margin', 'netprofit_margin',
                    'debt_to_assets', 'current_ratio', 'eps', 'bps', 'or_yoy', 'netprofit_yoy'] if c in fina.columns]
f = fina[have].copy()
print(f[f.end_date >= '20230101'].to_string(index=False))

print('\n【估值】')
db = pd.DataFrame(D['db'])
for c0 in ['close', 'pb', 'pe_ttm', 'ps_ttm', 'dv_ttm', 'total_mv', 'circ_mv', 'total_share']:
    db[c0] = pd.to_numeric(db[c0], errors='coerce')
db = db.sort_values('trade_date').reset_index(drop=True)
last = db.iloc[-1]
print(f"最新 {last['trade_date']} 收盘 {last.close:.2f} 元 PB {last.pb:.3f} PS {last.ps_ttm:.2f} "
      f"总市值 {last.total_mv/1e4:.0f}亿 流通 {last.circ_mv/1e4:.0f}亿 总股本 {last.total_share/1e4:.2f}亿股")
y26 = db[db.trade_date >= '20260101']
print(f"2026 年初 {y26.close.iloc[0]:.2f} → 现 {last.close:.2f} ({(last.close/y26.close.iloc[0]-1)*100:+.1f}%) "
      f"| 年内高 {y26.close.max():.2f} 低 {y26.close.min():.2f}")
for y in range(2019, 2027):
    s = db[db.trade_date.str[:4] == str(y)]
    if len(s):
        print(f"  {y}: PB {s.pb.min():.2f}~{s.pb.max():.2f} 均 {s.pb.mean():.2f} 末 {s.pb.iloc[-1]:.2f} "
              f"| 价 {s.close.iloc[0]:.2f}→{s.close.iloc[-1]:.2f} | 市值末 {s.total_mv.iloc[-1]/1e4:.0f}亿")
pbv = db['pb'].dropna()
print(f"PB 全样本({db.trade_date.iloc[0]}起 n={len(pbv)}) 当前 {last.pb:.2f} = {100*(pbv<last.pb).mean():.1f}% 分位; "
      f"min {pbv.min():.2f} / p10 {pbv.quantile(.1):.2f} / 中位 {pbv.median():.2f}")
print(f"近3年 PB 分位 {100*(db[db.trade_date>='20231115'].pb.dropna()<last.pb).mean():.1f}%")

print('\n【TTM】')
i = inc.set_index('end_date')
bsx = bs.set_index('end_date')
ttm_rev = i.loc['20260930', 'total_revenue'] - i.loc['20250930', 'total_revenue']
ttm_ni = i.loc['20260930', 'n_income_attr_p'] - i.loc['20250930', 'n_income_attr_p']
eq = bsx.loc['20260930', 'total_hldr_eqy_exc_min_int']
mc = last.total_mv / 1e4
print(f"TTM 营收 {ttm_rev/Y:.1f} 亿 / TTM 归母 {ttm_ni/Y:.1f} 亿 / 归母净资产 {eq/Y:.1f} 亿 / BVPS {eq/last.total_share:.2f} 元")
print(f"市值 {mc:.0f}亿 → PB(报告期) {mc/(eq/Y):.2f}x  PS(TTM) {mc/(ttm_rev/Y):.2f}x  净现金/市值 {((bsx.loc['20260930','money_cap']+ (bsx.loc['20260930','trad_asset'] or 0) - b[b.end_date=='20260930']['有息负债'].iloc[0]*Y)/Y)/mc*100:.1f}%")
