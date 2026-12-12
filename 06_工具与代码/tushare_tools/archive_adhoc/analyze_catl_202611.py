#!/usr/bin/env python3
"""宁德时代(300750.SZ) 2026-11 深度调研数据计算。

输出：估值分位 / 单季财务 / 现金流质量 / 有息负债 / 分红 / 同行对比
"""
import sys
import json
import time
from pathlib import Path

import pandas as pd

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro  # noqa: E402

TS = '300750.SZ'
OUT = _PROJ / 'output' / 'catl_202611'
OUT.mkdir(parents=True, exist_ok=True)


def to_native(o):
    if hasattr(o, 'item'):
        try:
            return o.item()
        except Exception:
            return o
    return o


def save(name, obj):
    p = OUT / f'{name}.json'
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, default=str)
    print(f'  💾 {p}')


def main():
    pro = init_pro()
    res = {}

    # ---------- 1. 估值分位 ----------
    print('\n1️⃣ 估值分位(daily_basic 近5年)...')
    frames = []
    for start, end in [('20210101', '20231231'), ('20240101', '20261113')]:
        time.sleep(0.4)
        df = pro.daily_basic(
            ts_code=TS, start_date=start, end_date=end,
            fields='trade_date,close,turnover_rate,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,circ_mv,total_share,float_share,free_share')
        if df is not None and not df.empty:
            frames.append(df)
    db = pd.concat(frames).sort_values('trade_date').reset_index(drop=True)
    db['trade_date'] = pd.to_datetime(db['trade_date'])
    db.to_csv(OUT / 'daily_basic.csv', index=False)

    last = db.iloc[-1]
    print(f'  最新 {last["trade_date"].date()} 收盘 {last["close"]} PE {last["pe_ttm"]:.2f} PB {last["pb"]:.2f} '
          f'股息率 {last["dv_ttm"]:.2f}% 总市值 {last["total_mv"]/1e4:.0f}亿 总股本 {last["total_share"]/1e4:.2f}亿股')

    pct = {}
    for col in ['pe_ttm', 'pb', 'ps_ttm', 'dv_ttm']:
        s = db[col].dropna()
        pct[col] = {
            'current': float(last[col]),
            'pct_5y': float((s <= last[col]).mean() * 100),
            'min': float(s.min()), 'max': float(s.max()),
            'median': float(s.median()),
            'mean': float(s.mean()),
            'p10': float(s.quantile(0.1)), 'p90': float(s.quantile(0.9)),
        }
    # 分位口径按日期（每日一个点）
    res['valuation_percentile'] = pct
    for k, v in pct.items():
        print(f'  {k}: 当前 {v["current"]:.2f} | 5年分位 {v["pct_5y"]:.1f}% | 中位 {v["median"]:.2f} | '
              f'区间 [{v["min"]:.2f}, {v["max"]:.2f}] | P10 {v["p10"]:.2f} P90 {v["p90"]:.2f}')

    # 近3年分位对照
    db3 = db[db['trade_date'] >= '2023-11-14']
    pct3 = {}
    for col in ['pe_ttm', 'pb', 'dv_ttm']:
        s = db3[col].dropna()
        pct3[col] = float((s <= last[col]).mean() * 100)
    res['valuation_percentile_3y'] = pct3
    print(f'  近3年分位: {pct3}')

    # ---------- 2. 股价走势 ----------
    print('\n2️⃣ 股价走势...')
    px = pro.daily(ts_code=TS, start_date='20240101', end_date='20261113')
    px['trade_date'] = pd.to_datetime(px['trade_date'])
    px = px.sort_values('trade_date').reset_index(drop=True)
    px.to_csv(OUT / 'daily_price.csv', index=False)

    def window_stat(days, label):
        sub = px[px['trade_date'] >= (px['trade_date'].max() - pd.Timedelta(days=days))]
        hi = sub['high'].max()
        lo = sub['low'].min()
        return {
            'window': label, 'high': float(hi), 'low': float(lo),
            'high_date': str(sub.loc[sub['high'].idxmax(), 'trade_date'].date()),
            'low_date': str(sub.loc[sub['low'].idxmin(), 'trade_date'].date()),
            'from_high': float(last['close'] / hi - 1) * 100,
            'from_low': float(last['close'] / lo - 1) * 100,
        }

    stats = [window_stat(365, '52周'), window_stat(730, '2年'), window_stat(1800, '5年')]
    res['price_stats'] = stats
    for s in stats:
        print(f'  {s["window"]}: 高 {s["high"]} ({s["high_date"]}) 低 {s["low"]} ({s["low_date"]}) | '
              f'现价距高 {s["from_high"]:.1f}% 距低 {s["from_low"]:+.1f}%')

    ytd = px[px['trade_date'] >= '2026-01-01']
    res['ytd_return'] = float(last['close'] / ytd.iloc[0]['close'] - 1) * 100
    print(f'  YTD: {res["ytd_return"]:+.1f}%（年初 {ytd.iloc[0]["close"]} → 现 {last["close"]}）')

    # ---------- 3. 单季财务 ----------
    print('\n3️⃣ 单季财务(income 累计差分)...')
    inc = pro.income(ts_code=TS, start_date='20230101', end_date='20261113',
                     fields='ts_code,ann_date,end_date,total_revenue,oper_cost,operate_profit,total_profit,'
                            'n_income,n_income_attr_p,sell_exp,admin_exp,rd_exp,fin_exp,invest_income')
    inc = inc.drop_duplicates(['end_date'], keep='first').sort_values('end_date')
    inc['end_date'] = inc['end_date'].astype(str)
    inc = inc[inc['end_date'].str[-4:].isin(['0331', '0630', '0930', '1231'])]
    inc.to_csv(OUT / 'income_cum.csv', index=False)

    # 取最近 10 期（含 2025/2026 全部）
    recent = inc[inc['end_date'] >= '20250331'].copy()
    rows = []
    for y in [2025, 2026]:
        yy = recent[recent['end_date'].str.startswith(str(y))].sort_values('end_date')
        prev_rev = prev_np = prev_cost = prev_op = 0.0
        for _, r in yy.iterrows():
            q = {'2025': 1, '2026': 1}
            qn = {'0331': 1, '0630': 2, '0930': 3, '1231': 4}[r['end_date'][-4:]]
            rev = (r['total_revenue'] - prev_rev) / 1e8
            np_ = (r['n_income_attr_p'] - prev_np) / 1e8
            cost = (r['oper_cost'] - prev_cost) / 1e8
            op = (r['operate_profit'] - prev_op) / 1e8
            rows.append({
                'period': f'{y}Q{qn}', 'end_date': r['end_date'],
                'revenue': rev, 'n_income_attr': np_, 'oper_profit': op,
                'gross_margin': (rev - cost) / rev * 100 if rev else None,
                'net_margin': np_ / rev * 100 if rev else None,
                'op_margin': op / rev * 100 if rev else None,
            })
            prev_rev, prev_np, prev_cost, prev_op = r['total_revenue'], r['n_income_attr_p'], r['oper_cost'], r['operate_profit']
    res['quarterly'] = rows
    print(f'  {"期":<8}{"营收":>10}{"归母":>10}{"毛利率":>9}{"净利率":>9}{"营业利润率":>11}')
    for r in rows:
        print(f'  {r["period"]:<8}{r["revenue"]:>10.0f}{r["n_income_attr"]:>10.1f}'
              f'{r["gross_margin"]:>8.2f}%{r["net_margin"]:>8.2f}%{r["op_margin"]:>10.2f}%')

    # ---------- 4. 现金流 ----------
    print('\n4️⃣ 现金流与 FCF...')
    cf = pro.cashflow(ts_code=TS, start_date='20200101', end_date='20261113',
                      fields='ts_code,end_date,n_cashflow_act,c_pay_acq_const_fiolta,'
                             'c_fr_sale_sg,c_paid_goods_srv,n_cashflow_inv_act,n_cashflow_fnc_act,'
                             'depr_fa_coga_dpba,amort_intang_assets')
    cf = cf.drop_duplicates(['end_date'], keep='first').sort_values('end_date')
    cf['end_date'] = cf['end_date'].astype(str)
    cf_ann = cf[cf['end_date'].str.endswith('1231')]
    cf_ann.to_csv(OUT / 'cashflow_annual.csv', index=False)
    res['cashflow_annual'] = []
    for _, r in cf_ann[cf_ann['end_date'] >= '20200101'].iterrows():
        ocf = r['n_cashflow_act'] / 1e8
        capex = r['c_pay_acq_const_fiolta'] / 1e8
        res['cashflow_annual'].append({
            'year': r['end_date'][:4], 'ocf': ocf, 'capex': capex, 'fcf': ocf - capex,
        })
        print(f'  {r["end_date"][:4]}: OCF {ocf:.0f}亿 CAPEX {capex:.0f}亿 FCF {ocf-capex:.0f}亿')

    # 最新 9M 对比
    cf_q = cf[cf['end_date'].isin(['20260930', '20250930'])]
    for _, r in cf_q.iterrows():
        print(f'  {r["end_date"]}: OCF {r["n_cashflow_act"]/1e8:.0f}亿 CAPEX {r["c_pay_acq_const_fiolta"]/1e8:.0f}亿 '
              f'FCF {(r["n_cashflow_act"]-r["c_pay_acq_const_fiolta"])/1e8:.0f}亿')
        res.setdefault('cashflow_9m', {})[r['end_date']] = {
            'ocf': r['n_cashflow_act'] / 1e8, 'capex': r['c_pay_acq_const_fiolta'] / 1e8,
            'fcf': (r['n_cashflow_act'] - r['c_pay_acq_const_fiolta']) / 1e8,
        }

    # ---------- 5. 有息负债 & 现金 ----------
    print('\n5️⃣ 资产负债表(有息负债)...')
    bs = pro.balancesheet(ts_code=TS, start_date='20200101', end_date='20261113',
                          fields='ts_code,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,'
                                 'money_cap,trad_fin_asset,notes_receiv,accounts_receiv,inventories,'
                                 'st_borr,lt_borr,bond_payable,notes_payable,accounts_payable,'
                                 'fix_assets,cip,goodwill,total_cur_assets,total_cur_liab')
    bs = bs.drop_duplicates(['end_date'], keep='first').sort_values('end_date')
    bs['end_date'] = bs['end_date'].astype(str)
    bs.to_csv(OUT / 'balancesheet.csv', index=False)
    print('  ' + bs.columns.tolist().__str__())

    def bs_row(ed):
        r = bs[bs['end_date'] == ed]
        if r.empty:
            return None
        r = r.iloc[0]
        interest_debt = sum(float(r.get(c) or 0) for c in ['st_borr', 'lt_borr', 'bond_payable'])
        cash = float(r.get('money_cap') or 0) + float(r.get('trad_fin_asset') or 0)
        return {
            'end_date': ed,
            'total_assets': r['total_assets'] / 1e8, 'total_liab': r['total_liab'] / 1e8,
            'equity': r['total_hldr_eqy_inc_min_int'] / 1e8 if pd.notna(r.get('total_hldr_eqy_inc_min_int')) else None,
            'debt_ratio': r['total_liab'] / r['total_assets'] * 100,
            'money_cap': float(r.get('money_cap') or 0) / 1e8,
            'trad_fin': float(r.get('trad_fin_asset') or 0) / 1e8,
            'interest_debt': interest_debt / 1e8,
            'net_cash': (cash - interest_debt) / 1e8,
            'inventories': float(r.get('inventories') or 0) / 1e8,
            'fix_assets': float(r.get('fix_assets') or 0) / 1e8,
            'cip': float(r.get('cip') or 0) / 1e8,
            'accounts_receiv': float(r.get('accounts_receiv') or 0) / 1e8,
            'current_ratio': float(r.get('total_cur_assets') or 0) / float(r.get('total_cur_liab') or 1),
        }

    res['balance'] = {}
    for ed in ['20221231', '20231231', '20241231', '20251231', '20260930']:
        b = bs_row(ed)
        if b:
            res['balance'][ed] = b
            print(f'  {ed}: 负债率 {b["debt_ratio"]:.2f}% 有息负债 {b["interest_debt"]:.0f}亿 现金 {b["money_cap"]:.0f}亿 '
                  f'净现金 {b["net_cash"]:+.0f}亿 存货 {b["inventories"]:.0f}亿 流动比 {b["current_ratio"]:.2f}')

    # ---------- 6. 分红 ----------
    print('\n6️⃣ 分红...')
    div = pro.dividend(ts_code=TS,
                       fields='ts_code,end_date,ann_date,div_proc,stk_div,cash_div,cash_div_tax,base_share,div_paydate')
    div = div.sort_values('end_date')
    div.to_csv(OUT / 'dividend.csv', index=False)
    recent_div = div[div['end_date'] >= '20200101']
    print(f'  近6年 {len(recent_div)} 条')
    tot = {}
    for _, r in recent_div.iterrows():
        y = str(r['end_date'])[:4]
        proc = str(r['div_proc'])
        if proc in ('实施', '股东大会通过', '预案') and pd.notna(r['cash_div']):
            tot.setdefault(y, {})[proc] = float(r['cash_div'])
    res['dividend_by_year'] = tot
    for y in sorted(tot):
        print(f'  {y}: {tot[y]}')

    # ---------- 7. 财务指标(季度) ----------
    print('\n7️⃣ 财务指标...')
    fi = pro.fina_indicator(ts_code=TS, start_date='20230101', end_date='20261113',
                            fields='ts_code,end_date,roe,roe_dt,roa,eps,bps,grossprofit_margin,netprofit_margin,'
                                   'profit_dedt,profit_dedt_yoy,netprofit_yoy,or_yoy,debt_to_assets,'
                                   'ocf_to_revenue,ocf_to_or,assets_turn,current_ratio,quick_ratio')
    fi = fi.drop_duplicates(['end_date'], keep='first').sort_values('end_date')
    fi['end_date'] = fi['end_date'].astype(str)
    fi.to_csv(OUT / 'fina_indicator.csv', index=False)
    for _, r in fi[fi['end_date'] >= '20250630'].iterrows():
        ded = r.get('profit_dedt')
        print(f'  {r["end_date"]}: ROE {r.get("roe")} 扣非 {ded/1e8 if pd.notna(ded) else "N/A"} 亿 '
              f'毛利率 {r.get("grossprofit_margin")} 净利率 {r.get("netprofit_margin")} '
              f'营收YoY {r.get("or_yoy")} 净利YoY {r.get("netprofit_yoy")}')

    save('catl_202611', res)
    print('\n✅ 完成')


if __name__ == '__main__':
    main()
