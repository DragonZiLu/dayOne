#!/usr/bin/env python3
"""筛选过去10年任意2年窗口内股价涨3倍+的A股公司，并标注市值范围。

数据源：weekly_harness adj_close_cache（2675只，2015~至今）
用法：python3 screen_3x_2yr.py
"""
import csv, json, os, sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

ADJ_CLOSE_DIR = Path.home() / "Work/weekly_harness/data/adj_close_cache"
STOCK_BASIC = Path.home() / "Work/weekly_harness/data/stock_basic.csv"
OUTPUT = Path(__file__).parent / "cache" / "screen_3x_2yr_results.json"

CUTOFF = datetime(2016, 7, 23)
TWO_YR = timedelta(days=365 * 2)
MIN_RET = 2.0  # 200% = 3倍


def load_stocks():
    st = {}
    with open(STOCK_BASIC, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["list_status"] != "L":
                continue
            try:
                ld = datetime.strptime(r["list_date"], "%Y%m%d")
            except Exception:
                continue
            if ld > datetime(2014, 7, 23):
                continue
            st[r["ts_code"]] = {"name": r["name"], "industry": r.get("industry", "")}
    return st


def load_prices(ts_code):
    fpath = ADJ_CLOSE_DIR / f"{ts_code}.csv"
    if not fpath.exists():
        return None
    dates, prices, raw_close = [], [], []
    with open(fpath, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                d = datetime.strptime(r["trade_date"], "%Y%m%d")
                if d < CUTOFF:
                    continue
                dates.append(d)
                prices.append(float(r["adj_close"]))
                raw_close.append(float(r["close"]) if r.get("close") else 0)
            except Exception:
                continue
    if len(dates) < 500:
        return None
    return {"dates": dates, "prices": prices, "raw": raw_close}


def max_2yr_ret(dates, prices):
    best = (0, None, None, 0, 0)
    n = len(dates)
    i = 0
    for j in range(n):
        while i < j and dates[j] - dates[i] > TWO_YR:
            i += 1
        if i < j:
            ret = (prices[j] - prices[i]) / prices[i]
            if ret > best[0]:
                best = (ret, dates[i], dates[j], prices[i], prices[j])
    return best if best[0] >= MIN_RET else None


def main():
    print("=" * 70)
    print("A股 2年3倍+ 筛选器（2016-07 ~ 2026-07）")
    print("=" * 70)

    stocks = load_stocks()
    print(f"\n股票池: {len(stocks)} 只 (L状态, 2014年前上市)")

    results = []
    total = len(stocks)
    for idx, (ts, info) in enumerate(stocks.items()):
        if (idx + 1) % 200 == 0:
            print(f"  进度: {idx+1}/{total} ({100*(idx+1)/total:.0f}%)")

        d = load_prices(ts)
        if not d:
            continue

        r = max_2yr_ret(d["dates"], d["prices"])
        if not r:
            continue

        ret, sd, ed, sp, ep = r
        # 取起点的原始收盘价（用于估算市值）
        si = d["dates"].index(sd)
        raw_px = d["raw"][si] if si < len(d["raw"]) else 0

        results.append({
            "ts_code": ts,
            "name": info["name"],
            "industry": info["industry"],
            "ret_2yr_pct": round(ret * 100, 1),
            "start_date": sd.strftime("%Y-%m-%d"),
            "end_date": ed.strftime("%Y-%m-%d"),
            "start_price_raw": round(raw_px, 2),
            "end_price_raw": 0,  # 后续从 daily_basic 补
            "start_price_adj": round(sp, 2),
            "end_price_adj": round(ep, 2),
        })

    print(f"\n扫描完成: {len(results)} 只达到 2年3倍+")

    results.sort(key=lambda x: x["ret_2yr_pct"], reverse=True)

    os.makedirs(OUTPUT.parent, exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    # 打印
    print(f"\n{'排名':<5} {'代码':<12} {'名称':<10} {'行业':<10} {'2年收益%':>8} {'起点日期':<12} {'终点日期':<12}")
    print("-" * 75)
    for i, r in enumerate(results[:50], 1):
        print(f"{i:<5} {r['ts_code']:<12} {r['name']:<10} {r['industry']:<10} {r['ret_2yr_pct']:>7.0f}% {r['start_date']:<12} {r['end_date']:<12}")

    print(f"\n完整结果已保存: {OUTPUT}")
    if len(results) > 50:
        print(f"(仅显示前50条，共{len(results)}条)")


if __name__ == "__main__":
    main()
