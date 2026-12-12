#!/usr/bin/env python3
"""广联达 002410.SZ 深度取数：10年估值分位 + 长历史财务 + 季报拆分 + 主营构成 + 股东 + 分红"""
import sys, json, statistics
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro, rate_limit_wait

pro = init_pro()
TS = '002410.SZ'
BASE = Path('/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache')
OUT = BASE / '002410_SZ_deep.json'
res = {}

def f(v):
    try:
        x = float(v)
        return None if x != x else x
    except Exception:
        return None

# ---------- 1. 10年日频估值 ----------
print('=== 1. daily_basic 2016-2026 ===')
df = pro.daily_basic(ts_code=TS, start_date='20160101', end_date='20261119',
    fields='ts_code,trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,total_share,circ_mv,turnover_rate')
records = df.to_dict('records')
records.sort(key=lambda r: r['trade_date'])
print(f'  Rows: {len(records)}  range: {records[0]["trade_date"]} ~ {records[-1]["trade_date"]}')
last = records[-1]

def pct(vals, cur):
    s = sorted(v for v in vals if v and v > 0)
    if not s or not cur or cur <= 0:
        return None
    return round(100.0 * sum(1 for v in s if v <= cur) / len(s), 2)

def stat(vals):
    s = [v for v in vals if v and v > 0]
    if len(s) < 4:
        return {}
    q = statistics.quantiles(s, n=4)
    return {'min': round(min(s),2), 'p25': round(q[0],2), 'median': round(statistics.median(s),2),
            'p75': round(q[2],2), 'mean': round(statistics.mean(s),2), 'max': round(max(s),2)}

for win, start in [('5y','20211119'), ('10y','20161119')]:
    sub = [r for r in records if r['trade_date'] >= start]
    res[f'pct_{win}'] = {
        'n': len(sub),
        'pe_cur': f(last['pe_ttm']), 'pe_pct': pct([r['pe_ttm'] for r in sub], f(last['pe_ttm'])), 'pe_stat': stat([r['pe_ttm'] for r in sub]),
        'pb_cur': f(last['pb']), 'pb_pct': pct([r['pb'] for r in sub], f(last['pb'])), 'pb_stat': stat([r['pb'] for r in sub]),
        'ps_cur': f(last['ps_ttm']), 'ps_pct': pct([r['ps_ttm'] for r in sub], f(last['ps_ttm'])), 'ps_stat': stat([r['ps_ttm'] for r in sub]),
        'dv_cur': f(last['dv_ttm']), 'dv_stat': stat([r['dv_ttm'] for r in sub]),
    }
    print(f"\n  [{win}] n={len(sub)}")
    print(f"    PE {last['pe_ttm']} 分位={res[f'pct_{win}']['pe_pct']}%  统计={res[f'pct_{win}']['pe_stat']}")
    print(f"    PB {last['pb']} 分位={res[f'pct_{win}']['pb_pct']}%  统计={res[f'pct_{win}']['pb_stat']}")
    print(f"    PS {last['ps_ttm']} 分位={res[f'pct_{win}']['ps_pct']}%  统计={res[f'pct_{win}']['ps_stat']}")

res['latest'] = {'trade_date': last['trade_date'], 'close': f(last['close']),
                 'pe_ttm': f(last['pe_ttm']), 'pb': f(last['pb']), 'ps_ttm': f(last['ps_ttm']),
                 'dv_ttm': f(last['dv_ttm']), 'total_mv_yi': round(last['total_mv']/1e4,2),
                 'circ_mv_yi': round(last['circ_mv']/1e4,2),
                 'total_share_yi': round(last['total_share']/1e4,4)}
print(f"\n  latest: {res['latest']}")

