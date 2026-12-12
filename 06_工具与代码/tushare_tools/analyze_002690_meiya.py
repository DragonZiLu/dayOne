#!/usr/bin/env python3
"""美亚光电（002690.SZ）深度调研数据加工：FCF/EV 5年、杜邦、分红、估值分位、分业务。"""
import sys
from pathlib import Path
import pandas as pd
import numpy as np

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro  # noqa

pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 60)
CODE = "002690.SZ"
pro = pro = init_pro()


def dedup(df, key="end_date"):
    df = df.copy()
    df["end_date"] = df["end_date"].astype(str)
    df["ann_date"] = df["ann_date"].astype(str)
    return df.sort_values("ann_date").drop_duplicates(subset=[key], keep="last")


# ---------- 三大表 ----------
inc = dedup(pro.income(ts_code=CODE, start_date="20190101", end_date="20261231",
                       fields="end_date,ann_date,report_type,total_revenue,oper_cost,operate_profit,"
                              "total_profit,net_profit,n_income_attr_p,sell_exp,admin_exp,rd_exp,fin_exp,"
                              "income_tax,invest_income,non_oper_income,non_oper_exp"))
cf = dedup(pro.cashflow(ts_code=CODE, start_date="20190101", end_date="20261231",
                        fields="end_date,ann_date,report_type,n_cashflow_act,c_pay_acq_const_fiolta,"
                               "c_pay_dist_dpcp_int_exp,c_fr_borr,c_pay_borr"))
bs = dedup(pro.balancesheet(ts_code=CODE, start_date="20190101", end_date="20261231",
                            fields="end_date,ann_date,report_type,total_assets,total_liab,total_hldr_eqy_exc_min_int,"
                                   "total_hldr_eqy_inc_min_int,money_cap,st_borr,lt_borr,bond_payable,"
                                   "non_cur_liab_due_1y,notes_receiv,accounts_receiv,inventories,"
                                   "fix_assets,cip,total_cur_liab,total_cur_assets,adv_receipts"))
print("== 年报（累计）==")
yr = inc[inc["end_date"].str.endswith("1231")].copy()
yr["年"] = yr["end_date"].str[:4]
print(yr[["年", "total_revenue", "n_income_attr_p", "oper_cost", "rd_exp", "sell_exp", "admin_exp"]].to_string(index=False))

# ---------- 五、单季拆解（最近 8 季）----------
print("\n== 单季（差分）走势 ==")
inc_s = inc.copy().set_index("end_date")
rows = []
for ed in sorted(inc_s.index):
    y, q = int(ed[:4]), int(ed[4:6]) // 3
    if q == 1:
        sq_rev, sq_np = inc_s.loc[ed, "total_revenue"], inc_s.loc[ed, "n_income_attr_p"]
        sq_ocf = cf.set_index("end_date").loc[ed, "n_cashflow_act"] if ed in cf["end_date"].values else np.nan
    else:
        prev = {2: f"{y}0331", 3: f"{y}0630", 4: f"{y}0930"}[q]
        if prev not in inc_s.index:
            continue
        sq_rev = inc_s.loc[ed, "total_revenue"] - inc_s.loc[prev, "total_revenue"]
        sq_np = inc_s.loc[ed, "n_income_attr_p"] - inc_s.loc[prev, "n_income_attr_p"]
        cfs = cf.set_index("end_date")
        sq_ocf = (cfs.loc[ed, "n_cashflow_act"] - cfs.loc[prev, "n_cashflow_act"]) if (ed in cfs.index and prev in cfs.index) else np.nan
    rows.append({"季度": f"{y}Q{q}", "单季营收亿": sq_rev / 1e8, "单季归母亿": sq_np / 1e8, "单季OCF亿": sq_ocf / 1e8})
sq = pd.DataFrame(rows).tail(10)
sq["营收同比"] = sq["单季营收亿"].pct_change(4) * 100
sq["归母同比"] = sq["单季归母亿"].pct_change(4) * 100
print(sq.round(2).to_string(index=False))

# ---------- 杜邦（2025 年报）----------
print("\n== 杜邦拆解（2025）==")
b = bs.set_index("end_date")
i = inc.set_index("end_date")
for y in ["2023", "2024", "2025"]:
    ed = f"{y}1231"
    rev, np_ = i.loc[ed, "total_revenue"], i.loc[ed, "n_income_attr_p"]
    ta = (b.loc[ed, "total_assets"] + b.loc[f"{int(y)-1}1231", "total_assets"]) / 2
    eq = (b.loc[ed, "total_hldr_eqy_exc_min_int"] + b.loc[f"{int(y)-1}1231", "total_hldr_eqy_exc_min_int"]) / 2
    npm = np_ / rev * 100
    tat = rev / ta
    em = ta / eq
    print(f"{y}: 净利率 {npm:.1f}% × 周转 {tat:.3f} × 权益乘数 {em:.3f} = ROE {npm/100*tat*em*100:.1f}%")

