#!/usr/bin/env python3
"""同花顺 300033.SZ 深度补充数据：10年估值分位 + 长历史财务 + 负债结构 + 股本 + 股价表现"""
import sys, json, statistics
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro, rate_limit_wait

pro = init_pro()
TS = '300033.SZ'
BASE = Path('/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache')
OUT = BASE / '300033_SZ_deep.json'

res = {}

# ---------- 1. 10年日频估值 ----------
print('=== 1. daily_basic 2016-2026 ===')
df = pro.daily_basic(ts_code=TS, start_date='20160101', end_date='20261113',
    fields='ts_code,trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,total_share,turnover_rate')
records = df.to_dict('records')
records.sort(key=lambda r: r['trade_date'])
print(f'  Rows: {len(records)}  range: {records[0]["trade_date"]} ~ {records[-1]["trade_date"]}')
last = records[-1]

def pct(vals, cur):
    s = sorted(v for v in vals if v and v > 0)
    if not s: return None
    return round(100.0 * sum(1 for v in s if v <= cur) / len(s), 2)

def stat(vals):
    s = [v for v in vals if v and v > 0]
    if not s: return {}
    return {'min': round(min(s),2), 'p25': round(statistics.quantiles(s, n=4)[0],2),
            'median': round(statistics.median(s),2), 'p75': round(statistics.quantiles(s, n=4)[2],2),
            'mean': round(statistics.mean(s),2), 'max': round(max(s),2)}

for win, start in [('5y','20211113'), ('10y','20161113')]:
    sub = [r for r in records if r['trade_date'] >= start]
    pes = [r['pe_ttm'] for r in sub]
    pbs = [r['pb'] for r in sub]
    pss = [r['ps_ttm'] for r in sub]
    dvs = [r['dv_ttm'] for r in sub]
    res[f'pct_{win}'] = {
        'n': len(sub),
        'pe_cur': last['pe_ttm'], 'pe_pct': pct(pes, last['pe_ttm']), 'pe_stat': stat(pes),
        'pb_cur': last['pb'], 'pb_pct': pct(pbs, last['pb']), 'pb_stat': stat(pbs),
        'ps_cur': last['ps_ttm'], 'ps_pct': pct(pss, last['ps_ttm']), 'ps_stat': stat(pss),
        'dv_cur': last['dv_ttm'], 'dv_stat': stat(dvs),
    }
    print(f"\n  [{win}] n={len(sub)}")
    print(f"    PE {last['pe_ttm']:.2f} 分位={res[f'pct_{win}']['pe_pct']}%  统计={res[f'pct_{win}']['pe_stat']}")
    print(f"    PB {last['pb']:.2f} 分位={res[f'pct_{win}']['pb_pct']}%  统计={res[f'pct_{win}']['pb_stat']}")
    print(f"    PS {last['ps_ttm']:.2f} 分位={res[f'pct_{win}']['ps_pct']}%  统计={res[f'pct_{win}']['ps_stat']}")

res['latest'] = {'trade_date': last['trade_date'], 'close': last['close'],
                 'pe_ttm': last['pe_ttm'], 'pb': last['pb'], 'ps_ttm': last['ps_ttm'],
                 'dv_ttm': last['dv_ttm'], 'total_mv_yi': round(last['total_mv']/1e4,2),
                 'total_share_yi': round(last['total_share']/1e4,4)}
print(f"\n  latest: {res['latest']}")

# ---------- 2. 年末快照 ----------
print('\n=== 2. 年末估值快照 ===')
ye = {}
for y in range(2016, 2026):
    m = [r for r in records if r['trade_date'].startswith(f'{y}12')]
    if m:
        r = m[-1]
        ye[str(y)] = {'date': r['trade_date'], 'close': r['close'], 'mv_yi': round(r['total_mv']/1e4,1),
                      'pe': r['pe_ttm'], 'pb': r['pb'], 'ps': r['ps_ttm'], 'dv': r['dv_ttm']}
        print(f"  {y}: close={r['close']:.2f} MV={r['total_mv']/1e4:.1f}亿 PE={r['pe_ttm']:.1f} PB={r['pb']:.1f}")
res['year_end'] = ye

# ---------- 3. 长历史年报 2010-2018 ----------
print('\n=== 3. 长历史年报 2010-2018 ===')
INC = 'ts_code,end_date,total_revenue,operate_profit,n_income_attr_p,sell_exp,admin_exp'
CF = 'ts_code,end_date,n_cashflow_act,c_pay_acq_const_fiolta'
BAL = 'ts_code,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,money_cap'
hist = {}
for y in range(2010, 2019):
    rate_limit_wait()
    row = {'year': y}
    for tbl, flds, key in [('income', INC, 'inc'), ('cashflow', CF, 'cf'), ('balancesheet', BAL, 'bal')]:
        try:
            d = pro.query(tbl, ts_code=TS, period=f'{y}1231', fields=flds)
            if d is not None and not d.empty:
                r = d.sort_values('end_date').iloc[0].to_dict()
                row[key] = {k: (float(v) if isinstance(v, (int, float)) else v) for k, v in r.items()}
        except Exception as e:
            print(f'  warn {y} {tbl}: {e}')
    hist[str(y)] = row
    inc = row.get('inc') or {}
    print(f"  {y}: 营收={(inc.get('total_revenue') or 0)/1e8:.2f}亿 归母净利={(inc.get('n_income_attr_p') or 0)/1e8:.2f}亿")
res['history_2010_2018'] = hist

