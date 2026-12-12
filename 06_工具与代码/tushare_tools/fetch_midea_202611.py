#!/usr/bin/env python3
"""美的集团(000333.SZ) 2026-11 深度调研补充数据
- 5 年历史估值（PE/PB/股息率分位 + 年末市值）
- 完整资产负债表（有息负债明细 / 商誉 / 归母权益）
- 现金流量表（OCF / CAPEX / 分红支付 / 折旧摊销）
- 季度利润表明细（fin_exp 汇兑口径）
输出: cache/000333.SZ_extra_202611.json
"""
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
    time.sleep(0.4)


# ---------- 1. 日频估值 ----------
print('=' * 70)
print('【1】日频估值序列 2021-01-01 ~ 2026-11-16')
db = pro.daily_basic(
    ts_code=TS, start_date='20210101', end_date='20261116',
    fields='ts_code,trade_date,close,total_mv,circ_mv,pe_ttm,pb,dv_ttm,total_share,turnover_rate_f'
)
db = db.sort_values('trade_date').reset_index(drop=True)
print(f'  记录数 {len(db)}  区间 {db.trade_date.iloc[0]} ~ {db.trade_date.iloc[-1]}')

latest = db.iloc[-1]
print(f"  最新 {latest.trade_date}: close={latest.close} total_mv={latest.total_mv/1e4:.1f}亿 "
      f"PE={latest.pe_ttm} PB={latest.pb} 股息率={latest.dv_ttm}% 总股本={latest.total_share}万股")

# 年末快照
db['year'] = db.trade_date.str[:4]
year_end = db.groupby('year').last()
print('\n  年末快照:')
for y, r in year_end.iterrows():
    print(f"    {y}: close={r.close:.2f} 市值={r.total_mv/1e4:.1f}亿 PE={r.pe_ttm} PB={r.pb} 股息率={r.dv_ttm}%")

# 分位（5 年窗口，剔除空值）
def pct_rank(series, v):
    s = series.dropna()
    return float((s < v).sum()) / len(s) * 100


pe_pct = pct_rank(db.pe_ttm, latest.pe_ttm)
pb_pct = pct_rank(db.pb, latest.pb)
dv_pct = pct_rank(db.dv_ttm, latest.dv_ttm)
print(f'\n  当前分位(5年,{len(db)}交易日): PE {pe_pct:.0f}% | PB {pb_pct:.0f}% | 股息率 {dv_pct:.0f}%')
print(f"  PE 区间 {db.pe_ttm.min():.2f} ~ {db.pe_ttm.max():.2f} 均值 {db.pe_ttm.mean():.2f}")
print(f"  PB 区间 {db.pb.min():.2f} ~ {db.pb.max():.2f} 均值 {db.pb.mean():.2f}")
print(f"  股息率区间 {db.dv_ttm.min():.2f}% ~ {db.dv_ttm.max():.2f}% 均值 {db.dv_ttm.mean():.2f}%")

# 近 1 年价格区间
recent = db[db.trade_date >= '20251116']
print(f"  近1年价格 {recent.close.min():.2f} ~ {recent.close.max():.2f} 元，当前 {latest.close:.2f}")