# ---------- FCF / EV 5 年 ----------
print("\n== FCF / EV 5 年（年末市值）==")
db = pro.daily_basic(ts_code=CODE, start_date="20201201", end_date="20261113",
                     fields="trade_date,close,total_mv,pe_ttm,pb,dv_ttm")
db["trade_date"] = db["trade_date"].astype(str)
out = []
for y in ["2021", "2022", "2023", "2024", "2025"]:
    ed = f"{y}1231"
    d = db[db["trade_date"] <= ed].sort_values("trade_date")
    mv = d.iloc[-1]["total_mv"] / 1e4 if len(d) else np.nan
    fcf = (cf.set_index("end_date").loc[ed, "n_cashflow_act"] - cf.set_index("end_date").loc[ed, "c_pay_acq_const_fiolta"]) / 1e8
    bb = b.loc[ed]
    _v = lambda x: 0.0 if pd.isna(x) else float(x)
    intdebt = (_v(bb["st_borr"]) + _v(bb["lt_borr"]) + _v(bb["bond_payable"])
               + _v(bb["non_cur_liab_due_1y"])) / 1e8
    cash = bb["money_cap"] / 1e8
    ev = mv + intdebt - cash
    out.append({"年": y, "FCF亿": fcf, "年末市值": mv, "有息负债": intdebt, "现金": cash,
                "EV": ev, "FCF/EV%": fcf / ev * 100})
fcfev = pd.DataFrame(out)
print(fcfev.round(2).to_string(index=False))

# 当前
bb = b.loc["20260930"]
mv_now = db.sort_values("trade_date").iloc[-1]["total_mv"] / 1e4
fcf25 = out[-1]["FCF亿"]
_v2 = lambda x: 0.0 if pd.isna(x) else float(x)
intdebt_now = (_v2(bb["st_borr"]) + _v2(bb["lt_borr"]) + _v2(bb["bond_payable"])
               + _v2(bb["non_cur_liab_due_1y"])) / 1e8
ev_now = mv_now + intdebt_now - bb["money_cap"] / 1e8
print(f"当前（2026-11-13）：市值 {mv_now:.1f} 亿｜有息负债 {intdebt_now:.2f} 亿｜现金 {bb['money_cap']/1e8:.1f} 亿｜"
      f"EV {ev_now:.1f} 亿｜FCF(2025) {fcf25:.2f} 亿 → FCF/EV {fcf25/ev_now*100:.2f}%｜FCF Yield {fcf25/mv_now*100:.2f}%")

# ---------- 估值分位 ----------
print("\n== 估值分位 ==")
db2 = pro.daily_basic(ts_code=CODE, start_date="20151101", end_date="20261113",
                      fields="trade_date,close,pe_ttm,pb,dv_ttm,total_mv")
last = db2.sort_values("trade_date").iloc[-1]
for span, yrs in [("5年", "20211115"), ("10年", "20161115")]:
    s = db2[db2["trade_date"] >= yrs]
    for c in ["pe_ttm", "pb", "dv_ttm"]:
        v = s.loc[s[c] > 0, c]
        print(f"{span} {c}: 当前 {last[c]:.2f}｜均值 {v.mean():.2f}｜中位 {v.median():.2f}｜分位 {(v < last[c]).mean()*100:.1f}%")
    print()

# ---------- 分红 ----------
print("== 分红（近 6 年）==")
dv = pro.dividend(ts_code=CODE, fields="end_date,ann_date,div_proc,cash_div_tax,stk_div,base_share")
dv = dv[dv["div_proc"].isin(["实施", "股东大会通过", "预案"])].copy()
dv["end_date"] = dv["end_date"].astype(str)
dv = dv.sort_values("end_date").drop_duplicates("end_date", keep="last")
dv["年度"] = dv["end_date"].str[:4]
for y in sorted(dv["年度"].unique())[-7:]:
    r = dv[dv["年度"] == y].iloc[-1]
    ni = inc.set_index("end_date").loc[f"{y}1231", "n_income_attr_p"] if f"{y}1231" in inc["end_date"].values else np.nan
    shares = r["base_share"] * 1e4 if pd.notna(r["base_share"]) else np.nan  # 万股 -> 股
    div_total = r["cash_div_tax"] * shares / 1e8 if pd.notna(shares) else np.nan
    payout = div_total / (ni / 1e8) * 100 if pd.notna(div_total) and pd.notna(ni) and ni else np.nan
    print(f"{y}: 每股现金分红(含税) {r['cash_div_tax']} 元｜进度 {r['div_proc']}｜分红总额 {div_total:.2f} 亿｜"
          f"归母 {ni/1e8 if pd.notna(ni) else float('nan'):.2f} 亿｜支付率 {payout:.1f}%")

