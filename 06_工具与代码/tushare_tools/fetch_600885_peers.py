#!/usr/bin/env python3
"""宏发股份：同行估值对比 + 分红CAGR + 股本/权益变动"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro, rate_limit_wait

TS = '600885.SH'
PEERS = ['300932.SZ', '002706.SZ', '601877.SH', '600563.SH', '300124.SZ']
pro = init_pro()

# ---------- 同行估值 ----------
print("=== 同行估值(TTM) ===")
print(f"{'代码':<12}{'名称':<10}{'PE_TTM':>9}{'PB':>8}{'股息率%':>9}{'总市值亿':>10}{'ROE%':>8}{'毛利率%':>9}{'营收亿':>9}{'净利亿':>9}")
rows = []
for c in [TS] + PEERS:
    b = pro.stock_basic(ts_code=c, fields='ts_code,name,industry')
    d = pro.daily_basic(ts_code=c, trade_date='20260918',
                        fields='ts_code,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,total_share')
    f = pro.fina_indicator(ts_code=c, period='20251231',
                           fields='ts_code,roe,grossprofit_margin,netprofit_margin')
    i = pro.income(ts_code=c, period='20251231', fields='ts_code,revenue,n_income_attr_p')
    if d is None or d.empty or b is None or b.empty:
        print(f"{c} 无数据"); continue
    nm = b.iloc[0]['name']; ind = b.iloc[0]['industry']
    r = d.iloc[0]
    roe = f.iloc[0]['roe'] if f is not None and not f.empty else None
    gm = f.iloc[0]['grossprofit_margin'] if f is not None and not f.empty else None
    rev = float(i.iloc[0]['revenue']) / 1e8 if i is not None and not i.empty else None
    ni = float(i.iloc[0]['n_income_attr_p']) / 1e8 if i is not None and not i.empty else None
    print(f"{c:<12}{nm:<10}{r['pe_ttm']:>9.2f}{r['pb']:>8.2f}{r['dv_ttm']:>9.2f}{r['total_mv']/1e4:>10.1f}"
          f"{roe if roe else 0:>8.2f}{gm if gm else 0:>9.2f}{rev or 0:>9.1f}{ni or 0:>9.1f}")
    rows.append(dict(code=c, name=nm, industry=ind, pe=r['pe_ttm'], pb=r['pb'], dv=r['dv_ttm'],
                     mv=float(r['total_mv']) / 1e4, roe=roe, gm=gm, rev=rev, ni=ni,
                     price=float(r['close']), share=float(r['total_share'])))
    rate_limit_wait()

# ---------- 分红明细 ----------
print("\n=== 分红明细(按会计年度, 取最进阶进度) ===")
div = pro.dividend(ts_code=TS, fields='ts_code,end_date,ann_date,div_proc,stk_div,cash_div,cash_div_tax,base_share,div_paydate')
div['ed'] = div['end_date'].astype(str).str[:4]
order = {'预案': 1, '股东大会通过': 2, '实施': 3, '取消': 0}
div['pr'] = div['div_proc'].map(lambda x: order.get(str(x).strip(), 0))
div = div.sort_values(['ed', 'pr'])
best = div.groupby('ed').tail(1)
cash = {}
for _, r in best.iterrows():
    if r['pr'] >= 1:
        cash[r['ed']] = float(r['cash_div_tax'] or r['cash_div'] or 0)
        print(f"  {r['ed']}年度: 每股现金(税前)={r['cash_div_tax']} 进度={r['div_proc']} 基准股本(万股)={r.get('base_share')}")
print("  (含税DPS序列)", cash)

# ---------- 股本 / 权益 变动 ----------
print("\n=== 股本与归母权益变动 ===")
for ed in ['20191231', '20201231', '20211231', '20221231', '20231231', '20241231', '20251231', '20260630']:
    d = pro.daily_basic(ts_code=TS, start_date=ed, end_date=ed, fields='ts_code,trade_date,total_share,total_mv,close')
    bs = pro.balancesheet(ts_code=TS, period=ed,
                          fields='ts_code,end_date,total_assets,total_liab,total_hldr_eqy_exc_min_int,cap_rese,total_share')
    sh = float(d.iloc[0]['total_share']) / 1e4 if d is not None and not d.empty else None
    if bs is not None and not bs.empty:
        b = bs.iloc[0]
        print(f"  {ed}: 总股本={sh or float(b.get('total_share') or 0)/1e4:.2f}亿股 归母权益={float(b['total_hldr_eqy_exc_min_int'])/1e8:.2f}亿 "
              f"资本公积={float(b.get('cap_rese') or 0)/1e8:.2f}亿 总资产={float(b['total_assets'])/1e8:.2f}亿")
    rate_limit_wait()

# ---------- 金融资产/筹资现金流(看融资) ----------
print("\n=== 筹资活动现金流 ===")
for y in [2023, 2024, 2025]:
    d = pro.cashflow(ts_code=TS, period=f'{y}1231',
                     fields='ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta,'
                            'n_cashflow_fin,c_fr_borrow_pay,c_recp_borrow,c_recp_cap_contrib,'
                            'c_pay_dist_dpcp_int_exp,free_cashflow')
    if d is not None and not d.empty:
        r = d[d['end_date'].astype(str).str.replace('-', '') == f'{y}1231'].iloc[0]
        g = lambda k: float(r.get(k) or 0) / 1e8
        print(f"  {y}: 筹资净额={g('n_cashflow_fin'):.2f}亿 吸收投资={g('c_recp_cap_contrib'):.2f}亿 "
              f"取得借款={g('c_recp_borrow'):.2f}亿 偿还债务={g('c_fr_borrow_pay'):.2f}亿 分红付息={g('c_pay_dist_dpcp_int_exp'):.2f}亿")
    rate_limit_wait()

Path('cache/600885.SH_peers.json').write_text(json.dumps(rows, ensure_ascii=False, indent=1, default=str))
print("\n💾 cache/600885.SH_peers.json")
