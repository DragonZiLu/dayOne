#!/usr/bin/env python3
"""华润三九(000999.SZ) 深度调研数据采集：年报/季报/分红/历史估值分位/同行对比/FCF-EV。

输出: cache/000999.SZ_huarun.json + 控制台关键表
"""
import sys
import json
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro, get_stock_basic_info, rate_limit_wait  # noqa: E402

PROJ = Path(__file__).parent
TS = '000999.SZ'
YEARS = [2020, 2021, 2022, 2023, 2024, 2025]
QUARTERS = ['20260331', '20260630', '20260930', '20250331', '20250630', '20250930']

INC_F = ('ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,'
         'net_profit,n_income_attr_p,minority_gain,sell_exp,admin_exp,fin_exp,rd_exp,'
         'invest_income,assets_impair_loss,credit_impair_loss,income_tax')
CF_F = ('ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta,c_fr_sale_sg,'
        'n_cashflow_inv_act,n_cashflow_fin_act,depr_fa_coga_dpba,amort_intang_assets')
BAL_F = ('ts_code,ann_date,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,'
         'total_hldr_eqy_exc_min_int,money_cap,accounts_receiv,notes_receiv,inventories,'
         'goodwill,intang_assets,fix_assets,st_borr,lt_borr,bond_payable,non_cur_liab_due_1y,'
         'lease_liab,accounts_payable,notes_payable,total_cur_assets,total_cur_liab,'
         'contract_liab,adv_receipts')
FINA_F = ('ts_code,ann_date,end_date,roe,roe_dt,roa,eps,bps,netprofit_yoy,or_yoy,'
          'netprofit_margin,grossprofit_margin,debt_to_assets,current_ratio,quick_ratio,'
          'ocf_to_revenue,ocf_to_or,dividend,profit_dedt')


def period_row(df, end_date):
    if df is None or df.empty:
        return None
    d = df.copy()
    d['ed'] = d['end_date'].astype(str).str[:8]
    rows = d[d['ed'] == end_date]
    if rows.empty:
        return None
    rows = rows.sort_values('ann_date', ascending=False)
    return {k: (v.item() if hasattr(v, 'item') else v) for k, v in rows.iloc[0].items()}


def fetch(pro, table, ts_code, end_date, fields):
    rate_limit_wait()
    try:
        df = pro.query(table, ts_code=ts_code, period=end_date, fields=fields)
        return period_row(df, end_date)
    except Exception as e:
        print(f'  warn {table} {end_date}: {e}')
        return None


