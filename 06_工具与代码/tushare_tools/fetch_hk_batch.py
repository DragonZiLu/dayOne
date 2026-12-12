#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""港股批量数据采集：行情 / 估值 / 财务指标 / 三表 / 股东权益

用法: python3 fetch_hk_batch.py
输出: cache/hk_batch/{code}_*.csv|json
"""
from __future__ import annotations

import json
import time
import traceback
from pathlib import Path

import akshare as ak
import pandas as pd

OUT = Path(__file__).resolve().parent / "cache" / "hk_batch"
OUT.mkdir(parents=True, exist_ok=True)

TARGETS = [
    ("00512", "远大医药"),
    ("00220", "统一企业中国"),
    ("00151", "中国旺旺"),
    ("00303", "VTECH HOLDINGS"),
    ("06110", "滔搏"),
    ("00968", "信义光能"),
]

VALUATION_ITEMS = ["市盈率(TTM)", "市净率", "总市值", "市现率"]


def safe(fn, desc=""):
    try:
        return fn()
    except Exception as e:
        print(f"  [WARN] {desc} 失败: {repr(e)[:150]}")
        return None


def main():
    summary = {}
    for code, name in TARGETS:
        print(f"\n{'='*60}\n{code} {name}")
        rec = {"code": code, "name": name}

        # 1) 历史行情（前复权）
        daily = safe(lambda: ak.stock_hk_daily(symbol=code, adjust="qfq"), f"{code} daily")
        if daily is not None and len(daily):
            daily["date"] = pd.to_datetime(daily["date"])
            daily.to_csv(OUT / f"{code}_daily.csv", index=False)
            last = daily.iloc[-1]
            rec["last_date"] = str(last["date"].date())
            rec["last_close_qfq"] = float(last["close"])
            # 真实涨幅：近 1 年 / 近 3 年 / 今年至今
            for label, days in [("ret_1y", 250), ("ret_2y", 500), ("ret_3y", 750)]:
                if len(daily) > days:
                    prev = daily["close"].iloc[-days - 1]
                    rec[label] = round(float(last["close"] / prev - 1) * 100, 2)
            ytd = daily[daily["date"] >= f"{last['date'].year}-01-01"]
            if len(ytd) > 1:
                rec["ret_ytd"] = round(float(last["close"] / ytd["close"].iloc[0] - 1) * 100, 2)
            hi = daily[daily["date"] >= last["date"] - pd.Timedelta(days=365)]["close"].max()
            rec["dd_from_52w_high"] = round(float(last["close"] / hi - 1) * 100, 2)

        # 2) 估值序列（近一年）
        for ind in VALUATION_ITEMS:
            df = safe(lambda: ak.stock_hk_valuation_baidu(symbol=code, indicator=ind, period="近一年"), f"{code} {ind}")
            if df is not None and len(df):
                df.to_csv(OUT / f"{code}_val_{ind.replace('(', '_').replace(')', '')}.csv", index=False)
                rec[ind] = float(df["value"].iloc[-1])
            time.sleep(0.3)

        # 3) 财务指标（年度）
        ind_df = safe(lambda: ak.stock_financial_hk_analysis_indicator_em(symbol=code, indicator="年度"), f"{code} indicator")
        if ind_df is not None and len(ind_df):
            ind_df.to_csv(OUT / f"{code}_indicator.csv", index=False)

        # 4) 三表（年度）
        for tbl in ["利润表", "资产负债表", "现金流量表"]:
            df = safe(lambda: ak.stock_financial_hk_report_em(stock=code, symbol=tbl, indicator="年度"), f"{code} {tbl}")
            if df is not None and len(df):
                df.to_csv(OUT / f"{code}_{tbl}.csv", index=False)
            time.sleep(0.3)

        summary[code] = rec
        print(json.dumps(rec, ensure_ascii=False, indent=2))
        time.sleep(0.5)

    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n✅ 汇总写入 {OUT/'summary.json'}")


if __name__ == "__main__":
    main()
