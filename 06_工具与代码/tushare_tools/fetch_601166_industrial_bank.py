#!/usr/bin/env python3
"""兴业银行（601166.SH）研究数据拉取：走 HTTPS 直连 Tushare（http 端点被环境拦截）。

输出:
  cache/601166.SH_bank_data.json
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
            r = requests.post(URL, json=payload, timeout=40)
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


CODE = '601166.SH'
data = {}

data['basic'] = api('stock_basic', 'ts_code,name,area,industry,market,list_date,exchange,act_name',
                    ts_code=CODE)[0]

# 最新估值（回溯最近交易日）
for d in ['20261128', '20261127', '20261126', '20261125', '20261124', '20261121']:
    rows = api('daily_basic', 'ts_code,trade_date,close,turnover_rate,pe,pe_ttm,pb,dv_ttm,ps_ttm,total_share,float_share,total_mv,circ_mv',
               ts_code=CODE, trade_date=d)
    if rows:
        data['quote'] = rows[0]
        break

# 5 年 PB/PE 序列
hist = api('daily_basic', 'trade_date,close,pe_ttm,pb,dv_ttm,total_mv',
           ts_code=CODE, start_date='20190101', end_date='20261130')
hist.sort(key=lambda x: x['trade_date'])
data['hist_daily_basic'] = hist

# 股价
px = api('daily', 'ts_code,trade_date,close,vol,amount', ts_code=CODE, start_date='20250101', end_date='20261130')
px.sort(key=lambda x: x['trade_date'])
data['price'] = px

YEARS = [2019, 2020, 2021, 2022, 2023, 2024, 2025]
INC = ('ts_code,end_date,report_type,revenue,total_revenue,int_income,int_exp,net_int_income,'
       'comm_income,n_commis_income,commission_income,operate_profit,total_profit,income_tax,n_income,'
       'n_income_attr_p,sell_exp,admin_exp,oper_cost')
CF = 'ts_code,end_date,n_cashflow_act,c_fr_sale_sg,c_paid_goods_srv'
BAL = ('ts_code,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,total_hldr_eqy_exc_min_int,'
       'money_cap,loan_adv_strc,deposit_strc,debt_to_assets,fix_assets')
FINA = ('ts_code,end_date,roe,roe_dt,roe_waa,roa,eps,bps,netprofit_yoy,netprofit_margin,debt_to_assets,'
        'ocf_to_revenue,equity_yoy,assets_yoy,tr_yoy,or_yoy,q_profit_yoy,q_sales_yoy')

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
    print(f'  {y}: 营收={yi((inc[0] or {}).get("revenue"))}亿 净利={yi((inc[0] or {}).get("n_income_attr_p"))}亿 '
          f'总资产={yi((bal[0] or {}).get("total_assets"))} ROE={((fin[0] or {}).get("roe"))}')

# 季报
QPERIODS = ['20240331', '20240630', '20240930', '20241231',
            '20250331', '20250630', '20250930', '20251231',
            '20260331', '20260630', '20260930']
data['quarterly'] = {}
for p in QPERIODS:
    inc = api('income', INC, ts_code=CODE, period=p)
    bal = api('balancesheet', BAL, ts_code=CODE, period=p)
    fin = api('fina_indicator', FINA, ts_code=CODE, period=p)
    data['quarterly'][p] = {
        'income': inc[0] if inc else None,
        'balance': bal[0] if bal else None,
        'fina': fin[0] if fin else None,
    }
    print(f'  {p}: 营收={yi((inc[0] or {}).get("revenue"))}亿 净利={yi((inc[0] or {}).get("n_income_attr_p"))}亿')

# 分红
div = api('dividend', 'ts_code,end_date,ann_date,div_proc,stk_div,cash_div,cash_div_tax,div_paydate,base_share',
          ts_code=CODE)
data['dividend'] = div

# 同行
PEERS = ['600036.SH', '600000.SH', '601998.SH', '601818.SH', '000001.SZ', '600016.SH', '600015.SH',
         '601169.SH', '601229.SH', '601009.SH', '601166.SH']
peers = {'quote_date': data['quote']['trade_date'], 'rows': {}}
for c in PEERS:
    q = api('daily_basic', 'ts_code,trade_date,close,pe_ttm,pb,dv_ttm,total_share,total_mv',
            ts_code=c, trade_date=data['quote']['trade_date'])
    fin = api('fina_indicator', FINA, ts_code=c, period='20260930')
    fin25 = api('fina_indicator', FINA, ts_code=c, period='20251231')
    name = api('stock_basic', 'ts_code,name,industry', ts_code=c)
    # 2026 年初以来涨跌幅
    p0 = api('daily', 'ts_code,trade_date,close', ts_code=c, start_date='20260101', end_date='20260115')
    p0.sort(key=lambda x: x['trade_date'])
    peers['rows'][c] = {
        'name': name[0]['name'] if name else c,
        'quote': q[0] if q else None,
        'fina_2026Q3': fin[0] if fin else None,
        'fina_2025': fin25[0] if fin25 else None,
        'y2026_first_close': p0[0]['close'] if p0 else None,
    }
    print(f'  同行 {c} {peers["rows"][c]["name"]}: PB={(q[0] or {}).get("pb")} PE={(q[0] or {}).get("pe_ttm")}')
data['peers'] = peers

out = OUT / '601166.SH_bank_data.json'
out.write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str))
print(f'\n✅ 已写入 {out}')
