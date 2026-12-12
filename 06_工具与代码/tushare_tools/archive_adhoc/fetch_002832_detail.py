#!/usr/bin/env python3
"""比音勒芬（002832.SZ）补充数据：有息负债/研发费用/历史估值分位/股东/分红明细。"""
import json
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro

PRO = init_pro()
TS = '002832.SZ'
CACHE = Path(__file__).parent / 'cache'
OUT = CACHE / f'{TS}_detail.json'


def q(api, **kw):
    time.sleep(0.35)
    try:
        df = getattr(PRO, api)(**kw)
        return df if df is not None else pd.DataFrame()
    except Exception as e:
        print(f'  !! {api} {kw.get("period", kw.get("end_date", ""))}: {e}')
        return pd.DataFrame()


def dump(df, name):
    if df is None or df.empty:
        print(f'  [{name}] 空')
        return []
    recs = df.to_dict('records')
    print(f'  [{name}] {len(recs)} 行')
    return recs


def main():
    data = {}

    # 1. 资产负债表明细（有息负债/存货/应收/商誉/在建工程）
    bal_fields = ('ts_code,ann_date,end_date,total_assets,total_liab,total_hldr_eqy_exc_min_int,'
                  'money_cap,st_borr,lt_borr,bond_payable,non_cur_liab_due_1y,lease_liab,'
                  'accounts_receiv,notes_receiv,inventories,acct_payable,notes_payable,'
                  'goodwill,fix_assets,cip,intangible_assets,cap_rese,undistr_porfit,'
                  'inventories_turnover')
    print('\n[1] 资产负债表明细')
    bal = q('balancesheet', ts_code=TS, start_date='20181231', end_date='20261231',
            fields=bal_fields)
    if not bal.empty:
        bal = bal.drop_duplicates('end_date').sort_values('end_date')
    data['balance'] = dump(bal, 'balance')

    # 2. 利润表明细（研发/减值/单季）
    inc_fields = ('ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,'
                  'n_income_attr_p,n_income,sell_exp,admin_exp,fin_exp,rd_exp,basic_eps,'
                  'assets_impair_loss,credit_impair_loss,other_income,invest_income')
    print('\n[2] 利润表明细')
    inc = q('income', ts_code=TS, start_date='20181231', end_date='20261231', fields=inc_fields)
    if not inc.empty:
        inc = inc.drop_duplicates('end_date').sort_values('end_date')
    data['income'] = dump(inc, 'income')

    # 3. 现金流明细
    cf_fields = ('ts_code,ann_date,end_date,n_cashflow_act,n_cashflow_inv_act,n_cashflow_fin_act,'
                 'c_pay_acq_const_fiolta,c_fr_sale_sg,c_paid_goods_srv,depr_fa_coga_dpba,'
                 'amort_intang_assets,c_paid_div_pro_int')
    print('\n[3] 现金流明细')
    cf = q('cashflow', ts_code=TS, start_date='20181231', end_date='20261231', fields=cf_fields)
    if not cf.empty:
        cf = cf.drop_duplicates('end_date').sort_values('end_date')
    data['cashflow'] = dump(cf, 'cashflow')

    # 4. 财务指标多期（含单季）
    print('\n[4] fina_indicator 全期')
    fi = q('fina_indicator', ts_code=TS, start_date='20181231', end_date='20261231')
    if not fi.empty:
        fi = fi.drop_duplicates('end_date').sort_values('end_date')
    data['fina'] = dump(fi, 'fina')

    # 5. 历史估值（月度）
    print('\n[5] daily_basic 历史')
    db = q('daily_basic', ts_code=TS, start_date='20161223', end_date='20261105',
           fields='trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,circ_mv,turnover_rate')
    if not db.empty:
        db = db.sort_values('trade_date')
    data['daily_basic'] = dump(db, 'daily_basic')

    # 6. 分红明细
    print('\n[6] dividend 明细')
    div = q('dividend', ts_code=TS,
            fields='end_date,ann_date,div_proc,stk_div,stk_bo_rate,stk_co_rate,cash_div,cash_div_tax,'
                   'record_date,ex_date,pay_date,div_listdate,base_share')
    data['dividend'] = dump(div, 'dividend')

    # 7. 股东
    print('\n[7] 十大股东 / 股东户数 / 质押 / 解禁')
    data['top10_holders'] = dump(q('top10_holders', ts_code=TS, period='20260930'), 'top10_holders')
    data['top10_floatholders'] = dump(q('top10_floatholders', ts_code=TS, period='20260930'), 'top10_floatholders')
    data['holder_number'] = dump(q('stk_holdernumber', ts_code=TS), 'holder_number')
    data['pledge'] = dump(q('pledge_stat', ts_code=TS), 'pledge')
    data['share_float'] = dump(q('share_float', ts_code=TS), 'share_float')

    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1, default=str)
    print(f'\n💾 {OUT}')


if __name__ == '__main__':
    main()
