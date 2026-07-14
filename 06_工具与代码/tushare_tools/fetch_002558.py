#!/usr/bin/env python3
"""获取巨人网络(002558.SZ)研究数据：年报2020-2025 + 2026Q1 + ROE指标 + 分红"""
import sys, json
from pathlib import Path
import pandas as pd

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))

from config import tushare_cfg
from tushare_helper import init_pro

TS_CODE = "002558.SZ"
CACHE = _PROJ / "cache"

def main():
    pro = init_pro()
    result = {"ts_code": TS_CODE, "basic": {}, "annual": {}, "quarterly": {}, "indicator": {}, "dividend": []}

    # 基本信息
    basic_df = pro.stock_basic(ts_code=TS_CODE, fields='ts_code,symbol,name,area,industry,list_date,market,list_status')
    basic = basic_df.iloc[0].to_dict()
    # 最新估值
    from datetime import datetime, timedelta
    for off in range(7):
        d = (datetime.now() - timedelta(days=off)).strftime('%Y%m%d')
        db = pro.daily_basic(ts_code=TS_CODE, trade_date=d, fields='ts_code,trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,circ_mv')
        if db is not None and not db.empty:
            basic.update(db.iloc[0].to_dict())
            break
    result["basic"] = basic
    print("== 基本信息 ==")
    for k, v in basic.items():
        print(f"  {k}: {v}")

    # 年报: 利润表 + 现金流 + 资产负债表 + 财务指标（income/cashflow/balancesheet 须用 period 参数）
    for year in range(2020, 2026):
        p = f"{year}1231"
        inc = pro.income(ts_code=TS_CODE, period=p,
                         fields='ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,net_profit,n_income_attr_p')
        cf = pro.cashflow(ts_code=TS_CODE, period=p,
                          fields='ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta')
        bal = pro.balancesheet(ts_code=TS_CODE, period=p,
                               fields='ts_code,ann_date,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,cap_rese,money_cap')
        ind = pro.fina_indicator(ts_code=TS_CODE, period=p,
                                 fields='ts_code,ann_date,end_date,roe,roa,netprofit_yoy,Or_yoy,grossprofit_margin,debt_to_assets,current_ratio,op_yoy')
        entry = {
            "income": inc.iloc[0].to_dict() if not inc.empty else None,
            "cashflow": cf.iloc[0].to_dict() if not cf.empty else None,
            "balance": bal.iloc[0].to_dict() if not bal.empty else None,
            "indicator": ind.iloc[0].to_dict() if not ind.empty else None,
        }
        result["annual"][year] = entry
        if entry["income"]:
            print(f"\n== {year} 年报 ==")
            print(f"  营收: {entry['income'].get('revenue')}  归母净利: {entry['income'].get('n_income_attr_p')}")
            if entry["cashflow"]:
                print(f"  OCF: {entry['cashflow'].get('n_cashflow_act')}  CapEx: {entry['cashflow'].get('c_pay_acq_const_fiolta')}")
            if entry["indicator"]:
                print(f"  ROE: {entry['indicator'].get('roe')}  营收增速: {entry['indicator'].get('Or_yoy')}  净利增速: {entry['indicator'].get('netprofit_yoy')}  负债率: {entry['indicator'].get('debt_to_assets')}")

    # 最新季报 2026Q1
    qp = '20260331'
    q = pro.income(ts_code=TS_CODE, period=qp,
                   fields='ts_code,ann_date,end_date,total_revenue,revenue,operate_profit,net_profit,n_income_attr_p')
    result["quarterly"]["2026Q1_income"] = q.iloc[0].to_dict() if not q.empty else None
    qc = pro.cashflow(ts_code=TS_CODE, period=qp, fields='ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta')
    result["quarterly"]["2026Q1_cashflow"] = qc.iloc[0].to_dict() if not qc.empty else None
    qi = pro.fina_indicator(ts_code=TS_CODE, period=qp, fields='ts_code,ann_date,end_date,roe,roa,netprofit_yoy,Or_yoy,grossprofit_margin,debt_to_assets')
    result["quarterly"]["2026Q1_indicator"] = qi.iloc[0].to_dict() if not qi.empty else None
    print("\n== 2026Q1 ==")
    if result["quarterly"]["2026Q1_income"]:
        print(f"  营收: {result['quarterly']['2026Q1_income'].get('revenue')}  归母净利: {result['quarterly']['2026Q1_income'].get('n_income_attr_p')}")
    if result["quarterly"]["2026Q1_indicator"]:
        print(f"  ROE: {result['quarterly']['2026Q1_indicator'].get('roe')}  营收增速: {result['quarterly']['2026Q1_indicator'].get('Or_yoy')}  净利增速: {result['quarterly']['2026Q1_indicator'].get('netprofit_yoy')}")

    # 分红
    div = pro.dividend(ts_code=TS_CODE, start_date='20200101', fields='ts_code,end_date,div_proc,stk_bo_rate,stk_bo_price,cash_div,net_profit,div_paydate,deliver_date')
    if div is not None and not div.empty:
        result["dividend"] = div.to_dict('records')
        print(f"\n== 分红 {len(result['dividend'])} 条, 列: {list(div.columns)} ==")
        cols = [c for c in ['end_date','cash_div','stk_bo_rate','div_proc','div_paydate','deliver_date'] if c in div.columns]
        print(div[cols].to_string())

    CACHE.mkdir(exist_ok=True)
    with open(CACHE / f"{TS_CODE}_research_data.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)
    print(f"\n💾 已缓存: {CACHE / (TS_CODE+'_research_data.json')}")

if __name__ == "__main__":
    main()
