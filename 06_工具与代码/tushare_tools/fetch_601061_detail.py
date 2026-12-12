#!/usr/bin/env python3
"""中信金属 601061.SH —— 估值分位 + 利润表细项(投资收益) + 分红 + 有息负债 + 同行对比"""
import sys, json, statistics
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro, rate_limit_wait, get_stock_basic_info

pro = init_pro()
TS = '601061.SH'
OUT = Path('/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache/601061_SH_detail.json')
result = {}

# 1. 日频估值序列（上市以来 2023-04-10 ~ 今）
print('=== 1. daily_basic (上市以来) ===')
df = pro.daily_basic(ts_code=TS, start_date='20230410', end_date='20261101',
    fields='ts_code,trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,circ_mv,turnover_ratio')
records = sorted(df.to_dict('records'), key=lambda r: r['trade_date'])
print(f'  rows={len(records)}  first={records[0]["trade_date"]}  last={records[-1]["trade_date"]}')

def pct(vals, cur):
    s = sorted(vals); n = len(s)
    return round(100.0 * sum(1 for v in s if v <= cur) / n, 2)

last = records[-1]
pe_vals = [r['pe_ttm'] for r in records if r['pe_ttm'] and r['pe_ttm'] > 0]
pb_vals = [r['pb'] for r in records if r['pb'] and r['pb'] > 0]
dv_vals = [r['dv_ttm'] for r in records if r['dv_ttm'] and r['dv_ttm'] > 0]
ps_vals = [r['ps_ttm'] for r in records if r['ps_ttm'] and r['ps_ttm'] > 0]

result['latest'] = {
    'trade_date': last['trade_date'], 'close': last['close'],
    'pe_ttm': last['pe_ttm'], 'pb': last['pb'], 'ps_ttm': last['ps_ttm'],
    'dv_ttm': last['dv_ttm'], 'total_mv_yi': round(last['total_mv']/1e4, 2),
    'circ_mv_yi': round(last['circ_mv']/1e4, 2),
}
print(f"  latest {last['trade_date']} close={last['close']} PE={last['pe_ttm']:.2f} PB={last['pb']:.2f} DV={last['dv_ttm']:.2f}% MV={last['total_mv']/1e4:.0f}亿")
print(f"  PE pct={pct(pe_vals,last['pe_ttm'])}%  PB pct={pct(pb_vals,last['pb'])}%  DV pct={pct(dv_vals,last['dv_ttm'])}%  PS pct={pct(ps_vals,last['ps_ttm'])}%")
result['percentile'] = {'pe': pct(pe_vals, last['pe_ttm']), 'pb': pct(pb_vals, last['pb']),
                        'dv': pct(dv_vals, last['dv_ttm']), 'ps': pct(ps_vals, last['ps_ttm']), 'n': len(records)}
result['stats'] = {
    'pe': {'min': round(min(pe_vals),2), 'med': round(statistics.median(pe_vals),2), 'max': round(max(pe_vals),2), 'mean': round(statistics.mean(pe_vals),2)},
    'pb': {'min': round(min(pb_vals),2), 'med': round(statistics.median(pb_vals),2), 'max': round(max(pb_vals),2), 'mean': round(statistics.mean(pb_vals),2)},
    'dv': {'min': round(min(dv_vals),2), 'med': round(statistics.median(dv_vals),2), 'max': round(max(dv_vals),2)},
}
print(f"  PE range {min(pe_vals):.1f}-{max(pe_vals):.1f} med {statistics.median(pe_vals):.1f}")
print(f"  PB range {min(pb_vals):.2f}-{max(pb_vals):.2f} med {statistics.median(pb_vals):.2f}")
print(f"  DV range {min(dv_vals):.2f}-{max(dv_vals):.2f} med {statistics.median(dv_vals):.2f}")

# 年内高低点 / 52周
closes = [(r['trade_date'], r['close']) for r in records]
hi = max(closes, key=lambda x: x[1]); lo = min(closes, key=lambda x: x[1])
print(f"  上市以来最高 {hi[1]} ({hi[0]})  最低 {lo[1]} ({lo[0]})  当前 {last['close']}")
result['price_range'] = {'hi': hi, 'lo': lo}

