#!/usr/bin/env python3
"""泡泡玛特 09992.HK 2026 中报 + 2025 年报关键财务提取与指标计算
数据源：AkShare 东方财富港股报表（结构化 API，非网页搜索）
"""
import json
from pathlib import Path

import akshare as ak
import pandas as pd

CACHE = Path(__file__).resolve().parent / "cache"
STOCK = "09992"

IC = {
    "004001001": "营业额", "004005002": "销售成本", "004007999": "毛利",
    "004010002": "其他收益", "004010003": "销售及分销费用", "004010004": "行政开支",
    "004010999": "经营溢利", "004011201": "融资成本", "004011999": "除税前溢利",
    "004012001": "税项", "004012999": "除税后溢利", "004025001": "少数股东损益",
    "004025002": "股东应占溢利", "004027002": "每股基本盈利",
}
CF = {
    "003999": "经营业务现金净额_OCF",
    "005005": "购建固定资产_CAPEX_PP",
    "005007": "购建无形资产_CAPEX_INT",
    "005999": "投资业务现金净额",
    "007999": "融资业务现金净额",
}
BS = {
    "004002010": "现金及等价物", "004002011": "短期存款", "004002001": "存货",
    "004002003": "应收帐款", "004002999": "流动资产合计", "004011999": "流动负债合计",
    "004020999": "非流动负债合计", "004025999": "总负债", "004030999": "股东权益",
    "004027999": "少数股东权益", "004036999": "总权益", "004009999": "总资产",
    "004011010": "短期贷款", "004011006": "融资租赁负债_流动",
    "004020005": "融资租赁负债_非流动", "004020010": "其他非流动负债",
}


def pivot(symbol, key_map, dates):
    df = ak.stock_financial_hk_report_em(stock=STOCK, symbol=symbol, indicator="报告期")
    df = df.copy()
    df["item_id"] = df["STD_ITEM_CODE"].astype(str).str.strip().str.lstrip("'").str.zfill(6)
    df = df[df["item_id"].isin(key_map)]
    df["item"] = df["item_id"].map(key_map)
    df["dt"] = pd.to_datetime(df["REPORT_DATE"]).dt.strftime("%Y-%m-%d")
    df["val"] = pd.to_numeric(df["AMOUNT"], errors="coerce") / 1e8
    p = df.pivot_table(index="dt", columns="item", values="val", aggfunc="first").sort_index()
    return p[p.index.isin(dates)]


dates = ["2023-12-31", "2024-06-30", "2024-12-31", "2025-06-30", "2025-12-31", "2026-06-30"]
ic = pivot("利润表", IC, dates)
cf = pivot("现金流量表", CF, dates)
bs = pivot("资产负债表", BS, dates)

print("=== 利润表（亿元）===")
print(ic.to_string())
print("\n=== 现金流量表（亿元）===")
print(cf.to_string())
print("\n=== 资产负债表（亿元）===")
print(bs.to_string())

# ---- 指标计算 ----
out = {"income_yi": ic.round(3).to_dict(), "cashflow_yi": cf.round(3).to_dict(),
       "balance_yi": bs.round(3).to_dict(), "derived": {}}

d = out["derived"]
for dt in ["2024-12-31", "2025-12-31", "2026-06-30"]:
    if dt not in ic.index:
        continue
    rev, gp = ic.loc[dt, "营业额"], ic.loc[dt, "毛利"]
    np_ = ic.loc[dt, "股东应占溢利"]
    d[f"gross_margin_{dt}"] = round(gp / rev * 100, 2)
    d[f"net_margin_{dt}"] = round(ic.loc[dt, "除税后溢利"] / rev * 100, 2)
    d[f"shares_implied_{dt}"] = round(np_ / ic.loc[dt, "每股基本盈利"], 2)

# TTM: 2025H2 + 2026H1
if "2025-12-31" in ic.index and "2025-06-30" in ic.index and "2026-06-30" in ic.index:
    for col in ["营业额", "毛利", "经营溢利", "除税后溢利", "股东应占溢利"]:
        ttm = ic.loc["2025-12-31", col] - ic.loc["2025-06-30", col] + ic.loc["2026-06-30", col]
        d[f"ttm_{col}"] = round(ttm, 2)
    ttm_ocf = cf.loc["2025-12-31", "经营业务现金净额_OCF"] - cf.loc["2025-06-30", "经营业务现金净额_OCF"] + cf.loc["2026-06-30", "经营业务现金净额_OCF"]
    ttm_capex = ((cf.loc["2025-12-31", "购建固定资产_CAPEX_PP"] - cf.loc["2025-06-30", "购建固定资产_CAPEX_PP"] + cf.loc["2026-06-30", "购建固定资产_CAPEX_PP"])
                 + (cf.loc["2025-12-31", "购建无形资产_CAPEX_INT"] - cf.loc["2025-06-30", "购建无形资产_CAPEX_INT"] + cf.loc["2026-06-30", "购建无形资产_CAPEX_INT"]))
    d["ttm_OCF"] = round(ttm_ocf, 2)
    d["ttm_CAPEX"] = round(ttm_capex, 2)
    d["ttm_FCF"] = round(ttm_ocf - ttm_capex, 2)

# 2026H1 同比
for col in ["营业额", "毛利", "经营溢利", "除税后溢利", "股东应占溢利"]:
    a, b = ic.loc["2026-06-30", col], ic.loc["2025-06-30", col]
    d[f"h1_yoy_{col}"] = round((a / b - 1) * 100, 2)
for col in ["经营业务现金净额_OCF"]:
    a, b = cf.loc["2026-06-30", col], cf.loc["2025-06-30", col]
    d[f"h1_yoy_{col}"] = round((a / b - 1) * 100, 2)

# 半年环比（2026H1 vs 2025H2）
for col in ["营业额", "股东应占溢利"]:
    h2_25 = ic.loc["2025-12-31", col] - ic.loc["2025-06-30", col]
    d[f"2026H1_vs_2025H2_{col}"] = round((ic.loc["2026-06-30", col] / h2_25 - 1) * 100, 2)

# 现金/有息负债/净现金
bs6 = bs.loc["2026-06-30"]
d["cash_total_2026H1"] = round(bs6.get("现金及等价物", 0) + bs6.get("短期存款", 0), 2)
d["int_debt_2026H1"] = round(sum(bs6.get(k, 0) or 0 for k in ["短期贷款", "融资租赁负债_流动", "融资租赁负债_非流动"]), 2)
d["net_cash_2026H1"] = round(d["cash_total_2026H1"] - d["int_debt_2026H1"], 2)
d["debt_ratio_2026H1"] = round(bs6["总负债"] / bs6["总资产"] * 100, 2)

out["derived"] = d
print("\n=== 派生指标 ===")
for k, v in d.items():
    print(f"{k}: {v}")

(CACHE / "popmart_09992_2026H1.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
print("\n✅ 已保存 cache/popmart_09992_2026H1.json")
