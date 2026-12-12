#!/usr/bin/env python3
"""海澜之家(600398.SH) 深度分析：财务指标 / 营运资本 / FCF / 估值分位 / 同行对比。

输出：cache/600398.SH_analysis.json + 控制台 markdown 表
"""
import sys
import json
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro, rate_limit_wait  # noqa: E402

CODE = '600398.SH'
YEAR_ENDS = [f'{y}1231' for y in range(2015, 2026)]
QUARTERS = ['20260331', '20260630', '20260930', '20250331', '20250630', '20250930']
PEERS = {'002154.SZ': '报喜鸟', '002563.SZ': '森马服饰', '601566.SH': '九牧王',
         '600177.SH': '雅戈尔', '603877.SH': '太平鸟', '002832.SZ': '比音勒芬'}


def pick(df):
    """同报告期多公告行取最新 ann_date。"""
    if df is None or df.empty:
        return None
    return df.sort_values('ann_date', ascending=False).iloc[0]


def get_table(pro, table, period):
    rate_limit_wait()
    try:
        df = pro.query(table, ts_code=CODE, period=period)
        return pick(df)
    except Exception as e:
        print(f'  warn {table} {period}: {e}')
        return None


def f(v, div=1e8, nd=2):
    try:
        if v is None or pd.isna(v):
            return None
        return round(float(v) / div, nd)
    except (TypeError, ValueError):
        return None


