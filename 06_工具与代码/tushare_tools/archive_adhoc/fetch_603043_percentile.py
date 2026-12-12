#!/usr/bin/env python3
"""广州酒家 603043.SH 5年估值分位 + 年末市值 + 有息负债 + 同行对比"""
import sys, json, statistics
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro, rate_limit_wait, get_stock_basic_info

pro = init_pro()
TS = '603043.SH'
BASE = Path('/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache')
OUT = BASE / '603043_SH_percentile.json'

# 1. 拉取5年日频 PE/PB/股息率 (2021-01-01 ~ 2026-09-17)
print('=== 1. Fetching daily_basic 5y ===')
all_rows = []
start, end = '20210101', '20260917'
df = pro.daily_basic(ts_code=TS, start_date=start, end_date=end,
    fields='ts_code,trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,turnover_ratio')
print(f'  Rows: {len(df)}')
records = df.to_dict('records')
records.sort(key=lambda r: r['trade_date'])

def percentile(vals, cur):
    s = sorted(vals)
    n = len(s)
    cnt = sum(1 for v in s if v <= cur)
    return round(100.0 * cnt / n, 2)

cur_pe = records[-1]['pe_ttm']
cur_pb = records[-1]['pb']
cur_ps = records[-1]['ps_ttm']
cur_dv = records[-1]['dv_ttm']
cur_close = records[-1]['close']
cur_mv = records[-1]['total_mv']

print(f'\n=== Latest (trade_date={records[-1]["trade_date"]}) ===')
print(f'  close={cur_close} PE={cur_pe} PB={cur_pb} PS={cur_ps} DV={cur_dv}% MV={cur_mv}万')

pe_vals = [r['pe_ttm'] for r in records if r['pe_ttm'] and r['pe_ttm'] > 0]
pb_vals = [r['pb'] for r in records if r['pb'] and r['pb'] > 0]
ps_vals = [r['ps_ttm'] for r in records if r['ps_ttm'] and r['ps_ttm'] > 0]
dv_vals = [r['dv_ttm'] for r in records if r['dv_ttm'] and r['dv_ttm'] > 0]

pe_pct = percentile(pe_vals, cur_pe)
pb_pct = percentile(pb_vals, cur_pb)
ps_pct = percentile(ps_vals, cur_ps)
dv_pct = percentile(dv_vals, cur_dv)

print(f'\n=== 5y Percentile (n={len(records)}) ===')
print(f'  PE分位={pe_pct}% PB分位={pb_pct}% PS分位={ps_pct}% DV分位={dv_pct}%')

pe_mean = round(statistics.mean(pe_vals), 2)
pe_med = round(statistics.median(pe_vals), 2)
pb_mean = round(statistics.mean(pb_vals), 2)
pb_med = round(statistics.median(pb_vals), 2)
pe_min = round(min(pe_vals), 2)
pe_max = round(max(pe_vals), 2)
pb_min = round(min(pb_vals), 2)
pb_max = round(max(pb_vals), 2)
dv_mean = round(statistics.mean(dv_vals), 4)
dv_med = round(statistics.median(dv_vals), 4)
print(f'  PE: min={pe_min} med={pe_med} mean={pe_mean} max={pe_max}')
print(f'  PB: min={pb_min} med={pb_med} mean={pb_mean} max={pb_max}')
print(f'  DV: min={min(dv_vals):.4f} med={dv_med} mean={dv_mean} max={max(dv_vals):.4f}')

# 2. 年末市值 (2021-2025)
print(f'\n=== 2. Year-end market cap ===')
year_end_mv = {}
for y in [2021, 2022, 2023, 2024, 2025]:
    match = [r for r in records if r['trade_date'].startswith(str(y)+'12')]
    if match:
        last = match[-1]
        year_end_mv[str(y)] = {'trade_date': last['trade_date'], 'close': last['close'],
                              'total_mv': last['total_mv'], 'pe_ttm': last['pe_ttm'],
                              'pb': last['pb'], 'dv_ttm': last['dv_ttm']}
        print(f'  {y}: date={last["trade_date"]} close={last["close"]} MV={last["total_mv"]/1e4:.2f}亿 PE={last["pe_ttm"]:.2f} PB={last["pb"]:.2f}')