def main():
    pro = init_pro()
    out = {'ts_code': TS, 'basic': {}, 'annual': {}, 'quarterly': {}, 'fina': {},
           'dividend': [], 'year_end_mv': {}, 'monthly_val': [], 'peers': {}}

    print('\n1) 基本信息')
    b = get_stock_basic_info(pro, TS)
    out['basic'] = {k: (v.item() if hasattr(v, 'item') else v) for k, v in (b or {}).items()}
    print('  ', {k: out['basic'].get(k) for k in
                 ('name', 'industry', 'list_date', 'pe_ttm', 'pb', 'dv_ttm', 'total_mv', 'circ_mv')})

    print('\n2) 年报 (2020-2025)')
    for y in YEARS:
        per = f'{y}1231'
        out['annual'][per] = {
            'income': fetch(pro, 'income', TS, per, INC_F),
            'cashflow': fetch(pro, 'cashflow', TS, per, CF_F),
            'balance': fetch(pro, 'balancesheet', TS, per, BAL_F),
        }
        inc = out['annual'][per]['income'] or {}
        print(f"  {y}: 营收={(inc.get('revenue') or 0)/1e8:.2f}亿 "
              f"归母={(inc.get('n_income_attr_p') or 0)/1e8:.2f}亿")

    print('\n3) 季报')
    for per in QUARTERS:
        out['quarterly'][per] = {
            'income': fetch(pro, 'income', TS, per, INC_F),
            'cashflow': fetch(pro, 'cashflow', TS, per, CF_F),
            'balance': fetch(pro, 'balancesheet', TS, per, BAL_F),
        }
        inc = out['quarterly'][per]['income'] or {}
        print(f"  {per}: 营收累计={(inc.get('revenue') or 0)/1e8:.2f}亿 "
              f"归母累计={(inc.get('n_income_attr_p') or 0)/1e8:.2f}亿")

    print('\n4) 财务指标 fina_indicator')
    for y in YEARS + ['2026Q3']:
        per = '20260930' if y == '2026Q3' else f'{y}1231'
        rate_limit_wait()
        try:
            df = pro.fina_indicator(ts_code=TS, period=per, fields=FINA_F)
            if df is not None and not df.empty:
                row = df.sort_values('ann_date', ascending=False).iloc[0]
                out['fina'][per] = {k: (v.item() if hasattr(v, 'item') else v) for k, v in row.items()}
                print(f"  {per}: ROE={out['fina'][per].get('roe')} "
                      f"毛利率={out['fina'][per].get('grossprofit_margin')} "
                      f"负债率={out['fina'][per].get('debt_to_assets')}")
        except Exception as e:
            print(f'  warn fina {per}: {e}')

    print('\n5) 分红历史')
    rate_limit_wait()
    try:
        dv = pro.dividend(ts_code=TS,
                          fields='ts_code,end_date,ann_date,div_proc,stk_div,cash_div,cash_div_tax,'
                                 'base_share,div_paydate')
        if dv is not None and not dv.empty:
            dv = dv.sort_values('end_date')
            out['dividend'] = dv.to_dict('records')
            print(dv[['end_date', 'div_proc', 'cash_div_tax', 'base_share']].to_string(index=False))
    except Exception as e:
        print(f'  warn dividend: {e}')

    print('\n6) 历史年末市值 (daily_basic)')
    for y in YEARS + [2026]:
        rate_limit_wait()
        try:
            db = pro.daily_basic(ts_code=TS, start_date=f'{y}1215', end_date=f'{y}1231',
                                 fields='trade_date,total_mv,circ_mv,pe_ttm,pb,dv_ttm,close')
            if db is not None and not db.empty:
                r = db.sort_values('trade_date').iloc[-1]
                out['year_end_mv'][str(y)] = {k: (v.item() if hasattr(v, 'item') else v) for k, v in r.items()}
                print(f"  {y}: 市值={r['total_mv']/1e4:.1f}亿 PE={r['pe_ttm']}")
        except Exception as e:
            print(f'  warn db {y}: {e}')

    print('\n7) 近5年月度估值序列 (分位计算)')
    rate_limit_wait()
    try:
        mb = pro.daily_basic(ts_code=TS, start_date='20200101', end_date='20261031',
                             fields='trade_date,close,pe_ttm,pb,dv_ttm,total_mv,ps_ttm')
        if mb is not None and not mb.empty:
            mb = mb.sort_values('trade_date')
            mb['ym'] = mb['trade_date'].astype(str).str[:6]
            mo = mb.groupby('ym').last().reset_index()
            out['monthly_val'] = mo.to_dict('records')
            print(f"  月度样本 {len(mo)} 条，最新 {mo.iloc[-1]['trade_date']} "
                  f"PE={mo.iloc[-1]['pe_ttm']} PB={mo.iloc[-1]['pb']} 股息率={mo.iloc[-1]['dv_ttm']}")
    except Exception as e:
        print(f'  warn monthly: {e}')

    print('\n8) 同行对比')
    peers = ['600422.SH', '600085.SH', '600436.SH', '000538.SZ', '600129.SH',
             '600750.SH', '002737.SZ', '600332.SH', '000423.SZ']
    for p in peers:
        rate_limit_wait()
        pb_ = get_stock_basic_info(pro, p)
        if pb_:
            pb_ = {k: (v.item() if hasattr(v, 'item') else v) for k, v in pb_.items()}
            out['peers'][p] = pb_
            print(f"  {p} {pb_.get('name')}: PE={pb_.get('pe_ttm')} PB={pb_.get('pb')} "
                  f"股息率={pb_.get('dv_ttm')} 市值={(pb_.get('total_mv') or 0)/1e4:.0f}亿")

    (PROJ / 'cache').mkdir(parents=True, exist_ok=True)
    fp = PROJ / 'cache' / f'{TS}_huarun.json'
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    print(f'\n saved: {fp}')


if __name__ == '__main__':
    main()
