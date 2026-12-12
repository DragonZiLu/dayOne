#!/usr/bin/env python3
"""隆基绿能(601012.SH) 深度调研数据包：单季拆分 + 资产负债 + 现金流 + PB分位。"""
import sys
import json
from pathlib import Path

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro  # noqa: E402

PRO = init_pro()
CODE = '601012.SH'

INC = ('ts_code,ann_date,end_date,total_revenue,oper_cost,biz_tax_surchg,sell_exp,admin_exp,rd_exp,'
       'fin_exp,fin_exp_int_exp,assets_impair_loss,oth_b_income,invest_income,ass_invest_income,'
       'fv_value_chg_gain,forex_gain,operate_profit,non_oper_income,non_oper_exp,total_profit,'
       'income_tax,n_income,minority_gain,n_income_attr_p,ebit,ebitda')
CF = ('ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta,n_cashflow_inv_act,'
      'n_cash_flows_fnc_act,depr_fa_coga_dpba,amort_intang_assets,c_fr_sale_sg')
BS = ('ts_code,ann_date,end_date,total_share,total_assets,total_liab,total_hldr_eqy_exc_min_int,'
      'total_hldr_eqy_inc_min_int,minority_int,money_cap,trad_asset,notes_receiv,accounts_receiv,'
      'oth_receiv,prepayment,inventories,total_cur_assets,total_cur_liab,fix_assets,cip,intan_assets,'
      'goodwill,total_nca,total_ncl,st_borr,lt_borr,bond_payable,st_bonds_payable,'
      'non_cur_liab_due_1y,notes_payable,acct_payable,contract_liab,payroll_payable,taxes_payable,'
       'treasury_share,lt_eqt_invest')


def grab(call, fields, start, end):
    df = call(ts_code=CODE, start_date=start, end_date=end, fields=fields)
    if df is None or df.empty:
        return []
    df = df.sort_values('ann_date').drop_duplicates(subset=['end_date'], keep='last')
    return df.sort_values('end_date').to_dict('records')


def main():
    inc = grab(PRO.income, INC, '20190101', '20261231')
    cf = grab(PRO.cashflow, CF, '20190101', '20261231')
    bs = grab(PRO.balancesheet, BS, '20190101', '20261231')
    fina = PRO.fina_indicator(ts_code=CODE, start_date='20190101', end_date='20261231',
                             fields='ts_code,end_date,roe,roe_dt,roe_waa,grossprofit_margin,'
                                    'netprofit_margin,debt_to_assets,current_ratio,ocf_to_revenue,'
                                    'eps,bps,netprofit_yoy,or_yoy,q_gr_yoy,q_netprofit_yoy').to_dict('records')
    db = PRO.daily_basic(ts_code=CODE, start_date='20190101', end_date='20261231',
                         fields='trade_date,close,pb,pe_ttm,ps_ttm,dv_ttm,total_mv,circ_mv,total_share')
    daily = PRO.daily(ts_code=CODE, start_date='20260101', end_date='20261231',
                      fields='trade_date,open,high,low,close,pct_chg,vol,amount')

    out = {
        'income': inc, 'cashflow': cf, 'balance': bs, 'fina': fina,
        'db': db.to_dict('records') if db is not None else [],
        'daily_2026': daily.to_dict('records') if daily is not None else [],
    }
    p = _PROJ / 'cache' / '601012.SH_detail_202611.json'
    p.write_text(json.dumps(out, ensure_ascii=False, default=str), encoding='utf-8')
    print('saved', p, len(inc), len(cf), len(bs), len(fina))


if __name__ == '__main__':
    main()