# ---------- 4. 负债结构 + 合同负债 2024-2026Q3 ----------
print('\n=== 4. 负债结构（合同负债等）===')
LIAB = ('ts_code,end_date,total_liab,contract_liab,adv_receipts,acct_payable,'
        'notes_payable,tax_payable,staff_sal_payable,deferred_rev,short_loan,lt_borr,money_cap,'
        'total_assets,total_hldr_eqy_exc_min_int,inventories')
liab = {}
for p in ['20231231','20241231','20251231','20260630','20260930']:
    rate_limit_wait()
    try:
        d = pro.balancesheet(ts_code=TS, period=p, fields=LIAB)
        if d is not None and not d.empty:
            r = d.sort_values('end_date').iloc[0].to_dict()
            liab[p] = {k: (None if v is None or (isinstance(v, float) and v != v) else
                           (float(v) if isinstance(v, (int, float)) else v)) for k, v in r.items()}
            cl = liab[p].get('contract_liab') or 0
            cl2 = liab[p].get('adv_receipts') or 0
            ar = liab[p].get('adv_receipts') or 0
            print(f"  {p}: 总负债={(liab[p].get('total_liab') or 0)/1e8:.2f}亿 "
                  f"合同负债={cl/1e8:.2f}亿 预收={ar/1e8:.2f}亿 "
                  f"应付薪酬={(liab[p].get('staff_sal_payable') or 0)/1e8:.2f}亿 "
                  f"应交税={(liab[p].get('tax_payable') or 0)/1e8:.2f}亿")
    except Exception as e:
        print(f'  warn {p}: {e}')
res['liab_structure'] = liab

# ---------- 5. 单季拆分（2024Q1-2026Q3）----------
print('\n=== 5. 单季营收/净利拆分 ===')
QINC = 'ts_code,end_date,total_revenue,n_income_attr_p,sell_exp,admin_exp,oper_cost'
qd = {}
for y in [2024, 2025, 2026]:
    for q in ['0331','0630','0930','1231']:
        p = f'{y}{q}'
        rate_limit_wait()
        try:
            d = pro.income(ts_code=TS, period=p, fields=QINC)
            if d is not None and not d.empty:
                r = d.sort_values('end_date').iloc[0].to_dict()
                qd[p] = {k: (float(v) if isinstance(v, (int, float)) else v) for k, v in r.items()}
        except Exception:
            pass
# 累计转单季
def single(p, key):
    y, md = int(p[:4]), p[4:]
    order = ['0331','0630','0930','1231']
    i = order.index(md)
    if i == 0:
        return qd.get(p, {}).get(key)
    prev = f'{y}{order[i-1]}'
    a = qd.get(p, {}).get(key)
    b = qd.get(prev, {}).get(key)
    if a is None or b is None: return None
    return a - b

single_q = {}
for p in sorted(qd.keys()):
    single_q[p] = {'rev': single(p,'total_revenue'), 'ni': single(p,'n_income_attr_p'),
                   'sell': single(p,'sell_exp'), 'admin': single(p,'admin_exp')}
    v = single_q[p]
    if v['rev']:
        print(f"  {p}: 单季营收={v['rev']/1e8:.2f}亿 单季净利={(v['ni'] or 0)/1e8:.2f}亿 "
              f"净利率={(v['ni']/v['rev']*100):.1f}%")
res['single_q'] = single_q

# ---------- 6. 股价表现 ----------
print('\n=== 6. 股价区间表现 ===')
px = pro.daily(ts_code=TS, start_date='20160101', end_date='20261113',
               fields='ts_code,trade_date,close')
adj = pro.adj_factor(ts_code=TS, start_date='20160101', end_date='20261113',
                     fields='ts_code,trade_date,adj_factor')
if px is not None and adj is not None:
    m = px.merge(adj, on='trade_date', how='left').sort_values('trade_date')
    m['adj_close'] = m['close'] * m['adj_factor']
    cur = m['adj_close'].iloc[-1]
    perf = {}
    for label, start in [('1y','20251113'), ('3y','20231113'), ('5y','20211113'), ('10y','20161113')]:
        s = m[m['trade_date'] >= start]
        if not s.empty:
            r = cur / s['adj_close'].iloc[0] - 1
            yrs = {'1y':1,'3y':3,'5y':5,'10y':10}[label]
            cagr = (1+r)**(1/yrs)-1
            perf[label] = {'start': s['trade_date'].iloc[0], 'start_adj': round(s['adj_close'].iloc[0],3),
                           'total_ret': round(r*100,1), 'cagr': round(cagr*100,2)}
            print(f"  {label}: 累计 {r*100:+.1f}%  年化 {cagr*100:+.2f}%")
    # 历史高点/低点(复权)
    res['price'] = {'latest_close': round(m['close'].iloc[-1],2),
                    'latest_adj': round(cur,3),
                    'perf': perf,
                    'adj_max': round(m['adj_close'].max(),3),
                    'adj_max_date': m.loc[m['adj_close'].idxmax(),'trade_date'],
                    'adj_min_5y': round(m[m['trade_date']>='20211113']['adj_close'].min(),3),
                    'drawdown_from_high_pct': round((cur/m['adj_close'].max()-1)*100,1)}
    print(f"  历史复权最高: {m['adj_close'].max():.2f} ({m.loc[m['adj_close'].idxmax(),'trade_date']})，当前距高点 {res['price']['drawdown_from_high_pct']}%")

with open(OUT, 'w') as f:
    json.dump(res, f, ensure_ascii=False, indent=2, default=str)
print(f'\n💾 saved: {OUT}')
