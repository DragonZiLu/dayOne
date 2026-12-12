#!/usr/bin/env python3
"""
复利机指标面板 — 分档校准脚本
用已知优质标的（迈瑞/福耀/汇川/海天）的真实财务数据，校准 A/B 模块各档分界值

⚠️ 口径纪律（针对 A 股，实测踩过的坑）：
1. NOPAT 必须用「核心经营利润」= 营业利润 − 投资收益 − 公允价值变动收益
   A 股 operate_profit 含金融性收益，但对应的理财资产不在投入资本里，
   不剔除会导致 ROIC 系统性虚高
2. 投入资本中的营运资本取 max(0, NWC)
   负营运资本是负债端的经营性融资，直接相加会把分母压到极小甚至为负，
   实测未修正前海天算出 1547%、迈瑞 115%，完全失去意义
3. 投入资本剔除商誉，避免并购型公司虚高

用法：
    cd 06_工具与代码/tushare_tools
    python3 compounder_calibrate.py

输出：
    output/compounder_calibration.json
"""
import sys
import json
import time
from pathlib import Path

import pandas as pd

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))

import tushare as ts
from config import tushare_cfg

# ---------------------------------------------------------------- 标的定义
TARGETS = {
    "300760.SZ": {"name": "迈瑞医疗", "asset": "轻资产", "sector": "医疗器械"},
    "600660.SH": {"name": "福耀玻璃", "asset": "重资产", "sector": "汽车零部件"},
    "300124.SZ": {"name": "汇川技术", "asset": "轻资产", "sector": "工控自动化"},
    "603288.SH": {"name": "海天味业", "asset": "轻资产", "sector": "调味品"},
}

YEARS = list(range(2016, 2026))
RATE_SLEEP = 0.35


def _num(v):
    if v is None:
        return 0.0
    try:
        f = float(v)
        return 0.0 if pd.isna(f) else f
    except (TypeError, ValueError):
        return 0.0


# ---------------------------------------------------------------- 取数
def fetch_annual_frames(pro, ts_code):
    start, end = "20150101", "20261231"

    income = pro.income(
        ts_code=ts_code, start_date=start, end_date=end,
        fields="end_date,ann_date,total_revenue,revenue,oper_cost,operate_profit,"
               "total_profit,income_tax,net_profit,n_income_attr_p,sell_exp,admin_exp,rd_exp,"
               "invest_income,fv_value_chg_gain,fin_exp,assets_impair_loss",
    )
    time.sleep(RATE_SLEEP)

    balance = pro.balancesheet(
        ts_code=ts_code, start_date=start, end_date=end,
        fields="end_date,ann_date,total_assets,money_cap,accounts_receiv,notes_receiv,"
               "inventories,prepayment,acct_payable,notes_payable,adv_receipts,contract_liab,"
               "fix_assets,cip,intan_assets,goodwill,total_hldr_eqy_exc_min_int,total_share",
    )
    time.sleep(RATE_SLEEP)

    cashflow = pro.cashflow(
        ts_code=ts_code, start_date=start, end_date=end,
        fields="end_date,ann_date,n_cashflow_act,c_pay_acq_const_fiolta,"
               "depr_fa_coga_dpba,amort_intang_assets,lta_amort_deferred_exp",
    )
    time.sleep(RATE_SLEEP)

    indicator = pro.fina_indicator(
        ts_code=ts_code, start_date=start, end_date=end,
        fields="end_date,ann_date,grossprofit_margin,netprofit_margin,roe,roe_dt,"
               "roa,debt_to_assets,or_yoy,netprofit_yoy",
    )
    time.sleep(RATE_SLEEP)

    def pick_annual(df):
        out = {}
        if df is None or df.empty:
            return out
        df = df.copy()
        df["end_date"] = df["end_date"].astype(str)
        df = df[df["end_date"].str.endswith("1231")]
        if "ann_date" in df.columns:
            df = df.sort_values("ann_date", ascending=False)
        for _, row in df.iterrows():
            y = int(row["end_date"][:4])
            if y not in out:
                out[y] = row.to_dict()
        return out

    return {
        "income": pick_annual(income),
        "balance": pick_annual(balance),
        "cashflow": pick_annual(cashflow),
        "indicator": pick_annual(indicator),
    }


