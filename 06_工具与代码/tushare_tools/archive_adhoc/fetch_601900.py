#!/usr/bin/env python3
"""南方传媒 601900.SH：分红明细 + 5年估值分位 + 同行财务对比"""
import sys, json
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro, rate_limit_wait

pro = init_pro()
TS = '601900.SH'
CACHE = Path('/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache')

out = {}

# 1. 分红明细（现金分红）
print('=== 1. dividend ===')
try:
    df = pro.dividend(ts_code=TS,
                      fields='ts_code,end_date,ann_date,div_proc,stk_div,stk_bo_rate,stk_co_rate,cash_div,cash_div_tax,ex_date,pay_date,net_profit,plan_notice_date')
    df = df.sort_values('end_date')
    recs = df.to_dict('records')
    out['dividend'] = recs
    for r in recs:
        print(f"  {r['end_date']} {r['div_proc']:>6} 现金(税前)={r['cash_div_tax']} 现金(税后)={r['cash_div']} 送转={r['stk_div']} 除权日={r['ex_date']}")
except Exception as e:
    print('  ⚠️', e)

# 2. 5年估值分位
print('\n=== 2. daily_basic 5y percentile ===')
rate_limit_wait()
db = pro.daily_basic(ts_code=TS, start_date='20211027', end_date='20261027',
                     fields='ts_code,trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv')
db = db.sort_values('trade_date')
recs = db.to_dict('records')
out['daily_basic'] = recs[-5:]

def pct(vals, cur):
    s = sorted(v for v in vals if v and v > 0)
    if not s or not cur:
        return None
    return round(100.0 * sum(1 for v in s if v <= cur) / len(s), 1)

last = recs[-1]
pe_vals = [r['pe_ttm'] for r in recs]
pb_vals = [r['pb'] for r in recs]
dv_vals = [r['dv_ttm'] for r in recs]
pe_med = sorted(v for v in pe_vals if v and v > 0)[len([v for v in pe_vals if v and v > 0]) // 2]
pb_med = sorted(v for v in pb_vals if v and v > 0)[len([v for v in pb_vals if v and v > 0]) // 2]
print(f"  latest {last['trade_date']}: close={last['close']} PE={last['pe_ttm']} PB={last['pb']} DV={last['dv_ttm']}% MV={last['total_mv']/1e4:.0f}亿")
print(f"  PE 分位={pct(pe_vals, last['pe_ttm'])}%  5年中位={pe_med}")
print(f"  PB 分位={pct(pb_vals, last['pb'])}%  5年中位={pb_med}")
print(f"  DV 分位={pct(dv_vals, last['dv_ttm'])}%")
# 极值
print(f"  PE 区间: {min(v for v in pe_vals if v and v>0):.2f} ~ {max(v for v in pe_vals if v and v>0):.2f}")
print(f"  PB 区间: {min(v for v in pb_vals if v and v>0):.2f} ~ {max(v for v in pb_vals if v and v>0):.2f}")
print(f"  DV 区间: {min(v for v in dv_vals if v):.2f}% ~ {max(v for v in dv_vals if v):.2f}%")
out['percentile'] = {
    'latest': last,
    'pe_pct': pct(pe_vals, last['pe_ttm']), 'pe_med': pe_med,
    'pb_pct': pct(pb_vals, last['pb']), 'pb_med': pb_med,
    'dv_pct': pct(dv_vals, last['dv_ttm']),
    'pe_min': min(v for v in pe_vals if v and v > 0), 'pe_max': max(v for v in pe_vals if v and v > 0),
    'pb_min': min(v for v in pb_vals if v and v > 0), 'pb_max': max(v for v in pb_vals if v and v > 0),
    'dv_min': min(v for v in dv_vals if v), 'dv_max': max(v for v in dv_vals if v),
}

# 3. 同行财务对比（2025年报 + fina_indicator）
print('\n=== 3. peers 2025 ===')
peers = ['601900.SH', '601019.SH', '601928.SH', '601098.SH', '600373.SH',
         '601801.SH', '601811.SH', '000719.SZ', '600757.SH']
INC = 'ts_code,end_date,revenue,operate_profit,n_income_attr_p,total_revenue'
CF = 'ts_code,end_date,n_cashflow_act,c_pay_acq_const_fiolta'
BAL = 'ts_code,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,money_cap,debt_to_assets'
FIN = 'ts_code,end_date,roe,roe_dt,roa,eps,bps,netprofit_margin,grossprofit_margin,debt_to_assets,current_ratio'
res = {}
for p in peers:
    rate_limit_wait()
    try:
        inc = pro.income(ts_code=p, period='20251231', fields=INC)
        rate_limit_wait()
        cf = pro.cashflow(ts_code=p, period='20251231', fields=CF)
        rate_limit_wait()
        bal = pro.balancesheet(ts_code=p, period='20251231', fields=BAL)
        rate_limit_wait()
        fi = pro.fina_indicator(ts_code=p, period='20251231', fields=FIN)
        rate_limit_wait()
        dbp = pro.daily_basic(ts_code=p, trade_date='20261027',
                              fields='ts_code,close,pe_ttm,pb,dv_ttm,total_mv')
        if dbp is None or dbp.empty:
            dbp = pro.daily_basic(ts_code=p, trade_date='20261023',
                                  fields='ts_code,close,pe_ttm,pb,dv_ttm,total_mv')
        g = lambda df, c: (df.iloc[0][c] if df is not None and not df.empty and c in df.columns else None)
        e8 = lambda v: round(v / 1e8, 2) if isinstance(v, (int, float)) else None
        row = {
            'rev': e8(g(inc, 'revenue')), 'op': e8(g(inc, 'operate_profit')), 'ni': e8(g(inc, 'n_income_attr_p')),
            'ocf': e8(g(cf, 'n_cashflow_act')), 'capex': e8(g(cf, 'c_pay_acq_const_fiolta')),
            'ta': e8(g(bal, 'total_assets')), 'tl': e8(g(bal, 'total_liab')),
            'eq': e8(g(bal, 'total_hldr_eqy_inc_min_int')), 'cash': e8(g(bal, 'money_cap')),
            'da': g(bal, 'debt_to_assets'),
            'roe': g(fi, 'roe'), 'roe_dt': g(fi, 'roe_dt'), 'roa': g(fi, 'roa'), 'eps': g(fi, 'eps'),
            'bps': g(fi, 'bps'), 'npm': g(fi, 'netprofit_margin'), 'gpm': g(fi, 'grossprofit_margin'),
            'close': g(dbp, 'close'), 'pe': g(dbp, 'pe_ttm'), 'pb': g(dbp, 'pb'),
            'dv': g(dbp, 'dv_ttm'), 'mv': round(g(dbp, 'total_mv') / 1e4, 0) if g(dbp, 'total_mv') else None,
        }
        res[p] = row
        print(f"  {p}: 营收{row['rev']} 归母{row['ni']} ROE{row['roe']} 毛利率{row['gpm']} 负债率{row['da']} "
              f"PE{row['pe']} PB{row['pb']} DV{row['dv']}% MV{row['mv']}亿 OCF{row['ocf']} capex{row['capex']}")
    except Exception as e:
        print(f"  ⚠️ {p}: {e}")
out['peers2025'] = res

with open(CACHE / '601900_SH_extra.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2, default=str)
print(f"\n💾 saved {CACHE / '601900_SH_extra.json'}")