out['valuation'] = {
    'latest_date': str(latest.trade_date),
    'close': float(latest.close),
    'total_mv_yi': float(latest.total_mv) / 1e4,
    'circ_mv_yi': float(latest.circ_mv) / 1e4,
    'pe_ttm': float(latest.pe_ttm),
    'pb': float(latest.pb),
    'dv_ttm': float(latest.dv_ttm),
    'total_share_wan': float(latest.total_share),
    'pe_pct_5y': pe_pct, 'pb_pct_5y': pb_pct, 'dv_pct_5y': dv_pct,
    'pe_mean_5y': float(db.pe_ttm.mean()), 'pb_mean_5y': float(db.pb.mean()),
    'dv_mean_5y': float(db.dv_ttm.mean()),
    'pe_min_5y': float(db.pe_ttm.min()), 'pe_max_5y': float(db.pe_ttm.max()),
    'pb_min_5y': float(db.pb.min()), 'pb_max_5y': float(db.pb.max()),
    'dv_min_5y': float(db.dv_ttm.min()), 'dv_max_5y': float(db.dv_ttm.max()),
    'price_min_1y': float(recent.close.min()), 'price_max_1y': float(recent.close.max()),
    'year_end': {str(y): {'close': float(r.close), 'mv_yi': float(r.total_mv) / 1e4,
                          'pe': float(r.pe_ttm), 'pb': float(r.pb), 'dv': float(r.dv_ttm)}
                 for y, r in year_end.iterrows()},
}

# ---------- 2. 资产负债表 ----------
print('\n' + '=' * 70)
print('【2】资产负债表关键项')
BS_FIELDS = ('ts_code,ann_date,end_date,total_assets,total_liab,'
             'money_cap,trad_asset,notes_receiv,accounts_receiv,inventories,'
             'st_borr,lt_borr,bond_payable,non_cur_liab_due_1y,lease_liab,'
             'goodwill,total_hldr_eqy_exc_min_int,minority_int,'
             'total_cur_assets,total_cur_liab')
periods = ['20211231', '20221231', '20231231', '20241231', '20251231', '20260930']
bs_out = {}
for p in periods:
    wait()
    try:
        df = pro.balancesheet(ts_code=TS, period=p, fields=BS_FIELDS)
        if df is None or df.empty:
            print(f'  {p}: 无数据')
            continue
        r = df.sort_values('ann_date').iloc[-1]
        d = {k: (float(v) / 1e8 if isinstance(v, (int, float)) and k not in ('ts_code',) else v)
             for k, v in r.items()}
        ib = sum(float(r.get(k) or 0) for k in
                 ['st_borr', 'lt_borr', 'bond_payable', 'non_cur_liab_due_1y', 'lease_liab']) / 1e8
        d['ib_debt_yi'] = ib
        bs_out[p] = d
        print(f"  {p}: 总资产{d['total_assets']:.0f} 负债率{d['total_liab']/d['total_assets']*100:.1f}% "
              f"货币{d['money_cap']:.0f} 交易性金融资产{d['trad_asset']:.0f} "
              f"短贷{float(r.get('st_borr') or 0)/1e8:.0f} 长贷{float(r.get('lt_borr') or 0)/1e8:.0f} "
              f"债券{float(r.get('bond_payable') or 0)/1e8:.0f} 一年内到期{float(r.get('non_cur_liab_due_1y') or 0)/1e8:.0f} "
              f"有息负债合计{ib:.0f} 商誉{float(r.get('goodwill') or 0)/1e8:.0f} "
              f"归母权益{d['total_hldr_eqy_exc_min_int']:.0f} 少数股东{float(r.get('minority_int') or 0)/1e8:.0f}")
    except Exception as e:
        print(f'  {p}: 失败 {e}')
out['balance'] = bs_out

# ---------- 3. 现金流量表 ----------
print('\n' + '=' * 70)
print('【3】现金流量表')
CF_FIELDS = ('ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta,'
             'c_pay_dist_dpcp_int_exp,depr_fa_coga_dpba,amort_intang_assets,'
             'c_fr_sale_sg,n_cashflow_inv_act,n_cash_flow_fnc_act')
