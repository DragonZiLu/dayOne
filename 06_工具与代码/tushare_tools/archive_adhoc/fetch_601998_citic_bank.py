#!/usr/bin/env python3
"""中信银行（601998.SH）研究数据拉取：HTTPS 直连 Tushare。

输出:
  cache/601998.SH_bank_data.json
  含: basic / quote / hist_daily_basic(2016起) / annual(2016-2025) / quarterly(2025Q3-2026Q3)
      / dividend / peers(9家同业估值+2025年报+2026Q3指标)
"""
import json
import sys
import time
from pathlib import Path

import requests

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
import config  # noqa: E402

URL = 'https://api.waditu.com'
TOKEN = config.tushare_cfg.token
OUT = _PROJ / 'cache'


def api(name, fields='', **params):
    payload = {'api_name': name, 'token': TOKEN, 'params': params, 'fields': fields}
    for i in range(4):
        try:
            r = requests.post(URL, json=payload, timeout=30)
            j = r.json()
            if j.get('code') != 0:
                raise RuntimeError(f"{name} {params}: {j.get('msg')}")
            d = j['data']
            return [dict(zip(d['fields'], it)) for it in d['items']]
        except Exception as e:
            if i == 3:
                raise
            print(f'  retry {name} ({e})')
            time.sleep(1 + i)


def yi(v, nd=2):
    try:
        return round(float(v) / 1e8, nd)
    except (TypeError, ValueError):
        return None


CODE = '601998.SH'
data = {}

data['basic'] = api('stock_basic', 'ts_code,name,area,industry,market,list_date,exchange',
                    ts_code=CODE)[0]

# 最新估值（回溯最近交易日）
latest_trade = None
for d in ['20261201', '20261128', '20261127', '20261126', '20261125', '20261124', '20261121']:
    rows = api('daily_basic', 'ts_code,trade_date,close,turnover_rate,pe,pe_ttm,pb,dv_ttm,ps_ttm,total_share,total_mv,circ_mv',
               ts_code=CODE, trade_date=d)
    if rows:
        data['quote'] = rows[0]
        latest_trade = rows[0]['trade_date']
        break

# 估值序列（2016 起，日频；分析时降采样）
hist = api('daily_basic', 'trade_date,close,pe_ttm,pb,dv_ttm,total_mv',
           ts_code=CODE, start_date='20160101', end_date='20261201')
hist.sort(key=lambda x: x['trade_date'])
data['hist_daily_basic'] = hist

# 股价
px = api('daily', 'ts_code,trade_date,close,vol,amount', ts_code=CODE,
         start_date='20250101', end_date='20261201')
px.sort(key=lambda x: x['trade_date'])
data['price'] = px

YEARS = [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025]
INC = ('ts_code,end_date,report_type,revenue,total_revenue,int_income,int_exp,n_commis_income,'
       'n_oth_income,invest_income,fv_value_chg_gain,oth_b_income,n_income,operate_profit,'
       'total_profit,income_tax,n_income_attr_p,sell_exp,admin_exp,oper_cost,credit_impa_loss,'
       'assets_impair_loss,comm_exp')
CF = 'ts_code,end_date,n_cashflow_act'
BAL = ('ts_code,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,'
       'total_hldr_eqy_exc_min_int,total_share,minority_int,depos,loanto_oth_bank_fi,'
       'debt_to_assets')
FINA = ('ts_code,end_date,roe,roe_dt,roa,eps,bps,netprofit_yoy,netprofit_margin,debt_to_assets,'
        'ocf_to_revenue,ocf_to_or,equity_yoy,assets_yoy,profit_dedt')

data['annual'] = {}
for y in YEARS:
    p = f'{y}1231'
    inc = api('income', INC, ts_code=CODE, period=p)
    bal = api('balancesheet', BAL, ts_code=CODE, period=p)
    cf = api('cashflow', CF, ts_code=CODE, period=p)
    fin = api('fina_indicator', FINA, ts_code=CODE, period=p)
    data['annual'][str(y)] = {
        'income': inc[0] if inc else None,
        'balance': bal[0] if bal else None,
        'cashflow': cf[0] if cf else None,
        'fina': fin[0] if fin else None,
    }
    i0 = inc[0] if inc else {}
    f0 = fin[0] if fin else {}
    print(f'  {y}: 营收={yi(i0.get("revenue"))}亿 净利={yi(i0.get("n_income_attr_p"))}亿 '
          f'ROE={f0.get("roe")} EPS={f0.get("eps")} BPS={f0.get("bps")}')

# 季报（同比需要的去年同期一并取）
data['quarterly'] = {}
for p in ['20250331', '20250630', '20250930', '20251231',
          '20260331', '20260630', '20260930']:
    inc = api('income', INC, ts_code=CODE, period=p)
    bal = api('balancesheet', BAL, ts_code=CODE, period=p)
    fin = api('fina_indicator', FINA, ts_code=CODE, period=p)
    data['quarterly'][p] = {
        'income': inc[0] if inc else None,
        'balance': bal[0] if bal else None,
        'fina': fin[0] if fin else None,
    }
    i0 = inc[0] if inc else {}
    print(f'  {p}: 营收={yi(i0.get("revenue"))}亿 净利={yi(i0.get("n_income_attr_p"))}亿')

# 分红
div = api('dividend', 'ts_code,end_date,ann_date,div_proc,stk_div,cash_div,cash_div_tax,div_paydate',
          ts_code=CODE)
div.sort(key=lambda x: (x.get('end_date') or ''))
data['dividend'] = div

# 同业
PEERS = ['600036.SH', '601166.SH', '600000.SH', '600016.SH', '601818.SH',
         '000001.SZ', '601916.SH', '601398.SH', '601328.SH']
peers = {'quote_date': latest_trade, 'rows': {}}
for c in PEERS:
    q = api('daily_basic', 'ts_code,trade_date,close,pe_ttm,pb,dv_ttm,total_share,total_mv',
            ts_code=c, trade_date=latest_trade)
    fin = api('fina_indicator', FINA, ts_code=c, period='20260930')
    fin25 = api('fina_indicator', FINA, ts_code=c, period='20251231')
    inc25 = api('income', INC, ts_code=c, period='20251231')
    inc26 = api('income', INC, ts_code=c, period='20260930')
    name = api('stock_basic', 'ts_code,name,industry', ts_code=c)
    peers['rows'][c] = {
        'name': name[0]['name'] if name else c,
        'quote': q[0] if q else None,
        'fina_2026Q3': fin[0] if fin else None,
        'fina_2025': fin25[0] if fin25 else None,
        'income_2025': inc25[0] if inc25 else None,
        'income_2026Q3': inc26[0] if inc26 else None,
    }
    print(f'  同行 {c} {peers["rows"][c]["name"]}: '
          f'PB={(q[0] or {}).get("pb")} PE={(q[0] or {}).get("pe_ttm")}')
data['peers'] = peers

out = OUT / '601998.SH_bank_data.json'
out.write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str))
print(f'\n✅ 已写入 {out}')
