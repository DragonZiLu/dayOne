#!/usr/bin/env python3
"""华润万象生活 01209.HK 深度调研数据拉取（Tushare 港股接口）
- hk_basic 基本信息（总股本、流通股、上市日期）
- hk_daily 日线（5年，用于 52 周高低、YTD、PE/PB 分位）
- 港元兑人民币汇率（akshare currency_boc_safe）
"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from tushare_helper import init_pro

pro = init_pro()
TS_CODE = "01209.HK"
NAME = "华润万象生活"
CACHE = Path(__file__).resolve().parent / "cache"

result = {"stock": TS_CODE, "name": NAME,
          "generated_at": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")}

def try_call(name, fn):
    try:
        df = fn()
        if df is None or (hasattr(df, "empty") and df.empty):
            print(f"  {name}: empty/None")
            return None
        print(f"  {name}: rows={len(df)} cols={list(df.columns)[:20]}")
        return df
    except Exception as e:
        print(f"  {name}: ❌ {e}")
        return None

# 1. 基本信息
print("=== Tushare hk_basic ===")
df_basic = try_call("hk_basic", lambda: pro.hk_basic(ts_code=TS_CODE))
if df_basic is not None:
    result["basic"] = df_basic.to_dict("records")[0] if len(df_basic) > 0 else {}

# 2. 日线（近5年）
print("\n=== Tushare hk_daily ===")
df_daily = try_call("hk_daily", lambda: pro.hk_daily(ts_code=TS_CODE, start_date="20210101", end_date="20260814"))
if df_daily is not None and len(df_daily) > 0:
    df_daily = df_daily.sort_values("trade_date").reset_index(drop=True)
    last = df_daily.iloc[-1]
    result["quote"] = {
        "latest_date": last["trade_date"],
        "close": float(last["close"]),
        "high": float(last["high"]),
        "low": float(last["low"]),
        "vol": float(last["vol"]) if pd.notna(last["vol"]) else None,
    }
    # 52周
    from datetime import datetime, timedelta
    last_dt = datetime.strptime(last["trade_date"], "%Y%m%d")
    cutoff_52 = (last_dt - timedelta(days=365)).strftime("%Y%m%d")
    df_52 = df_daily[df_daily["trade_date"] >= cutoff_52]
    result["quote"]["high_52w"] = float(df_52["high"].max())
    result["quote"]["low_52w"] = float(df_52["low"].min())
    # 1年前
    cutoff_1y = (last_dt - timedelta(days=365)).strftime("%Y%m%d")
    df_1y = df_daily[df_daily["trade_date"] <= cutoff_1y]
    if len(df_1y) > 0:
        result["quote"]["close_1y_ago"] = float(df_1y.iloc[-1]["close"])
        result["quote"]["chg_1y_pct"] = round((result["quote"]["close"] / result["quote"]["close_1y_ago"] - 1) * 100, 2)
    # YTD
    df_ytd = df_daily[df_daily["trade_date"] >= "20260101"]
    if len(df_ytd) > 0:
        result["quote"]["close_ytd_start"] = float(df_ytd.iloc[0]["close"])
        result["quote"]["chg_ytd_pct"] = round((result["quote"]["close"] / result["quote"]["close_ytd_start"] - 1) * 100, 2)
    # 5年高低
    result["quote"]["high_5y"] = float(df_daily["high"].max())
    result["quote"]["low_5y"] = float(df_daily["low"].min())
    # 全量日线保存（用于估值分位）
    daily_out = CACHE / f"crwl_01209_daily.csv"
    df_daily.to_csv(daily_out, index=False)
    result["quote"]["daily_saved"] = str(daily_out)
    print(f"  最新价={result['quote']['close']} 52w高低={result['quote']['high_52w']}/{result['quote']['low_52w']}")

# 3. 汇率
print("\n=== 港元兑人民币汇率 ===")
try:
    import akshare as ak
    fx = ak.currency_boc_safe()
    t = fx[["日期", "港元"]].dropna(subset=["港元"]).tail(1).iloc[0]
    result["fx_hkd_cny"] = {"rate": round(float(t["港元"]) / 100, 5), "date": str(t["日期"])}
    print(f"  HKD/CNY = {result['fx_hkd_cny']}")
except Exception as e:
    print(f"  汇率: ❌ {e}")

out = CACHE / f"crwl_01209_quote_data.json"
out.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
print(f"\n✅ 已保存: {out}")
