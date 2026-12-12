#!/usr/bin/env python3
"""联瑞新材 688300.SH 5年估值分位 + FCF/EV 计算"""
import sys, json
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro, rate_limit_wait

pro = init_pro()
TS = '688300.SH'
OUT = Path('/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache/688300_SH_percentile.json')

# 1. 拉取5年日频 PE/PB/股息率 (2021-01-01 ~ 2026-09-09)
print('=== 1. Fetching daily_basic 5y ===')
all_rows = []
start, end = '20210101', '20260909'
# Tushare 一次最多约5000条,5年约1200交易日,一次就够
df = pro.daily_basic(ts_code=TS, start_date=start, end_date=end,
    fields='ts_code,trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,turnover_ratio')
print(f'  Rows: {len(df)}')
records = df.to_dict('records')
# 按日期升序排
records.sort(key=lambda r: r['trade_date'])

# 2. 计算PE/PB分位
pe_vals = [r['pe_ttm'] for r in records if r['pe_ttm'] and r['pe_ttm'] > 0]
pb_vals = [r['pb'] for r in records if r['pb'] and r['pb'] > 0]
ps_vals = [r['ps_ttm'] for r in records if r['ps_ttm'] and r['ps_ttm'] > 0]
dv_vals = [r['dv_ttm'] for r in records if r['dv_ttm'] and r['dv_ttm'] > 0]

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
print(f'  close={cur_close} PE={cur_pe} PB={cur_pb} PS={cur_ps} DV={cur_dv}% MV={cur_mv}万元')

# 5年分位
pe_pct = percentile(pe_vals, cur_pe)
pb_pct = percentile(pb_vals, cur_pb)
ps_pct = percentile(ps_vals, cur_ps)
dv_pct = percentile(dv_vals, cur_dv)

print(f'\n=== 5y Percentile (n={len(records)}) ===')
print(f'  PE分位={pe_pct}% (n_pe={len(pe_vals)})')
print(f'  PB分位={pb_pct}% (n_pb={len(pb_vals)})')
print(f'  PS分位={ps_pct}%')
print(f'  DV分位={dv_pct}%')

# 均值/中位数
import statistics
pe_mean = round(statistics.mean(pe_vals), 2)
pe_med = round(statistics.median(pe_vals), 2)
pb_mean = round(statistics.mean(pb_vals), 2)
pb_med = round(statistics.median(pb_vals), 2)
pe_min = round(min(pe_vals), 2)
pe_max = round(max(pe_vals), 2)
pb_min = round(min(pb_vals), 2)
pb_max = round(max(pb_vals), 2)
print(f'  PE: min={pe_min} med={pe_med} mean={pe_mean} max={pe_max}')
print(f'  PB: min={pb_min} med={pb_med} mean={pb_mean} max={pb_max}')

# 3. 年末市值 (取每年12月31日或最近交易日)
print(f'\n=== 3. Year-end market cap ===')
year_end_mv = {}
for y in [2021, 2022, 2023, 2024, 2025]:
    target = f'{y}1231'
    match = [r for r in records if r['trade_date'].startswith(str(y)+'12')]
    if match:
        last = match[-1]  # last trading day in Dec
        year_end_mv[str(y)] = {'trade_date': last['trade_date'], 'close': last['close'],
                              'total_mv': last['total_mv'], 'pe_ttm': last['pe_ttm'],
                              'pb': last['pb'], 'dv_ttm': last['dv_ttm']}
        print(f'  {y}: date={last["trade_date"]} close={last["close"]} MV={last["total_mv"]/1e4:.2f}亿 PE={last["pe_ttm"]:.2f} PB={last["pb"]:.2f}')

# 4. 保存结果
result = {
    'latest': {'trade_date': records[-1]['trade_date'], 'close': cur_close,
               'pe_ttm': cur_pe, 'pb': cur_pb, 'ps_ttm': cur_ps, 'dv_ttm': cur_dv,
               'total_mv_wan': cur_mv, 'total_mv_yi': round(cur_mv/1e4, 2)},
    'percentile_5y': {'pe': pe_pct, 'pb': pb_pct, 'ps': ps_pct, 'dv': dv_pct,
                      'n_days': len(records)},
    'stats_5y': {
        'pe': {'min': pe_min, 'median': pe_med, 'mean': pe_mean, 'max': pe_max, 'cur': cur_pe},
        'pb': {'min': pb_min, 'median': pb_med, 'mean': pb_mean, 'max': pb_max, 'cur': cur_pb},
        'ps': {'min': round(min(ps_vals),2), 'median': round(statistics.median(ps_vals),2),
               'mean': round(statistics.mean(ps_vals),2), 'max': round(max(ps_vals),2), 'cur': cur_ps},
        'dv': {'min': round(min(dv_vals),4), 'median': round(statistics.median(dv_vals),4),
               'mean': round(statistics.mean(dv_vals),4), 'max': round(max(dv_vals),4), 'cur': cur_dv},
    },
    'year_end_mv': year_end_mv,
}

with open(OUT, 'w') as f:
    json.dump(result, f, ensure_ascii=False, indent=2, default=str)
print(f'\n💾 saved to {OUT}')
