#!/usr/bin/env python3
"""
太阳纸业(002078.SZ) 2026-11-20 数据刷新：
1) 最新 daily_basic 估值快照 + 近期日线
2) PE/PB 近5年历史分位（截至最新交易日）
3) 同行最新估值快照
4) 分红逐笔（检查是否有新增/年度分红实施）
5) 业绩预告/快报（2026 全年）
6) TTM 现金流/净负债重算
输出: cache/002078.SZ_update_20261120.json
"""
import sys, json
from pathlib import Path
import pandas as pd

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro, rate_limit_wait

PRO = init_pro()

END = '20261120'
START = '20261101'

def latest_trade_date(pro, ts_code):
    df = pro.daily_basic(ts_code=ts_code, start_date='20261001', end_date=END,
                         fields='trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,circ_mv,turnover_rate')
    if df is None or df.empty:
        return None, None
    df = df.sort_values('trade_date')
    return df, df.iloc[-1]

out = {}

print("\n=== 1. 近期日线与估值 ===")
db, last = latest_trade_date(PRO, '002078.SZ')
out['recent_daily_basic'] = db.to_dict('records')
print(db.tail(12).to_string(index=False))
out['latest'] = {k: (float(v) if (k != 'trade_date' and v is not None) else v) for k, v in last.items()}

print("\n=== 2. PE/PB 5年历史分位 ===")
hist = PRO.daily_basic(ts_code='002078.SZ', start_date='20210101', end_date=END,
                       fields='trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv')
hist = hist.sort_values('trade_date')
def pct(s, v):
    s = s.dropna()
    return float((s < v).mean() * 100), float(s.mean()), float(s.median()), float(s.min()), float(s.max())
pe = pct(hist['pe_ttm'], float(last['pe_ttm']))
pb = pct(hist['pb'], float(last['pb']))
out['percentile'] = {
    'n_days': int(len(hist)),
    'pe': dict(zip(['pct', 'mean', 'median', 'min', 'max'], pe)),
    'pb': dict(zip(['pct', 'mean', 'median', 'min', 'max'], pb)),
}
print(f"样本 {len(hist)} 日；PE {last['pe_ttm']:.2f} 分位 {pe[0]:.1f}% (均{pe[1]:.2f}/中{pe[2]:.2f}/区间{pe[3]:.2f}-{pe[4]:.2f})")
print(f"PB {last['pb']:.2f} 分位 {pb[0]:.1f}% (均{pb[1]:.2f}/中{pb[2]:.2f}/区间{pb[3]:.2f}-{pb[4]:.2f})")

# 52周区间
y1 = PRO.daily(ts_code='002078.SZ', start_date='20251120', end_date=END, fields='trade_date,close,high,low')
out['high_52w'] = float(y1['high'].max()); out['low_52w'] = float(y1['low'].min())
print(f"52周 最高 {out['high_52w']:.2f} 最低 {out['low_52w']:.2f}；最新收盘 {float(last['close']):.2f}")
# YTD
ytd = PRO.daily(ts_code='002078.SZ', start_date='20251201', end_date='20251231', fields='trade_date,close')
base = float(ytd.sort_values('trade_date').iloc[-1]['close']) if ytd is not None and not ytd.empty else None
out['close_2025_last'] = base
if base:
    print(f"2025年末收盘 {base:.2f} → YTD {100*(float(last['close'])/base-1):+.2f}%")

print("\n=== 3. 同行最新快照 ===")
peers = ['002078.SZ', '603733.SH', '002511.SZ', '600567.SH', '600963.SH',
         '605007.SH', '000488.SZ', '600966.SH']
rows = []
for c in peers:
    rate_limit_wait()
    d = PRO.daily_basic(ts_code=c, start_date='20261101', end_date=END,
                        fields='ts_code,trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv')
    if d is None or d.empty:
        continue
    d = d.sort_values('trade_date')
    r = d.iloc[-1].to_dict()
    b = PRO.stock_basic(ts_code=c, fields='ts_code,name')
    r['name'] = b.iloc[0]['name'] if b is not None and not b.empty else c
    rows.append(r)
out['peers'] = [{k: (float(v) if (k not in ('ts_code','trade_date','name') and v is not None) else v) for k, v in r.items()} for r in rows]
print(pd.DataFrame(rows)[['ts_code', 'name', 'trade_date', 'close', 'pe_ttm', 'pb', 'ps_ttm', 'dv_ttm', 'total_mv']].to_string(index=False))

print("\n=== 4. 分红最新记录 ===")
div = PRO.dividend(ts_code='002078.SZ', fields='ts_code,end_date,ann_date,div_proc,stk_div,cash_div,cash_div_tax,base_share,div_paydate')
div = div.sort_values(['end_date', 'ann_date'])
out['dividend'] = div.to_dict('records')
print(div.tail(10).to_string(index=False))

print("\n=== 5. 业绩预告/快报 ===")
for api, nm in [(PRO.forecast, 'forecast'), (PRO.express, 'express')]:
    try:
        f = api(ts_code='002078.SZ', start_date='20260101', end_date=END)
        out[nm] = f.to_dict('records') if f is not None and not f.empty else []
        print(f"{nm}: {len(out[nm])} 条")
        if out[nm]:
            print(pd.DataFrame(out[nm]).to_string(index=False))
    except Exception as e:
        print(f"{nm} 失败: {e}")
        out[nm] = []

print("\n=== 6. 最新报表关键项（2026Q3）===")
inc = PRO.income(ts_code='002078.SZ', period='20260930',
                 fields='ts_code,end_date,ann_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,n_income_attr_p,sell_exp,admin_exp,fin_exp')
cf = PRO.cashflow(ts_code='002078.SZ', period='20260930',
                  fields='ts_code,end_date,ann_date,n_cashflow_act,c_pay_acq_const_fiolta,depr_fa_coga_dpba,amort_intang_assets,lt_amort_deferred_exp')
bs = PRO.balancesheet(ts_code='002078.SZ', period='20260930',
                      fields='ts_code,end_date,ann_date,total_assets,total_liab,total_hldr_eqy_exc_min_int,money_cap,st_borr,lt_borr,bond_payable,st_fin_payable,notes_payable,accounts_payable')
for nm, df in [('income_q3', inc), ('cashflow_q3', cf), ('balance_q3', bs)]:
    if df is not None and not df.empty:
        rec = df.sort_values('ann_date').iloc[-1].to_dict()
        out[nm] = {k: (float(v) if (k not in ('ann_date','end_date','ts_code') and v is not None) else v) for k, v in rec.items()}
        print(nm, out[nm])

out['refresh_date'] = END
f = _PROJ / 'cache' / '002078.SZ_update_20261120.json'
with open(f, 'w', encoding='utf-8') as fh:
    json.dump(out, fh, ensure_ascii=False, indent=2, default=str)
print(f"\n💾 已保存 {f}")
