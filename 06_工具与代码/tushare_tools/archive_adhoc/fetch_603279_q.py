#!/usr/bin/env python3
"""景津装备 603279.SH：季度序列、分红明细、实控人持股、2023年现金流异常归因。"""
import sys, json
from pathlib import Path
import pandas as pd

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro, rate_limit_wait

CODE = "603279.SH"
pro = init_pro()
res = {}

# 1. 季度序列（单季拆分）
print("1) 季度序列（2024Q1~2026Q2）...")
periods = ["20240331", "20240630", "20240930", "20241231",
           "20250331", "20250630", "20250930", "20251231",
           "20260331", "20260630"]
rows = []
for p in periods:
    try:
        inc = pro.income(ts_code=CODE, period=p,
                         fields="ts_code,end_date,total_revenue,revenue,oper_cost,operate_profit,n_income_attr_p")
        rate_limit_wait()
        cf = pro.cashflow(ts_code=CODE, period=p,
                          fields="ts_code,end_date,n_cashflow_act,c_pay_acq_const_fiolta")
        rate_limit_wait()
        if inc is None or inc.empty:
            print(f"   {p}: 无数据"); continue
        inc = inc.drop_duplicates("end_date").iloc[0]
        ocf = None; cap = None
        if cf is not None and not cf.empty:
            cf = cf.drop_duplicates("end_date").iloc[0]
            ocf = float(cf["n_cashflow_act"]); cap = float(cf["c_pay_acq_const_fiolta"])
        rows.append({"end": p, "rev": float(inc["total_revenue"]), "cost": float(inc["oper_cost"]),
                     "op": float(inc["operate_profit"]), "ni": float(inc["n_income_attr_p"]),
                     "ocf": ocf, "capex": cap})
    except Exception as e:
        print(f"   ⚠️ {p}: {e}")

df = pd.DataFrame(rows)
# Tushare 财报为累计值 → 单季 = 本期累计 - 上期累计（同年）
df["y"] = df["end"].str[:4].astype(int)
df["q"] = df["end"].str[4:].astype(int)
cum = {}
single = []
for _, r in df.iterrows():
    key_year = r["y"]
    prev = None
    if key_year in cum:
        prev = cum[key_year]
    d = {"end": r["end"]}
    for col, lbl in [("rev", "营收"), ("cost", "营业成本"), ("op", "营业利润"), ("ni", "归母净利"), ("ocf", "OCF"), ("capex", "CAPEX")]:
        v = r[col]
        d[f"cum_{col}"] = v
        d[f"sq_{col}"] = None if (v is None or prev is None or prev[col] is None) else v - prev[col]
    single.append(d)
    cum[key_year] = r
sd = pd.DataFrame(single)
pd.set_option("display.width", 250)
print("\n【累计值(亿)】")
print((df.set_index("end")[["rev", "op", "ni", "ocf", "capex"]] / 1e8).round(3).to_string())
print("\n【单季值(亿)】")
print((sd.set_index("end")[[c for c in sd.columns if c.startswith("sq_")]] / 1e8).round(3).to_string())
res["quarterly"] = df.to_dict("records")
res["quarterly_single"] = sd.to_dict("records")

# 2. 毛利率/净利率 单季
print("\n2) 单季毛利率 / 净利率")
for _, r in sd.iterrows():
    if r["sq_rev"] is not None and r["sq_rev"] != 0:
        gm = (r["sq_rev"] - r["sq_cost"]) / r["sq_rev"] * 100 if r["sq_cost"] is not None else None
        nm = r["sq_ni"] / r["sq_rev"] * 100 if r["sq_ni"] is not None else None
        print(f"   {r['end']}: 单季营收{r['sq_rev']/1e8:.2f}亿 毛利率{gm:.1f}% 净利率{nm:.1f}%")

# 3. 分红历史
print("\n3) 分红历史...")
try:
    div = pro.dividend(ts_code=CODE, fields="ts_code,end_date,ann_date,div_proc,stk_div,stk_bo_rate,stk_co_rate,cash_div,cash_div_tax,record_date,ex_date,pay_date,div_listdate,imp_ann_date,base_date,base_share")
    rate_limit_wait()
    if div is not None and not div.empty:
        div = div.sort_values("end_date")
        res["dividend"] = div.to_dict("records")
        print(div[["end_date", "div_proc", "cash_div_tax", "ex_date", "base_share"]].to_string())
except Exception as e:
    print(f"   ⚠️ {e}")

# 4. 股东（含非流通）
print("\n4) 前十大股东（含限售）...")
for p in ["20250630", "20251231", "20260331", "20260630"]:
    try:
        df2 = pro.top10_holders(ts_code=CODE, period=p)
        rate_limit_wait()
        if df2 is not None and not df2.empty:
            print(f"--- {p} ---")
            print(df2[["holder_name", "hold_amount", "hold_ratio"]].to_string())
            res.setdefault("holders", {})[p] = df2.to_dict("records")
    except Exception as e:
        print(f"   ⚠️ {p}: {e}")

# 5. 股东增减持
print("\n5) 股东增减持...")
try:
    ht = pro.stk_holdertrade(ts_code=CODE, start_date="20230101", end_date="20260909")
    rate_limit_wait()
    if ht is not None and not ht.empty:
        print(ht[["ann_date", "holder_name", "in_de", "chg_ratio", "chg_vol", "chg_amt"]].head(30).to_string())
        res["holdertrade"] = ht.to_dict("records")
    else:
        print("   无")
except Exception as e:
    print(f"   ⚠️ {e}")

# 6. 2023 现金流异常归因
print("\n6) 2023 现金流拆解...")
for y in ["20221231", "20231231", "20241231", "20251231"]:
    try:
        bs = pro.balancesheet(ts_code=CODE, period=y,
                              fields="ts_code,end_date,accounts_receiv,notes_receiv,accounts_receiv_bad,inventories,contract_liab,acct_payable,notes_payable,adv_receipts,total_liab,total_assets,money_cap,trad_asset,oth_cur_assets")
        rate_limit_wait()
        if bs is not None and not bs.empty:
            r = bs.iloc[0]
            print(f"   {y}: 应收{r.get('accounts_receiv',0)/1e8:.2f} 票据{r.get('notes_receiv')} 存货{r.get('inventories',0)/1e8:.2f} 合同负债{r.get('contract_liab',0)/1e8:.2f} 应付{r.get('acct_payable',0)/1e8:.2f} 应付票据{r.get('notes_payable',0)/1e8:.2f} 货币{r.get('money_cap',0)/1e8:.2f} 交易性金融{r.get('trad_asset')}")
            res.setdefault("bs_detail", {})[y] = {k: (None if v != v else v) for k, v in r.to_dict().items()}
    except Exception as e:
        print(f"   ⚠️ {y}: {e}")

p_out = _PROJ / "cache" / "603279.SH_q.json"
p_out.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str))
print(f"\n💾 {p_out}")
