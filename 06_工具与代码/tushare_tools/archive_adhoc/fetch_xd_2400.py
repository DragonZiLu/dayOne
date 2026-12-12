#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""心动公司(02400.HK) / TapTap 数据采集：行情 + 估值 + 财务指标 + 三表

用法: python3 fetch_xd_2400.py
输出: cache/xd2400/
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import akshare as ak
import pandas as pd

CODE = "02400"
NAME = "心动公司"
OUT = Path(__file__).resolve().parent / "cache" / "xd2400"
OUT.mkdir(parents=True, exist_ok=True)

VALUATION_ITEMS = ["市盈率(TTM)", "市净率", "总市值", "市现率", "市销率"]


def safe(fn, desc=""):
    try:
        return fn()
    except Exception as e:
        print(f"  [WARN] {desc} 失败: {repr(e)[:200]}")
        return None


def main():
    rec = {"code": CODE, "name": NAME}

    # 1) 历史行情（前复权 + 不复权）
    for adj in ["qfq", ""]:
        daily = safe(lambda: ak.stock_hk_daily(symbol=CODE, adjust=adj), f"daily adj={adj}")
        if daily is not None and len(daily):
            daily["date"] = pd.to_datetime(daily["date"])
            tag = adj or "raw"
            daily.to_csv(OUT / f"daily_{tag}.csv", index=False)
            last = daily.iloc[-1]
            print(f"\n[{tag}] last={last['date'].date()} close={last['close']}")
            if tag == "qfq":
                rec["last_date"] = str(last["date"].date())
                rec["last_close_qfq"] = float(last["close"])
                for label, days in [("ret_3m", 60), ("ret_6m", 125), ("ret_1y", 250),
                                    ("ret_2y", 500), ("ret_3y", 750), ("ret_5y", 1250)]:
                    if len(daily) > days:
                        prev = daily["close"].iloc[-days - 1]
                        rec[label] = round(float(last["close"] / prev - 1) * 100, 2)
                ytd = daily[daily["date"] >= f"{last['date'].year}-01-01"]
                if len(ytd) > 1:
                    rec["ret_ytd"] = round(float(last["close"] / ytd["close"].iloc[0] - 1) * 100, 2)
                recent = daily[daily["date"] >= last["date"] - pd.Timedelta(days=365)]
                rec["dd_from_52w_high"] = round(float(last["close"] / recent["close"].max() - 1) * 100, 2)
                rec["ret_from_5y_low"] = round(
                    float(last["close"] / daily["close"].min() - 1) * 100, 2)
                rec["all_time_high"] = float(daily["close"].max())
                rec["all_time_low"] = float(daily["close"].min())

    # 2) 估值
    for ind in VALUATION_ITEMS:
        for period in ["近一年", "近三年", "近十年"]:
            df = safe(lambda: ak.stock_hk_valuation_baidu(symbol=CODE, indicator=ind, period=period),
                      f"{ind} {period}")
            if df is not None and len(df):
                tag = ind.replace("(", "_").replace(")", "")
                df.to_csv(OUT / f"val_{tag}_{period}.csv", index=False)
                if period == "近一年":
                    rec[ind] = float(df["value"].iloc[-1])
                    vals = pd.to_numeric(df["value"], errors="coerce").dropna()
                    rec[f"{ind}_1y_min"] = float(vals.min())
                    rec[f"{ind}_1y_max"] = float(vals.max())
                    rec[f"{ind}_1y_median"] = float(vals.median())
                elif period == "近三年":
                    vals = pd.to_numeric(df["value"], errors="coerce").dropna()
                    rec[f"{ind}_3y_median"] = float(vals.median())
                    rec[f"{ind}_3y_pct"] = round(float((vals <= rec.get(ind, vals.iloc[-1])).mean() * 100), 1)
            time.sleep(0.4)

    # 3) 财务指标（年度 + 报告期）
    for ind_type in ["年度", "报告期"]:
        df = safe(lambda: ak.stock_financial_hk_analysis_indicator_em(symbol=CODE, indicator=ind_type),
                  f"indicator {ind_type}")
        if df is not None and len(df):
            df.to_csv(OUT / f"indicator_{ind_type}.csv", index=False)
            print(f"\n=== indicator {ind_type} ===")
            print(df.head(8).to_string())
        time.sleep(0.4)

    # 4) 三表（年度 + 报告期）
    for tbl in ["利润表", "资产负债表", "现金流量表"]:
        for ind_type in ["年度", "报告期"]:
            df = safe(lambda: ak.stock_financial_hk_report_em(stock=CODE, symbol=tbl, indicator=ind_type),
                      f"{tbl} {ind_type}")
            if df is not None and len(df):
                df.to_csv(OUT / f"{tbl}_{ind_type}.csv", index=False)
                print(f"  ✓ {tbl}_{ind_type}.csv rows={len(df)}")
            time.sleep(0.3)

    (OUT / "summary.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n" + json.dumps(rec, ensure_ascii=False, indent=2))
    print(f"\n✅ 写入 {OUT}")


if __name__ == "__main__":
    main()
