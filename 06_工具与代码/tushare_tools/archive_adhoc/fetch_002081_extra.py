#!/usr/bin/env python3
"""金螳螂(002081.SZ) 补充数据：2025H1 对比、年末市值、有息负债、历史估值分位。"""
import sys, json, time
from pathlib import Path

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro, rate_limit_wait

pro = init_pro()
ts_code = "002081.SZ"
out = {}

# 1. 2025H1 财务（用于 2026H1 同比）
rate_limit_wait()
try:
    df = pro.income(ts_code=ts_code, period="20250630",
                    fields="ts_code,end_date,total_revenue,revenue,oper_cost,operate_profit,n_income_attr_p,sell_exp,admin_exp,fin_exp")
    out["2025H1_income"] = df.to_dict("records")
except Exception as e:
    print("income 20250630:", e)

rate_limit_wait()
try:
    df = pro.cashflow(ts_code=ts_code, period="20250630",
                      fields="ts_code,end_date,n_cashflow_act,c_pay_acq_const_fiolta")
    out["2025H1_cashflow"] = df.to_dict("records")
except Exception as e:
    print("cashflow 20250630:", e)

rate_limit_wait()
try:
    df = pro.fina_indicator(ts_code=ts_code, period="20250630",
                            fields="ts_code,end_date,roe,eps,bps,netprofit_yoy,netprofit_margin,grossprofit_margin,debt_to_assets")
    out["2025H1_fina"] = df.to_dict("records")
except Exception as e:
    print("fina 20250630:", e)

# 2. 年末行情（市值/PE/PB）2020-2025
out["year_end"] = {}
for y in range(2020, 2026):
    rate_limit_wait()
    try:
        df = pro.daily_basic(ts_code=ts_code, trade_date=f"{y}1231",
                             fields="ts_code,trade_date,close,pe_ttm,pb,dv_ttm,total_mv,turnover_rate")
        if df is None or df.empty:
            # 某些年末可能休市，取最近交易日
            df = pro.daily_basic(ts_code=ts_code, start_date=f"{y}1201", end_date=f"{y}1231",
                                 fields="ts_code,trade_date,close,pe_ttm,pb,dv_ttm,total_mv,turnover_rate")
        if df is not None and not df.empty:
            row = df.iloc[-1]
            out["year_end"][str(y)] = row.to_dict()
            print(f"  {y} 年末: 收盘={row.get('close')} PE={row.get('pe_ttm')} PB={row.get('pb')} 市值={row.get('total_mv')}")
    except Exception as e:
        print(f"  year_end {y}:", e)
    time.sleep(0.3)

# 3. 有息负债分项（年末）
out["debt_detail"] = {}
for y in range(2020, 2026):
    rate_limit_wait()
    try:
        df = pro.balancesheet(ts_code=ts_code, period=f"{y}1231",
                              fields="ts_code,end_date,st_borr,lt_borr,bond_payable,lt_payable,lease_liab,notes_payable,acct_payable,contract_liab,money_cap,total_assets,total_liab,total_hldr_eqy_inc_min_int")
        if df is not None and not df.empty:
            row = df.iloc[0]
            out["debt_detail"][str(y)] = row.to_dict()
            print(f"  {y} 有息负债: ST借={row.get('st_borr')} LT借={row.get('lt_borr')} 债={row.get('bond_payable')} 租={row.get('lease_liab')}")
    except Exception as e:
        print(f"  debt_detail {y}:", e)
    time.sleep(0.3)

# 4. 2026-08-31 当前有息负债
rate_limit_wait()
try:
    df = pro.balancesheet(ts_code=ts_code, period="20260630",
                          fields="ts_code,end_date,st_borr,lt_borr,bond_payable,lt_payable,lease_liab,money_cap,total_assets,total_liab,total_hldr_eqy_inc_min_int")
    out["debt_now"] = df.to_dict("records") if df is not None and not df.empty else None
except Exception as e:
    print("debt_now:", e)

# 5. 历史 PE/PB 分位（近5年日频）
rate_limit_wait()
try:
    df = pro.daily_basic(ts_code=ts_code, start_date="20210831", end_date="20260831",
                         fields="ts_code,trade_date,pe_ttm,pb,total_mv,dv_ttm")
    if df is not None and not df.empty:
        import pandas as pd
        d = df.copy()
        out["val_history"] = {
            "n": len(d),
            "pe_ttm_min": float(d["pe_ttm"].min()),
            "pe_ttm_p5": float(d["pe_ttm"].quantile(0.05)),
            "pe_ttm_p25": float(d["pe_ttm"].quantile(0.25)),
            "pe_ttm_p50": float(d["pe_ttm"].median()),
            "pe_ttm_p75": float(d["pe_ttm"].quantile(0.75)),
            "pe_ttm_p95": float(d["pe_ttm"].quantile(0.95)),
            "pe_ttm_max": float(d["pe_ttm"].max()),
            "pb_min": float(d["pb"].min()),
            "pb_p5": float(d["pb"].quantile(0.05)),
            "pb_p25": float(d["pb"].quantile(0.25)),
            "pb_p50": float(d["pb"].median()),
            "pb_p75": float(d["pb"].quantile(0.75)),
            "pb_p95": float(d["pb"].quantile(0.95)),
            "pb_max": float(d["pb"].max()),
            "current_pe": float(d["pe_ttm"].iloc[-1]),
            "current_pb": float(d["pb"].iloc[-1]),
        }
        print(f"  历史PE分位: p5={out['val_history']['pe_ttm_p5']:.1f} p50={out['val_history']['pe_ttm_p50']:.1f} p95={out['val_history']['pe_ttm_p95']:.1f}")
        print(f"  历史PB分位: p5={out['val_history']['pb_p5']:.2f} p50={out['val_history']['pb_p50']:.2f} p95={out['val_history']['pb_p95']:.2f}")
except Exception as e:
    print("val_history:", e)

with open(_PROJ / "cache" / "002081_extra.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2, default=str)
print("\n💾 已保存 cache/002081_extra.json")