# ---------- 2. 年末估值快照 ----------
print('\n=== 2. 年末估值快照 ===')
ye = {}
for y in range(2016, 2026):
    m = [r for r in records if r['trade_date'].startswith(f'{y}12')]
    if m:
        r = m[-1]
        ye[str(y)] = {'date': r['trade_date'], 'close': f(r['close']), 'mv_yi': round(r['total_mv']/1e4,1),
                      'pe': f(r['pe_ttm']), 'pb': f(r['pb']), 'ps': f(r['ps_ttm']), 'dv': f(r['dv_ttm'])}
        print(f"  {y}: close={r['close']} MV={r['total_mv']/1e4:.1f}亿 PE={r['pe_ttm']} PB={r['pb']} PS={r['ps_ttm']}")
res['year_end'] = ye

# ---------- 3. 长历史年报 2015-2025 ----------
print('\n=== 3. 年报 2015-2025 ===')
INC = ('ts_code,end_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,n_income_attr_p,'
       'sell_exp,admin_exp,fin_exp,rd_exp,assets_impair_loss,credit_impair_loss,invest_income')
CF = 'ts_code,end_date,n_cashflow_act,c_pay_acq_const_fiolta,n_cashflow_inv_act,c_pay_dist_dpcp_int_exp'
BAL = ('ts_code,end_date,total_assets,total_liab,total_hldr_eqy_exc_min_int,money_cap,accounts_receiv,notes_receiv,'
       'contract_liab,adv_receipts,goodwill,inventories,fix_assets,dev_exp,intang_assets,st_borr,lt_borr,st_fin_payable')
hist = {}
for y in range(2015, 2026):
    rate_limit_wait()
    row = {'year': y}
    for tbl, flds, key in [('income', INC, 'inc'), ('cashflow', CF, 'cf'), ('balancesheet', BAL, 'bal')]:
        try:
            d = pro.query(tbl, ts_code=TS, period=f'{y}1231', fields=flds)
            if d is not None and not d.empty:
                d = d.sort_values('end_date')
                row[key] = {k: f(v) for k, v in d.iloc[-1].to_dict().items()}
        except Exception as e:
            print(f'  warn {y} {tbl}: {e}')
    hist[str(y)] = row
    inc, cf, bal = row.get('inc') or {}, row.get('cf') or {}, row.get('bal') or {}
    ocf = (cf.get('n_cashflow_act') or 0)/1e8
    capex = (cf.get('c_pay_acq_const_fiolta') or 0)/1e8
    print(f"  {y}: 营收={(inc.get('total_revenue') or 0)/1e8:.2f}亿 营业利润={(inc.get('operate_profit') or 0)/1e8:.2f}亿 "
          f"归母={(inc.get('n_income_attr_p') or 0)/1e8:.2f}亿 研发={(inc.get('rd_exp') or 0)/1e8:.2f}亿 "
          f"OCF={ocf:.2f}亿 Capex={capex:.2f}亿 FCF={ocf-capex:.2f}亿 商誉={(bal.get('goodwill') or 0)/1e8:.2f}亿 "
          f"合同负债={(bal.get('contract_liab') or 0)/1e8:.2f}亿 应收={(bal.get('accounts_receiv') or 0)/1e8:.2f}亿")
res['annual'] = hist

# ---------- 4. 财务指标 ----------
print('\n=== 4. fina_indicator ===')
FINA = ('ts_code,end_date,roe,roe_dt,roe_waa,roa,grossprofit_margin,netprofit_margin,debt_to_assets,'
        'ocf_to_revenue,ocf_to_profit,q_sales_yoy,q_profit_yoy,tr_yoy,or_yoy,eps,bps,dividend')
fina = {}
for y in range(2015, 2026):
    rate_limit_wait()
    try:
        d = pro.fina_indicator(ts_code=TS, period=f'{y}1231', fields=FINA)
        if d is not None and not d.empty:
            d = d.sort_values('end_date')
            fina[str(y)] = {k: f(v) for k, v in d.iloc[-1].to_dict().items()}
            r = fina[str(y)]
            print(f"  {y}: ROE={r.get('roe')} 扣非ROE={r.get('roe_dt')} 毛利率={r.get('grossprofit_margin')} "
                  f"净利率={r.get('netprofit_margin')} 负债率={r.get('debt_to_assets')} EPS={r.get('eps')}")
    except Exception as e:
        print(f'  warn {y}: {e}')
