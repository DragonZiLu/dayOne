#!/usr/bin/env python3
"""宏发股份(600885.SH)深度数据补充：有息负债 / 年末市值 / FCF-EV / 扣非 / 估值分位 / 分红CAGR / 同行"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro, rate_limit_wait

TS = '600885.SH'
YEARS = [2019, 2020, 2021, 2022, 2023, 2024, 2025]

pro = init_pro()
out = {}

# ---------- 1. 有息负债明细 ----------
BS_FIELDS = ('ts_code,ann_date,end_date,total_assets,total_liab,total_hldr_eqy_exc_min_int,'
             'money_cap,st_borr,lt_borr,bond_payable,non_cur_liab_due_1y,lease_liab,'
             'notes_payable,acct_payable,accounts_receiv,inventories,fix_assets,cip,total_cur_liab,total_cur_assets')
bs = {}
for y in YEARS + [2026]:
    for ed in ([f'{y}1231'] if y <= 2025 else ['20260630']):
        rate_limit_wait()
        df = pro.balancesheet(ts_code=TS, period=ed, fields=BS_FIELDS)
        if df is not None and not df.empty:
            df = df[df['end_date'].astype(str).str.replace('-', '') == ed]
            if not df.empty:
                df = df.sort_values('ann_date', ascending=False)
                bs[ed] = df.iloc[0].to_dict()
out['balancesheet'] = bs
for k, v in bs.items():
    ib = sum(float(v.get(f) or 0) for f in ['st_borr', 'lt_borr', 'bond_payable', 'non_cur_liab_due_1y', 'lease_liab'])
    print(f"{k}: 总资产={float(v['total_assets'])/1e8:.2f}亿 有息负债={ib/1e8:.2f}亿 现金={float(v.get('money_cap') or 0)/1e8:.2f}亿 "
          f"[st={float(v.get('st_borr') or 0)/1e8:.1f} lt={float(v.get('lt_borr') or 0)/1e8:.1f} bond={float(v.get('bond_payable') or 0)/1e8:.1f} "
          f"due1y={float(v.get('non_cur_liab_due_1y') or 0)/1e8:.1f} lease={float(v.get('lease_liab') or 0)/1e8:.1f}]")

# ---------- 2. 年末市值 / 估值历史 ----------
rate_limit_wait()
db = pro.daily_basic(ts_code=TS, start_date='20180101', end_date='20260919',
                     fields='ts_code,trade_date,close,total_mv,circ_mv,pe_ttm,pb,ps_ttm,dv_ttm,total_share,turnover_rate')
db = db.sort_values('trade_date')
out['daily_basic'] = db.to_dict('records')
print(f"\ndaily_basic 行数={len(db)} 区间={db['trade_date'].iloc[0]}~{db['trade_date'].iloc[-1]}")
db['year'] = db['trade_date'].str[:4]
ye = db.groupby('year').tail(1)
print("\n年末市值/估值:")
for _, r in ye.iterrows():
    print(f"  {r['year']}-{r['trade_date'][4:]}: close={r['close']} 市值={r['total_mv']/1e4:.1f}亿 PE={r['pe_ttm']} PB={r['pb']} 股息率={r['dv_ttm']}")

# 当前估值分位（近5年 + 近8年）
import statistics
cur = db.iloc[-1]
for label, sub in [('近8年', db), ('近5年', db[db['trade_date'] >= '20210919'])]:
    for col in ['pe_ttm', 'pb', 'dv_ttm']:
        s = sub[col].dropna()
        if len(s) > 0:
            pct = (s < cur[col]).mean() * 100
            print(f"  {label} {col}: 当前={cur[col]:.3f} 均值={s.mean():.2f} 中位={s.median():.2f} 分位={pct:.0f}% (min={s.min():.2f}/max={s.max():.2f})")

# ---------- 3. 扣非净利 / 指标 ----------
FI = 'ts_code,ann_date,end_date,roe,roe_dt,roa,eps,bps,dividend,profit_dedt,netprofit_yoy,netprofit_margin,grossprofit_margin,debt_to_assets,current_ratio,quick_ratio,ocf_to_revenue,ocf_to_profit,ebit_interest_cover,assets_turn,extra_item'
fi = {}
for y in YEARS:
    rate_limit_wait()
    d = pro.fina_indicator(ts_code=TS, period=f'{y}1231', fields=FI)
    if d is not None and not d.empty:
        fi[f'{y}1231'] = d.iloc[0].to_dict()
for ed in ['20260331', '20260630', '20250331', '20250630']:
    rate_limit_wait()
    d = pro.fina_indicator(ts_code=TS, period=ed, fields=FI)
    if d is not None and not d.empty:
        fi[ed] = d.iloc[0].to_dict()
out['fina_indicator'] = fi
print("\n年度指标(扣非/杜邦):")
for y in YEARS:
    r = fi.get(f'{y}1231')
    if r:
        print(f"  {y}: ROE={r.get('roe')} 扣非ROE={r.get('roe_dt')} 扣非净利={float(r.get('profit_dedt') or 0)/1e8:.2f}亿 "
              f"净利率={r.get('netprofit_margin')} 毛利率={r.get('grossprofit_margin')} 资产周转={r.get('assets_turn')} "
              f"OCF/营收={r.get('ocf_to_revenue')} 利息保障={r.get('ebit_interest_cover')}")
print("\n季报指标:")
for ed in ['20250331', '20250630', '20260331', '20260630']:
    r = fi.get(ed)
    if r:
        print(f"  {ed}: ROE={r.get('roe')} 扣非净利={float(r.get('profit_dedt') or 0)/1e8:.2f}亿 净利同比={r.get('netprofit_yoy')} 毛利率={r.get('grossprofit_margin')}")

# ---------- 4. 现金流量表明细(分红/筹资) ----------
CF = 'ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta,c_pay_dist_dpcp_int_exp,depr_fa_coga_dpba,free_cashflow'
cf = {}
for y in YEARS:
    rate_limit_wait()
    d = pro.cashflow(ts_code=TS, period=f'{y}1231', fields=CF)
    if d is not None and not d.empty:
        d = d[d['end_date'].astype(str).str.replace('-', '') == f'{y}1231'].sort_values('ann_date', ascending=False)
        if not d.empty:
            cf[f'{y}1231'] = d.iloc[0].to_dict()
for ed in ['20260630']:
    rate_limit_wait()
    d = pro.cashflow(ts_code=TS, period=ed, fields=CF)
    if d is not None and not d.empty:
        cf[ed] = d.iloc[0].to_dict()
out['cashflow_detail'] = cf
print("\n现金流:")
for k, v in cf.items():
    ocf = float(v.get('n_cashflow_act') or 0) / 1e8
    capex = float(v.get('c_pay_acq_const_fiolta') or 0) / 1e8
    div = float(v.get('c_pay_dist_dpcp_int_exp') or 0) / 1e8
    print(f"  {k}: OCF={ocf:.2f}亿 CAPEX={capex:.2f}亿 FCF={ocf-capex:.2f}亿 分红付现={div:.2f}亿")

Path('cache/600885.SH_deep.json').write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str))
print("\n💾 cache/600885.SH_deep.json")
