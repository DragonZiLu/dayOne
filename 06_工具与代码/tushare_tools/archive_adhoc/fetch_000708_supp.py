#!/usr/bin/env python3
"""中信特钢(000708.SZ) 补充取数：有息负债 / 年末市值 / 估值分位 / 分红明细 / 同行对比。"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro, rate_limit_wait

pro = init_pro()
TS = '000708.SZ'
out = {}

BF = 'ts_code,end_date,short_loan,lt_loan,bond_payable,non_current_liab_due_1y,lease_liab,money_cap,total_liab,total_assets,st_borr,lt_borr'

print('1) 有息负债...')
debt = {}
for per in ['20201231', '20211231', '20221231', '20231231', '20241231', '20251231', '20260930']:
    rate_limit_wait()
    try:
        df = pro.balancesheet(ts_code=TS, period=per, fields=BF)
        if df is not None and not df.empty:
            r = df.iloc[0].to_dict()
            debt[per] = {k: (None if str(v) == 'nan' else v) for k, v in r.items()}
    except Exception as e:
        print('  err', per, e)
out['debt'] = debt

print('2) 年末市值...')


def last_bar(code, end_date, fields='trade_date,close,total_mv,total_share,pe_ttm,pb,dv_ttm'):
    """取 <= end_date 的最后一个交易日行情（年末/周末自动回退）。"""
    from datetime import datetime, timedelta
    start = (datetime.strptime(end_date, '%Y%m%d') - timedelta(days=12)).strftime('%Y%m%d')
    rate_limit_wait()
    df = pro.daily_basic(ts_code=code, start_date=start, end_date=end_date, fields=fields)
    if df is None or df.empty:
        return None
    return df.sort_values('trade_date').iloc[-1].to_dict()


mv = {}
for d in ['20201231', '20211231', '20221231', '20231231', '20241231', '20251231', '20261130']:
    try:
        r = last_bar(TS, d)
        if r:
            mv[d] = r
            print(f'   {d} -> {r["trade_date"]} close={r["close"]} mv={r["total_mv"]/1e4:.0f}亿')
    except Exception as e:
        print('  err', d, e)
out['mv'] = mv

print('3) 近5年估值分位...')
rate_limit_wait()
hist = pro.daily_basic(ts_code=TS, start_date='20211201', end_date='20261130',
                       fields='trade_date,close,pe_ttm,pb,dv_ttm,total_mv')
h = hist.to_dict('records')
out['valuation_hist'] = h
import statistics as st
for f in ['pe_ttm', 'pb', 'dv_ttm']:
    vals = sorted([x[f] for x in h if x[f] and x[f] > 0])
    if vals:
        cur = mv.get('20261130', {}).get(f)
        pct = sum(1 for v in vals if v < cur) / len(vals) * 100 if cur else None
        out.setdefault('percentile', {})[f] = {
            'cur': cur, 'min': vals[0], 'max': vals[-1],
            'median': st.median(vals), 'mean': round(st.mean(vals), 4),
            'pct': round(pct, 1) if pct is not None else None, 'n': len(vals)}
        print(f'   {f}: cur={cur} median={st.median(vals):.3f} pct={pct}% n={len(vals)}')

print('4) 分红明细...')
rate_limit_wait()
dv = pro.dividend(ts_code=TS, fields='end_date,div_proc,stk_div,cash_div,cash_div_tax,div_paydate,record_date')
out['dividend'] = dv.to_dict('records') if dv is not None and not dv.empty else []

print('5) 同行...')
peers = {}
for code in ['000708.SZ', '600019.SH', '000932.SZ', '600507.SH', '600399.SH', '002318.SZ', '600282.SH', '002756.SZ']:
    rate_limit_wait()
    try:
        b = last_bar(code, '20261130', 'trade_date,close,pe_ttm,pb,dv_ttm,total_mv')
        n = pro.stock_basic(ts_code=code, fields='ts_code,name,industry')
        fi = pro.fina_indicator(ts_code=code, period='20260930',
                                fields='ts_code,end_date,roe,grossprofit_margin,netprofit_margin,debt_to_assets,netprofit_yoy')
        row = {'name': n.iloc[0]['name'] if n is not None and not n.empty else code,
               'industry': n.iloc[0]['industry'] if n is not None and not n.empty else ''}
        if b:
            row.update(b)
        if fi is not None and not fi.empty:
            f0 = fi.iloc[0].to_dict()
            row.update({f'q3_{k}': v for k, v in f0.items() if k not in ('ts_code',)})
        peers[code] = row
        print('   ', row.get('name'), row.get('pe_ttm'), row.get('pb'), row.get('q3_roe'))
    except Exception as e:
        print('  err', code, e)
out['peers'] = peers

p = Path(__file__).parent / 'cache' / '000708_supp.json'
json.dump(out, open(p, 'w'), ensure_ascii=False, indent=1, default=str)
print('\n💾', p)
