#!/usr/bin/env python3
"""四川路桥(600039.SH) 深度调研取数：有息负债/现金流/季度单季/估值历史分位/分红。

输出：cache/600039.SH_extra.json
"""
import sys
import json
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro, rate_limit_wait  # noqa: E402

PROJ = Path(__file__).parent
TS = '600039.SH'

INCOME = ('ts_code,ann_date,f_ann_date,end_date,report_type,total_revenue,revenue,oper_cost,'
          'operate_profit,total_profit,net_profit,n_income_attr_p,admin_exp,fin_exp,'
          'invest_income,assets_impair_loss,credit_impair_loss,non_oper_income,'
          'non_oper_exp,income_tax,minority_gain')
CASHFLOW = ('ts_code,ann_date,f_ann_date,end_date,report_type,n_cashflow_act,'
            'c_pay_acq_const_fiolta,c_fr_sale_sg,n_cashflow_inv_act,n_cashflow_fin_act,'
            'c_paid_goods_srv,c_fr_sale_sg,depr_fa_coga_dpba,amort_intang_assets')
BALANCE = ('ts_code,ann_date,f_ann_date,end_date,report_type,total_assets,total_liab,'
           'money_cap,st_borr,lt_borr,bond_payable,non_cur_liab_due_1y,lease_liab,'
           'total_hldr_eqy_exc_min_int,total_hldr_eqy_inc_min_int,total_share,'
           'accounts_receiv,notes_receiv,contract_assets,inventory,debt_to_assets,'
           'note_payable,acct_payable')
FINA = ('ts_code,ann_date,end_date,roe,roe_dt,roa,eps,bps,netprofit_yoy,dt_netprofit_yoy,'
        'netprofit_margin,grossprofit_margin,debt_to_assets,current_ratio,quick_ratio,'
        'ocf_to_revenue,ocf_to_or,ebit_interest_cover,tr_yoy,or_yoy')


def fetch_range(pro, api, fields, start, end):
    rate_limit_wait()
    df = getattr(pro, api)(ts_code=TS, start_date=start, end_date=end, fields=fields)
    if df is None or df.empty:
        return pd.DataFrame()
    if 'report_type' in df.columns:
        df = df[df['report_type'].astype(str) == '1']
    df = df.drop_duplicates(subset=['end_date'], keep='last')
    return df.sort_values('end_date').reset_index(drop=True)


def num(v):
    try:
        f = float(v)
        return None if pd.isna(f) else f
    except (TypeError, ValueError):
        return None