# ---------------------------------------------------------------- 指标计算
def calc_invested_capital(bal):
    """
    投入资本（有形，剔商誉）
    = max(0, 有形净营运资本) + 固定资产 + 在建工程 + 无形资产(不含商誉)
    """
    ar = _num(bal.get("accounts_receiv")) + _num(bal.get("notes_receiv"))
    inv = _num(bal.get("inventories"))
    prep = _num(bal.get("prepayment"))
    ap = _num(bal.get("acct_payable")) + _num(bal.get("notes_payable"))
    adv = _num(bal.get("adv_receipts")) + _num(bal.get("contract_liab"))

    nwc = (ar + inv + prep) - (ap + adv)

    fix = _num(bal.get("fix_assets"))
    cip = _num(bal.get("cip"))
    intan = _num(bal.get("intan_assets"))

    ic = max(0.0, nwc) + fix + cip + intan
    return ic, nwc


def calc_nopat(inc):
    """
    NOPAT = 核心经营利润 × (1 − 实际税率)
    核心经营利润 = 营业利润 − 投资收益 − 公允价值变动收益
    """
    raw_op = _num(inc.get("operate_profit"))
    invest = _num(inc.get("invest_income"))
    fv = _num(inc.get("fv_value_chg_gain"))
    core_op = raw_op - invest - fv

    total_profit = _num(inc.get("total_profit"))
    tax = _num(inc.get("income_tax"))
    if total_profit > 0 and tax >= 0:
        rate = min(max(tax / total_profit, 0.0), 0.45)
    else:
        rate = 0.25

    return core_op * (1 - rate), rate, core_op, raw_op, invest


def build_series(frames):
    rows = []
    for y in YEARS:
        inc = frames["income"].get(y)
        bal = frames["balance"].get(y)
        cf = frames["cashflow"].get(y)
        ind = frames["indicator"].get(y, {})
        if not inc or not bal:
            continue

        nopat, tax_rate, core_op, raw_op, invest = calc_nopat(inc)
        ic, nwc = calc_invested_capital(bal)
        rev = _num(inc.get("revenue")) or _num(inc.get("total_revenue"))
        ni = _num(inc.get("n_income_attr_p"))

        ocf = _num(cf.get("n_cashflow_act")) if cf else 0.0
        capex = _num(cf.get("c_pay_acq_const_fiolta")) if cf else 0.0
        dep = ((_num(cf.get("depr_fa_coga_dpba")) + _num(cf.get("amort_intang_assets"))
                + _num(cf.get("lta_amort_deferred_exp"))) if cf else 0.0)

        sell = _num(inc.get("sell_exp"))
        admin = _num(inc.get("admin_exp"))
        fix = _num(bal.get("fix_assets"))
        cip = _num(bal.get("cip"))

        rows.append({
            "year": y,
            "revenue": rev,
            "net_profit": ni,
            "nopat": nopat,
            "core_op": core_op,
            "raw_op": raw_op,
            "invest_income": invest,
            "tax_rate": tax_rate,
            "invested_capital": ic,
            "nwc": nwc,
            "roic": nopat / ic if ic > 0 else None,
            "ocf": ocf,
            "capex": capex,
            "dep_amort": dep,
            "capex_to_dep": capex / dep if dep > 0 else None,
            "capex_to_rev": capex / rev if rev > 0 else None,
            "sga_to_rev": (sell + admin) / rev if rev > 0 else None,
            "nwc_to_rev": nwc / rev if rev > 0 else None,
            "cip_to_fix": cip / fix if fix > 0 else None,
            "gross_margin": _num(ind.get("grossprofit_margin")) or None,
            "roe": _num(ind.get("roe")) or None,
            "goodwill": _num(bal.get("goodwill")),
            "equity": _num(bal.get("total_hldr_eqy_exc_min_int")),
            "total_share": _num(bal.get("total_share")),
            "fix_assets": fix,
            "debt_to_assets": _num(ind.get("debt_to_assets")) or None,
        })
    return rows


