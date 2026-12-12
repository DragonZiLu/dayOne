#!/usr/bin/env python3
"""海澜之家(600398.SH)补充取数：利润表/现金流/资产负债明细 + 历史估值分位 + 分红。"""
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro, rate_limit_wait  # noqa: E402

INC = ('ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,'
       'invest_income,ass_invest_income,fv_value_chg_gain,non_oper_income,non_oper_exp,'
       'total_profit,income_tax,net_profit,n_income_attr_p,minority_gain,'
       'sell_exp,admin_exp,fin_exp,rd_exp,basic_eps,assets_impair_loss,credit_impa_loss')
CF = ('ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta,'
      'depr_fa_coga_dpba,amort_intang_assets,c_fr_sale_sg,c_paid_goods_serv,'
      'n_cashflow_inv_act,n_cash_flows_fnc_act,c_pay_dist_dpcp_int_exp')
BAL = ('ts_code,ann_date,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,'
       'total_hldr_eqy_exc_min_int,money_cap,accounts_receiv,notes_receiv,'
       'acct_payable,notes_payable,inventories,total_cur_assets,total_cur_liab,'
       'st_borr,lt_borr,bond_payable,goodwill,fix_assets,cip_total,minority_int,'
       'oth_payable,contract_liab,adv_receipts,non_cur_liab_due_in_1y,lt_payable')

PERIODS = ['20260930', '20260630', '20260331', '20251231', '20250930', '20250630',
           '20250331', '20241231', '20231231', '20221231', '20211231', '20201231',
           '20191231', '20181231']


def q(pro, table, fields, period):
    rate_limit_wait()
    try:
        df = pro.query(table, ts_code='600398.SH', period=period, fields=fields)
        if df is None or df.empty:
            return None
        df = df.sort_values('ann_date', ascending=False)
        return json.loads(df.iloc[0].to_json(force_ascii=False))
    except Exception as e:
        print(f"  warn {table} {period}: {e}")
        return None


def _y(v):
    try:
        return round(float(v) / 1e8, 3)
    except (TypeError, ValueError):
        return 'N/A'


def main():
    pro = init_pro()
    out = {'income': {}, 'cashflow': {}, 'balance': {}}
    for p in PERIODS:
        out['income'][p] = q(pro, 'income', INC, p)
        out['cashflow'][p] = q(pro, 'cashflow', CF, p)
        out['balance'][p] = q(pro, 'balancesheet', BAL, p)
        inc = out['income'][p] or {}
        bal = out['balance'][p] or {}
        cf = out['cashflow'][p] or {}
        print(f"{p} 营收={_y(inc.get('revenue'))} 归母={_y(inc.get('n_income_attr_p'))} "
              f"OCF={_y(cf.get('n_cashflow_act'))} 存货={_y(bal.get('inventories'))} "
              f"应收={_y(bal.get('accounts_receiv'))} 应付={_y(bal.get('accounts_payable'))} "
              f"货币={_y(bal.get('money_cap'))} 短借={_y(bal.get('st_borr'))} "
              f"债券={_y(bal.get('bond_payable'))}")

    # 历史估值分位（近10年）
    rate_limit_wait()
    db = pro.daily_basic(ts_code='600398.SH', start_date='20160101', end_date='20261102',
                         fields='trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,circ_mv')
    if db is not None and not db.empty:
        db = db.sort_values('trade_date')
        out['daily_basic'] = json.loads(db.to_json(orient='records', force_ascii=False))
        print(f"daily_basic rows={len(db)} latest={db.iloc[-1]['trade_date']}")

    # 分红记录
    rate_limit_wait()
    div = pro.dividend(ts_code='600398.SH',
                       fields='ts_code,end_date,ann_date,div_proc,stk_div,stk_bo_rate,'
                              'stk_co_rate,cash_div,cash_div_tax,record_date,ex_date,pay_date')
    if div is not None and not div.empty:
        out['dividend'] = json.loads(div.to_json(orient='records', force_ascii=False))
        print(f"dividend rows={len(div)}")

    out_dir = Path(__file__).parent / 'cache'
    out_dir.mkdir(exist_ok=True)
    f = out_dir / '600398.SH_extra.json'
    f.write_text(json.dumps(out, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    print(f"saved {f}")


if __name__ == '__main__':
    main()
