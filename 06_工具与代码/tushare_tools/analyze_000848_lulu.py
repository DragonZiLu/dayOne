#!/usr/bin/env python3
"""
承德露露(000848.SZ) 深度调研数据脚本 —— 2026-11-15

一键复现报告中的全部表格：
  1) 2009-2025 长历史年报（营收/净利/OCF/capex/分红支付/有息负债/股本）
  2) 2024Q1-2026Q3 单季拆解（累计差分）
  3) 估值历史与 5 年分位（PE/PB/股息率/市值）+ 年末市值
  4) 分红全记录（元/股）
  5) 5 年 FCF/EV 表 + 当前 TTM 口径
  6) 杜邦拆解 / 净现比 / 分红率
  7) 同行横向对比（养元/香飘飘/李子园/均瑶/东鹏）

用法：
  python3 analyze_000848_lulu.py            # 全部
  python3 analyze_000848_lulu.py --section fcf   # 只看 FCF/EV

注意：财务单位 —— income/balance/cashflow 原始为「元」，daily_basic.total_mv 为「万元」。
"""
import sys
import argparse
sys.path.insert(0, '.')
import pandas as pd
from tushare_helper import init_pro

CODE = '000848.SZ'
pd.set_option('display.width', 260)


# ---------------- 1) 长历史年报 ----------------
def annual_history(pro, start=2009, end=2025):
    rows = []
    for y in range(start, end + 1):
        inc = pro.income(ts_code=CODE, period=f'{y}1231',
                         fields='ts_code,ann_date,end_date,revenue,n_income_attr_p,sell_exp,oper_cost')
        cf = pro.cashflow(ts_code=CODE, period=f'{y}1231',
                          fields='ts_code,end_date,n_cashflow_act,c_pay_acq_const_fiolta,c_pay_dist_dpcp_int_exp')
        bs = pro.balancesheet(ts_code=CODE, period=f'{y}1231',
                              fields='ts_code,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,'
                                     'money_cap,st_borr,lt_borr,bond_payable,non_cur_liab_due_1y,'
                                     'lease_liab,inventories,contract_liab,total_share')
        if inc is None or inc.empty:
            continue
        i = inc.sort_values('ann_date').iloc[-1]
        c = cf.iloc[0] if cf is not None and not cf.empty else None
        b = bs.iloc[0] if bs is not None and not bs.empty else None

        def yi(v):
            try:
                return round(float(v) / 1e8, 3)
            except (TypeError, ValueError):
                return None

        def num(v):
            try:
                return float(v)
            except (TypeError, ValueError):
                return 0.0

        rows.append(dict(
            year=y, rev=yi(i['revenue']), nap=yi(i['n_income_attr_p']),
            gross_margin=round((1 - num(i['oper_cost']) / num(i['revenue'])) * 100, 2) if num(i['revenue']) else None,
            sell_rate=round(num(i['sell_exp']) / num(i['revenue']) * 100, 2) if num(i['revenue']) else None,
            ocf=yi(c['n_cashflow_act']) if c is not None else None,
            capex=yi(c['c_pay_acq_const_fiolta']) if c is not None else None,
            div_paid=yi(c['c_pay_dist_dpcp_int_exp']) if c is not None else None,
            assets=yi(b['total_assets']) if b is not None else None,
            liab=yi(b['total_liab']) if b is not None else None,
            eqy=yi(b['total_hldr_eqy_inc_min_int']) if b is not None else None,
            cash=yi(b['money_cap']) if b is not None else None,
            int_debt=round((num(b['st_borr']) + num(b['lt_borr']) + num(b['bond_payable'])
                            + num(b['non_cur_liab_due_1y']) + num(b['lease_liab'])) / 1e8, 3) if b is not None else None,
            shares=round(num(b['total_share']) / 1e8, 2) if b is not None else None,  # 股 → 亿股
        ))
    df = pd.DataFrame(rows)
    df['fcf'] = (df['ocf'] - df['capex']).round(3)
    df['net_cash'] = (df['cash'] - df['int_debt']).round(3)
    df['net_ratio'] = (df['ocf'] / df['nap']).round(2)
    print('\n=== 1) 长历史年报（亿元）===')
    print(df[['year', 'rev', 'nap', 'gross_margin', 'sell_rate', 'ocf', 'capex', 'fcf',
              'div_paid', 'assets', 'liab', 'cash', 'int_debt', 'net_cash', 'net_ratio', 'shares']].to_string(index=False))
    return df