def calc_panel(rows):
    if len(rows) < 3:
        return {}

    df = pd.DataFrame(rows).set_index("year")
    latest = int(df.index.max())
    out = {"data_years": [int(df.index.min()), latest]}

    # ---- A1 ROIC
    roic = df["roic"].dropna()
    r5 = roic.tail(5)
    out["A1_roic_5y_avg"] = round(r5.mean() * 100, 2) if len(r5) else None
    out["A1_roic_10y_avg"] = round(roic.mean() * 100, 2) if len(roic) else None
    out["A1_roic_series"] = {int(k): round(v * 100, 2) for k, v in roic.items()}

    # ---- A2 一致性
    if len(roic) >= 5:
        out["A2_roic_min"] = round(roic.min() * 100, 2)
        out["A2_roic_min_year"] = int(roic.idxmin())
        out["A2_cv"] = round(roic.std() / roic.mean(), 3) if roic.mean() else None
        out["A2_years_above_15"] = int((roic > 0.15).sum())
        out["A2_years_count"] = int(len(roic))

    # ---- A3 ROIIC
    for n in (3, 5):
        base_y = latest - n
        if base_y in df.index:
            d_nopat = df.loc[latest, "nopat"] - df.loc[base_y, "nopat"]
            d_ic = df.loc[latest, "invested_capital"] - df.loc[base_y, "invested_capital"]
            if d_ic > 0:
                out[f"A3_roiic_{n}y"] = round(d_nopat / d_ic * 100, 2)
            elif d_ic < 0 and d_nopat > 0:
                out[f"A3_roiic_{n}y"] = "资本回撤型改善"
            else:
                out[f"A3_roiic_{n}y"] = None
            out[f"A3_d_ic_{n}y_yi"] = round(d_ic / 1e8, 1)
            out[f"A3_d_nopat_{n}y_yi"] = round(d_nopat / 1e8, 1)

    # ---- A4 ROIIC/ROIC
    r5v, ri = out.get("A1_roic_5y_avg"), out.get("A3_roiic_5y")
    if isinstance(ri, (int, float)) and r5v:
        out["A4_roiic_over_roic"] = round(ri / r5v, 3)

    # ---- A5 再投资空间
    lb = df.loc[latest]
    out["A5_capex_to_dep_5y"] = (round(df["capex_to_dep"].dropna().tail(5).mean(), 2)
                                 if df["capex_to_dep"].dropna().size else None)
    out["A5_capex_to_rev_latest"] = round(lb["capex_to_rev"] * 100, 2) if lb["capex_to_rev"] else None
    out["A5_cip_to_fix_latest"] = round(lb["cip_to_fix"] * 100, 2) if lb["cip_to_fix"] else None
    b5 = latest - 5
    if b5 in df.index and df.loc[b5, "invested_capital"] > 0:
        cagr = (df.loc[latest, "invested_capital"] / df.loc[b5, "invested_capital"]) ** 0.2 - 1
        out["A5_ic_cagr_5y"] = round(cagr * 100, 2)

    # ---- B1 毛利率
    gm = df["gross_margin"].dropna()
    if 2020 in gm.index and 2023 in gm.index:
        out["B1_gm_2020"] = round(gm.loc[2020], 2)
        out["B1_gm_2023"] = round(gm.loc[2023], 2)
        out["B1_gm_delta_20_23"] = round(gm.loc[2023] - gm.loc[2020], 2)
    if len(gm) >= 2:
        out["B1_gm_latest"] = round(gm.iloc[-1], 2)
        out["B1_gm_max_drawdown"] = round(gm.max() - gm.min(), 2)
    out["B1_gm_series"] = {int(k): round(v, 2) for k, v in gm.items()}

    # ---- B2 OCF/净利
    tail5 = df.tail(5)
    ocf_sum, ni_sum = tail5["ocf"].sum(), tail5["net_profit"].sum()
    out["B2_ocf_over_ni_5y"] = round(ocf_sum / ni_sum, 3) if ni_sum else None
    out["B2_years_ocf_gt_ni"] = int((tail5["ocf"] > tail5["net_profit"]).sum())

    # ---- B3 capex/D&A
    out["B3_capex_to_dep_5y_avg"] = out["A5_capex_to_dep_5y"]
    out["B3_series"] = {int(k): round(v, 2) for k, v in df["capex_to_dep"].dropna().items()}

    # ---- B4 费用率杠杆
    if len(df) >= 5:
        f, l = df.iloc[-5], df.iloc[-1]
        if f["capex_to_rev"] and l["capex_to_rev"]:
            out["B4_capex_rev_delta"] = round((l["capex_to_rev"] - f["capex_to_rev"]) * 100, 2)
        if f["sga_to_rev"] and l["sga_to_rev"]:
            out["B4_sga_rev_delta"] = round((l["sga_to_rev"] - f["sga_to_rev"]) * 100, 2)
            out["B4_sga_rev_latest"] = round(l["sga_to_rev"] * 100, 2)
        if f["revenue"] > 0:
            out["B4_rev_cagr_5y"] = round(((l["revenue"] / f["revenue"]) ** 0.25 - 1) * 100, 2)

    # ---- B5 营运资本
    out["B5_nwc_to_rev_latest"] = round(lb["nwc_to_rev"] * 100, 2) if lb["nwc_to_rev"] else None
    nwcs = df["nwc_to_rev"].dropna()
    out["B5_nwc_to_rev_5y_avg"] = round(nwcs.tail(5).mean() * 100, 2) if nwcs.size else None

    # ---- B6 商誉/股本
    if lb["equity"]:
        out["B6_goodwill_to_equity"] = round(lb["goodwill"] / lb["equity"] * 100, 2)
    if b5 in df.index and df.loc[b5, "total_share"]:
        out["B6_share_change_5y"] = round(
            (df.loc[latest, "total_share"] / df.loc[b5, "total_share"] - 1) * 100, 2)

    # ---- 参考量
    out["_revenue_latest_yi"] = round(lb["revenue"] / 1e8, 1)
    out["_ic_latest_yi"] = round(lb["invested_capital"] / 1e8, 1)
    out["_nwc_latest_yi"] = round(lb["nwc"] / 1e8, 1)
    out["_fix_latest_yi"] = round(lb["fix_assets"] / 1e8, 1)
    out["_raw_op_latest_yi"] = round(lb["raw_op"] / 1e8, 1)
    out["_core_op_latest_yi"] = round(lb["core_op"] / 1e8, 1)
    out["_invest_income_latest_yi"] = round(lb["invest_income"] / 1e8, 1)
    out["_ic_to_rev"] = round(lb["invested_capital"] / lb["revenue"] * 100, 1) if lb["revenue"] else None
    out["_debt_to_assets_latest"] = round(lb["debt_to_assets"], 2) if lb["debt_to_assets"] else None
    return out


