#!/usr/bin/env python3
"""中海物业 02669.HK 深度调研数据拉取
- Tushare hk_basic / hk_daily：行情、52周高低、历史年末价
- akshare 东财港股三表：年度(2005-2025) + 半年(截至 2026H1)
- akshare 雪球：股本、PE/PB/股息率
- 汇率
输出：cache/zhonghai_02669_hk_data.json
用法: python3 fetch_zhonghai_property_02669.py
"""
import sys, json
from pathlib import Path

_PROJ = Path(__file__).resolve().parent
sys.path.insert(0, str(_PROJ))

import pandas as pd
from tushare_helper import init_pro

pro = init_pro()
TS_CODE = "02669.HK"
CODE6 = "02669"
NAME = "中海物业"
RESULT = {"ts_code": TS_CODE, "name": NAME, "generated_at": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")}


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


print("=== Tushare 港股 ===")
df_basic = try_call("hk_basic", lambda: pro.hk_basic(ts_code=TS_CODE))
if df_basic is not None:
    RESULT["basic"] = df_basic.to_dict("records")[0]

df_daily = try_call("hk_daily", lambda: pro.hk_daily(ts_code=TS_CODE, start_date="20180101", end_date="20261110"))
if df_daily is not None and len(df_daily) > 0:
    df_daily = df_daily.sort_values("trade_date").reset_index(drop=True)
    df_daily.to_csv(_PROJ / "cache" / "zhonghai_02669_daily.csv", index=False)
    last = df_daily.iloc[-1]
    RESULT["quote"] = {
        "latest_date": last["trade_date"],
        "close": float(last["close"]),
        "high": float(last["high"]),
        "low": float(last["low"]),
        "vol": float(last["vol"]) if pd.notna(last["vol"]) else None,
        "amount": float(last["amount"]) if pd.notna(last["amount"]) else None,
    }
    from datetime import datetime, timedelta
    last_dt = datetime.strptime(str(last["trade_date"]), "%Y%m%d")
    cut52 = (last_dt - timedelta(days=365)).strftime("%Y%m%d")
    df52 = df_daily[df_daily["trade_date"] >= cut52]
    RESULT["quote"]["high_52w"] = float(df52["high"].max())
    RESULT["quote"]["low_52w"] = float(df52["low"].min())
    RESULT["quote"]["pct_from_52w_high"] = round(
        (float(last["close"]) / float(df52["high"].max()) - 1) * 100, 2)
    df_daily["dt"] = pd.to_datetime(df_daily["trade_date"], format="%Y%m%d")
    # 各年末收盘价
    yearly_close = df_daily.sort_values("dt").groupby(df_daily["dt"].dt.year).agg(
        last_close=("close", "last"), last_date=("dt", "last"))
    RESULT["year_end_close"] = {int(k): {"close": round(float(v["last_close"]), 3),
                                        "date": str(v["last_date"].date())}
                                for k, v in yearly_close.iterrows()}
    print(df_daily.tail(3)[["trade_date", "close", "high", "low"]].to_string())

print("\n=== akshare 东财港股三表 ===")
from fetch_hk_financials import CF_KEY_ITEMS, BS_KEY_ITEMS, IC_KEY, extract_key_items


def ak_report(report_type, indicator):
    import akshare as ak
    return ak.stock_financial_hk_report_em(stock=CODE6, symbol=report_type, indicator=indicator)


for label, sym in [("annual", "年度"), ("half", "半年")]:
    try:
        cf = extract_key_items(ak_report("现金流量表", sym), CF_KEY_ITEMS) / 1e8
        cf = cf.round(2)
        if "购建固定资产_CAPEX_PP" in cf and "购建无形资产及其他资产_CAPEX_INT" in cf:
            cf["CAPEX_合计"] = cf["购建固定资产_CAPEX_PP"].fillna(0) + cf["购建无形资产及其他资产_CAPEX_INT"].fillna(0)
        if "经营业务现金净额_OCF" in cf and "CAPEX_合计" in cf:
            cf["FCF"] = cf["经营业务现金净额_OCF"] - cf["CAPEX_合计"]
        RESULT[f"cashflow_{label}_yi"] = cf.to_dict()
        print(f"  [现金流-{sym}] {list(cf.index[-4:])}")
    except Exception as e:
        print(f"  现金流-{sym}: ❌ {e}")
    try:
        bs = (extract_key_items(ak_report("资产负债表", sym), BS_KEY_ITEMS) / 1e8).round(2)
        RESULT[f"balancesheet_{label}_yi"] = bs.to_dict()
        print(f"  [资产负债-{sym}] {list(bs.index[-4:])}")
    except Exception as e:
        print(f"  资产负债-{sym}: ❌ {e}")
    try:
        ic = (extract_key_items(ak_report("利润表", sym), IC_KEY) / 1e8).round(2)
        RESULT[f"income_{label}_yi"] = ic.to_dict()
        print(f"  [利润-{sym}] {list(ic.index[-4:])}")
    except Exception as e:
        print(f"  利润-{sym}: ❌ {e}")

print("\n=== akshare 雪球基本信息（股本/估值） ===")
try:
    import akshare as ak
    info = ak.stock_individual_basic_info_hk_xq(symbol=CODE6)
    RESULT["xq_basic"] = info.set_index("item").to_dict().get("value", {})
    print(info.to_string()[:2000])
except Exception as e:
    print(f"  xq_basic: ❌ {e}")

try:
    import akshare as ak
    fx = ak.currency_boc_safe()
    t = fx[["日期", "港元"]].dropna(subset=["港元"]).tail(1).iloc[0]
    RESULT["fx_hkd_cny"] = {"rate": round(float(t["港元"]) / 100, 5), "date": str(t["日期"])}
    print(f"  FX HKD/CNY = {RESULT['fx_hkd_cny']}")
except Exception as e:
    print(f"  FX: ❌ {e}")

out = _PROJ / "cache" / "zhonghai_02669_hk_data.json"
out.write_text(json.dumps(RESULT, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
print(f"\n✅ 已保存: {out}")