# ---------------- 2) 单季拆解 ----------------
def quarterly(pro, periods):
    rows, prev = [], {}
    for p in periods:
        i = pro.income(ts_code=CODE, period=p,
                       fields='ts_code,end_date,total_revenue,oper_cost,sell_exp,n_income_attr_p')
        c = pro.cashflow(ts_code=CODE, period=p, fields='ts_code,end_date,n_cashflow_act')
        if i is None or i.empty:
            continue
        r = i.iloc[0]
        rev_c, np_c = float(r['total_revenue']), float(r['n_income_attr_p'])
        cost_c, sell_c = float(r['oper_cost']), float(r['sell_exp'] or 0)
        ocf_c = float(c.iloc[0]['n_cashflow_act']) if c is not None and not c.empty and pd.notna(c.iloc[0]['n_cashflow_act']) else 0.0
        y, m = p[:4], p[4:6]
        if m == '03':
            base = dict(rev=0, np=0, cost=0, sell=0, ocf=0)
        else:
            base = prev.get(y, dict(rev=0, np=0, cost=0, sell=0, ocf=0))
        s = dict(rev=(rev_c - base['rev']) / 1e8, np=(np_c - base['np']) / 1e8,
                 cost=(cost_c - base['cost']) / 1e8, sell=(sell_c - base['sell']) / 1e8,
                 ocf=(ocf_c - base['ocf']) / 1e8)
        prev[y] = dict(rev=rev_c, np=np_c, cost=cost_c, sell=sell_c, ocf=ocf_c)
        rows.append(dict(q=f'{y}Q{(int(m) - 1) // 3 + 1}',
                         rev=round(s['rev'], 2), nap=round(s['np'], 2),
                         gross=round((1 - s['cost'] / s['rev']) * 100, 2) if s['rev'] else None,
                         sell_rate=round(s['sell'] / s['rev'] * 100, 2) if s['rev'] else None,
                         ocf=round(s['ocf'], 2),
                         cum_rev=round(rev_c / 1e8, 2), cum_np=round(np_c / 1e8, 2)))
    df = pd.DataFrame(rows)
    print('\n=== 2) 单季拆解（亿元）===')
    print(df.to_string(index=False))
    return df


# ---------------- 3) 估值分位 ----------------
def valuation(pro):
    db = pro.daily_basic(ts_code=CODE, start_date='20190101', end_date='20261114',
                         fields='trade_date,close,pe_ttm,pb,dv_ttm,total_mv,total_share')
    db['trade_date'] = pd.to_datetime(db['trade_date'])
    db = db.sort_values('trade_date')
    w = db[db['trade_date'] >= '2021-11-15'].copy()
    print('\n=== 3) 估值分位（近 5 年）===')
    for col in ['pe_ttm', 'pb', 'dv_ttm']:
        s = w[col].dropna()
        cur = s.iloc[-1]
        print(f'{col}: 当前={cur:.3f} 均值={s.mean():.3f} 中位={s.median():.3f} '
              f'min={s.min():.3f} max={s.max():.3f} 分位={100 * (s < cur).mean():.1f}% n={len(s)}')
    w['y'] = w['trade_date'].dt.year
    print('\n年末收盘 / 市值：')
    for y, g in w.groupby('y'):
        r = g.iloc[-1]
        print(f"  {y} {str(r['trade_date'].date())} close={r['close']} mv={r['total_mv']/1e4:.2f}亿 "
              f"pe={r['pe_ttm']:.2f} pb={r['pb']:.2f} dv={r['dv_ttm'] if pd.notna(r['dv_ttm']) else 'NA'}")
    last = db.iloc[-1]
    print(f"\n最新：{last['trade_date'].date()} close={last['close']} pe={last['pe_ttm']:.2f} "
          f"pb={last['pb']:.2f} dv={last['dv_ttm']:.2f}% mv={last['total_mv']/1e4:.2f}亿")
    return w


# ---------------- 4) 分红 ----------------
def dividends(pro):
    div = pro.dividend(ts_code=CODE)
    div['end_date'] = div['end_date'].astype(str)
    d = div[(div['end_date'].str[4:8] == '1231') & (div['div_proc'] == '实施')]
    print('\n=== 4) 年度现金分红（元/股，含税）===')
    print(d.sort_values('end_date')[['end_date', 'ann_date', 'cash_div_tax', 'stk_div', 'ex_date']].to_string(index=False))
    return d


