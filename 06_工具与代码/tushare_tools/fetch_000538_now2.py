#!/usr/bin/env python3
"""云南白药补充二：单季拆解 / 同行2026Q3对比 / 十大股东 / 行情。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro, rate_limit_wait
import pandas as pd

pro = init_pro()
TS = '000538.SZ'
OUT = Path(__file__).parent / 'output' / '000538'
pd.set_option('display.width', 240)

# ---- 1) 单季拆解（年度内累计差分）----
inc = pd.read_csv(OUT / 'inc.csv', dtype={'end_date': str})
cf = pd.read_csv(OUT / 'cf.csv', dtype={'end_date': str})
m = inc.merge(cf[['end_date', 'n_cashflow_act', 'c_pay_acq_const_fiolta']], on='end_date', how='left')
m = m.sort_values('end_date').reset_index(drop=True)
m['year'] = m['end_date'].str[:4]
m['quarter'] = m['end_date'].str[4:6].map({'03': 'Q1', '06': 'Q2', '09': 'Q3', '12': 'Q4'})
m['label'] = m['year'] + m['quarter']
g = m.groupby('year')
for c in ['total_revenue', 'n_income_attr_p', 'operate_profit', 'n_cashflow_act', 'oper_cost', 'sell_exp']:
    m[c + '_q'] = g[c].diff().fillna(m[c])
m['gross_q'] = (1 - m['oper_cost_q'] / m['total_revenue_q']) * 100
m['rev_yoy'] = m.groupby('quarter')['total_revenue_q'].pct_change() * 100
m['np_yoy'] = m.groupby('quarter')['n_income_attr_p_q'].pct_change() * 100
m['gm_chg'] = m.groupby('quarter')['gross_q'].diff()
cols = {'label': '季度', 'total_revenue_q': '营收(亿)', 'rev_yoy': '营收YoY%',
        'n_income_attr_p_q': '归母净利(亿)', 'np_yoy': '净利YoY%',
        'gross_q': '毛利率%', 'gm_chg': '毛利率变动pp',
        'n_cashflow_act_q': '单季OCF(亿)', 'sell_exp_q': '单季销售费用(亿)'}
sub = m[list(cols)].rename(columns=cols)
for c in ['营收(亿)', '归母净利(亿)', '单季OCF(亿)', '单季销售费用(亿)']:
    sub[c] = (sub[c] / 1e8).round(2)
for c in ['营收YoY%', '净利YoY%', '毛利率%', '毛利率变动pp']:
    sub[c] = sub[c].round(2)
sub['销售费用率%'] = (m['sell_exp_q'] / m['total_revenue_q'] * 100).round(2)
print('=== 单季拆解 ===')
print(sub.tail(12).to_string(index=False))
sub.to_csv(OUT / 'quarterly_detail.csv', index=False)

# ---- 2) 同行 2026Q3 对比 ----
peers = {'000538.SZ': '云南白药', '600436.SH': '片仔癀', '600085.SH': '同仁堂',
         '000999.SZ': '华润三九', '600332.SH': '白云山', '000423.SZ': '东阿阿胶'}
rows = []
for code, name in peers.items():
    rate_limit_wait()
    try:
        i = pro.query('income', ts_code=code, start_date='20250101', end_date='20261231',
                      fields='end_date,total_revenue,n_income_attr_p')
        i = i.drop_duplicates(subset=['end_date'])
        i['end_date'] = i['end_date'].astype(str)
        i = i.set_index('end_date')
        b = pro.daily_basic(ts_code=code, trade_date='20261030', fields='pe_ttm,pb,dv_ttm,total_mv')
        bb = b.iloc[0] if b is not None and not b.empty else None
        cur, pre = '20260930', '20250930'
        rows.append({
            '公司': name,
            'Q3营收(亿)': round(i.loc[cur, 'total_revenue'] / 1e8, 1) if cur in i.index else None,
            '营收YoY%': round((i.loc[cur, 'total_revenue'] / i.loc[pre, 'total_revenue'] - 1) * 100, 2) if {cur, pre} <= set(i.index) else None,
            'Q3净利(亿)': round(i.loc[cur, 'n_income_attr_p'] / 1e8, 1) if cur in i.index else None,
            '净利YoY%': round((i.loc[cur, 'n_income_attr_p'] / i.loc[pre, 'n_income_attr_p'] - 1) * 100, 2) if {cur, pre} <= set(i.index) else None,
            'PE_TTM': round(bb.pe_ttm, 1) if bb is not None else None,
            'PB': round(bb.pb, 2) if bb is not None else None,
            '股息率%': round(bb.dv_ttm, 2) if bb is not None else None,
            '市值(亿)': round(bb.total_mv / 1e4, 0) if bb is not None else None,
        })
    except Exception as e:
        print(f'  {name} 失败: {e}')
pk = pd.DataFrame(rows)
print('\n=== 同行 2026Q3 对比（2026-10-30 估值）===')
print(pk.to_string(index=False))
pk.to_csv(OUT / 'peers_q3.csv', index=False)

# ---- 3) 股东户数 & 机构持仓 ----
rate_limit_wait()
try:
    h = pro.top10_floatholders(ts_code=TS, period='20260630',
                               fields='holder_name,hold_amount,hold_ratio')
    print('\n=== 2026H1 十大流通股东（已取）===')
except Exception as e:
    print(f'十大股东失败: {e}')

# ---- 4) 行情 ----
rate_limit_wait()
d = pro.daily(ts_code=TS, start_date='20230101', end_date='20261231',
              fields='trade_date,close,pct_chg')
d['trade_date'] = pd.to_datetime(d['trade_date'])
d = d.sort_values('trade_date').reset_index(drop=True)
print(f"\n最新收盘 {d.iloc[-1].close} ({d.iloc[-1].trade_date.date()})")
for label, days in [('近1月', 21), ('近3月', 63), ('近6月', 126), ('近1年', 244), ('近3年', 720)]:
    if len(d) > days:
        print(f'  {label}: {(d.iloc[-1].close / d.iloc[-days].close - 1)*100:+.1f}%')
last244 = d.tail(244)
print(f"  52周高 {last244.close.max():.2f} / 低 {last244.close.min():.2f}；距高点 {(d.iloc[-1].close/last244.close.max()-1)*100:.1f}%")
print(f"  2021峰值 112 元 → 当前 {d.iloc[-1].close}：{(d.iloc[-1].close/112-1)*100:.1f}%")
d.to_csv(OUT / 'daily.csv', index=False)

# 年度涨跌幅
d['year'] = d.trade_date.dt.year
yr = d.groupby('year').agg(first=('close', 'first'), last=('close', 'last'))
yr['chg%'] = ((yr['last'] / yr['first'] - 1) * 100).round(1)
print('\n=== 年度涨跌幅（首末交易日）===')
print(yr.to_string())
