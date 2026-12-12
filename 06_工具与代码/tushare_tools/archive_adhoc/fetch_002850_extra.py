#!/usr/bin/env python3
"""科达利(002850.SZ) 补充数据：年末市值/PE-PB历史分位/有息负债明细/分红明细/同行财务。

输出：cache/002850_extra.json
"""
import sys
import json
import time
from pathlib import Path

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro, rate_limit_wait

TS = '002850.SZ'


def to_rec(df):
    if df is None or df.empty:
        return []
    return df.to_dict('records')


def main():
    pro = init_pro()
    out = {'ts_code': TS}

    # 1) 日行情+估值历史（用于年末市值与 PE/PB 分位）
    print('1) daily_basic 历史...')
    frames = []
    for s, e in [('20200101', '20221231'), ('20230101', '20241231'), ('20250101', '20261027')]:
        rate_limit_wait()
        df = pro.daily_basic(ts_code=TS, start_date=s, end_date=e,
                             fields='ts_code,trade_date,close,total_share,total_mv,circ_mv,pe_ttm,pb,ps_ttm,dv_ttm')
        if df is not None and not df.empty:
            frames.append(df)
    import pandas as pd
    px = pd.concat(frames).sort_values('trade_date') if frames else pd.DataFrame()
    out['daily_basic'] = to_rec(px)
    print(f'   {len(px)} 行, {px["trade_date"].min()} ~ {px["trade_date"].max()}' if len(px) else '   空')

    # 2) 年末市值
    print('2) 年末市值...')
    yend = {}
    for y in range(2020, 2026):
        sub = px[px['trade_date'].astype(str).str.startswith(str(y))]
        if len(sub):
            r = sub.iloc[-1]
            yend[str(y)] = {'trade_date': str(r['trade_date']), 'close': float(r['close']),
                            'total_mv_wan': float(r['total_mv']), 'total_share_wan': float(r['total_share']),
                            'pe_ttm': float(r['pe_ttm']) if r['pe_ttm'] == r['pe_ttm'] else None,
                            'pb': float(r['pb']) if r['pb'] == r['pb'] else None}
            print(f'   {y}-12 收盘 {r["close"]} 市值 {float(r["total_mv"])/1e4:.1f}亿 PE {r["pe_ttm"]} PB {r["pb"]}')
    out['year_end_mv'] = yend

    # 3) 有息负债明细 + 更多资产负债科目
    print('3) 有息负债明细...')
    bal_fields = ('ts_code,ann_date,end_date,st_borr,lt_borr,bond_payable,non_cur_liab_due_in1y,'
                  'st_bonds_payable,lt_payable,total_cur_liab,total_ncl,total_liab,'
                  'accounts_payable,notes_payable,advance_receipts,contract_liab,inventories,'
                  'total_hldr_eqy_exc_min_int,total_assets,money_cap,trad_asset')
    debt = {}
    for y in range(2020, 2026):
        for p in [f'{y}1231', f'{y}0630']:
            rate_limit_wait()
            try:
                df = pro.balancesheet(ts_code=TS, period=p, fields=bal_fields)
            except Exception as ex:
                print(f'   ⚠️ {p}: {ex}')
                continue
            if df is None or df.empty:
                continue
            df = df.sort_values('ann_date', ascending=False)
            row = df.iloc[0]
            key = f'{y}{"1231" if p.endswith("1231") else "0630"}'
            def _num(v):
                if v != v or v is None:
                    return None
                try:
                    return float(v)
                except (TypeError, ValueError):
                    return v
            debt[key] = {k: _num(row[k]) for k in row.index}
        print(f'   {y}: st_borr={debt.get(f"{y}1231",{}).get("st_borr")} lt_borr={debt.get(f"{y}1231",{}).get("lt_borr")} bond={debt.get(f"{y}1231",{}).get("bond_payable")}')
    out['balance_detail'] = debt

    # 4) 分红明细
    print('4) 分红明细...')
    rate_limit_wait()
    try:
        dv = pro.dividend(ts_code=TS, fields='ts_code,end_date,ann_date,div_proc,stk_div,stk_bo_rate,stk_co_rate,cash_div,cash_div_tax,record_date,ex_date,pay_date,div_listdate,base_date,base_share')
        out['dividend'] = to_rec(dv)
        print(f'   {len(out["dividend"])} 条')
    except Exception as e:
        print(f'   ⚠️ {e}')

    # 5) 同行财务
    print('5) 同行财务...')
    peers = ['300953.SZ', '300382.SZ', '301587.SZ', '301210.SZ', '002600.SZ']
    pf = {}
    for c in peers:
        pf[c] = {}
        for y in [2024, 2025]:
            rate_limit_wait()
            try:
                inc = pro.income(ts_code=c, period=f'{y}1231',
                                 fields='ts_code,end_date,revenue,n_income_attr_p,operate_profit')
                fin = pro.fina_indicator(ts_code=c, period=f'{y}1231',
                                         fields='ts_code,end_date,roe,grossprofit_margin,netprofit_margin,debt_to_assets,eps')
            except Exception as ex:
                print(f'   ⚠️ {c} {y}: {ex}')
                continue
            rec = {'income': to_rec(inc)[-1] if inc is not None and not inc.empty else None,
                   'fina': to_rec(fin)[-1] if fin is not None and not fin.empty else None}
            pf[c][str(y)] = rec
            print(f'   {c} {y}: 营收={rec["income"].get("revenue") if rec["income"] else None} 归母={rec["income"].get("n_income_attr_p") if rec["income"] else None} ROE={rec["fina"].get("roe") if rec["fina"] else None}')
    out['peers_fin'] = pf

    # 6) 十大股东（最新）
    print('6) 十大股东...')
    try:
        rate_limit_wait()
        th = pro.top10_holders(ts_code=TS, fields='ts_code,end_date,ann_date,holder_name,hold_amount,hold_ratio')
        if th is not None and not th.empty:
            th = th.sort_values(['end_date', 'ann_date'], ascending=False)
            latest = th.iloc[0]['end_date']
            out['top10'] = to_rec(th[th['end_date'] == latest])
            print(f'   {latest}: {len(out["top10"])} 位')
    except Exception as e:
        print(f'   ⚠️ {e}')

    # 7) 股东户数趋势
    print('7) 股东户数...')
    try:
        rate_limit_wait()
        hn = pro.holder_number(ts_code=TS, fields='ts_code,end_date,ann_date,holder_num')
        out['holder_num'] = to_rec(hn.sort_values('end_date') if hn is not None and not hn.empty else None)
        print(f'   {len(out["holder_num"])} 期')
    except Exception as e:
        print(f'   ⚠️ {e}')

    # 8) 主营构成
    print('8) 主营构成...')
    try:
        rate_limit_wait()
        mc = pro.fina_mainbz(ts_code=TS, period='20251231', type='P')
        out['mainbz'] = to_rec(mc)
        print(f'   {len(out["mainbz"])} 项')
    except Exception as e:
        print(f'   ⚠️ {e}')

    out_path = _PROJ / 'cache' / '002850_extra.json'
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1, default=str)
    print(f'\n💾 {out_path}')


if __name__ == '__main__':
    main()
