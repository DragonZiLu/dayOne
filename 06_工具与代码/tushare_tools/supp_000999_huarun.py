#!/usr/bin/env python3
"""华润三九 补充数据：10年估值分位 / 复权收益 / 分红历史 / 同业估值。"""
import sys
import json
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro, rate_limit_wait  # noqa: E402

PROJ = Path(__file__).parent
TS = '000999.SZ'
pro = init_pro()
out = {}

print('=== 1) 2015-2026 月末估值序列 ===')
rate_limit_wait()
mb = pro.daily_basic(ts_code=TS, start_date='20150101', end_date='20261031',
                     fields='trade_date,close,pe_ttm,pb,dv_ttm,ps_ttm,total_mv,total_share')
mb = mb.sort_values('trade_date')
mb['ym'] = mb['trade_date'].astype(str).str[:6]
mo = mb.groupby('ym').last().reset_index()
print(f'  样本 {len(mo)} 个月, 区间 {mo.iloc[0]["trade_date"]} ~ {mo.iloc[-1]["trade_date"]}')

cur = mo.iloc[-1]


def pctl(col, sub=None):
    s = pd.to_numeric((sub if sub is not None else mo)[col], errors='coerce').dropna()
    return (s <= float(cur[col])).mean() * 100, s.mean(), s.median(), s.min(), s.max()


for span, sub in [('全区间 2015-2026', mo),
                  ('近10年 2016-10~2026-10', mo[mo['ym'] >= '201610']),
                  ('近5年 2021-10~2026-10', mo[mo['ym'] >= '202110']),
                  ('近3年 2023-10~2026-10', mo[mo['ym'] >= '202310'])]:
    print(f'\n  [{span}]')
    for col in ('pe_ttm', 'pb', 'dv_ttm', 'ps_ttm'):
        p, m, md, lo, hi = pctl(col, sub)
        print(f'    {col:8s} 当前={float(cur[col]):8.3f} 均值={m:7.2f} 中位={md:7.2f} '
              f'min={lo:6.2f} max={hi:7.2f} 分位={p:5.1f}%')
    out[span] = {c: dict(current=float(cur[c]), pctl=float(pctl(c, sub)[0]),
                         mean=float(pctl(c, sub)[1]), median=float(pctl(c, sub)[2]),
                         lo=float(pctl(c, sub)[3]), hi=float(pctl(c, sub)[4]))
                 for c in ('pe_ttm', 'pb', 'dv_ttm', 'ps_ttm')}

print('\n=== 2) 复权收益（后复权，adj_factor 合并）===')
rate_limit_wait()
dl = pro.daily(ts_code=TS, start_date='20150101', end_date='20261031',
               fields='trade_date,close,pct_chg')
af = pro.adj_factor(ts_code=TS, start_date='20150101', end_date='20261031',
                    fields='trade_date,adj_factor')
dl = dl.merge(af, on='trade_date').sort_values('trade_date')
dl['adj'] = dl['close'] * dl['adj_factor']
dl['dt'] = pd.to_datetime(dl['trade_date'])
last = dl.iloc[-1]
for years in (1, 3, 5, 10):
    tgt = last['dt'] - pd.DateOffset(years=years)
    prev = dl[dl['dt'] <= tgt]
    if not prev.empty:
        base = prev.iloc[-1]
        ret = (last['adj'] / base['adj'] - 1) * 100
        ann = ((last['adj'] / base['adj']) ** (1 / years) - 1) * 100
        print(f'  近{years:>2}年: {base["trade_date"]} {base["close"]:.2f} -> '
              f'{last["trade_date"]} {last["close"]:.2f} | 累计={ret:+.1f}% 年化={ann:+.1f}%')
        out[f'ret_{years}y'] = dict(base=base['trade_date'], ret=float(ret), ann=float(ann))
print(f'  最新复权价基准 (2026-10-30): close={last["close"]:.2f} adj={last["adj"]:.2f}')

print('\n=== 3) 分红历史（按会计年度聚合，实施口径）===')
rate_limit_wait()
dv = pro.dividend(ts_code=TS,
                  fields='ts_code,end_date,ann_date,div_proc,stk_div,cash_div_tax,base_share,div_paydate')
dv = dv[dv['div_proc'] == '实施'].copy()
dv['cash_div_tax'] = pd.to_numeric(dv['cash_div_tax'], errors='coerce')
dv['base_share'] = pd.to_numeric(dv['base_share'], errors='coerce')
dv = dv.dropna(subset=['cash_div_tax'])
dv['total'] = dv['cash_div_tax'] * dv['base_share'] / 1e4   # 万元
agg = dv.groupby('end_date').agg(每股合计=('cash_div_tax', 'sum'),
                                 总额万=('total', 'sum'),
                                 股本万=('base_share', 'last')).reset_index()
agg['年度'] = agg['end_date'].astype(str).str[:4]
print(agg[['年度', 'end_date', '每股合计', '总额万', '股本万']].to_string(index=False))

print('\n=== 4) 同业估值快照（2026-10-30 附近）===')
peers = {'000999.SZ': '华润三九', '600422.SH': '昆药集团', '600535.SH': '天士力',
         '600085.SH': '同仁堂', '600436.SH': '片仔癀', '000538.SZ': '云南白药',
         '600332.SH': '白云山', '600750.SH': '华润江中', '000423.SZ': '东阿阿胶',
         '002737.SZ': '葵花药业', '600129.SH': '太极集团', '600572.SH': '康恩贝'}
rows = []
for code, name in peers.items():
    rate_limit_wait()
    try:
        db = pro.daily_basic(ts_code=code, start_date='20261020', end_date='20261031',
                             fields='trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv')
        if db is None or db.empty:
            continue
        r = db.sort_values('trade_date').iloc[-1]
        rows.append(dict(code=code, name=name, close=r['close'], pe=r['pe_ttm'],
                         pb=r['pb'], ps=r['ps_ttm'], dv=r['dv_ttm'],
                         mv亿=float(r['total_mv']) / 1e4, date=r['trade_date']))
    except Exception as e:
        print(f'  warn {code}: {e}')
pe = pd.DataFrame(rows)
print(pe.to_string(index=False))
out['peers'] = pe.to_dict('records')

(PROJ / 'cache' / f'{TS}_huarun_supp.json').write_text(
    json.dumps(out, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
print('\n saved supp')