# ---------------- 5) FCF/EV ----------------
def fcf_ev(yearly, mv_by_year, cur):
    print('\n=== 5) 5 年 FCF/EV ===')
    print(f"{'年':<6}{'FCF':>8}{'市值':>9}{'有息':>8}{'现金':>8}{'EV':>9}{'FCF/EV':>9}")
    out = []
    for y in sorted(mv_by_year):
        row = yearly[yearly['year'] == y]
        if row.empty:
            continue
        r = row.iloc[0]
        ev = mv_by_year[y] + r['int_debt'] - r['cash']
        ratio = r['fcf'] / ev * 100
        out.append(dict(year=y, fcf=r['fcf'], mv=round(mv_by_year[y], 2), int_debt=r['int_debt'],
                        cash=r['cash'], ev=round(ev, 2), fcf_ev=round(ratio, 2)))
        print(f"{y:<6}{r['fcf']:>8.2f}{mv_by_year[y]:>9.2f}{r['int_debt']:>8.2f}{r['cash']:>8.2f}{ev:>9.2f}{ratio:>8.2f}%")
    out = pd.DataFrame(out)
    print(f"\n5 年平均 FCF/EV = {out['fcf_ev'].mean():.2f}%")

    # 当前 TTM
    ttm = cur
    print(f"\n当前 TTM：营收 {ttm['rev']:.2f} 归母 {ttm['nap']:.3f} OCF {ttm['ocf']:.2f} "
          f"capex {ttm['capex']:.2f} FCF {ttm['fcf']:.2f}")
    print(f"EV = {ttm['ev']:.2f} 亿｜FCF/EV = {ttm['fcf'] / ttm['ev'] * 100:.2f}%｜"
          f"EV/归母 = {ttm['ev'] / ttm['nap']:.2f}x｜净现金 {ttm['net_cash']:.2f} 亿 "
          f"({ttm['net_cash'] / ttm['mv'] * 100:.1f}% 市值)")
    print(f"每股净现金 {ttm['net_cash'] / ttm['shares']:.2f} 元｜扣现金 PE "
          f"{(ttm['price'] - ttm['net_cash'] / ttm['shares']) / (ttm['nap'] / ttm['shares']):.2f}x｜"
          f"扣现金股息率 {ttm['dps'] / (ttm['price'] - ttm['net_cash'] / ttm['shares']) * 100:.2f}%")
    return out


# ---------------- 6) 杜邦 / 分红率 ----------------
def dupont(yearly, divs, mv_by_year):
    print('\n=== 6) 杜邦拆解 & 分红率 ===')
    for y in range(2021, 2026):
        cur, prv = yearly[yearly['year'] == y], yearly[yearly['year'] == y - 1]
        if cur.empty or prv.empty:
            continue
        c, p = cur.iloc[0], prv.iloc[0]
        avg_assets = (c['assets'] + p['assets']) / 2
        avg_eqy = (c['eqy'] + p['eqy']) / 2
        npm = c['nap'] / c['rev'] * 100
        turn = c['rev'] / avg_assets
        mult = avg_assets / avg_eqy
        roe = c['nap'] / avg_eqy * 100
        dps = divs.get(y, 0.0)
        payout = dps * c['shares'] / c['nap'] * 100 if dps else 0.0
        print(f'{y}: 净利率 {npm:.2f}% × 周转 {turn:.3f} × 乘数 {mult:.3f} = ROE {roe:.2f}%｜'
              f'DPS {dps:.2f} 分红率 {payout:.1f}%｜净现比 {c["net_ratio"]:.2f}')


