#!/usr/bin/env python3
"""美团 03690.HK 数据拉取：Tushare hk_* + akshare 东财港股财报交叉验证
用法: python3 fetch_meituan_3690.py
输出: cache/meituan_03690_hk_data.json
"""
import sys, json
from pathlib import Path

_PROJ = Path(__file__).resolve().parent
sys.path.insert(0, str(_PROJ))

import pandas as pd
from tushare_helper import init_pro

pro = init_pro()
TS_CODE = "03690.HK"
TODAY = "20261113"
RESULT = {"ts_code": TS_CODE, "name": "美团-W", "pulled_at": str(pd.Timestamp.now())}


def try_call(name, fn):
    try:
        df = fn()
        if df is None or (hasattr(df, "empty") and df.empty):
            print(f"  {name}: empty/None")
            return None
        print(f"  {name}: rows={len(df)} cols={list(df.columns)[:30]}")
        return df
    except Exception as e:
        print(f"  {name}: FAIL {e}")
        return None


print("=== Tushare HK ===")
df_basic = try_call("hk_basic", lambda: pro.hk_basic(ts_code=TS_CODE))
if df_basic is not None:
    RESULT["basic"] = df_basic.to_dict("records")[0]

# --- 日线：2022 起，用于估值历史/52周 ---
df_daily = try_call("hk_daily", lambda: pro.hk_daily(ts_code=TS_CODE, start_date="20220101", end_date=TODAY))
if df_daily is not None:
    df_daily = df_daily.sort_values("trade_date").reset_index(drop=True)
    df_daily.to_csv(_PROJ / "cache" / "meituan_03690_daily.csv", index=False)
    last = df_daily.iloc[-1]
    from datetime import datetime, timedelta
    last_dt = datetime.strptime(str(last["trade_date"]), "%Y%m%d")
    cutoff = (last_dt - timedelta(days=365)).strftime("%Y%m%d")
    d52 = df_daily[df_daily["trade_date"].astype(str) >= cutoff]
    d1y_ago = df_daily[df_daily["trade_date"].astype(str) <= cutoff].iloc[-1] if len(df_daily[df_daily["trade_date"].astype(str) <= cutoff]) else None
    ytd = df_daily[df_daily["trade_date"].astype(str) >= "20260101"]
    RESULT["quote"] = {
        "latest_date": str(last["trade_date"]),
        "close_hkd": float(last["close"]),
        "high_52w": float(d52["high"].max()),
        "low_52w": float(d52["low"].min()),
        "close_1y_ago": float(d1y_ago["close"]) if d1y_ago is not None else None,
        "ytd_pct": round((float(last["close"]) / float(ytd.iloc[0]["close"]) - 1) * 100, 2) if len(ytd) else None,
        "amt_last": float(last["amount"]) if pd.notna(last.get("amount")) else None,
        "avg_amt_1y": float(d52["amount"].mean()) if "amount" in d52 else None,
        "n_days": len(df_daily),
    }
    print(f"  quote: {RESULT['quote']}")

# --- 财务：全期间 ---
for key, fn in [
    ("financials", lambda: pro.hk_financials(ts_code=TS_CODE)),
    ("profit", lambda: pro.hk_profit(ts_code=TS_CODE)),
    ("cashflow", lambda: pro.hk_cashflow(ts_code=TS_CODE)),
    ("balancesheet", lambda: pro.hk_balancesheet(ts_code=TS_CODE)),
    ("deriv_financials", lambda: pro.hk_deriv_financials(ts_code=TS_CODE)),
]:
    df = try_call(f"hk_{key}(all)", fn)
    if df is not None:
        df.to_csv(_PROJ / "cache" / f"meituan_03690_{key}.csv", index=False)
        RESULT[key] = df.to_dict("records")

# --- 汇率 ---
try:
    import akshare as ak
    fx = ak.currency_boc_safe()
    t = fx[["日期", "港元"]].dropna(subset=["港元"]).tail(1).iloc[0]
    RESULT["fx_hkd_cny"] = {"rate": round(float(t["港元"]) / 100, 5), "date": str(t["日期"])}
    print(f"  FX HKD/CNY = {RESULT['fx_hkd_cny']}")
except Exception as e:
    print(f"  FX: FAIL {e}")

# --- akshare 东财港股三大报表（报告期口径，用于最新季报）---
print("\n=== akshare 东财港股财报 ===")
from fetch_hk_financials import extract_key_items, CF_KEY_ITEMS, BS_KEY_ITEMS, IC_KEY
import akshare as ak


def ak_report(report_type, indicator):
    df = ak.stock_financial_hk_report_em(stock="03690", symbol=report_type, indicator=indicator)
    return extract_key_items(df, {"现金流量表": CF_KEY_ITEMS, "资产负债表": BS_KEY_ITEMS, "利润表": IC_KEY}[report_type])


for rt in ["利润表", "现金流量表", "资产负债表"]:
    for ind in ["年度", "报告期"]:
        try:
            p = ak_report(rt, ind) / 1e8
            out = _PROJ / "cache" / f"meituan_03690_ak_{rt}_{ind}.csv"
            p.round(3).to_csv(out, encoding="utf-8-sig")
            print(f"  {rt}-{ind}: rows={len(p)} last={p.index[-1]}")
            print(p.tail(6).to_string())
        except Exception as e:
            print(f"  {rt}-{ind}: FAIL {e}")

out = _PROJ / "cache" / "meituan_03690_hk_data.json"
out.write_text(json.dumps(RESULT, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
print(f"\nSaved: {out}")
