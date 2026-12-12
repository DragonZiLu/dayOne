#!/usr/bin/env python3
"""双汇发展(000895.SZ) 2026Q3 数据刷新：估值分位 + 三季报明细 + 单季拆分 + 分红 + 同行。"""
import sys, json
from pathlib import Path
from datetime import datetime, timedelta
import pandas as pd

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro, get_stock_basic_info, rate_limit_wait

TS = '000895.SZ'
OUT = _PROJ / 'cache' / '000895_valuation_supplement_202610.json'

INC = 'ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,net_profit,n_income_attr_p,sell_exp,admin_exp,fin_exp,rd_exp'
CF = 'ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta'
BAL = ('ts_code,ann_date,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,total_hldr_eqy_exc_min_int,'
       'money_cap,short_loan,lt_borr,bond_payable,non_cur_liab_due_1y,lease_liab,accounts_receiv,inventories,'
       'total_cur_assets,total_cur_liab,notes_payable,acct_payable')

PERIODS = ['20260930', '20260630', '20260331', '20251231', '20250930', '20250630', '20250331', '20241231']


def pick(pro, api, fields, ts_code=TS):
    df = api(ts_code=ts_code, start_date='20240101', end_date='20261231', fields=fields)
    if df is None or df.empty:
        return {}
    df['ed'] = df['end_date'].astype(str).str.replace('-', '', regex=False).str[:8]
    out = {}
    for p in PERIODS:
        rows = df[df['ed'] == p].sort_values('ann_date', ascending=False)
        if not rows.empty:
            out[p] = {k: (v.item() if hasattr(v, 'item') else v) for k, v in rows.iloc[0].items()}
    return out


def main():
    pro = init_pro()
    data = {'ts_code': TS, 'generated_at': datetime.now().isoformat(timespec='seconds')}

    print('\n1) 估值历史(2021-2026)')
    db = pro.daily_basic(ts_code=TS, start_date='20210101', end_date='20261231',
                         fields='ts_code,trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,circ_mv,turnover_rate')
    db = db.sort_values('trade_date')
    data['daily_basic'] = db.to_dict('records')
    latest = db.iloc[-1].to_dict()
    data['latest'] = {k: (v.item() if hasattr(v, 'item') else v) for k, v in latest.items()}
    print('  最新交易日:', latest['trade_date'], '收盘', latest['close'], 'PE', latest['pe_ttm'],
          'PB', latest['pb'], '股息率', latest['dv_ttm'], '总市值(万)', latest['total_mv'])

    stats = {}
    for col in ['pe_ttm', 'pb', 'dv_ttm', 'ps_ttm']:
        s = db[col].dropna()
        cur = float(latest[col])
        stats[col] = {'current': cur, 'min': float(s.min()), 'max': float(s.max()),
                      'median': float(s.median()), 'mean': float(round(s.mean(), 4)),
                      'percentile': float(round((s < cur).sum() / len(s) * 100, 2)),
                      'percentile_excl_zero': None, 'sample_size': int(len(s))}
        if col == 'dv_ttm':
            s2 = s[s > 0]
            stats[col]['percentile_excl_zero'] = float(round((s2 < cur).sum() / len(s2) * 100, 2))
    data['percentile_stats'] = stats
    print('  分位:', {k: v['percentile'] for k, v in stats.items()})

    print('\n2) 利润表/现金流量表/资产负债表 明细')
    data['income'] = pick(pro, pro.income, INC)
    rate_limit_wait()
    data['cashflow'] = pick(pro, pro.cashflow, CF)
    rate_limit_wait()
    data['balance'] = pick(pro, pro.balancesheet, BAL)

    print('\n3) 年报口径 income/cashflow (2016-2025)')
    inc_a = pro.income(ts_code=TS, start_date='20150101', end_date='20261231', fields=INC)
    cf_a = pro.cashflow(ts_code=TS, start_date='20150101', end_date='20261231', fields=CF)
    bal_a = pro.balancesheet(ts_code=TS, start_date='20150101', end_date='20261231', fields=BAL)
    for name, df in [('income', inc_a), ('cashflow', cf_a), ('balance', bal_a)]:
        df['ed'] = df['end_date'].astype(str).str.replace('-', '', regex=False).str[:8]
        df = df.drop_duplicates(subset=['ed'], keep='first').set_index('ed')
        data[f'{name}_all'] = {str(k): {kk: (v.item() if hasattr(v, 'item') else v) for kk, v in r.items()}
                               for k, r in df.iterrows()}

    print('\n4) 分红历史')
    rate_limit_wait()
    div = pro.dividend(ts_code=TS, fields='ts_code,end_date,ann_date,div_proc,stk_div,cash_div,cash_div_tax,base_share,div_paydate')
    data['dividend'] = div.to_dict('records') if div is not None else None
    print('  分红记录:', 0 if div is None else len(div))

    print('\n5) 同行对比')
    peers = ['002726.SZ', '002515.SZ', '002299.SZ', '002714.SZ', '300498.SZ', '603043.SH']
    pd_out = {}
    for c in peers:
        rate_limit_wait()
        b = get_stock_basic_info(pro, c)
        if b:
            pd_out[c] = {k: (v.item() if hasattr(v, 'item') else v) for k, v in b.items()}
            print('  ', c, b.get('name'), 'PE', b.get('pe_ttm'), 'PB', b.get('pb'), '股息率', b.get('dv_ttm'),
                  '市值(万)', b.get('total_mv'))
    data['peers'] = pd_out

    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1, default=str)
    print(f'\n💾 {OUT}')


if __name__ == '__main__':
    main()
