#!/usr/bin/env python3
"""茅台 (300750.SZ) 复利机面板计算"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import pandas as pd
import tushare as ts
from config import tushare_cfg

pro = ts.pro_api(tushare_cfg.token)
TS_CODE = '300750.SZ'
START, END = '20150101', '20261231'

print('=== 拉取宁德时代数据 ===')

income = pro.income(ts_code=TS_CODE, start_date=START, end_date=END,
    fields='end_date,ann_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,'
           'income_tax,net_profit,n_income_attr_p,sell_exp,admin_exp,rd_exp,'
           'invest_income,fv_value_chg_gain,fin_exp,assets_impair_loss')
time.sleep(0.4)

balance = pro.balancesheet(ts_code=TS_CODE, start_date=START, end_date=END,
    fields='end_date,ann_date,total_assets,money_cap,accounts_receiv,notes_receiv,'
           'inventories,prepayment,acct_payable,notes_payable,adv_receipts,contract_liab,'
           'fix_assets,cip,intan_assets,goodwill,total_hldr_eqy_exc_min_int,total_share')
time.sleep(0.4)

cashflow = pro.cashflow(ts_code=TS_CODE, start_date=START, end_date=END,
    fields='end_date,ann_date,n_cashflow_act,c_pay_acq_const_fiolta,'
           'depr_fa_coga_dpba,amort_intang_assets,lta_amort_deferred_exp,stot_cash_in_fnc_act')
time.sleep(0.4)

indicator = pro.fina_indicator(ts_code=TS_CODE, start_date=START, end_date=END,
    fields='end_date,ann_date,grossprofit_margin,netprofit_margin,roe,roe_dt,roa,debt_to_assets')
time.sleep(0.4)


def _num(v):
    if v is None: return 0.0
    try:
        f = float(v); return 0.0 if pd.isna(f) else f
    except: return 0.0


def pick_annual(df):
    out = {}
    if df is None or df.empty: return out
    df = df.copy()
    df['end_date'] = df['end_date'].astype(str)
    df = df[df['end_date'].str.endswith('1231')]
    if 'ann_date' in df.columns:
        df = df.sort_values('ann_date', ascending=False)
    for _, row in df.iterrows():
        y = int(row['end_date'][:4])
        if y not in out: out[y] = row.to_dict()
    return out


inc_d  = pick_annual(income)
bal_d  = pick_annual(balance)
cf_d   = pick_annual(cashflow)
ind_d  = pick_annual(indicator)


def calc_nopat(inc):
    raw_op  = _num(inc.get('operate_profit'))
    invest  = _num(inc.get('invest_income'))
    fv      = _num(inc.get('fv_value_chg_gain'))
    core_op = raw_op - invest - fv
    tp, tax = _num(inc.get('total_profit')), _num(inc.get('income_tax'))
    rate = min(max(tax / tp, 0.0), 0.45) if tp > 0 and tax >= 0 else 0.25
    return core_op * (1 - rate), rate, core_op, raw_op, invest


def calc_ic(bal):
    ar   = _num(bal.get('accounts_receiv')) + _num(bal.get('notes_receiv'))
    inv  = _num(bal.get('inventories'))
    prep = _num(bal.get('prepayment'))
    ap   = _num(bal.get('acct_payable')) + _num(bal.get('notes_payable'))
    adv  = _num(bal.get('adv_receipts')) + _num(bal.get('contract_liab'))
    nwc  = (ar + inv + prep) - (ap + adv)
    fix  = _num(bal.get('fix_assets'))
    cip  = _num(bal.get('cip'))
    intan = _num(bal.get('intan_assets'))
    ic   = max(0.0, nwc) + fix + cip + intan
    return ic, nwc


# ---- 逐年汇总
YEARS = list(range(2016, 2026))
rows = {}

hdr = ('年份', '营收亿', '核心经营利润亿', 'NOPAT亿', 'IC亿', 'NWC亿',
       'ROIC', '毛利率', '税率', '投资收益亿')
print('\n' + ' | '.join(f'{h}' for h in hdr))
print('-' * 100)

for y in YEARS:
    inc = inc_d.get(y); bal = bal_d.get(y)
    if not inc or not bal: continue
    cf  = cf_d.get(y, {}); ind = ind_d.get(y, {})

    nopat, rate, core_op, raw_op, invest = calc_nopat(inc)
    ic, nwc = calc_ic(bal)
    rev  = _num(inc.get('revenue')) or _num(inc.get('total_revenue'))
    gm   = _num(ind.get('grossprofit_margin'))
    roic = nopat / ic if ic > 0 else None
    ocf  = _num(cf.get('n_cashflow_act'))
    capex= _num(cf.get('c_pay_acq_const_fiolta'))
    dep  = (_num(cf.get('depr_fa_coga_dpba')) + _num(cf.get('amort_intang_assets'))
            + _num(cf.get('lta_amort_deferred_exp')))
    ni   = _num(inc.get('n_income_attr_p'))
    sell = _num(inc.get('sell_exp')); admin = _num(inc.get('admin_exp'))
    fix  = _num(bal.get('fix_assets')); cip_v = _num(bal.get('cip'))

    rows[y] = dict(rev=rev, nopat=nopat, core_op=core_op, raw_op=raw_op,
                   invest=invest, ic=ic, nwc=nwc, roic=roic, gm=gm,
                   ocf=ocf, capex=capex, dep=dep, ni=ni,
                   sell=sell, admin=admin, fix=fix, cip=cip_v,
                   goodwill=_num(bal.get('goodwill')),
                   equity=_num(bal.get('total_hldr_eqy_exc_min_int')),
                   total_share=_num(bal.get('total_share')), rate=rate,
                   total_assets=_num(bal.get('total_assets')))

    print(f"{y} | {rev/1e8:7.1f} | {core_op/1e8:13.1f} | {nopat/1e8:8.1f} | "
          f"{ic/1e8:6.1f} | {nwc/1e8:7.1f} | {(roic*100 if roic else 0):6.2f}% | "
          f"{gm:5.2f}% | {rate*100:4.1f}% | {invest/1e8:9.1f}")

yr_list = sorted(rows.keys())
latest  = max(yr_list)

# ---- ROIIC
print('\n=== ROIIC ===')
for n in [3, 5]:
    by = latest - n
    if by in rows:
        dn = rows[latest]['nopat'] - rows[by]['nopat']
        di = rows[latest]['ic']    - rows[by]['ic']
        print(f'ROIIC_{n}y: dNOPAT={dn/1e8:.1f}亿  dIC={di/1e8:.1f}亿  → ', end='')
        if di > 1e6:           print(f'{dn/di*100:.2f}%')
        elif di < 0 and dn > 0: print('资本回撤型改善')
        else:                   print('N/A')

# ---- A1 统计
roic_s = {y: rows[y]['roic'] for y in yr_list if rows[y]['roic'] is not None}
r_vals = list(roic_s.values())
r5     = r_vals[-5:]
import statistics
mean5 = statistics.mean(r5)
print(f'\n=== A1 ROIC ===')
print(f'5yr均值: {mean5*100:.2f}%')
print(f'最低年: {min(roic_s, key=roic_s.get)} = {min(roic_s.values())*100:.2f}%')
if len(r_vals) >= 2:
    m = statistics.mean(r_vals)
    s = statistics.stdev(r_vals)
    print(f'CV(全期): {s/m:.3f}')

# ---- IC/Rev（资产类型）
ic5_avg = sum(rows[y]['ic']/rows[y]['rev'] for y in yr_list[-5:] if rows[y]['rev']) / 5
print(f'\n=== 资产类型判定 ===')
print(f'IC/营收(5yr均值): {ic5_avg*100:.2f}%')
print(f'IC/营收(最新):    {rows[latest]["ic"]/rows[latest]["rev"]*100:.2f}%')
for y in yr_list[-3:]:
    ta = rows[y]['total_assets']
    fix = rows[y]['fix']
    if ta > 0: print(f'  {y} 固定资产/总资产: {fix/ta*100:.1f}%')

# ---- B 模块
print('\n=== B 模块 ===')

# B1
gm_s = {y: rows[y]['gm'] for y in yr_list if rows[y]['gm']}
print('B1 毛利率序列:', {y: round(v,2) for y,v in gm_s.items()})
if 2020 in gm_s and 2023 in gm_s:
    print(f'  2020→2023: {gm_s[2023]-gm_s[2020]:+.2f}pct')
if 2020 in gm_s and latest in gm_s:
    print(f'  修复率(vs 2020): {gm_s[latest]/gm_s[2020]*100:.1f}%')
if gm_s:
    print(f'  10yr最大波幅: {max(gm_s.values())-min(gm_s.values()):.2f}pct')

# B2
t5 = {y: rows[y] for y in yr_list[-5:]}
gt  = sum(1 for r in t5.values() if r['ocf'] > r['ni'])
os_ = sum(r['ocf'] for r in t5.values())
ns_ = sum(r['ni']  for r in t5.values())
print(f'B2 OCF>NI年数: {gt}/5  累计比: {os_/ns_:.3f}')

# B3
cd5 = [rows[y]['capex']/rows[y]['dep'] for y in yr_list[-5:] if rows[y]['dep']>0]
print(f'B3 capex/D&A(5yr均值): {sum(cd5)/len(cd5):.2f}')

# B4
if len(yr_list) >= 6:
    fy, ly = yr_list[-6], yr_list[-1]
    fr, lr = rows[fy], rows[ly]
    crev_d = (lr['capex']/lr['rev'] - fr['capex']/fr['rev']) * 100
    sga_d  = ((lr['sell']+lr['admin'])/lr['rev'] - (fr['sell']+fr['admin'])/fr['rev']) * 100
    rcagr  = ((lr['rev']/fr['rev'])**0.2 - 1) * 100
    print(f'B4 capex率变动: {crev_d:+.2f}pct  销管费率变动: {sga_d:+.2f}pct  营收CAGR: {rcagr:.2f}%')
    print(f'   销管费率(最新): {(lr["sell"]+lr["admin"])/lr["rev"]*100:.2f}%')

# B5
print(f'B5 NWC/营收(最新): {rows[latest]["nwc"]/rows[latest]["rev"]*100:.2f}%')
nwc_series = {y: round(rows[y]['nwc']/rows[y]['rev']*100, 1) for y in yr_list}
print(f'   NWC/营收序列: {nwc_series}')

# B6
gw_eq = rows[latest]['goodwill'] / rows[latest]['equity'] * 100
sh_f  = rows[yr_list[0]]['total_share'] / 1e4
sh_l  = rows[latest]['total_share'] / 1e4
print(f'B6 商誉/净资产: {gw_eq:.2f}%')
print(f'   股本: {yr_list[0]}={sh_f:.2f}亿股 → {latest}={sh_l:.2f}亿股 (变动{(sh_l/sh_f-1)*100:+.1f}%)')

# A5
print(f'\n=== A5 再投资 ===')
cip_ratio = rows[latest]['cip'] / rows[latest]['fix'] * 100 if rows[latest]['fix'] else 0
print(f'在建/固定资产(最新): {cip_ratio:.2f}%')
if yr_list[0] in rows and rows[yr_list[0]]['ic'] > 0:
    n = latest - yr_list[0]
    icgr = (rows[latest]['ic'] / rows[yr_list[0]]['ic']) ** (1/n) - 1
    print(f'IC CAGR({yr_list[0]}→{latest}): {icgr*100:.2f}%')
print(f'capex/D&A(5yr均值): {sum(cd5)/len(cd5):.2f}')
