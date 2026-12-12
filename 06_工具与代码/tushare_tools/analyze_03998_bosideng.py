#!/usr/bin/env python3
"""波司登 03998.HK 数据拉取与核心财务/估值计算（财年 3 月 31 日结束）"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pandas as pd
import tushare as ts
from config import tushare_cfg

pro = ts.pro_api(tushare_cfg.token)
CACHE = Path(__file__).resolve().parent / "cache"
CODE = "03998.HK"


def pull():
    out = {}
    fi = pro.hk_fina_indicator(ts_code=CODE)
    out["fina_indicator"] = fi.to_dict("records")
    for api in ["hk_income", "hk_cashflow", "hk_balancesheet"]:
        df = getattr(pro, api)(ts_code=CODE)
        out[api] = df.to_dict("records")
    d = pro.hk_daily_adj(ts_code=CODE, start_date="20150101", end_date="20261231")
    out["hk_daily_adj"] = d.to_dict("records")
    fx_hk = pro.fx_daily(ts_code="USDHKD.FXCM", start_date="20150101", end_date="20261231")
    fx_cn = pro.fx_daily(ts_code="USDCNH.FXCM", start_date="20150101", end_date="20261231")
    out["fx_usdhkd"] = fx_hk.to_dict("records")
    out["fx_usdcnh"] = fx_cn.to_dict("records")
    (CACHE / "03998.HK_research_data.json").write_text(
        json.dumps(out, ensure_ascii=False, default=str), encoding="utf-8")
    print("saved raw:", {k: len(v) for k, v in out.items()})
    return out


def pivot(df, key="ind_name", val="ind_value"):
    df = df.copy()
    df["end_date"] = df["end_date"].astype(str)
    return df.pivot_table(index="end_date", columns=key, values=val, aggfunc="first").sort_index()


def main():
    raw = pull()
    inc = pivot(pd.DataFrame(raw["hk_income"]))
    cf = pivot(pd.DataFrame(raw["hk_cashflow"]))
    bs = pivot(pd.DataFrame(raw["hk_balancesheet"]))
    fi = pd.DataFrame(raw["fina_indicator"])
    fi["end_date"] = fi["end_date"].astype(str)

    ann_i = inc[inc.index.str.endswith("0331")]
    ann_c = cf[cf.index.str.endswith("0331")]
    ann_b = bs[bs.index.str.endswith("0331")]

    df = pd.DataFrame(index=ann_i.index)
    df["营业额"] = ann_i.get("营业额")
    df["销售成本"] = ann_i.get("销售成本")
    df["毛利"] = ann_i.get("毛利")
    df["销售及分销费用"] = ann_i.get("销售及分销费用")
    df["行政开支"] = ann_i.get("行政开支")
    df["其他收入"] = ann_i.get("其他收入")
    df["其他收益"] = ann_i.get("其他收益")
    df["其他支出"] = ann_i.get("其他支出")
    df["经营溢利"] = ann_i.get("经营溢利")
    df["融资成本"] = ann_i.get("融资成本")
    df["应占联营公司溢利"] = ann_i.get("应占联营公司溢利")
    df["除税前溢利"] = ann_i.get("除税前溢利")
    df["税项"] = ann_i.get("税项")
    df["股东应占溢利"] = ann_i.get("股东应占溢利")
    df["少数股东损益"] = ann_i.get("少数股东损益")

    df["OCF"] = ann_c.get("经营业务现金净额")
    # 2026 年报 Tushare 流出项符号翻转（负数），统一取绝对值
    df["CAPEX_PP"] = ann_c.get("购建固定资产").abs()
    df["CAPEX_INT"] = ann_c.get("购建无形资产及其他资产").abs()
    df["CAPEX"] = df["CAPEX_PP"].fillna(0) + df["CAPEX_INT"].fillna(0)
    df["FCF"] = df["OCF"] - df["CAPEX"]
    df["已付股息"] = ann_c.get("已付股息(融资)").abs()
    df["回购股份"] = ann_c.get("回购股份").abs()
    df["DA"] = ann_c.get("加:折旧及摊销")
    df["存货变动"] = ann_c.get("存货(增加)减少")
    df["应收减少"] = ann_c.get("应收帐款减少")

    for k in ["现金及等价物", "短期存款", "中长期存款", "受限制存款及现金", "现金及等价物(非流动)",
              "其他金融资产(流动)", "其他金融资产(非流动)",
              "短期贷款", "长期贷款", "应付债券", "可转换票据及债券", "融资租赁负债(流动)",
              "融资租赁负债(非流动)", "总资产", "总负债", "股东权益", "少数股东权益", "净资产",
              "存货", "应收帐款", "应付帐款", "流动资产合计", "流动负债合计", "股本", "储备"]:
        df[k] = ann_b.get(k)

    daily = pd.DataFrame(raw["hk_daily_adj"])
    daily["trade_date"] = daily["trade_date"].astype(str)
    daily["year"] = daily["trade_date"].str[:4]
    fx_hk = pd.DataFrame(raw["fx_usdhkd"]); fx_hk["trade_date"] = fx_hk["trade_date"].astype(str)
    fx_cn = pd.DataFrame(raw["fx_usdcnh"]); fx_cn["trade_date"] = fx_cn["trade_date"].astype(str)
    fx = fx_hk.merge(fx_cn, on="trade_date", suffixes=("_hk", "_cn"))
    fx["hkd_cny"] = fx["bid_close_cn"] / fx["bid_close_hk"]
    fx["year"] = fx["trade_date"].str[:4]
    fx_year = fx.groupby("year")["hkd_cny"].last()

    # 财年市值：取财年末 3-31 附近收盘
    daily = daily.sort_values("trade_date")
    def px_at(y):
        sub = daily[(daily.trade_date <= f"{y}0331")]
        return sub.iloc[-1] if len(sub) else None
    px, sh, mv = [], [], []
    for ed in df.index:
        y = ed[:4]
        r = px_at(y)
        if r is None:
            px.append(None); sh.append(None); mv.append(None)
        else:
            px.append(r["close"]); sh.append(r["total_share"])
            mv.append(r["close"] * r["total_share"])
    df["股价_HKD"] = px; df["总股本"] = sh; df["市值_HKD"] = mv
    df["HKDCNY"] = df.index.str[:4].map(fx_year)
    df["市值_CNY"] = df["市值_HKD"] * df["HKDCNY"]

    df["有息负债"] = df[["短期贷款", "长期贷款", "应付债券", "可转换票据及债券",
                       "融资租赁负债(流动)", "融资租赁负债(非流动)"]].sum(axis=1, min_count=1)
    # 现金口径：现金及等价物 + 短期存款 + 中长期存款（受限制存款不计）
    df["现金"] = df[["现金及等价物", "短期存款", "中长期存款"]].sum(axis=1, min_count=1)
    # 广义现金：再计入「其他金融资产(流动)」（结构性存款/理财，剔除前 EV 会虚高）
    df["广义现金"] = df["现金"] + df["其他金融资产(流动)"].fillna(0)
    df["EV_CNY"] = df["市值_CNY"] + df["有息负债"] - df["广义现金"]
    df["EV_CNY_窄"] = df["市值_CNY"] + df["有息负债"] - df["现金"]
    df["FCF/EV"] = df["FCF"] / df["EV_CNY"] * 100
    df["FCF_Yield"] = df["FCF"] / df["市值_CNY"] * 100
    df["净现比"] = df["OCF"] / df["股东应占溢利"]
    df["FCF/净利"] = df["FCF"] / df["股东应占溢利"]
    df["毛利率"] = df["毛利"] / df["营业额"] * 100
    df["净利率"] = df["股东应占溢利"] / df["营业额"] * 100
    df["销售费用率"] = df["销售及分销费用"] / df["营业额"] * 100
    df["管理费用率"] = df["行政开支"] / df["营业额"] * 100
    df["负债率"] = df["总负债"] / df["总资产"] * 100
    df["净现金"] = df["广义现金"] - df["有息负债"]
    df["ROE"] = df["股东应占溢利"] / ((df["股东权益"] + df["股东权益"].shift(1)) / 2) * 100
    df["期末ROE"] = df["股东应占溢利"] / df["股东权益"] * 100
    df["资产周转率"] = df["营业额"] / ((df["总资产"] + df["总资产"].shift(1)) / 2)
    df["权益乘数"] = ((df["总资产"] + df["总资产"].shift(1)) / 2) / ((df["股东权益"] + df["股东权益"].shift(1)) / 2)
    df["派息率"] = df["已付股息"] / df["股东应占溢利"] * 100

    yi = df.copy()
    for c in ["营业额", "销售成本", "毛利", "销售及分销费用", "行政开支", "其他收入", "其他收益",
              "其他支出", "经营溢利", "融资成本", "除税前溢利", "税项", "股东应占溢利", "少数股东损益",
              "OCF", "CAPEX", "FCF", "已付股息", "回购股份", "DA", "存货变动", "应收减少",
              "现金及等价物", "短期存款", "中长期存款", "受限制存款及现金", "短期贷款", "长期贷款",
              "应付债券", "可转换票据及债券", "总资产", "总负债", "股东权益", "少数股东权益", "净资产",
              "存货", "应收帐款", "应付帐款", "流动资产合计", "流动负债合计", "现金", "有息负债",
              "EV_CNY", "EV_CNY_窄", "市值_CNY", "净现金", "股本", "储备",
              "其他金融资产(流动)", "其他金融资产(非流动)", "广义现金", "融资租赁负债(流动)", "融资租赁负债(非流动)"]:
        yi[c] = (yi[c] / 1e8).round(2)
    yi["市值_HKD"] = (yi["市值_HKD"] / 1e8).round(2)
    yi["总股本"] = (yi["总股本"] / 1e8).round(3)
    for c in ["FCF/EV", "FCF_Yield", "净现比", "FCF/净利", "毛利率", "净利率", "销售费用率",
              "管理费用率", "负债率", "ROE", "期末ROE", "派息率", "HKDCNY", "股价_HKD",
              "资产周转率", "权益乘数"]:
        yi[c] = yi[c].round(3)

    cols = ["营业额", "毛利率", "销售费用率", "经营溢利", "股东应占溢利", "净利率", "OCF", "CAPEX",
            "FCF", "净现比", "FCF/净利", "现金", "广义现金", "有息负债", "净现金", "总资产", "总负债",
            "负债率", "股东权益", "ROE", "派息率", "市值_HKD", "HKDCNY", "市值_CNY", "EV_CNY",
            "FCF_Yield", "FCF/EV", "股价_HKD", "总股本"]
    show = yi.loc[yi.index >= "20160331", cols]
    print(show.to_string())
    yi.to_csv(CACHE / "03998_annual_calc.csv", encoding="utf-8-sig")

    print("\n===== 现金/存款科目拆解（亿） =====")
    print(yi.loc[yi.index >= "20200331", ["现金及等价物", "短期存款", "中长期存款", "受限制存款及现金",
                                          "现金及等价物(非流动)", "短期贷款", "长期贷款", "应付债券",
                                          "融资租赁负债(流动)", "融资租赁负债(非流动)", "有息负债"]].to_string())

    print("\n===== 现金流拆解（亿） =====")
    print(yi.loc[yi.index >= "20190331", ["OCF", "DA", "存货变动", "应收减少", "CAPEX", "FCF", "已付股息", "回购股份"]].to_string())

    # 最新中报
    print("\n===== 最新报告期（累计） =====")
    f = fi.sort_values("end_date")
    print(f[["end_date", "report_type", "std_report_date", "operate_income", "operate_income_yoy",
             "holder_profit", "holder_profit_yoy", "gross_profit_ratio", "net_profit_ratio", "roe_avg",
             "debt_asset_ratio", "basic_eps", "netcash_operate"]].tail(8).to_string())

    # 最新中报三表关键行
    print("\n===== 最新中报关键科目（亿） =====")
    lq = "20260930"
    for nm, tab in [("利润表", inc), ("现金流量表", cf), ("资产负债表", bs)]:
        if lq in tab.index:
            s = tab.loc[lq].dropna().sort_index()
            print(f"--- {nm} ---")
            print((s / 1e8).round(2).to_string())

    # 估值历史分位
    print("\n===== 估值历史分位 =====")
    daily2 = daily.reset_index(drop=True).copy()
    f2 = fi.drop_duplicates("end_date").set_index("end_date").sort_index()
    shares_map = f2["issued_common_shares"]
    # 用「报告期 + 披露滞后」作为可用起点，防前视：年报 6 月下旬（约 +90 天）、中报 11 月下旬（约 +60 天）
    avail = sorted([((pd.Timestamp(ed) + pd.Timedelta(days=90 if ed.endswith("0331") else 60)).strftime("%Y%m%d"), ed)
                    for ed in f2.index])
    def pick_period(ymd):
        elig = [ed for sr, ed in avail if sr <= ymd]
        return elig[-1] if elig else None
    def ttm_profit(end_date):
        y = int(end_date[:4])
        if end_date.endswith("0331"):
            return f2.loc[end_date, "holder_profit"]
        # 财年 3 月结束：2026-09-30 的上一完整财年是 2026-03-31，同期 2025-09-30
        prev = f"{y-1}{end_date[4:]}"
        if end_date in f2.index and prev in f2.index and f"{y}0331" in f2.index:
            return f2.loc[end_date, "holder_profit"] + f2.loc[f"{y}0331", "holder_profit"] - f2.loc[prev, "holder_profit"]
        return None
    daily2["hkd_cny"] = daily2["year"].map(fx_year)
    daily2["px_cny"] = daily2["close"] * daily2["hkd_cny"]
    daily2["period"] = daily2["trade_date"].map(pick_period)
    daily2["ttm_eps"] = daily2["period"].map(lambda ed: (ttm_profit(ed) / shares_map.loc[ed]) if ed and ttm_profit(ed) else None)
    daily2["bps"] = daily2["period"].map(lambda ed: f2.loc[ed, "bps"] if ed else None)
    daily2["pe"] = daily2["px_cny"] / daily2["ttm_eps"]
    daily2["pb"] = daily2["px_cny"] / daily2["bps"]
    cur = daily2.iloc[-1]
    five = daily2[daily2.year >= "2021"].dropna(subset=["pe"])
    five_pb = daily2[daily2.year >= "2021"].dropna(subset=["pb"])
    print("最新交易日 %s 收盘 %.2f HKD, HKDCNY %.4f, 总市值 %.1f亿HKD / %.1f亿CNY" % (
        cur["trade_date"], cur["close"], cur["hkd_cny"], cur["total_mv"]/1e8, cur["total_mv"]*cur["hkd_cny"]/1e8))
    print("PE(TTM): 当前 %.2f | 近5年均值 %.2f | 中位 %.2f | 分位 %.1f%%" % (
        cur["pe"], five["pe"].mean(), five["pe"].median(), (five["pe"] < cur["pe"]).mean()*100))
    print("PB(MRQ): 当前 %.2f | 近5年均值 %.2f | 中位 %.2f | 分位 %.1f%%" % (
        cur["pb"], five_pb["pb"].mean(), five_pb["pb"].median(), (five_pb["pb"] < cur["pb"]).mean()*100))
    print("近5年 PE min/max: %.2f / %.2f ; PB min/max: %.2f / %.2f" % (
        five["pe"].min(), five["pe"].max(), five_pb["pb"].min(), five_pb["pb"].max()))
    print("52周高低: %.2f / %.2f" % (daily2.tail(250)["close"].max(), daily2.tail(250)["close"].min()))
    print("历史最高收盘: %.2f 于 %s" % (daily2["close"].max(), daily2.loc[daily2["close"].idxmax(), "trade_date"]))

    # 股息：用「本财年已付股息（=上一财年宣派）」/ 上年归母 得派息率，并据此估股息率
    print("\n===== 分红测算 =====")
    dv = yi[["已付股息", "股东应占溢利", "派息率", "总股本"]].copy()
    dv["每股_CNY"] = dv["已付股息"] / dv["总股本"]
    dv["每股_HKD_按现价汇率"] = dv["每股_CNY"] / cur["hkd_cny"]
    dv["对应股息率_现价"] = dv["每股_HKD_按现价汇率"] / cur["close"] * 100
    print(dv.loc[dv.index >= "20190331"].round(3).to_string())
    print("当年（FY2026）宣派需以公告核对；上表已付股息属上一财年宣派口径")
    daily2[["trade_date", "close", "pe", "pb", "total_mv", "ttm_eps", "bps"]].to_csv(CACHE/"03998_daily_val.csv", index=False)

    # 半年度序列
    print("\n===== 半年度序列（亿） =====")
    half = ["20210331", "20210930", "20220331", "20220930", "20230331", "20230930", "20240331",
            "20240930", "20250331", "20250930", "20260331", "20260930"]
    rows = []
    for ed in half:
        if ed in inc.index:
            rows.append({
                "期末": ed,
                "营收": inc.loc[ed].get("营业额", 0)/1e8,
                "毛利": inc.loc[ed].get("毛利", 0)/1e8,
                "毛利率": inc.loc[ed].get("毛利", 0)/inc.loc[ed].get("营业额", 1)*100,
                "销售费用": inc.loc[ed].get("销售及分销费用", 0)/1e8,
                "销售费用率": inc.loc[ed].get("销售及分销费用", 0)/inc.loc[ed].get("营业额", 1)*100,
                "归母": inc.loc[ed].get("股东应占溢利", 0)/1e8,
                "净利率": inc.loc[ed].get("股东应占溢利", 0)/inc.loc[ed].get("营业额", 1)*100,
                "OCF": cf.loc[ed].get("经营业务现金净额", 0)/1e8 if ed in cf.index else None,
            })
    hdf = pd.DataFrame(rows).round(2)
    print(hdf.to_string(index=False))
    hdf.to_csv(CACHE/"03998_halfyear.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
