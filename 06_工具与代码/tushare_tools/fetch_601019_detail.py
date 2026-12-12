#!/usr/bin/env python3
"""山东出版 601019.SH：资产负债明细 + 利润拆解(2023高利润之谜) + 2026Q3同比 + 估值分位 + 主营构成 + 股东"""
import sys, json, statistics
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro, rate_limit_wait

pro = init_pro()
TS = '601019.SH'
CACHE = Path('/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache')
out = {}


def yi(v):
    try:
        return round(float(v) / 1e8, 2)
    except (TypeError, ValueError):
        return None


def clean(df):
    df = df.sort_values('ann_date', ascending=False)
    r = df.iloc[0].to_dict()
    return {k: (yi(v) if isinstance(v, (int, float)) and abs(v) > 1e5 else v) for k, v in r.items()}


# 1. 资产负债表全字段
print('=== 1. balancesheet detail ===')
bal = {}
for p in ['20230930', '20231231', '20241231', '20251231', '20260930', '20250930']:
    rate_limit_wait()
    df = pro.balancesheet(ts_code=TS, period=p)
    if df is not None and not df.empty:
        bal[p] = clean(df)
        print(f"\n--- {p} ---")
        for k in ['total_assets', 'total_liab', 'total_hldr_eqy_inc_min_int', 'total_hldr_eqy_exc_min_int',
                  'money_cap', 'trad_asset', 'notes_receiv', 'accounts_receiv', 'oth_receiv', 'inventories',
                  'total_cur_assets', 'lt_eqt_invest', 'fix_assets', 'cip', 'intan_assets', 'goodwill',
                  'total_nca', 'st_borr', 'lt_borr', 'bond_payable', 'lease_liab', 'accounts_payable',
                  'adv_receipts', 'contract_liab', 'total_cur_liab', 'debt_to_assets', 'total_share']:
            if k in bal[p]:
                print(f"  {k}: {bal[p][k]}")
out['balance_detail'] = bal

# 2. 利润表明细（含所得税，解释 2023 vs 2024）
print('\n=== 2. income detail ===')
inc = {}
for p in ['20211231', '20221231', '20231231', '20241231', '20251231', '20260930', '20250930']:
    rate_limit_wait()
    df = pro.income(ts_code=TS, period=p)
    if df is not None and not df.empty:
        inc[p] = clean(df)
        print(f"\n--- {p} ---")
        for k in ['total_revenue', 'revenue', 'oper_cost', 'operate_profit', 'total_profit',
                  'n_income_attr_p', 'n_income', 'income_tax', 'invest_income', 'f_value_chg_gain',
                  'credit_impa_loss', 'assets_impair_loss', 'asset_disp_income', 'oth_income',
                  'non_oper_income', 'non_oper_exp', 'sell_exp', 'admin_exp', 'rd_exp', 'fin_exp',
                  'ebit', 'ebitda']:
            if k in inc[p]:
                print(f"  {k}: {inc[p][k]}")
out['income_detail'] = inc

# 3. 现金流
print('\n=== 3. cashflow ===')
cf = {}
for p in ['20221231', '20231231', '20241231', '20251231', '20260930', '20250930']:
    rate_limit_wait()
    df = pro.cashflow(ts_code=TS, period=p)
    if df is not None and not df.empty:
        cf[p] = clean(df)
        print(f"  {p}: OCF={cf[p].get('n_cashflow_act')} CAPEX={cf[p].get('c_pay_acq_const_fiolta')}")
out['cashflow'] = cf

# 4. 主营构成
print('\n=== 4. fina_mainbz ===')
mb = {}
try:
    df = pro.fina_mainbz(ts_code=TS, type='P', start_date='20211231', end_date='20251231')
    if df is not None and not df.empty:
        mb['by_product'] = df.to_dict('records')
        for r in df.to_dict('records')[:40]:
            print(f"  {r.get('end_date')} {r.get('bz_item')}: {yi(r.get('bz_sales'))}亿 ({r.get('curr_type')})")
    rate_limit_wait()
    df2 = pro.fina_mainbz(ts_code=TS, type='D', start_date='20211231', end_date='20251231')
    if df2 is not None and not df2.empty:
        mb['by_region'] = df2.to_dict('records')
        for r in df2.to_dict('records')[:20]:
            print(f"  [区域] {r.get('end_date')} {r.get('bz_item')}: {yi(r.get('bz_sales'))}亿")
except Exception as e:
    print(f'  ⚠️ mainbz: {e}')