res['fina'] = fina

# ---------- 5. 季报 2024Q1 - 2026Q3 ----------
print('\n=== 5. 季报累计 + 单季拆分 ===')
QINC = 'ts_code,end_date,total_revenue,operate_profit,n_income_attr_p,sell_exp,admin_exp,rd_exp,oper_cost'
QCF = 'ts_code,end_date,n_cashflow_act,c_pay_acq_const_fiolta'
qd, qcf = {}, {}
periods = []
for y in [2023, 2024, 2025, 2026]:
    for q in ['0331','0630','0930','1231']:
        periods.append(f'{y}{q}')
for p in periods:
    rate_limit_wait()
    try:
        d = pro.income(ts_code=TS, period=p, fields=QINC)
        if d is not None and not d.empty:
            qd[p] = {k: f(v) for k, v in d.sort_values('end_date').iloc[-1].to_dict().items()}
    except Exception:
        pass
    try:
        d = pro.cashflow(ts_code=TS, period=p, fields=QCF)
        if d is not None and not d.empty:
            qcf[p] = {k: f(v) for k, v in d.sort_values('end_date').iloc[-1].to_dict().items()}
    except Exception:
        pass

def single(d, p, key):
    y, md = p[:4], p[4:]
    order = ['0331','0630','0930','1231']
    i = order.index(md)
    cur = (d.get(p) or {}).get(key)
    if i == 0:
        return cur
    prev = (d.get(f'{y}{order[i-1]}') or {}).get(key)
    if cur is None or prev is None:
        return None
    return cur - prev

sq = {}
for p in sorted(set(list(qd.keys()) + list(qcf.keys()))):
    sq[p] = {'rev': single(qd,p,'total_revenue'), 'op': single(qd,p,'operate_profit'),
             'ni': single(qd,p,'n_income_attr_p'), 'sell': single(qd,p,'sell_exp'),
             'admin': single(qd,p,'admin_exp'), 'rd': single(qd,p,'rd_exp'),
             'ocf': single(qcf,p,'n_cashflow_act'), 'capex': single(qcf,p,'c_pay_acq_const_fiolta')}
    v = sq[p]
    if v['rev']:
        print(f"  {p}: 单季营收={v['rev']/1e8:.2f}亿 单季归母={(v['ni'] or 0)/1e8:.2f}亿 "
              f"净利率={(v['ni']/v['rev']*100):.1f}% 研发={(v['rd'] or 0)/1e8:.2f}亿 OCF={(v['ocf'] or 0)/1e8:.2f}亿")
res['single_q'] = sq
res['cum_q'] = qd

# ---------- 6. 主营构成 ----------
print('\n=== 6. 主营构成 ===')
mb = {}
for p in ['20241231','20251231','20260630']:
    rate_limit_wait()
    for tp in ['P','I']:
        try:
            d = pro.fina_mainbz(ts_code=TS, period=p, type=tp)
            if d is not None and not d.empty:
                mb[f'{p}_{tp}'] = d.to_dict('records')
                print(f'  {p} type={tp}:')
                for r in d.to_dict('records'):
                    print(f"    {r.get('bz_item')}: 收入={(f(r.get('bz_sales')) or 0)/1e8:.2f}亿 "
                          f"利润={(f(r.get('bz_profit')) or 0)/1e8:.2f}亿 成本={(f(r.get('bz_cost')) or 0)/1e8:.2f}亿")
        except Exception as e:
            print(f'  warn {p}{tp}: {e}')
res['mainbz'] = mb

