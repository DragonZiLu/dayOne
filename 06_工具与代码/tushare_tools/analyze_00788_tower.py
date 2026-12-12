#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中国铁塔（00788.HK）数据拉取与核心指标计算
- Tushare Pro 港股接口：hk_basic / hk_daily / hk_fina_indicator / hk_income / hk_balancesheet / hk_cashflow
- 输出缓存到 06_工具与代码/cache/00788/
用法: python3 analyze_00788_tower.py
"""
import os
import json
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
import tushare as ts

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent / "cache" / "00788"
CACHE.mkdir(parents=True, exist_ok=True)

load_dotenv(HERE / ".env")
pro = ts.pro_api(os.getenv("TUSHARE_TOKEN"))
TS_CODE = "00788.HK"

# 2025-02-20 起 10 合 1 并股：并股前股本 176.8bn，并股后 17.68bn
SHARES_NEW = 17.68e9
SPLIT_DATE = "20250220"


def save(name, df):
    df.to_json(CACHE / f"{name}.json", orient="records", force_ascii=False, indent=1)


def pivot(df):
    df = df.copy()
    df["d"] = pd.to_datetime(df["end_date"]).dt.strftime("%Y-%m-%d")
    df["v"] = pd.to_numeric(df["ind_value"], errors="coerce")
    return df.pivot_table(index="d", columns="ind_name", values="v", aggfunc="first").sort_index()


def main():
    basic = pro.hk_basic(list_status="L")
    basic = basic[basic.ts_code == TS_CODE]
    save("basic_info", basic)

    fi = pro.hk_fina_indicator(ts_code=TS_CODE).sort_values("end_date")
    save("fina_indicator", fi)

    inc = pivot(pro.hk_income(ts_code=TS_CODE))
    bs = pivot(pro.hk_balancesheet(ts_code=TS_CODE))
    cf = pivot(pro.hk_cashflow(ts_code=TS_CODE))
    save("income", inc.reset_index())
    save("balancesheet", bs.reset_index())
    save("cashflow", cf.reset_index())

    daily = pro.hk_daily(ts_code=TS_CODE, start_date="20180101", end_date="20261231")
    daily = daily.sort_values("trade_date")
    save("daily", daily)

    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 100)

    ann = fi[fi.end_date.str.endswith("1231")].copy()
    ann["rev"] = (ann.operate_income / 1e8).round(1)
    ann["np"] = (ann.holder_profit / 1e8).round(2)
    ann["ocf"] = (ann.netcash_operate / 1e8).round(1)
    print("\n=== 年报：营收 / 归母 / OCF / ROE / 负债率 ===")
    print(ann[["end_date", "rev", "operate_income_yoy", "np", "holder_profit_yoy",
               "roe_avg", "net_profit_ratio", "ocf", "debt_asset_ratio"]].to_string(index=False))

    print("\n=== 现金流量表（年报，亿元）===")
    cols = ["经营业务现金净额", "购建固定资产", "购建无形资产及其他资产", "已付股息(融资)", "已付利息(融资)", "加:折旧及摊销"]
    cf_y = cf[cf.index.str.endswith("12-31")][cols] / 1e8
    print(cf_y.round(1).to_string())

    print("\n=== 资产负债表（年报，亿元）===")
    bcols = ["现金及等价物", "短期贷款", "长期贷款", "融资租赁负债(流动)", "融资租赁负债(非流动)",
             "总资产", "总负债", "股东权益", "少数股东权益"]
    bs_y = bs[bs.index.str.endswith("12-31")][bcols] / 1e8
    print(bs_y.round(1).to_string())

    print("\n=== 最新中报现金流量表（亿元）===")
    print((cf[cf.index.str.endswith("06-30")][cols] / 1e8).round(1).tail(4).to_string())

    print("\n=== 最新中报资产负债表（亿元）===")
    print((bs[bs.index.str.endswith("06-30")][bcols] / 1e8).round(1).tail(3).to_string())

    # ---- FCF / EV 逐年 ----
    rows = []
    for y in range(2019, 2027):
        d = f"{y}-12-31"
        if d not in cf.index or d not in bs.index:
            continue
        c, b = cf.loc[d], bs.loc[d]
        fcf = (c.get("经营业务现金净额", float("nan"))
               - c.get("购建固定资产", 0) - c.get("购建无形资产及其他资产", 0))
        debt = sum(b.get(k, 0) for k in ["短期贷款", "长期贷款", "融资租赁负债(流动)", "融资租赁负债(非流动)"])
        cash = b.get("现金及等价物", 0)
        # 年末股价
        px = daily[daily.trade_date <= d.replace("-", "")].tail(1)["close"]
        price = float(px.iloc[0]) if len(px) else float("nan")
        shares = SHARES_NEW if y >= 2025 else SHARES_NEW * 10
        mcap_hkd = price * shares / 1e8
        fx = 0.92  # HKD->CNY 近似
        mcap = mcap_hkd * fx
        ev = mcap + debt / 1e8 - cash / 1e8
        rows.append({"year": y, "FCF亿": round(fcf / 1e8, 1), "市值亿HKD": round(mcap_hkd, 0),
                     "市值亿CNY": round(mcap, 0), "有息负债亿": round(debt / 1e8, 1),
                     "现金亿": round(cash / 1e8, 1), "EV亿": round(ev, 0),
                     "FCF/EV%": round(fcf / 1e8 / ev * 100, 2) if ev else None,
                     "股价HKD": price})
    print("\n=== FCF / EV 逐年（市值按年末收盘，HKD→CNY 0.92）===")
    print(pd.DataFrame(rows).to_string(index=False))

    # 当前快照
    last = daily.iloc[-1]
    print(f"\n最新交易日 {last.trade_date} 收盘 {last.close} HKD；股本 {SHARES_NEW/1e8:.2f} 亿股")
    print(f"市值 ≈ {last.close*SHARES_NEW/1e8:.0f} 亿 HKD ≈ {last.close*SHARES_NEW/1e8*0.92:.0f} 亿 CNY")
    for d in ["2026-06-30", "2025-12-31"]:
        r = fi[fi.end_date == d.replace("-", "")].iloc[0]
        print(f"{d}: EPS {r.basic_eps}, BPS {r.bps}, PE(TTM) {r.pe_ttm}, PB {r.pb_ttm}, "
              f"分红率 {r.divi_ratio}%, 股息率 {r.dividend_rate}%")


if __name__ == "__main__":
    main()