# ---------- 分业务（主营业务构成）----------
print("\n== 主营业务构成（fina_mainbz）==")
try:
    mb = pro.fina_mainbz(ts_code=CODE, type="P", start_date="20230101", end_date="20261231")
    mb["end_date"] = mb["end_date"].astype(str)
    mb = mb.sort_values("end_date")
    latest = mb[mb["end_date"] == mb["end_date"].max()]
    print(f"报告期 {mb['end_date'].max()}")
    print(latest[["bz_item", "bz_sales", "bz_profit", "curr_type"]].assign(
        bz_sales_yi=latest["bz_sales"] / 1e8, bz_profit_yi=latest["bz_profit"] / 1e8
    )[["bz_item", "bz_sales_yi", "bz_profit_yi"]].round(2).to_string(index=False))
except Exception as e:
    print("fina_mainbz 不可用:", e)

# ---------- 现金流质量 ----------
print("\n== 现金流质量（年报）==")
for y in ["2021", "2022", "2023", "2024", "2025"]:
    ed = f"{y}1231"
    ocf = cf.set_index("end_date").loc[ed, "n_cashflow_act"] / 1e8
    capex = cf.set_index("end_date").loc[ed, "c_pay_acq_const_fiolta"] / 1e8
    ni = inc.set_index("end_date").loc[ed, "n_income_attr_p"] / 1e8
    div = cf.set_index("end_date").loc[ed, "c_pay_dist_dpcp_int_exp"]
    div = div / 1e8 if pd.notna(div) else np.nan
    print(f"{y}: OCF {ocf:.2f}｜CAPEX {capex:.2f}｜FCF {ocf-capex:.2f}｜净利 {ni:.2f}｜OCF/净利 {ocf/ni:.2f}｜FCF/净利 {(ocf-capex)/ni:.2f}｜分红现金 {div}")

# ---------- 资产负债 & 营运 ----------
print("\n== 资产负债与营运（2026Q3 vs 2025）==")
for ed in ["20251231", "20260930"]:
    r = b.loc[ed]
    print(f"{ed}: 总资产 {r['total_assets']/1e8:.1f}｜总负债 {r['total_liab']/1e8:.1f}｜负债率 {r['total_liab']/r['total_assets']*100:.1f}%｜"
          f"净资产 {r['total_hldr_eqy_exc_min_int']/1e8:.1f}｜货币资金 {r['money_cap']/1e8:.1f}｜"
          f"应收票据 {r['notes_receiv']/1e8:.2f}｜应收账款 {r['accounts_receiv']/1e8:.2f}｜存货 {r['inventories']/1e8:.2f}｜"
          f"固资 {r['fix_assets']/1e8:.1f}｜在建 {r['cip']/1e8:.2f}｜流动比率 {r['total_cur_assets']/r['total_cur_liab']:.2f}")

# ---------- 同业估值 ----------
print("\n== 同业估值（2026-11-13）==")
peers = {"002690.SZ": "美亚光电", "300633.SZ": "开立医疗", "300896.SZ": "爱美客",
         "300760.SZ": "迈瑞医疗", "688212.SH": "澳华内镜", "002382.SZ": "蓝帆医疗",
         "688139.SH": "海尔生物", "002223.SZ": "鱼跃医疗", "300244.SZ": "迪安诊断"}
for c, n in peers.items():
    try:
        d = pro.daily_basic(ts_code=c, start_date="20261106", end_date="20261113",
                            fields="trade_date,close,pe_ttm,pb,dv_ttm,total_mv")
        if d is None or d.empty:
            print(f"{n}（{c}）: 无数据"); continue
        r = d.sort_values("trade_date").iloc[-1]
        print(f"{n}（{c}）: 收盘 {r['close']}｜PE {r['pe_ttm']:.1f}｜PB {r['pb']:.2f}｜股息 {r['dv_ttm']:.2f}%｜市值 {r['total_mv']/1e4:.0f} 亿")
    except Exception as e:
        print(n, "err", e)