# ---------- 7. 分红 ----------
print('\n=== 7. 分红 ===')
try:
    dv = pro.dividend(ts_code=TS, fields='ts_code,end_date,div_proc,stk_div,cash_div_tax,cash_div,base_share,div_ann_date,pay_date')
    if dv is not None and not dv.empty:
        dv = dv.sort_values('end_date')
        res['dividend'] = dv.to_dict('records')
        for r in dv.to_dict('records')[-12:]:
            print(f"  {r.get('end_date')} {r.get('div_proc')} 每股税前={r.get('cash_div_tax')}")
except Exception as e:
    print(f'  warn: {e}')

# ---------- 8. 股东 ----------
print('\n=== 8. 十大股东 2026Q3 ===')
for api, nm in [('top10_holders','top10'), ('top10_floatholders','top10f')]:
    try:
        d = pro.query(api, ts_code=TS, period='20260930')
        if d is not None and not d.empty:
            res[nm] = d.to_dict('records')
            for r in d.to_dict('records'):
                print(f"  {r.get('holder_name')}: {r.get('hold_ratio')}%")
    except Exception as e:
        print(f'  warn {nm}: {e}')

# ---------- 9. 回购 ----------
print('\n=== 9. 回购 ===')
try:
    d = pro.repurchase(ts_code=TS, start_date='20230101', end_date='20261119')
    if d is not None and not d.empty:
        res['repurchase'] = d.to_dict('records')
        print(f'  rows={len(d)}')
        print(d.head(10).to_string())
except Exception as e:
    print(f'  warn: {e}')

# ---------- 10. 股价表现 ----------
print('\n=== 10. 股价区间表现 ===')
px = pro.daily(ts_code=TS, start_date='20160101', end_date='20261119', fields='ts_code,trade_date,close')
adj = pro.adj_factor(ts_code=TS, start_date='20160101', end_date='20261119', fields='ts_code,trade_date,adj_factor')
if px is not None and adj is not None and not px.empty:
    m = px.merge(adj, on='trade_date', how='left').sort_values('trade_date')
    m['adj_close'] = m['close'] * m['adj_factor']
    cur = m['adj_close'].iloc[-1]
    perf = {}
    for label, start, yrs in [('1y','20251119',1), ('3y','20231119',3), ('5y','20211119',5), ('10y','20161119',10)]:
        s = m[m['trade_date'] >= start]
        if not s.empty:
            r = cur / s['adj_close'].iloc[0] - 1
            perf[label] = {'start': s['trade_date'].iloc[0], 'start_adj': round(s['adj_close'].iloc[0],3),
                           'total_ret': round(r*100,1), 'cagr': round(((1+r)**(1/yrs)-1)*100,2)}
            print(f"  {label}: 累计 {r*100:+.1f}%  年化 {((1+r)**(1/yrs)-1)*100:+.2f}%")
    res['price'] = {'latest_close': round(f(m['close'].iloc[-1]),2), 'latest_adj': round(cur,3),
                    'perf': perf, 'adj_max': round(m['adj_close'].max(),3),
                    'adj_max_date': m.loc[m['adj_close'].idxmax(),'trade_date'],
                    'adj_min_5y': round(m[m['trade_date']>='20211119']['adj_close'].min(),3),
                    'min_5y_date': m.loc[m[m['trade_date']>='20211119']['adj_close'].idxmin(),'trade_date'],
                    'drawdown_from_high_pct': round((cur/m['adj_close'].max()-1)*100,1)}
    print(f"  历史复权最高: {m['adj_close'].max():.2f} ({m.loc[m['adj_close'].idxmax(),'trade_date']})，当前距高点 {res['price']['drawdown_from_high_pct']}%")
    # 近一年月度
    m['ym'] = m['trade_date'].str[:6]
    mo = m.groupby('ym')['adj_close'].last()
    res['monthly'] = {k: round(float(v),3) for k, v in mo.items()}

with open(OUT, 'w') as fp:
    json.dump(res, fp, ensure_ascii=False, indent=2, default=str)
print(f'\n💾 saved: {OUT}')
