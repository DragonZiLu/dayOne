import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from tushare_helper import init_pro
pro = init_pro()

CODES = ['000932.SZ', '600507.SH']  # 华菱钢铁, 方大特钢

def jnum(x):
    try:
        if x is None or x != x:
            return None
        return float(x)
    except Exception:
        return None

for CODE in CODES:
    print('='*70, flush=True)
    print('##### ', CODE, ' #####', flush=True)
    print('=== 1) 历史 PB / PE / 市值 ===', flush=True)
    try:
        db = pro.daily_basic(ts_code=CODE, start_date='20100101', end_date='20260722',
                             fields='trade_date,close,pe_ttm,pb,total_mv')
        if db is not None and not db.empty:
            db = db.sort_values('trade_date')
            pb = db['pb'].dropna().astype(float)
            pe = db['pe_ttm'].dropna().astype(float)
            mv = db['total_mv'].dropna().astype(float)
            cur_pb = float(pb.iloc[-1]); cur_pe = float(pe.iloc[-1]); cur_mv = float(mv.iloc[-1])/1e4
            print(f'PB: min={pb.min():.2f} max={pb.max():.2f} 当前={cur_pb:.2f} 中位数={pb.median():.2f}', flush=True)
            pct = (pb < cur_pb).mean()*100
            print(f'当前 PB={cur_pb:.2f}, 历史分位≈{pct:.1f}% (破净? {"是" if cur_pb<1 else "否"})', flush=True)
            print(f'当前 PE(TTM)={cur_pe:.2f}, 当前总市值={cur_mv:.1f}亿', flush=True)
            idx_min = pb.idxmin()
            print(f'历史最低 PB={pb.min():.2f} 日期={db["trade_date"].iloc[idx_min]}', flush=True)
            # 破净占比
            print(f'历史上破净(PB<1)交易日占比={(pb<1).mean()*100:.1f}%', flush=True)
            for q in [0.1,0.2,0.3,0.5]:
                print(f'PB {int(q*100)}分位={pb.quantile(q):.2f}', flush=True)
        else:
            print('daily_basic 空', flush=True)
    except Exception as e:
        print('ERR daily_basic:', e, flush=True)

    print('\n=== 2) 年度利润趋势 ===', flush=True)
    try:
        inc = pro.income(ts_code=CODE, fields='ts_code,end_date,n_income,revenue')
        if inc is not None and not inc.empty:
            inc = inc[inc['end_date'].str.endswith('1231')].sort_values('end_date')
            for _, r in inc.iterrows():
                print(f"{r['end_date']}: 营收={jnum(r['revenue'])/1e8:.1f}亿 净利={jnum(r['n_income'])/1e8:.2f}亿", flush=True)
    except Exception as e:
        print('ERR income:', e, flush=True)

    print('\n=== 3) 最新资产负债表 ===', flush=True)
    try:
        for per in ['20231231','20241231','20250630','20251231']:
            b = pro.balancesheet(ts_code=CODE, period=per,
                                 fields='ts_code,end_date,money_cap,st_borr,lt_borr,bond_payable,lease_liab,non_cur_liab_due_1y,fix_assets,intan_assets,goodwill,total_liab,total_hldr_eqy_inc_min_int')
            if b is not None and not b.empty:
                r = b.iloc[0]
                def g(x):
                    v=r.get(x)
                    try: return float(v)/1e8 if v==v and v is not None else 0.0
                    except: return 0.0
                mc=g('money_cap'); sb=g('st_borr'); lb=g('lt_borr'); bp=g('bond_payable'); ls=g('lease_liab'); nd=g('non_cur_liab_due_1y'); fa=g('fix_assets'); tl=g('total_liab'); eq=g('total_hldr_eqy_inc_min_int')
                nc = mc - sb - lb - bp - ls - nd
                print(f"--- {per} ---", flush=True)
                print(f'  货币资金={mc:.1f} 短借={sb:.1f} 长借={lb:.1f} 应付债券={bp:.1f} 租赁={ls:.1f} 一年内到期={nd:.1f}', flush=True)
                print(f'  固定资产净值={fa:.1f}亿 无形资产={g("intan_assets"):.1f}亿 商誉={g("goodwill"):.1f}亿', flush=True)
                print(f'  总资产侧: 总负债={tl:.1f}亿 归母权益={eq:.1f}亿', flush=True)
                print(f'  狭义净现金(扣一年内到期)={nc:.1f}亿; 有息负债合计={sb+lb+bp+ls+nd:.1f}亿; 净现金/市值≈{nc/cur_mv*100:.1f}%', flush=True)
                print(f'  固定资产净值/市值≈{fa/cur_mv:.2f}×', flush=True)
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
    print('', flush=True)

print('DONE', flush=True)
