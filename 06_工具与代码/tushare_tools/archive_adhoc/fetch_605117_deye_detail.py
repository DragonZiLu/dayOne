#!/usr/bin/env python3
"""
德业股份(605117.SH) 深度调研补充数据获取：
1. 2023Q4~2026Q2 全季度 三表明细（单季拆分用）
2. fina_indicator 季度（扣非利润 profit_dedt / 毛利率 / ROE / 增速）
3. 有息负债明细（短期借款/长期借款/应付债券/一年内到期/租赁负债）
4. 历史估值序列 daily_basic（PE/PB/PS/股息率/市值）→ 算5年分位
5. 最新收盘价
输出: cache/605117.SH_deye_detail.json
"""
import sys, json, os
from pathlib import Path

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro, rate_limit_wait

TS = '605117.SH'
PERIODS = ['20201231', '20211231', '20221231',
           '20231231', '20240331', '20240630', '20240930', '20241231',
           '20250331', '20250630', '20250930', '20251231',
           '20260331', '20260630']

INC = 'ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,net_profit,n_income_attr_p,sell_exp,admin_exp,fin_exp,rd_exp,non_oper_income,non_oper_exp'
CF = ('ts_code,ann_date,end_date,n_cashflow_act,n_cash_flows_fnc_act,n_cashflow_inv_act,'
      'c_pay_acq_const_fiolta,c_fr_sale_sg,c_fr_oth_operate_a,n_incr_cash_cash_equ,free_cashflow')
BAL = ('ts_code,ann_date,end_date,total_assets,total_liab,total_hldr_eqy_exc_min_int,money_cap,'
       'accounts_receiv,notes_receiv,inventories,st_borr,lt_borr,bond_payable,non_cur_liab_due_1y,'
       'lease_liab,notes_payable,acct_payable,adv_receipts,contract_liab,goodwill,fix_assets,cip,total_cur_assets,total_cur_liab')
FINA = ('ts_code,ann_date,end_date,roe,roe_dt,roa,eps,bps,profit_dedt,or_yoy,netprofit_yoy,dt_netprofit_yoy,'
        'netprofit_margin,grossprofit_margin,debt_to_assets,current_ratio,quick_ratio,ocf_to_revenue,assets_turn,inv_turn,ar_turn')


def num_ok(v):
    try:
        f = float(v)
        return f == f
    except (TypeError, ValueError):
        return False


def q(pro, api, **kw):
    try:
        df = getattr(pro, api)(**kw)
        if df is not None and not df.empty:
            return df.to_dict('records')
    except Exception as e:
        print(f'  warn {api} {kw.get("period")}: {e}')
    return []


def main():
    pro = init_pro()
    f = _PROJ / 'cache' / f'{TS}_deye_detail.json'
    # 增量：已缓存则只补缺失 period
    if f.exists():
        with open(f, encoding='utf-8') as fh:
            out = json.load(fh)
        print('  [增量模式] 复用已有缓存')
    else:
        out = {'ts_code': TS, 'income': {}, 'cashflow': {}, 'balance': {}, 'fina': {}, 'index': {}}

    print('\n1) 季度三表...')
    force = os.environ.get('FORCE') == '1'
    for p in PERIODS:
        if not force and out['income'].get(p) and out['cashflow'].get(p) and out['balance'].get(p):
            continue
        rate_limit_wait()
        out['income'][p] = q(pro, 'income', ts_code=TS, period=p, fields=INC)
        rate_limit_wait()
        out['cashflow'][p] = q(pro, 'cashflow', ts_code=TS, period=p, fields=CF)
        rate_limit_wait()
        out['balance'][p] = q(pro, 'balancesheet', ts_code=TS, period=p, fields=BAL)
        print(f'  {p} inc={len(out["income"][p])} cf={len(out["cashflow"][p])} bal={len(out["balance"][p])}')

    print('\n2) fina_indicator 季度...')
    for p in PERIODS:
        rate_limit_wait()
        out['fina'][p] = q(pro, 'fina_indicator', ts_code=TS, period=p, fields=FINA)
        if out['fina'][p]:
            r = out['fina'][p][0]
            print(f'  {p} ROE={r.get("roe")} 扣非={r.get("profit_dedt")} 毛利率={r.get("grossprofit_margin")}')

    # 20260630 扣非若缺失，用全字段重取
    if not num_ok((out['fina'].get('20260630') or [{}])[0].get('profit_dedt')):
        rate_limit_wait()
        try:
            full = pro.fina_indicator(ts_code=TS, period='20260630')
            if full is not None and not full.empty:
                out['fina']['20260630_full'] = full.to_dict('records')
                print(f"  20260630 全字段重取：扣非={full.iloc[0].get('profit_dedt')} 营收YoY={full.iloc[0].get('or_yoy')}")
        except Exception as e:
            print(f'  warn fina full 20260630: {e}')

    print('\n3) 历史估值序列...')
    rate_limit_wait()
    db = pro.daily_basic(ts_code=TS, start_date='20210701', end_date='20260919',
                         fields='ts_code,trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,circ_mv,turnover_rate')
    out['daily_basic'] = sorted(db.to_dict('records'), key=lambda r: str(r['trade_date'])) if db is not None else []
    print(f'  估值序列 {len(out["daily_basic"])} 行，最新 {out["daily_basic"][-1]["trade_date"] if out["daily_basic"] else "N/A"}')

    print('\n4) 上市信息...')
    rate_limit_wait()
    sb = pro.stock_basic(ts_code=TS)
    out['stock_basic'] = sb.to_dict('records') if sb is not None else []

    print('\n4b) 分红明细（含基准股本）...')
    rate_limit_wait()
    dv = pro.dividend(ts_code=TS,
                      fields='ts_code,end_date,ann_date,div_proc,stk_div,stk_bo_rate,cash_div,cash_div_tax,base_share,div_paydate')
    out['dividend_detail'] = dv.to_dict('records') if dv is not None else []
    for d in (out['dividend_detail'] or [])[:20]:
        print(f"  {d.get('end_date')} {d.get('div_proc')} 税前 {d.get('cash_div_tax')} 基准股本 {d.get('base_share')} 实施 {d.get('div_paydate')}")

    # 5) 指数行情（创业板指/沪深300 基准对照）
    for idx, name in [('399006.SZ', '创业板指'), ('000300.SH', '沪深300')]:
        if out.get('index', {}).get(name):
            continue
        rate_limit_wait()
        try:
            d = pro.index_daily(ts_code=idx, start_date='20210701', end_date='20260919')
            out.setdefault('index', {})[name] = d.to_dict('records') if d is not None else []
        except Exception as e:
            print(f'  warn index {name}: {e}')

    with open(f, 'w', encoding='utf-8') as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2, default=str)
    print(f'\n💾 已保存: {f}')


if __name__ == '__main__':
    main()
