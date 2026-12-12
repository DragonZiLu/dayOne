import sys, os, json, datetime
sys.path.insert(0, os.path.dirname(__file__))
from tushare_helper import init_pro
pro = init_pro()

CODE = '600096.SH'

def jnum(x):
    try:
        if x is None or x != x:
            return None
        return float(x)
    except Exception:
        return None

print('=== 1) 历史 PB / PE / 市值 序列 (用于分位) ===', flush=True)
try:
    daily_basic = pro.daily_basic(ts_code=CODE, start_date='20150101', end_date='20260722',
                                  fields='trade_date,close,pe_ttm,pb,total_mv')
    if daily_basic is not None and not daily_basic.empty:
        pb = daily_basic['pb'].dropna().astype(float)
        pe = daily_basic['pe_ttm'].dropna().astype(float)
        mv = daily_basic['total_mv'].dropna().astype(float)  # 万元
        print(f'PB 统计: min={pb.min():.2f} max={pb.max():.2f} 当前(末值)={pb.iloc[-1]:.2f} 中位数={pb.median():.2f}', flush=True)
        # 当前分位
        cur_pb = float(daily_basic.sort_values("trade_date")['pb'].dropna().iloc[-1])
        pct = (pb < cur_pb).mean()*100
        print(f'当前 PB={cur_pb:.2f}, 十年分位≈{pct:.1f}%', flush=True)
        cur_pe = float(daily_basic.sort_values("trade_date")['pe_ttm'].dropna().iloc[-1])
        cur_mv = float(daily_basic.sort_values("trade_date")['total_mv'].dropna().iloc[-1])/1e4  # 亿
        print(f'当前 PE(TTM)={cur_pe:.2f}, 当前总市值={cur_mv:.1f}亿', flush=True)
        # 历史最低 PB 及对应日期
        idx_min = pb.idxmin()
        print(f'历史最低 PB={pb.min():.2f} 日期={daily_basic["trade_date"].iloc[idx_min]}', flush=True)
        # 分位 10/20/30
        for q in [0.1,0.2,0.3,0.5]:
            print(f'PB {int(q*100)}分位={pb.quantile(q):.2f}', flush=True)
    else:
        print('daily_basic 空', flush=True)
except Exception as e:
    print('ERR daily_basic:', e, flush=True)

print('\n=== 2) 年度利润/ROE 趋势 (net income, roe) ===', flush=True)
try:
    fina = pro.fina_indicator(ts_code=CODE, fields='ts_code,end_date,roe,roe_dt,netprofit_yoy,eps')
    if fina is not None and not fina.empty:
        fina = fina[fina['end_date'].str.endswith('1231')]
        fina = fina.sort_values('end_date')
        # 也拿净利润绝对额
    inc = pro.income(ts_code=CODE, fields='ts_code,end_date,n_income,revenue')
    if inc is not None and not inc.empty:
        inc = inc[inc['end_date'].str.endswith('1231')].sort_values('end_date')
        for _, r in inc.iterrows():
            print(f"{r['end_date']}: 营收={jnum(r['revenue'])/1e8:.1f}亿 净利={jnum(r['n_income'])/1e8:.2f}亿", flush=True)
except Exception as e:
    print('ERR income:', e, flush=True)

print('\n=== 3) 最新资产负债表 (现金/有息负债/固定资产净值) ===', flush=True)
try:
    for per in ['20231231','20241231','20250630','20251231']:
        bal = pro.balancesheet(ts_code=CODE, period=per,
                               fields='ts_code,end_date,money_cap,trad_fin_assets,notes_receivable,accounts_receiv,debt_cur,notes_payable,accounts_payable,'
                                      'st_borr,lt_borr,bond_payable,lease_liab,fix_assets,goodwill,intan_assets,total_liab,total_assets,equity,capital_rese')
        if bal is not None and not bal.empty:
            r = bal.iloc[0]
            money_cap = jnum(r['money_cap']) or 0
            trad_fin = jnum(r['trad_fin_assets']) or 0
            st_borr = jnum(r['st_borr']) or 0
            lt_borr = jnum(r['lt_borr']) or 0
            bond = jnum(r['bond_payable']) or 0
            lease = jnum(r['lease_liab']) or 0
            fix = jnum(r['fix_assets']) or 0
            total_assets = jnum(r['total_assets']) or 0
            total_liab = jnum(r['total_liab']) or 0
            equity = jnum(r['equity']) or 0
            print(f"\n--- {per} ---", flush=True)
            print(f'  货币资金={money_cap/1e8:.1f}亿 交易性金融资产={trad_fin/1e8:.1f}亿', flush=True)
            print(f'  短期借款={st_borr/1e8:.1f}亿 长期借款={lt_borr/1e8:.1f}亿 应付债券={bond/1e8:.1f}亿 租赁负债={lease/1e8:.1f}亿', flush=True)
            print(f'  固定资产净值={fix/1e8:.1f}亿 商誉={jnum(r["goodwill"])/1e8:.1f}亿 无形资产={jnum(r["intan_assets"])/1e8:.1f}亿', flush=True)
            print(f'  总资产={total_assets/1e8:.1f}亿 总负债={total_liab/1e8:.1f}亿 归母权益={equity/1e8:.1f}亿', flush=True)
            # 净现金(狭义): 货币资金+交易性金融资产 - 短借-长借-应付债券-租赁
            nc = money_cap + trad_fin - st_borr - lt_borr - bond - lease
            print(f'  狭义净现金={nc/1e8:.1f}亿', flush=True)
            # 广义有息负债 = 短借+长借+债券+租赁+ (应付票据? 这里不算票据)
            ibd = st_borr + lt_borr + bond + lease
            print(f'  广义有息负债={ibd/1e8:.1f}亿 广义净债务={-nc/1e8:.1f}亿', flush=True)
            print(f'  固定资产净值/市值(需手算) fix={fix/1e8:.1f}亿', flush=True)
        else:
            print(f'{per}: 无数据', flush=True)
except Exception as e:
    print('ERR balancesheet:', e, flush=True)

print('\n=== 4) 经营现金流 OCF ===', flush=True)
try:
    for per in ['20231231','20241231','20250630','20251231']:
        cf = pro.cashflow(ts_code=CODE, period=per, fields='ts_code,end_date,n_cashflow_act,c_pay_acq_const_fiolta')
        if cf is not None and not cf.empty:
            r = cf.iloc[0]
            ocf = jnum(r['n_cashflow_act']) or 0
            capex = jnum(r['c_pay_acq_const_fiolta']) or 0
            print(f'{per}: OCF={ocf/1e8:.1f}亿 CapEx={capex/1e8:.1f}亿 FCF≈{(ocf-capex)/1e8:.1f}亿', flush=True)
except Exception as e:
    print('ERR cashflow:', e, flush=True)

print('\nDONE', flush=True)
