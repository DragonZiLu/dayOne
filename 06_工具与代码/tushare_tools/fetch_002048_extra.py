#!/usr/bin/env python3
"""宁波华翔(002048.SZ) 补充数据：估值分位/资产负债表明细/有息负债/研发/股东/股价"""
import sys, json
from pathlib import Path

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro, rate_limit_wait

CODE = '002048.SZ'
OUT = _PROJ / 'cache' / '002048.SZ_extra.json'

BS_FIELDS = ('ts_code,ann_date,end_date,report_type,total_assets,total_liab,total_hldr_eqy_exc_min_int,'
             'money_cap,accounts_receiv,inventories,acct_payable,goodwill,st_borr,lt_borrow,bond_payable,'
             'st_bonds_payable,lt_payable,lease_liab,notes_payable,adv_receipts,contract_liab')
INC_FIELDS = 'ts_code,ann_date,end_date,report_type,revenue,oper_cost,rd_exp,sell_exp,admin_exp,fin_exp,n_income_attr_p,net_profit'


def pick(df, end_date):
    if df is None or df.empty:
        return None
    d = df.copy()
    d['ed'] = d['end_date'].astype(str).str.replace('-', '', regex=False).str[:8]
    rows = d[(d['ed'] == end_date) & (d['report_type'] == '1')]
    if rows.empty:
        rows = d[d['ed'] == end_date]
    if rows.empty:
        return None
    rows = rows.sort_values('ann_date', ascending=False)
    r = rows.iloc[0]
    return {k: (v.item() if hasattr(v, 'item') else v) for k, v in r.items()}


def main():
    pro = init_pro()
    data = {}

    # 1. 估值序列（近5年+）
    print('1️⃣ 估值序列...')
    try:
        db = pro.daily_basic(ts_code=CODE, start_date='20190101', end_date='20260902',
                             fields='ts_code,trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,turnover_rate')
        data['daily_basic'] = db.to_dict('records') if db is not None else None
        print(f'    {0 if db is None else len(db)} 行')
    except Exception as e:
        print('  ⚠️ daily_basic:', e)
    rate_limit_wait()

    # 2. 资产负债表 / 利润表明细（2021-2025年报 + 2026中报）
    print('2️⃣ 报表明细...')
    periods = ['20211231', '20221231', '20231231', '20241231', '20251231', '20260630']
    bs, inc = {}, {}
    for p in periods:
        rate_limit_wait()
        try:
            d = pro.balancesheet(ts_code=CODE, period=p, fields=BS_FIELDS)
            bs[p] = pick(d, p)
        except Exception as e:
            print('  ⚠️ bs', p, e)
        rate_limit_wait()
        try:
            d = pro.income(ts_code=CODE, period=p, fields=INC_FIELDS)
            inc[p] = pick(d, p)
        except Exception as e:
            print('  ⚠️ inc', p, e)
        r = inc.get(p) or {}
        b = bs.get(p) or {}
        f = lambda x: round(x / 1e8, 2) if isinstance(x, (int, float)) else None
        print(f'    {p}: rev={f(r.get("revenue"))} rd={f(r.get("rd_exp"))} gw={f(b.get("goodwill"))} '
              f'st_borr={f(b.get("st_borr"))} lt_borr={f(b.get("lt_borrow"))} bond={f(b.get("bond_payable"))}')
    data['balance_detail'], data['income_detail'] = bs, inc

    # 3. 十大股东（最新）
    print('3️⃣ 十大股东...')
    try:
        rate_limit_wait()
        th = pro.top10_holders(ts_code=CODE, period='20260630',
                               fields='ts_code,ann_date,end_date,holder_name,hold_amount,hold_ratio')
        data['top10_holders'] = th.to_dict('records') if th is not None else None
        print(f'    {0 if th is None else len(th)} 行')
    except Exception as e:
        print('  ⚠️ top10:', e)

    # 4. 十大流通股东
    print('4️⃣ 十大流通股东...')
    try:
        rate_limit_wait()
        tf = pro.top10_floatholders(ts_code=CODE, period='20260630',
                                    fields='ts_code,ann_date,end_date,holder_name,hold_amount,hold_ratio')
        data['top10_float'] = tf.to_dict('records') if tf is not None else None
        print(f'    {0 if tf is None else len(tf)} 行')
    except Exception as e:
        print('  ⚠️ top10f:', e)

    # 5. 股价（近3年后复权）
    print('5️⃣ 股价...')
    try:
        rate_limit_wait()
        px = pro.daily(ts_code=CODE, start_date='20210901', end_date='20260902',
                       fields='ts_code,trade_date,open,high,low,close,vol,amount')
        data['daily'] = px.to_dict('records') if px is not None else None
        print(f'    {0 if px is None else len(px)} 行')
    except Exception as e:
        print('  ⚠️ daily:', e)

    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    print(f'\n💾 已保存: {OUT}')


if __name__ == '__main__':
    main()