# ---------------- 7) 同行 ----------------
def peers(pro):
    table = {'603156.SH': '养元饮品', '603711.SH': '香飘飘', '605337.SH': '李子园',
             '605388.SH': '均瑶健康', '605499.SH': '东鹏饮料'}
    print('\n=== 7) 同行对比（2025 年报 + 2026Q3 + 最新估值）===')
    for code, name in table.items():
        i25 = pro.income(ts_code=code, period='20251231')
        i26 = pro.income(ts_code=code, period='20260930')
        i25q3 = pro.income(ts_code=code, period='20250930')
        fi = pro.fina_indicator(ts_code=code, period='20251231')
        db = pro.daily_basic(ts_code=code, start_date='20261110', end_date='20261114')
        if i25 is None or i25.empty:
            print(f'{name}: 无数据')
            continue
        a = i25.iloc[0]
        b = i26.iloc[0] if i26 is not None and not i26.empty else None
        c = i25q3.iloc[0] if i25q3 is not None and not i25q3.empty else None
        f = fi.iloc[0] if fi is not None and not fi.empty else None
        d = db.iloc[0] if db is not None and not db.empty else None

        def yi(v):
            try:
                return round(float(v) / 1e8, 2)
            except (TypeError, ValueError):
                return None

        yoy = None
        if b is not None and c is not None and float(c['n_income_attr_p']) != 0:
            yoy = round((float(b['n_income_attr_p']) - float(c['n_income_attr_p'])) / abs(float(c['n_income_attr_p'])) * 100, 1)
        print(f"{name}({code}): 2025营收{yi(a['total_revenue'])} 归母{yi(a['n_income_attr_p'])}｜"
              f"26Q3归母{yi(b['n_income_attr_p']) if b is not None else None}({yoy}%)｜"
              f"ROE{f['roe'] if f is not None else None} 毛利{f['grossprofit_margin'] if f is not None else None} "
              f"净利{f['netprofit_margin'] if f is not None else None} 负债{f['debt_to_assets'] if f is not None else None}｜"
              f"PE{d['pe_ttm'] if d is not None else None} PB{d['pb'] if d is not None else None} "
              f"股息{d['dv_ttm'] if d is not None else None} 市值{round(float(d['total_mv'])/1e4,1) if d is not None else None}亿")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--section', default='all',
                    choices=['all', 'annual', 'quarterly', 'valuation', 'dividend', 'fcf', 'peers'])
    args = ap.parse_args()
    pro = init_pro()

    # 近期行情（现价/市值）
    db = pro.daily_basic(ts_code=CODE, start_date='20261101', end_date='20261114',
                         fields='trade_date,close,pe_ttm,pb,dv_ttm,total_mv')
    last = db.sort_values('trade_date').iloc[-1]
    price, mv = float(last['close']), float(last['total_mv']) / 1e4

    yearly = annual_history(pro) if args.section in ('all', 'annual', 'fcf') else None

    if args.section in ('all', 'quarterly'):
        quarterly(pro, ['20240331', '20240630', '20240930', '20241231',
                        '20250331', '20250630', '20250930', '20251231',
                        '20260331', '20260630', '20260930'])
    if args.section in ('all', 'valuation'):
        valuation(pro)
    if args.section in ('all', 'dividend'):
        divs_df = dividends(pro)
    else:
        divs_df = None

    if args.section in ('all', 'fcf'):
        # 年末市值（用 daily_basic 每年最后一个交易日）
        hist = pro.daily_basic(ts_code=CODE, start_date='20210101', end_date='20251231',
                               fields='trade_date,close,total_mv')
        hist['trade_date'] = pd.to_datetime(hist['trade_date'])
        hist['y'] = hist['trade_date'].dt.year
        mv_by_year = {int(y): float(g.sort_values('trade_date').iloc[-1]['total_mv']) / 1e4
                      for y, g in hist.groupby('y')}
        # TTM 口径（2025FY - 2025前三季 + 2026前三季）
        def get(tbl, period, field):
            df = tbl(ts_code=CODE, period=period, fields=f'ts_code,end_date,{field}')
            return float(df.iloc[0][field]) if df is not None and not df.empty and pd.notna(df.iloc[0][field]) else 0.0

        inc = lambda **kw: pro.income(**kw)
        cfl = lambda **kw: pro.cashflow(**kw)
        bs_ = lambda **kw: pro.balancesheet(**kw)
        ocf_ttm = (get(cfl, '20251231', 'n_cashflow_act') - get(cfl, '20250930', 'n_cashflow_act')
                   + get(cfl, '20260930', 'n_cashflow_act')) / 1e8
        capex_ttm = (get(cfl, '20251231', 'c_pay_acq_const_fiolta') - get(cfl, '20250930', 'c_pay_acq_const_fiolta')
                     + get(cfl, '20260930', 'c_pay_acq_const_fiolta')) / 1e8
        rev_ttm = (get(inc, '20251231', 'total_revenue') - get(inc, '20250930', 'total_revenue')
                   + get(inc, '20260930', 'total_revenue')) / 1e8
        nap_ttm = (get(inc, '20251231', 'n_income_attr_p') - get(inc, '20250930', 'n_income_attr_p')
                   + get(inc, '20260930', 'n_income_attr_p')) / 1e8
        cash = get(bs_, '20260930', 'money_cap') / 1e8
        int_debt = (get(bs_, '20260930', 'st_borr') + get(bs_, '20260930', 'lt_borr')
                    + get(bs_, '20260930', 'non_cur_liab_due_1y') + get(bs_, '20260930', 'lease_liab')) / 1e8
        shares = get(bs_, '20260930', 'total_share') / 1e8
        cur = dict(price=price, mv=mv, rev=rev_ttm, nap=nap_ttm, ocf=ocf_ttm, capex=capex_ttm,
                   fcf=ocf_ttm - capex_ttm, ev=mv + int_debt - cash, net_cash=cash - int_debt,
                   shares=shares, dps=0.50)
        fcf_ev(yearly, mv_by_year, cur)

        divs = {2020: 0.26, 2021: 0.00, 2022: 0.30, 2023: 0.40, 2024: 0.30, 2025: 0.50}
        dupont(yearly, divs, mv_by_year)

    if args.section in ('all', 'peers'):
        peers(pro)


if __name__ == '__main__':
    main()