# 2. 利润表细项：投资收益/公允价值变动/其他收益/营业利润
print('\n=== 2. income 细项 (投资收益等) ===')
F = 'ts_code,end_date,ann_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,n_income_attr_p,invest_income,fv_value_chg_gain,other_busi_income,assets_impair_loss,credit_impair_loss,fin_exp,admin_exp,sell_exp,rd_exp'
inc = {}
for p in ['20191231','20201231','20211231','20221231','20231231','20241231','20251231',
          '20250930','20260331','20260630','20260930']:
    rate_limit_wait()
    try:
        d = pro.income(ts_code=TS, period=p, fields=F)
        if d is not None and not d.empty:
            r = d.sort_values('ann_date').iloc[-1].to_dict()
            inc[p] = {k: (None if (v is None or (isinstance(v, float) and v != v)) else (float(v) if isinstance(v,(int,float)) or hasattr(v,'item') else v)) for k, v in r.items()}
            iv = inc[p].get('invest_income') or 0
            fv = inc[p].get('fv_value_chg_gain') or 0
            op = inc[p].get('operate_profit') or 0
            ni = inc[p].get('n_income_attr_p') or 0
            print(f'  {p}: 营业利润={op/1e8:8.2f}亿  投资收益={iv/1e8:8.2f}亿  公允价值={fv/1e8:7.2f}亿  归母={ni/1e8:7.2f}亿')
    except Exception as e:
        print(f'  ⚠️ {p}: {e}')
result['income_detail'] = inc

# 3. 分红全历史
print('\n=== 3. dividend 全历史 ===')
try:
    div = pro.dividend(ts_code=TS, fields='ts_code,ann_date,end_date,div_proc,stk_div,cash_div,cash_div_tax,base_share,div_paydate')
    if div is not None and not div.empty:
        rows = [r for r in div.to_dict('records') if (r.get('div_proc') in ('实施','股东大会通过','预案'))]
        result['dividend'] = rows
        seen = {}
        for r in sorted(rows, key=lambda x: str(x.get('end_date'))):
            key = f"{r.get('end_date')}"
            cd = r.get('cash_div_tax')
            if cd and float(cd) > 0:
                seen.setdefault(key, []).append((r.get('div_proc'), float(cd)))
        for k, v in sorted(seen.items()):
            print(f'  {k}: {v}')
except Exception as e:
    print(f'  ⚠️ {e}')

# 4. 有息负债
print('\n=== 4. 有息负债 ===')
debt = {}
for y in [2022,2023,2024,2025]:
    rate_limit_wait()
    try:
        d = pro.balancesheet(ts_code=TS, period=f'{y}1231',
            fields='ts_code,end_date,short_loan,lt_borr,bond_payable,one_yr_lt_borr,lease_liab,money_cap,total_assets,total_liab,notes_payable,acct_payable,inventories,total_cur_assets,total_cur_liab,total_hldr_eqy_exc_min_int')
        if d is not None and not d.empty:
            r = {k: (None if v is None or (isinstance(v,float) and v!=v) else float(v)) for k,v in d.iloc[0].to_dict().items() if k!='ts_code'}
            debt[str(y)] = r
            idt = sum((r.get(k) or 0) for k in ['short_loan','lt_borr','bond_payable','one_yr_lt_borr','lease_liab'])
            print(f"  {y}: 有息负债={idt/1e8:.1f}亿 现金={r.get('money_cap',0)/1e8:.1f}亿 净负债={(idt-(r.get('money_cap') or 0))/1e8:.1f}亿 存货={r.get('inventories',0)/1e8:.1f}亿 应付={((r.get('acct_payable') or 0)+(r.get('notes_payable') or 0))/1e8:.1f}亿")
    except Exception as e:
        print(f'  ⚠️ {y}: {e}')
result['interest_debt'] = debt

# 5. 同行
print('\n=== 5. Peers ===')
PEERS = ['600057.SH','600755.SH','600153.SH','600704.SH','600058.SH','603993.SH','601899.SH','000060.SZ']
peers = {}
for c in PEERS:
    rate_limit_wait()
    b = get_stock_basic_info(pro, c)
    if b:
        bb = {k:(v.item() if hasattr(v,'item') else v) for k,v in b.items()}
        peers[c] = bb
        print(f"  {c} {bb.get('name')}: PE={bb.get('pe_ttm')} PB={bb.get('pb')} DV={bb.get('dv_ttm')}% MV={(bb.get('total_mv') or 0)/1e4:.0f}亿")
result['peers'] = peers

# 6. 同行业 ROE（对比用）
print('\n=== 6. Peers ROE 2025 ===')
peers_roe = {}
for c in PEERS:
    rate_limit_wait()
    try:
        d = pro.fina_indicator(ts_code=c, period='20251231', fields='ts_code,end_date,roe,roe_dt,netprofit_margin,grossprofit_margin,debt_to_assets,netprofit_yoy')
        if d is not None and not d.empty:
            r = d.iloc[0].to_dict()
            peers_roe[c] = {k:(v.item() if hasattr(v,'item') else v) for k,v in r.items()}
            print(f"  {c}: ROE={r.get('roe')} 净利率={r.get('netprofit_margin')} 负债率={r.get('debt_to_assets')}")
    except Exception as e:
        pass
result['peers_roe'] = peers_roe

with open(OUT,'w') as f:
    json.dump(result, f, ensure_ascii=False, indent=2, default=str)
print(f'\n💾 saved: {OUT}')