def main():
    pro = init_pro()
    raw = {'income': {}, 'cashflow': {}, 'balance': {}}
    for p in YEAR_ENDS + QUARTERS:
        raw['income'][p] = get_table(pro, 'income', p)
        raw['cashflow'][p] = get_table(pro, 'cashflow', p)
        raw['balance'][p] = get_table(pro, 'balancesheet', p)
        print(f'  pulled {p}')

    # 历史估值
    rate_limit_wait()
    db = pro.daily_basic(ts_code=CODE, start_date='20150101', end_date='20261231',
                         fields='trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,circ_mv,turnover_rate')
    db = db.sort_values('trade_date').reset_index(drop=True)

    # 分红
    rate_limit_wait()
    div = pro.dividend(ts_code=CODE, fields='ts_code,end_date,ann_date,div_proc,stk_div,'
                                            'cash_div,cash_div_tax,record_date,ex_date,pay_date')

    rows = []
    for p in YEAR_ENDS:
        inc, cf, bal = raw['income'][p], raw['cashflow'][p], raw['balance'][p]
        if inc is None:
            continue
        rev = float(inc.get('revenue') or 0)
        cost = float(inc.get('oper_cost') or 0)
        ni = float(inc.get('n_income_attr_p') or 0)
        cf_v = cf if cf is not None else {}
        ocf = float(cf_v.get('n_cashflow_act') or 0)
        capex = float(cf_v.get('c_pay_acq_const_fiolta') or 0)
        b = bal if bal is not None else {}
        inv = float(b.get('inventories') or 0)
        ar = float(b.get('accounts_receiv') or 0)
        ap = float(b.get('acct_payable') or 0)
        cash = float(b.get('money_cap') or 0)
        ta = float(b.get('total_assets') or 0)
        tl = float(b.get('total_liab') or 0)
        eq = float(b.get('total_hldr_eqy_exc_min_int') or 0)
        bond = float(b.get('bond_payable') or 0)
        stb = float(b.get('st_borr') or 0)
        ltb = float(b.get('lt_borr') or 0)
        rows.append(dict(
            year=p[:4],
            rev=f(rev), rev_yoy=None,
            ni=f(ni),
            gm=round((rev - cost) / rev * 100, 2) if rev else None,
            nm=round(ni / rev * 100, 2) if rev else None,
            ocf=f(ocf), capex=f(capex), fcf=f(ocf - capex),
            inv=f(inv), ar=f(ar), ap=f(ap), cash=f(cash),
            ta=f(ta), tl=f(tl), eq=f(eq), lev=round(tl / ta * 100, 2) if ta else None,
            int_debt=f(bond + stb + ltb),
            inv_turn=round(cost / inv, 2) if inv else None,
            inv_days=round(inv / cost * 365, 0) if cost else None,
            ar_days=round(ar / rev * 365, 0) if rev else None,
            ap_days=round(ap / cost * 365, 0) if cost else None,
            roe=round(ni / eq * 100, 2) if eq else None,
            sell_exp=f(inc.get('sell_exp')),
            sell_ratio=round(float(inc.get('sell_exp') or 0) / rev * 100, 2) if rev else None,
            ni_margin_of_ocf=round(ocf / ni, 2) if ni else None,
        ))
    for i in range(1, len(rows)):
        prev, cur = rows[i - 1]['rev'], rows[i]['rev']
        rows[i]['rev_yoy'] = round((cur / prev - 1) * 100, 2) if prev else None

    print('\n### 年度财务')
    print(pd.DataFrame(rows).to_string(index=False))

    # 季度
    qrows = []
    for p in QUARTERS:
        inc = raw['income'][p]
        if inc is None:
            continue
        qrows.append(dict(period=p, rev=f(inc.get('revenue')),
                          ni=f(inc.get('n_income_attr_p')),
                          gm=round((float(inc.get('revenue') or 0) - float(inc.get('oper_cost') or 0))
                                   / float(inc.get('revenue') or 1) * 100, 2),
                          ocf=f((raw['cashflow'][p].get('n_cashflow_act') if raw['cashflow'][p] is not None else None))))
    print('\n### 季度(累计)')
    print(pd.DataFrame(qrows).to_string(index=False))

    # 估值分位
    db['year'] = db['trade_date'].str[:4]
    latest = db.iloc[-1]
    def pct(series, v):
        s = pd.to_numeric(series, errors='coerce').dropna()
        return round((s < v).mean() * 100, 1)
    for win_name, start in [('5y', '20210101'), ('10y', '20160101'), ('all', '20000101')]:
        sub = db[db['trade_date'] >= start]
        print(f'\n### 估值分位 {win_name} (n={len(sub)})  '
              f'PE={latest["pe_ttm"]:.1f}({pct(sub["pe_ttm"], latest["pe_ttm"])}%) '
              f'PB={latest["pb"]:.2f}({pct(sub["pb"], latest["pb"])}%) '
              f'股息率={latest["dv_ttm"]:.2f}%({pct(sub["dv_ttm"], latest["dv_ttm"])}%)')

    # 分红
    div = div.sort_values('end_date')
    cashdiv = div[(div['div_proc'] == '实施') & (div['cash_div'].notna())]
    byyear = cashdiv.groupby(cashdiv['end_date'].str[:4])['cash_div'].sum().reset_index()
    print('\n### 每股现金分红(实施, 元)')
    print(byyear.to_string(index=False))
    print(f'\n最新交易日={latest["trade_date"]} 收盘={latest["close"]} '
          f'总市值={latest["total_mv"]/1e4:.1f}亿 PE={latest["pe_ttm"]:.2f} '
          f'PB={latest["pb"]:.2f} 股息率={latest["dv_ttm"]:.2f}%')

    # 同行
    prows = []
    for code, name in PEERS.items():
        rate_limit_wait()
        d = pro.daily_basic(ts_code=code, trade_date=latest['trade_date'],
                            fields='ts_code,pe_ttm,pb,dv_ttm,total_mv')
        fi = pro.fina_indicator(ts_code=code, period='20251231',
                                fields='ts_code,roe,grossprofit_margin,netprofit_margin,debt_to_assets,netprofit_yoy')
        inc = pro.income(ts_code=code, period='20251231', fields='ts_code,revenue,n_income_attr_p')
        row = {'code': code, 'name': name}
        if d is not None and not d.empty:
            row.update(pe_ttm=d.iloc[0]['pe_ttm'], pb=d.iloc[0]['pb'],
                       dv=d.iloc[0]['dv_ttm'], mv_yi=round(d.iloc[0]['total_mv'] / 1e4, 1))
        if fi is not None and not fi.empty:
            row.update(roe=fi.iloc[0]['roe'], gm=fi.iloc[0]['grossprofit_margin'],
                       nm=fi.iloc[0]['netprofit_margin'], lev=fi.iloc[0]['debt_to_assets'])
        if inc is not None and not inc.empty:
            row.update(rev_yi=round(inc.iloc[0]['revenue'] / 1e8, 1),
                       ni_yi=round(inc.iloc[0]['n_income_attr_p'] / 1e8, 2))
        prows.append(row)
    print('\n### 同行对比(2025年报+最新估值)')
    print(pd.DataFrame(prows).to_string(index=False))

    out = {'annual': rows, 'quarterly': qrows, 'peers': prows,
           'latest': latest.to_dict(), 'dividend_by_year': byyear.to_dict('records')}
    fpath = Path(__file__).parent / 'cache' / '600398.SH_analysis.json'
    fpath.write_text(json.dumps(out, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    print(f'\nsaved {fpath}')


if __name__ == '__main__':
    main()