def main():
    pro = init_pro()

    inc = fetch_range(pro, 'income', INCOME, '20170101', '20261113')
    cf = fetch_range(pro, 'cashflow', CASHFLOW, '20170101', '20261113')
    bal = fetch_range(pro, 'balancesheet', BALANCE, '20170101', '20261113')
    fina = fetch_range(pro, 'fina_indicator', FINA, '20170101', '20261113')

    raw = {}
    for name, df in [('income', inc), ('cashflow', cf), ('balance', bal), ('fina', fina)]:
        raw[name] = {str(r['end_date']): {k: num(v) if not isinstance(v, str) else v
                                          for k, v in r.items()} for _, r in df.iterrows()}

    # 估值历史（5年）
    rate_limit_wait()
    db = pro.daily_basic(ts_code=TS, start_date='20200101', end_date='20261113',
                         fields='trade_date,close,pe_ttm,pb,dv_ttm,total_mv,circ_mv,total_share')
    db = db.sort_values('trade_date').reset_index(drop=True)
    val_hist = [{k: (num(v) if not isinstance(v, str) else v) for k, v in r.items()}
                for _, r in db.iterrows()]

    # 分红
    rate_limit_wait()
    div = pro.dividend(ts_code=TS,
                       fields='ts_code,end_date,div_proc,stk_div,cash_div,cash_div_tax,'
                              'base_share,div_paydate,ann_date')
    div_hist = [{k: (num(v) if not isinstance(v, str) else v) for k, v in r.items()}
                for _, r in div.iterrows()] if div is not None and not div.empty else []

    out = {'ts_code': TS, 'raw': raw, 'valuation_history': val_hist, 'dividend': div_hist}
    (PROJ / 'cache' / f'{TS}_extra.json').write_text(
        json.dumps(out, ensure_ascii=False, indent=2, default=str), encoding='utf-8')

    # ---------- 打印 ----------
    def g(t, per, k):
        return (raw[t].get(per) or {}).get(k)

    def yi(v):
        return f'{v/1e8:.2f}' if v is not None else 'N/A'

    print('\n=== 年度核心（亿元）===')
    hdr = f"{'年度':<6}{'营收':>10}{'归母净利':>10}{'OCF':>10}{'CAPEX':>10}{'FCF':>10}{'总资产':>10}{'净资产':>10}{'现金':>9}{'有息负债':>10}"
    print(hdr)
    for y in range(2017, 2027):
        per = f'{y}1231'
        if per not in raw['income']:
            continue
        rev = g('income', per, 'total_revenue')
        ni = g('income', per, 'n_income_attr_p')
        ocf = g('cashflow', per, 'n_cashflow_act')
        capex = g('cashflow', per, 'c_pay_acq_const_fiolta')
        ta = g('balance', per, 'total_assets')
        eq = g('balance', per, 'total_hldr_eqy_exc_min_int')
        cash = g('balance', per, 'money_cap')
        st = g('balance', per, 'st_borr') or 0
        lt = g('balance', per, 'lt_borr') or 0
        bond = g('balance', per, 'bond_payable') or 0
        due = g('balance', per, 'non_cur_liab_due_1y') or 0
        lease = g('balance', per, 'lease_liab') or 0
        ibd = st + lt + bond + due + lease
        fcf = (ocf - capex) if (ocf is not None and capex is not None) else None
        print(f"{y:<6}{yi(rev):>10}{yi(ni):>10}{yi(ocf):>10}{yi(capex):>10}{yi(fcf):>10}"
              f"{yi(ta):>10}{yi(eq):>10}{yi(cash):>9}{yi(ibd):>10}")

    print('\n=== 有息负债拆分（亿元）===')
    print(f"{'年度':<6}{'短借':>9}{'长借':>9}{'应付债券':>9}{'一年内到期':>10}{'租赁':>7}{'合计':>9}{'货币资金':>10}{'净负债':>9}")
    for y in range(2019, 2026):
        per = f'{y}1231'
        if per not in raw['balance']:
            continue
        st = g('balance', per, 'st_borr') or 0
        lt = g('balance', per, 'lt_borr') or 0
        bond = g('balance', per, 'bond_payable') or 0
        due = g('balance', per, 'non_cur_liab_due_1y') or 0
        lease = g('balance', per, 'lease_liab') or 0
        cash = g('balance', per, 'money_cap') or 0
        ibd = (st + lt + bond + due + lease) / 1e8
        print(f"{y:<6}{st/1e8:>9.1f}{lt/1e8:>9.1f}{bond/1e8:>9.1f}{due/1e8:>10.1f}"
              f"{lease/1e8:>7.1f}{ibd:>9.1f}{cash/1e8:>10.1f}{ibd-cash/1e8:>9.1f}")

    print('\n=== 单季拆分（亿元，累计差分；Q1 累计即单季）===')
    PREV_Q = {'06': '0331', '09': '0630', '12': '0930'}

    MAP = {'ocf': ('cashflow', 'n_cashflow_act'),
           'capex': ('cashflow', 'c_pay_acq_const_fiolta'),
           'total_revenue': ('income', 'total_revenue'),
           'n_income_attr_p': ('income', 'n_income_attr_p')}

    def single(p, key):
        tbl, fld = MAP[key]
        y, m = p[:4], p[4:6]
        prev = f'{y}{PREV_Q[m]}' if m in PREV_Q else None
        cur = g(tbl, p, fld)
        if cur is None:
            return None
        base = 0.0 if prev is None else (g(tbl, prev, fld) or 0.0)
        return cur - base

    print(f"{'期间':<12}{'单季营收':>10}{'单季归母':>10}{'单季OCF':>10}{'单季CAPEX':>11}{'单季FCF':>10}")
    for p in sorted([x for x in raw['income'] if x >= '20230101']):
        s_rev = single(p, 'total_revenue')
        s_ni = single(p, 'n_income_attr_p')
        s_ocf = single(p, 'ocf')
        s_capex = single(p, 'capex')
        if s_rev is None:
            continue
        print(f"{p:<12}{s_rev/1e8:>10.1f}{(s_ni or 0)/1e8:>10.1f}{(s_ocf or 0)/1e8:>10.1f}"
              f"{(s_capex or 0)/1e8:>11.1f}{((s_ocf or 0)-(s_capex or 0))/1e8:>10.1f}")

    print('\n=== 累积 FCF 与收现比 ===')
    print(f"{'年度':<6}{'收现比':>8}{'信用减值':>10}{'资产减值':>10}{'应收+合同资产':>14}{'投资净现金':>11}")
    for y in range(2019, 2026):
        per = f'{y}1231'
        if per not in raw['income']:
            continue
        rev = g('income', per, 'total_revenue')
        cash_in = g('cashflow', per, 'c_fr_sale_sg')
        credit = g('income', per, 'credit_impair_loss')
        assetimp = g('income', per, 'assets_impair_loss')
        ar = (g('balance', per, 'accounts_receiv') or 0) + (g('balance', per, 'contract_assets') or 0)
        icf = g('cashflow', per, 'n_cashflow_inv_act')
        ratio = (cash_in / rev * 100) if (cash_in and rev) else None
        print(f"{y:<6}{(ratio or 0):>8.1f}{(credit or 0)/1e8:>10.2f}{(assetimp or 0)/1e8:>10.2f}"
              f"{ar/1e8:>14.1f}{(icf or 0)/1e8:>11.1f}")

    print('\n=== 5 年 FCF/EV（年末口径）===')
    vdf0 = pd.DataFrame(val_hist)
    vdf0['trade_date'] = vdf0['trade_date'].astype(str)
    print(f"{'年度':<6}{'FCF亿':>9}{'市值亿':>9}{'有息负债亿':>11}{'现金亿':>9}{'EV亿':>9}{'FCF/EV':>9}")
    evs, fcfs = [], []
    for y in range(2021, 2026):
        per = f'{y}1231'
        sub = vdf0[vdf0['trade_date'].str[:4] == str(y)]
        mv = float(sub.iloc[-1]['total_mv']) / 1e4 if not sub.empty else None
        ocf = g('cashflow', per, 'n_cashflow_act')
        capex = g('cashflow', per, 'c_pay_acq_const_fiolta')
        fcf = (ocf - capex) / 1e8 if (ocf is not None and capex is not None) else None
        st = g('balance', per, 'st_borr') or 0
        lt = g('balance', per, 'lt_borr') or 0
        bond = g('balance', per, 'bond_payable') or 0
        due = g('balance', per, 'non_cur_liab_due_1y') or 0
        lease = g('balance', per, 'lease_liab') or 0
        cash = g('balance', per, 'money_cap') or 0
        ibd = (st + lt + bond + due + lease) / 1e8
        ev = mv + ibd - cash / 1e8
        evs.append(ev)
        fcfs.append(fcf)
        print(f"{y:<6}{fcf:>9.1f}{mv:>9.0f}{ibd:>11.1f}{cash/1e8:>9.1f}{ev:>9.0f}{fcf/ev*100:>8.1f}%")
    print(f"5 年累计 FCF {sum(fcfs):.1f} 亿 / 平均 EV {sum(evs)/len(evs):.0f} 亿 = "
          f"{sum(fcfs)/(sum(evs)/len(evs))*100:.1f}%")

    print('\n=== 股本与每股（年末）===')
    for y in range(2019, 2026):
        sub = vdf0[vdf0['trade_date'].str[:4] == str(y)]
        if sub.empty:
            continue
        r = sub.iloc[-1]
        ni = g('income', f'{y}1231', 'n_income_attr_p') or 0
        sh = float(r['total_share']) / 1e4
        print(f"{y} 末 总股本 {sh:>6.2f} 亿股 收盘 {float(r['close']):>6.2f} 归母 {ni/1e8:>6.2f} 亿 "
              f"EPS {ni/1e8/sh:>5.2f} 元 BPS {float(r['pb']) and (float(r['close'])/float(r['pb'])):>6.2f} 元")

    print('\n=== 财务指标（%）===')
    print(f"{'期间':<12}{'ROE':>8}{'扣非ROE':>9}{'净利率':>8}{'毛利率':>8}{'负债率':>8}{'OCF/营收':>9}{'营收YoY':>9}{'净利YoY':>9}")
    for p in sorted(raw['fina'].keys()):
        f = raw['fina'][p]
        print(f"{p:<12}{(f.get('roe') or 0):>8.2f}{(f.get('roe_dt') or 0):>9.2f}"
              f"{(f.get('netprofit_margin') or 0):>8.2f}{(f.get('grossprofit_margin') or 0):>8.2f}"
              f"{(f.get('debt_to_assets') or 0):>8.2f}{(f.get('ocf_to_or') or 0):>9.2f}"
              f"{(f.get('or_yoy') or 0):>9.2f}{(f.get('netprofit_yoy') or 0):>9.2f}")

    print('\n=== 估值历史分位（2020-01 至今）===')
    vdf = pd.DataFrame(val_hist)
    vdf['trade_date'] = vdf['trade_date'].astype(str)
    last = vdf.iloc[-1]
    for col, label in [('pe_ttm', 'PE(TTM)'), ('pb', 'PB'), ('dv_ttm', '股息率%')]:
        s = pd.to_numeric(vdf[col], errors='coerce').dropna()
        cur = float(last[col])
        pct = (s <= cur).mean() * 100
        print(f'{label:<10} 当前 {cur:>8.2f} | 均值 {s.mean():>8.2f} | 中位 {s.median():>8.2f} '
              f'| 最低 {s.min():>7.2f} | 最高 {s.max():>7.2f} | 分位 {pct:>5.1f}%')
    print(f"最新交易日 {last['trade_date']} 收盘 {last['close']} 总市值 {float(last['total_mv'])/1e4:.0f}亿 "
          f"流通市值 {float(last['circ_mv'])/1e4:.0f}亿 总股本 {float(last['total_share'])/1e4:.2f}亿股")

    print('\n=== 年末估值（12月末）===')
    for y in range(2020, 2026):
        sub = vdf[vdf['trade_date'].str[:4] == str(y)]
        if sub.empty:
            continue
        r = sub.iloc[-1]
        print(f"{y} 末 {r['trade_date']} 收盘 {r['close']:>7.2f} PE {r['pe_ttm']:>7.2f} "
              f"PB {r['pb']:>5.2f} 股息率 {r['dv_ttm']:>5.2f}% 市值 {float(r['total_mv'])/1e4:>6.0f}亿")

    print('\n=== 分红记录（实施/预案）===')
    for d in div_hist:
        if d.get('div_proc') in ('实施', '预案', '股东大会通过'):
            print(f"  {str(d.get('end_date'))[:8]:<10} {d.get('div_proc'):<8} "
                  f"每股现金(税前) {d.get('cash_div_tax')} 元 | 每股现金 {d.get('cash_div')} | "
                  f"除权日 {d.get('div_paydate')}")

    print('\n✅ 保存 cache/600039.SH_extra.json')


if __name__ == '__main__':
    main()