# 3. 有息负债 (年报 balancesheet 借款字段)
print(f'\n=== 3. Interest-bearing debt ===')
debt_fields = 'ts_code,end_date,short_loan,lt_borr,bond_payable,lt_borr,notes_payable,acct_payable,lease_liab,one_yr_lt_borr,cash_equi,total_assets,total_liab,money_cap'
interest_debt = {}
for y in [2020, 2021, 2022, 2023, 2024, 2025]:
    rate_limit_wait()
    try:
        df = pro.balancesheet(ts_code=TS, period=f'{y}1231',
            fields='ts_code,end_date,short_loan,lt_borr,bond_payable,one_yr_lt_borr,lease_liab,money_cap,total_assets,total_liab')
        if df is not None and not df.empty:
            row = df.iloc[0].to_dict()
            bl = {}
            for k, v in row.items():
                if k == 'ts_code':
                    bl[k] = v
                    continue
                if v is None or (isinstance(v, float) and v != v):
                    bl[k] = None
                else:
                    try:
                        bl[k] = float(v)
                    except (TypeError, ValueError):
                        bl[k] = None
            interest_debt[str(y)] = bl
            short = bl.get('short_loan') or 0
            lt = bl.get('lt_borr') or 0
            bond = bl.get('bond_payable') or 0
            one_yr = bl.get('one_yr_lt_borr') or 0
            lease = bl.get('lease_liab') or 0
            total_debt = short + lt + bond + one_yr + lease
            cash = bl.get('money_cap') or 0
            print(f'  {y}: 有息负债={total_debt/1e8:.2f}亿 (短借{short/1e8:.2f}+长借{lt/1e8:.2f}+债券{bond/1e8:.2f}+一年内{one_yr/1e8:.2f}+租赁{lease/1e8:.2f}) 现金={cash/1e8:.2f}亿')
    except Exception as e:
        print(f'  ⚠️ {y}: {e}')

# 4. 同行对比
print(f'\n=== 4. Peers ===')
PEERS = ['603886.SH', '603866.SH', '603345.SH', '002216.SZ', '002186.SZ', '605108.SH']
peers = {}
for code in PEERS:
    rate_limit_wait()
    b = get_stock_basic_info(pro, code)
    if b:
        peers[code] = {k: (v.item() if hasattr(v, 'item') else v) for k, v in b.items()}
        print(f'  {code} {b.get("name")}: PE={b.get("pe_ttm")} PB={b.get("pb")} 股息率={b.get("dv_ttm")}% 市值={b.get("total_mv")/1e4:.1f}亿')

result = {
    'ts_code': TS,
    'latest': {'trade_date': records[-1]['trade_date'], 'close': cur_close,
               'pe_ttm': cur_pe, 'pb': cur_pb, 'ps_ttm': cur_ps, 'dv_ttm': cur_dv,
               'total_mv_wan': cur_mv, 'total_mv_yi': round(cur_mv/1e4, 2)},
    'percentile_5y': {'pe': pe_pct, 'pb': pb_pct, 'ps': ps_pct, 'dv': dv_pct, 'n_days': len(records)},
    'stats_5y': {
        'pe': {'min': pe_min, 'median': pe_med, 'mean': pe_mean, 'max': pe_max, 'cur': cur_pe},
        'pb': {'min': pb_min, 'median': pb_med, 'mean': pb_mean, 'max': pb_max, 'cur': cur_pb},
        'dv': {'min': round(min(dv_vals),4), 'median': dv_med, 'mean': dv_mean, 'max': round(max(dv_vals),4), 'cur': cur_dv},
    },
    'year_end_mv': year_end_mv,
    'interest_debt': interest_debt,
    'peers': peers,
}
with open(OUT, 'w') as f:
    json.dump(result, f, ensure_ascii=False, indent=2, default=str)
print(f'\n💾 saved to {OUT}')