cf_out = {}
for p in periods:
    wait()
    try:
        df = pro.cashflow(ts_code=TS, period=p, fields=CF_FIELDS)
        if df is None or df.empty:
            print(f'  {p}: 无数据')
            continue
        r = df.sort_values('ann_date').iloc[-1]
        ocf = float(r.n_cashflow_act or 0) / 1e8
        capex = float(r.c_pay_acq_const_fiolta or 0) / 1e8
        fcf = ocf - capex
        div_paid = float(r.c_pay_dist_dpcp_int_exp or 0) / 1e8
        dep = float(r.get('depr_fa_coga_dpba') or 0) / 1e8
        cf_out[p] = {'ocf_yi': ocf, 'capex_yi': capex, 'fcf_yi': fcf,
                     'div_paid_yi': div_paid, 'dep_yi': dep}
        print(f'  {p}: OCF {ocf:.1f} CAPEX {capex:.1f} FCF {fcf:.1f} 分红付息支付 {div_paid:.1f} 折旧 {dep:.1f}')
    except Exception as e:
        print(f'  {p}: 失败 {e}')
out['cashflow'] = cf_out

# ---------- 4. 季度利润表（汇兑口径） ----------
print('\n' + '=' * 70)
print('【4】季度利润表明细（单季拆分）')
INC_FIELDS = ('ts_code,ann_date,end_date,revenue,oper_cost,operate_profit,'
              'fin_exp,sell_exp,admin_exp,rd_exp,n_income_attr_p,total_profit')
qs = ['20250331', '20250630', '20250930', '20251231',
      '20260331', '20260630', '20260930']
q_out = {}
for p in qs:
    wait()
    try:
        df = pro.income(ts_code=TS, period=p, fields=INC_FIELDS)
        if df is None or df.empty:
            continue
        r = df.sort_values('ann_date').iloc[-1]
        q_out[p] = {k: float(r.get(k) or 0) / 1e8 for k in
                    ['revenue', 'oper_cost', 'operate_profit', 'fin_exp', 'sell_exp',
                     'admin_exp', 'rd_exp', 'n_income_attr_p', 'total_profit']}
        print(f"  {p}: 营收{q_out[p]['revenue']:.1f} 归母{q_out[p]['n_income_attr_p']:.2f} "
              f"财务费用{q_out[p]['fin_exp']:+.2f} 研发{q_out[p]['rd_exp']:.1f} 销售{q_out[p]['sell_exp']:.1f}")
    except Exception as e:
        print(f'  {p}: 失败 {e}')
out['income_q'] = q_out

# 单季拆分
print('\n  单季拆分（累计差分）:')
def q_single(cur, prev):
    if cur in q_out and prev in q_out:
        return {k: q_out[cur][k] - q_out[prev][k] for k in q_out[cur]}
    return None

singles = {}
for label, (cur, prev) in {
    '2025Q1': ('20250331', None), '2025Q2': ('20250630', '20250331'),
    '2025Q3': ('20250930', '20250630'), '2025Q4': ('20251231', '20250930'),
    '2026Q1': ('20260331', None), '2026Q2': ('20260630', '20260331'),
    '2026Q3': ('20260930', '20260630'),
}.items():
    d = q_out.get(cur) if prev is None else q_single(cur, prev)
    if d:
        singles[label] = d
        print(f"    {label}: 营收{d['revenue']:.1f} 归母{d['n_income_attr_p']:.2f} 财务费用{d['fin_exp']:+.2f}")
out['income_single_q'] = singles

# ---------- 5. 分红 ----------
print('\n' + '=' * 70)
print('【5】分红明细（近 3 年实施）')
try:
    div = pro.dividend(ts_code=TS, fields='ts_code,end_date,ann_date,div_proc,stk_div,cash_div,cash_div_tax,div_paydate')
    div = div[div.div_proc == '实施'].sort_values('end_date')
    for _, r in div.tail(10).iterrows():
        print(f"  {r.end_date} 每股现金(税前){r.cash_div_tax} 元 支付日{r.div_paydate}")
    out['dividend'] = div.tail(12).to_dict('records')
except Exception as e:
    print(f'  失败 {e}')

with open(CACHE / '000333.SZ_extra_202611.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2, default=str)
print(f'\n✅ 已保存 {CACHE}/000333.SZ_extra_202611.json')