# ---------------------------------------------------------------- 主流程
def main():
    if not tushare_cfg.token:
        print("❌ TUSHARE_TOKEN 未配置")
        sys.exit(1)
    pro = ts.pro_api(tushare_cfg.token)
    print("✅ Tushare 已连接\n")

    result = {}
    for code, meta in TARGETS.items():
        print(f"→ 拉取 {meta['name']} ({code}) ...")
        try:
            frames = fetch_annual_frames(pro, code)
            rows = build_series(frames)
            result[code] = {"meta": meta, "panel": calc_panel(rows), "series": rows}
            print(f"   ✅ {len(rows)} 个年度")
        except Exception as e:
            print(f"   ❌ 失败: {e}")
            result[code] = {"meta": meta, "error": str(e)}

    outdir = _PROJ / "output"
    outdir.mkdir(exist_ok=True)
    fp = outdir / "compounder_calibration.json"
    with open(fp, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)
    print(f"\n💾 已保存 {fp}\n")

    keys = [
        ("A1_roic_5y_avg", "A1 ROIC近5年均值%"),
        ("A1_roic_10y_avg", "A1 ROIC近10年均值%"),
        ("A2_roic_min", "A2 ROIC最低年%"),
        ("A2_roic_min_year", "A2 最低年份"),
        ("A2_cv", "A2 变异系数"),
        ("A2_years_above_15", "A2 >15%年数/10"),
        ("A3_roiic_5y", "A3 ROIIC-5年%"),
        ("A3_roiic_3y", "A3 ROIIC-3年%"),
        ("A3_d_ic_5y_yi", "A3 5年IC增量(亿)"),
        ("A3_d_nopat_5y_yi", "A3 5年NOPAT增量(亿)"),
        ("A4_roiic_over_roic", "A4 ROIIC/ROIC"),
        ("A5_ic_cagr_5y", "A5 投入资本CAGR%"),
        ("A5_cip_to_fix_latest", "A5 在建/固定资产%"),
        ("A5_capex_to_rev_latest", "A5 capex/营收%"),
        ("B1_gm_2020", "B1 毛利率2020%"),
        ("B1_gm_2023", "B1 毛利率2023%"),
        ("B1_gm_delta_20_23", "B1 毛利率变动pct"),
        ("B1_gm_latest", "B1 毛利率最新%"),
        ("B1_gm_max_drawdown", "B1 十年最大波幅pct"),
        ("B2_ocf_over_ni_5y", "B2 累计OCF/净利"),
        ("B2_years_ocf_gt_ni", "B2 达标年数/5"),
        ("B3_capex_to_dep_5y_avg", "B3 capex/D&A"),
        ("B4_rev_cagr_5y", "B4 营收CAGR%"),
        ("B4_capex_rev_delta", "B4 capex率变动pct"),
        ("B4_sga_rev_delta", "B4 销管费率变动pct"),
        ("B4_sga_rev_latest", "B4 销管费率%"),
        ("B5_nwc_to_rev_latest", "B5 营运资本/营收%"),
        ("B5_nwc_to_rev_5y_avg", "B5 5年均值%"),
        ("B6_goodwill_to_equity", "B6 商誉/净资产%"),
        ("B6_share_change_5y", "B6 股本变动%"),
        ("_revenue_latest_yi", "· 营收(亿)"),
        ("_ic_latest_yi", "· 投入资本(亿)"),
        ("_ic_to_rev", "· 投入资本/营收%"),
        ("_nwc_latest_yi", "· 营运资本(亿)"),
        ("_fix_latest_yi", "· 固定资产(亿)"),
        ("_raw_op_latest_yi", "· 营业利润(亿)"),
        ("_core_op_latest_yi", "· 核心经营利润(亿)"),
        ("_invest_income_latest_yi", "· 投资收益(亿)"),
        ("_debt_to_assets_latest", "· 资产负债率%"),
    ]

    codes = [c for c in TARGETS if result.get(c, {}).get("panel")]
    print(f"{'指标':<24}" + "".join(f"{TARGETS[c]['name']:>12}" for c in codes))
    print("-" * 76)
    for k, label in keys:
        line = f"{label:<24}"
        for c in codes:
            v = result[c]["panel"].get(k)
            line += f"{(str(v) if v is not None else '-'):>12}"
        print(line)

    print("\n【ROIC 逐年（修正口径）】")
    for c in codes:
        s = result[c]["panel"].get("A1_roic_series", {})
        print(f"  {TARGETS[c]['name']}: " + " ".join(f"{y}:{v}" for y, v in sorted(s.items())))

    print("\n【毛利率逐年】")
    for c in codes:
        s = result[c]["panel"].get("B1_gm_series", {})
        print(f"  {TARGETS[c]['name']}: " + " ".join(f"{y}:{v}" for y, v in sorted(s.items())))

    print("\n【capex/D&A 逐年】")
    for c in codes:
        s = result[c]["panel"].get("B3_series", {})
        print(f"  {TARGETS[c]['name']}: " + " ".join(f"{y}:{v}" for y, v in sorted(s.items())))


if __name__ == "__main__":
    main()