out['mainbz'] = mb

# 5. 估值分位 + 年末市值
print('\n=== 5. daily_basic 5y percentile ===')
df = pro.daily_basic(ts_code=TS, start_date='20210101', end_date='20261101',
                     fields='ts_code,trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,total_share,float_share')
records = sorted(df.to_dict('records'), key=lambda r: r['trade_date'])


def pct(vals, cur):
    s = sorted(vals)
    return round(100.0 * sum(1 for v in s if v <= cur) / len(s), 2)


cur = records[-1]
pe_v = [r['pe_ttm'] for r in records if r['pe_ttm'] and r['pe_ttm'] > 0]
pb_v = [r['pb'] for r in records if r['pb'] and r['pb'] > 0]
dv_v = [r['dv_ttm'] for r in records if r['dv_ttm'] and r['dv_ttm'] > 0]
print(f"  latest {cur['trade_date']} close={cur['close']} PE={cur['pe_ttm']} PB={cur['pb']} DV={cur['dv_ttm']}% MV={cur['total_mv']/1e4:.1f}亿")
print(f"  PE分位={pct(pe_v, cur['pe_ttm'])}% PB分位={pct(pb_v, cur['pb'])}% DV分位={pct(dv_v, cur['dv_ttm'])}% (n={len(records)})")
print(f"  PE: min={min(pe_v):.2f} med={statistics.median(pe_v):.2f} mean={statistics.mean(pe_v):.2f} max={max(pe_v):.2f}")
print(f"  PB: min={min(pb_v):.2f} med={statistics.median(pb_v):.2f} mean={statistics.mean(pb_v):.2f} max={max(pb_v):.2f}")
print(f"  DV: min={min(dv_v):.2f} med={statistics.median(dv_v):.2f} max={max(dv_v):.2f}")

ye = {}
for y in [2021, 2022, 2023, 2024, 2025]:
    m = [r for r in records if r['trade_date'].startswith(str(y) + '12')]
    if m:
        ye[str(y)] = {'date': m[-1]['trade_date'], 'close': m[-1]['close'],
                      'mv_yi': round(m[-1]['total_mv'] / 1e4, 2), 'pe': m[-1]['pe_ttm'], 'pb': m[-1]['pb']}
        print(f"  {y}年末: {m[-1]['trade_date']} close={m[-1]['close']} MV={m[-1]['total_mv']/1e4:.2f}亿 PE={m[-1]['pe_ttm']} PB={m[-1]['pb']}")
out['valuation'] = {'latest': cur, 'percentile_5y': {'pe': pct(pe_v, cur['pe_ttm']), 'pb': pct(pb_v, cur['pb']),
                                                     'dv': pct(dv_v, cur['dv_ttm']), 'n': len(records)},
                    'pe_stats': {'min': min(pe_v), 'med': statistics.median(pe_v), 'max': max(pe_v)},
                    'pb_stats': {'min': min(pb_v), 'med': statistics.median(pb_v), 'max': max(pb_v)},
                    'dv_stats': {'min': min(dv_v), 'med': statistics.median(dv_v), 'max': max(dv_v)},
                    'year_end': ye}

# 6. 股东结构
print('\n=== 6. holders ===')
try:
    rate_limit_wait()
    h = pro.top10_holders(ts_code=TS, period='20260930')
    if h is None or h.empty:
        rate_limit_wait()
        h = pro.top10_holders(ts_code=TS, period='20260630')
    if h is not None and not h.empty:
        out['holders'] = h.to_dict('records')
        for r in h.to_dict('records')[:10]:
            print(f"  {r.get('holder_name')}: {r.get('hold_ratio')}%")
except Exception as e:
    print(f'  ⚠️ holders: {e}')

# 7. 分红明细
print('\n=== 7. dividend ===')
try:
    rate_limit_wait()
    d = pro.dividend(ts_code=TS, fields='ts_code,end_date,ann_date,div_proc,stk_div,cash_div,cash_div_tax,base_share,div_paydate')
    if d is not None and not d.empty:
        out['dividend'] = d.to_dict('records')
        for r in d.sort_values('end_date', ascending=False).to_dict('records')[:15]:
            print(f"  {r['end_date']} {r['div_proc']}: cash_div={r['cash_div']} 基准股本={yi(r.get('base_share'))}亿")
except Exception as e:
    print(f'  ⚠️ dividend: {e}')

with open(CACHE / '601019_SH_detail.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2, default=str)
print(f"\n💾 saved {CACHE / '601019_SH_detail.json'}")
