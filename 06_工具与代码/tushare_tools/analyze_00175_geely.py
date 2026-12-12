#!/usr/bin/env python3
"""吉利汽车 00175.HK 数据拉取与核心财务/估值计算"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pandas as pd
import tushare as ts
from config import tushare_cfg

pro = ts.pro_api(tushare_cfg.token)
CACHE = Path(__file__).resolve().parent / "cache"
CODE = "00175.HK"

# ---------- 拉取 ----------
def pull():
    out = {}
    fi = pro.hk_fina_indicator(ts_code=CODE)
    out["fina_indicator"] = fi.to_dict("records")
    for api in ["hk_income", "hk_cashflow", "hk_balancesheet"]:
        df = getattr(pro, api)(ts_code=CODE)
        out[api] = df.to_dict("records")
    d = pro.hk_daily_adj(ts_code=CODE, start_date="20190101", end_date="20261231")
    out["hk_daily_adj"] = d.to_dict("records")
    fx_hk = pro.fx_daily(ts_code="USDHKD.FXCM", start_date="20190101", end_date="20261231")
    fx_cn = pro.fx_daily(ts_code="USDCNH.FXCM", start_date="20190101", end_date="20261231")
    out["fx_usdhkd"] = fx_hk.to_dict("records")
    out["fx_usdcnh"] = fx_cn.to_dict("records")
    (CACHE / "00175.HK_research_data.json").write_text(
        json.dumps(out, ensure_ascii=False, default=str), encoding="utf-8")
    print("saved raw:", {k: len(v) for k, v in out.items()})
    return out


def pivot(df, key="ind_name", val="ind_value"):
    df = df.copy()
    df["end_date"] = df["end_date"].astype(str)
    p = df.pivot_table(index="end_date", columns=key, values=val, aggfunc="first")
    return p.sort_index()


def main():
    raw = pull()
    inc = pivot(pd.DataFrame(raw["hk_income"]))
    cf = pivot(pd.DataFrame(raw["hk_cashflow"]))
    bs = pivot(pd.DataFrame(raw["hk_balancesheet"]))
    fi = pd.DataFrame(raw["fina_indicator"])
    fi["end_date"] = fi["end_date"].astype(str)

    # 年报口径
    ann_inc = inc[inc.index.str.endswith("1231")]
    ann_cf = cf[cf.index.str.endswith("1231")]
    ann_bs = bs[bs.index.str.endswith("1231")]

    df = pd.DataFrame(index=ann_inc.index)
    df["营业额"] = ann_inc.get("营业额")
    df["毛利"] = ann_inc.get("毛利")
    df["经营溢利"] = ann_inc.get("经营溢利")
    df["股东应占溢利"] = ann_inc.get("股东应占溢利")
    df["研发费用"] = ann_inc.get("研发费用")
    df["销售及分销费用"] = ann_inc.get("销售及分销费用")
    df["行政开支"] = ann_inc.get("行政开支")
    df["融资成本"] = ann_inc.get("融资成本")
    df["应占合营公司溢利"] = ann_inc.get("应占合营公司溢利")
    df["应占联营公司溢利"] = ann_inc.get("应占联营公司溢利")
    df["OCF"] = ann_cf.get("经营业务现金净额")
    df["CAPEX_PP"] = ann_cf.get("购建固定资产")
    df["CAPEX_INT"] = ann_cf.get("购建无形资产及其他资产")
    df["CAPEX"] = df["CAPEX_PP"].fillna(0) + df["CAPEX_INT"].fillna(0)
    df["FCF"] = df["OCF"] - df["CAPEX"]
    df["现金及等价物"] = ann_bs.get("现金及等价物")
    df["短期存款"] = ann_bs.get("短期存款")
    df["受限制存款"] = ann_bs.get("受限制存款及现金")
    df["短期贷款"] = ann_bs.get("短期贷款")
    df["长期贷款"] = ann_bs.get("长期贷款")
    df["应付债券"] = ann_bs.get("应付债券")
    df["可转债"] = ann_bs.get("可转换票据及债券")
    df["租赁负债_流"] = ann_bs.get("融资租赁负债(流动)")
    df["租赁负债_非"] = ann_bs.get("融资租赁负债(非流动)")
    df["总资产"] = ann_bs.get("总资产")
    df["总负债"] = ann_bs.get("总负债")
    df["股东权益"] = ann_bs.get("股东权益")
    df["少数股东权益"] = ann_bs.get("少数股东权益")
    df["净资产"] = ann_bs.get("净资产")
    df["存货"] = ann_bs.get("存货")
    df["应收帐款"] = ann_bs.get("应收帐款")
    df["应付帐款"] = ann_bs.get("应付帐款")

    # 年末市值（HKD）与汇率
    daily = pd.DataFrame(raw["hk_daily_adj"])
    daily["trade_date"] = daily["trade_date"].astype(str)
    daily["year"] = daily["trade_date"].str[:4]
    fx_hk = pd.DataFrame(raw["fx_usdhkd"]); fx_hk["trade_date"] = fx_hk["trade_date"].astype(str)
    fx_cn = pd.DataFrame(raw["fx_usdcnh"]); fx_cn["trade_date"] = fx_cn["trade_date"].astype(str)
    fx = fx_hk.merge(fx_cn, on="trade_date", suffixes=("_hk", "_cn"))
    fx["hkd_cny"] = fx["bid_close_cn"] / fx["bid_close_hk"]
    fx["year"] = fx["trade_date"].str[:4]
    fx_year = fx.groupby("year")["hkd_cny"].last()

    ye = daily.sort_values("trade_date").groupby("year").last()
    df["股价_HKD"] = ye["close"].reindex(df.index.str[:4]).values
    df["总股本"] = ye["total_share"].reindex(df.index.str[:4]).values
    df["市值_HKD"] = df["股价_HKD"] * df["总股本"]
    df["HKDCNY"] = df.index.str[:4].map(fx_year)
    df["市值_CNY"] = df["市值_HKD"] * df["HKDCNY"]
    df["有息负债"] = df[["短期贷款","长期贷款","应付债券","可转债","租赁负债_流","租赁负债_非"]].sum(axis=1, min_count=1)
    # 注：Tushare 2025 年「短期存款」为现金及等价物附注重复项（流动资产仅+77亿），不计入现金
    df["现金"] = df["现金及等价物"]
    df["EV_CNY"] = df["市值_CNY"] + df["有息负债"] - df["现金"]
    df["FCF/EV"] = df["FCF"] / df["EV_CNY"] * 100
    df["FCF_Yield"] = df["FCF"] / df["市值_CNY"] * 100
    df["净现比"] = df["OCF"] / df["股东应占溢利"]
    df["毛利率"] = df["毛利"] / df["营业额"] * 100
    df["净利率"] = df["股东应占溢利"] / df["营业额"] * 100
    df["研发占收入"] = df["研发费用"] / df["营业额"] * 100
    df["负债率"] = df["总负债"] / df["总资产"] * 100
    df["净现金"] = df["现金"] - df["有息负债"]

    # 亿元
    yi = df.copy()
    for c in ["营业额","毛利","经营溢利","股东应占溢利","研发费用","销售及分销费用","行政开支",
              "OCF","CAPEX","FCF","现金","有息负债","总资产","总负债","股东权益","净资产","EV_CNY",
              "市值_CNY","净现金","存货","应收帐款","应付帐款","融资成本","应占合营公司溢利","应占联营公司溢利"]:
        yi[c] = (yi[c] / 1e8).round(2)
    yi["市值_HKD"] = (yi["市值_HKD"] / 1e8).round(2)
    yi["总股本"] = (yi["总股本"] / 1e8).round(4)
    for c in ["FCF/EV","FCF_Yield","净现比","毛利率","净利率","研发占收入","负债率","HKDCNY","股价_HKD"]:
        yi[c] = yi[c].round(2)

    cols = ["营业额","毛利率","经营溢利","股东应占溢利","净利率","研发费用","研发占收入","OCF","CAPEX","FCF","净现比","现金","有息负债","净现金","总资产","总负债","负债率","股东权益","市值_HKD","HKDCNY","市值_CNY","EV_CNY","FCF_Yield","FCF/EV","股价_HKD","总股本"]
    show = yi.loc[yi.index >= "20190101", cols]
    print(show.to_string())
    yi.to_csv(CACHE / "00175_annual_calc.csv", encoding="utf-8-sig")

    # ---- 最新季报 ----
    print("\n===== 最新报告期（累计） =====")
    f = fi.sort_values("end_date")
    print(f[["end_date","report_type","operate_income","operate_income_yoy","holder_profit","holder_profit_yoy","gross_profit_ratio","net_profit_ratio","roe_avg","debt_asset_ratio","basic_eps","pe_ttm","pb_ttm","dividend_rate","divi_ratio"]].tail(10).to_string())

    # ---- 单季拆分 ----
    print("\n===== 单季拆分（亿元） =====")
    q = f[f.end_date.isin([f"{y}{m}" for y in range(2024,2027) for m in ["0331","0630","0930","1231"]])].copy()
    q = q.sort_values("end_date").set_index("end_date")
    q["rev_q"] = q["operate_income"].diff().fillna(q["operate_income"]) / 1e8
    q["np_q"] = q["holder_profit"].diff().fillna(q["holder_profit"]) / 1e8
    # 每年Q1本身就是单季
    for y in ["2024","2025","2026"]:
        q.loc[f"{y}0331","rev_q"] = q.loc[f"{y}0331","operate_income"]/1e8
        q.loc[f"{y}0331","np_q"] = q.loc[f"{y}0331","holder_profit"]/1e8
    print(q[["rev_q","np_q","gross_profit_ratio","net_profit_ratio"]].round(2).to_string())

    # ---- 历史 PE/PB 分位 ----
    print("\n===== 估值历史分位 =====")
    daily = daily.sort_values("trade_date").reset_index(drop=True)
    f2 = fi.drop_duplicates("end_date").set_index("end_date").sort_index()
    shares_map = f2["issued_common_shares"]
    # 用公告日 std_report_date 作为可用起点，避免前视
    avail = []
    for ed in f2.index:
        sr = str(f2.loc[ed, "std_report_date"])
        avail.append((sr, ed))
    avail = sorted([a for a in avail if a[0] not in ("nan", "None", "")])
    def pick_period(ymd):
        elig = [ed for sr, ed in avail if sr <= ymd]
        return elig[-1] if elig else None
    def ttm_profit(end_date):
        y = int(end_date[:4])
        if end_date.endswith("1231"):
            return f2.loc[end_date, "holder_profit"]
        prev = f"{y-1}{end_date[4:]}"
        if end_date in f2.index and prev in f2.index and f"{y-1}1231" in f2.index:
            return f2.loc[end_date, "holder_profit"] + f2.loc[f"{y-1}1231", "holder_profit"] - f2.loc[prev, "holder_profit"]
        return None
    daily["hkd_cny"] = daily["year"].map(fx_year)
    daily["px_cny"] = daily["close"] * daily["hkd_cny"]
    daily["period"] = daily["trade_date"].map(pick_period)
    daily["ttm_eps"] = daily["period"].map(lambda ed: (ttm_profit(ed) / shares_map.loc[ed]) if ed and ttm_profit(ed) else None)
    daily["bps"] = daily["period"].map(lambda ed: f2.loc[ed, "bps"] if ed else None)
    daily["pe"] = daily["px_cny"] / daily["ttm_eps"]
    daily["pb"] = daily["px_cny"] / daily["bps"]
    cur = daily.iloc[-1]
    five = daily[daily.year >= "2021"].dropna(subset=["pe"])
    five_pb = daily[daily.year >= "2021"].dropna(subset=["pb"])
    print("最新交易日 %s 收盘 %.2f HKD, HKDCNY %.4f, 市值 %.1f亿CNY" % (
        cur["trade_date"], cur["close"], cur["hkd_cny"], cur["total_mv"]*cur["hkd_cny"]/1e8))
    print("PE(TTM): 当前 %.2f | 近5年均值 %.2f | 中位 %.2f | 分位 %.1f%%" % (
        cur["pe"], five["pe"].mean(), five["pe"].median(), (five["pe"] < cur["pe"]).mean()*100))
    print("PB(MRQ): 当前 %.2f | 近5年均值 %.2f | 中位 %.2f | 分位 %.1f%%" % (
        cur["pb"], five_pb["pb"].mean(), five_pb["pb"].median(), (five_pb["pb"] < cur["pb"]).mean()*100))
    print("近5年 PE min/max: %.2f / %.2f ; PB min/max: %.2f / %.2f" % (
        five["pe"].min(), five["pe"].max(), five_pb["pb"].min(), five_pb["pb"].max()))
    daily[["trade_date","close","pe","pb","total_mv","ttm_eps","bps"]].to_csv(CACHE/"00175_daily_val.csv", index=False)

if __name__ == "__main__":
    main()
