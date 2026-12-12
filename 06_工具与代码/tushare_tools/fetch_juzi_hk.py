#!/usr/bin/env python3
"""巨子生物 02367.HK 港股数据拉取：Tushare hk_* 接口 + akshare 交叉验证
用法: python3 fetch_juzi_hk.py
"""
import sys, json
from pathlib import Path
_PROJ = Path(__file__).resolve().parent
sys.path.insert(0, str(_PROJ))

import pandas as pd

# ---------- Tushare 港股接口 ----------
from tushare_helper import init_pro
pro = init_pro()

TS_CODE = "02367.HK"
RESULT = {"ts_code": TS_CODE, "name": "巨子生物"}

def try_call(name, fn):
    try:
        df = fn()
        if df is None or (hasattr(df, 'empty') and df.empty):
            print(f"  {name}: empty/None")
            return None
        print(f"  {name}: rows={len(df)} cols={list(df.columns)[:25]}")
        return df
    except Exception as e:
        print(f"  {name}: ❌ {e}")
        return None

print("=== Tushare 港股接口 ===")
# 基本信息
df_basic = try_call("hk_basic", lambda: pro.hk_basic(ts_code=TS_CODE))
if df_basic is not None:
    RESULT["basic"] = df_basic.to_dict("records")[0]

# 日线（近两年，算52周高低和最新价 + 上市后全部）
df_daily = try_call("hk_daily", lambda: pro.hk_daily(ts_code=TS_CODE, start_date="20240101", end_date="20260813"))
if df_daily is not None and len(df_daily) > 0:
    df_daily = df_daily.sort_values("trade_date").reset_index(drop=True)
    last = df_daily.iloc[-1]
    RESULT["quote"] = {
        "latest_date": last["trade_date"],
        "close": float(last["close"]),
        "open": float(last["open"]),
        "high": float(last["high"]),
        "low": float(last["low"]),
        "vol": float(last["vol"]) if pd.notna(last["vol"]) else None,
        "amt": float(last["amount"]) if pd.notna(last["amount"]) else None,
    }
    # 近一年窗口
    df_1y = df_daily.tail(250) if len(df_daily) > 250 else df_daily
    RESULT["quote"]["high_1y"] = float(df_1y["high"].max())
    RESULT["quote"]["low_1y"] = float(df_1y["low"].min())
    RESULT["quote"]["close_1y_ago"] = float(df_daily.iloc[-251]["close"]) if len(df_daily) > 251 else None
    # 52周
    from datetime import datetime, timedelta
    last_dt = datetime.strptime(last["trade_date"], "%Y%m%d")
    cutoff = (last_dt - timedelta(days=365)).strftime("%Y%m%d")
    df_52 = df_daily[df_daily["trade_date"] >= cutoff]
    RESULT["quote"]["high_52w"] = float(df_52["high"].max())
    RESULT["quote"]["low_52w"] = float(df_52["low"].min())
    RESULT["quote"]["chg_pct_52w"] = round((float(last["close"]) / float(df_daily.iloc[0]["close"]) - 1) * 100, 2)
    # 保存全量日线
    daily_out = _PROJ / "cache" / "juzi_02367_daily.csv"
    df_daily.to_csv(daily_out, index=False)
    RESULT["quote"]["daily_saved"] = str(daily_out)

# 财务指标（hk_financials 是 PIT 接口）
df_fin = try_call("hk_financials", lambda: pro.hk_financials(ts_code=TS_CODE, period="20251231"))
if df_fin is not None:
    RESULT["financials_2025"] = df_fin.to_dict("records")
    try:
        RESULT["financials_all"] = pro.hk_financials(ts_code=TS_CODE).to_dict("records")
    except Exception as e:
        print(f"  hk_financials(all): ❌ {e}")

# 利润表
df_profit = try_call("hk_profit", lambda: pro.hk_profit(ts_code=TS_CODE, period="20251231"))
if df_profit is not None:
    RESULT["profit_2025"] = df_profit.to_dict("records")
    try:
        RESULT["profit_all"] = pro.hk_profit(ts_code=TS_CODE).to_dict("records")
    except Exception as e:
        print(f"  hk_profit(all): ❌ {e}")

# 现金流量表
df_cashflow = try_call("hk_cashflow", lambda: pro.hk_cashflow(ts_code=TS_CODE, period="20251231"))
if df_cashflow is not None:
    RESULT["cashflow_2025"] = df_cashflow.to_dict("records")
    try:
        RESULT["cashflow_all"] = pro.hk_cashflow(ts_code=TS_CODE).to_dict("records")
    except Exception as e:
        print(f"  hk_cashflow(all): ❌ {e}")

# 资产负债表
df_bs = try_call("hk_balancesheet", lambda: pro.hk_balancesheet(ts_code=TS_CODE, period="20251231"))
if df_bs is not None:
    RESULT["bs_2025"] = df_bs.to_dict("records")
    try:
        RESULT["bs_all"] = pro.hk_balancesheet(ts_code=TS_CODE).to_dict("records")
    except Exception as e:
        print(f"  hk_balancesheet(all): ❌ {e}")

# 汇率
try:
    import akshare as ak
    fx = ak.currency_boc_safe()
    t = fx[["日期", "港元"]].dropna(subset=["港元"]).tail(1).iloc[0]
    RESULT["fx_hkd_cny"] = {"rate": round(float(t["港元"]) / 100, 5), "date": str(t["日期"])}
    print(f"  FX HKD/CNY = {RESULT['fx_hkd_cny']}")
except Exception as e:
    print(f"  FX: ❌ {e}")

# ---------- akshare 财务交叉验证 ----------
print("\n=== akshare 东财港股财务 ===")
try:
    from fetch_hk_financials import fetch_report, extract_key_items, CF_KEY_ITEMS, BS_KEY_ITEMS, IC_KEY
    import importlib
    m = importlib.import_module("fetch_hk_financials")
    m.STOCK = "02367"
    m.NAME = "巨子生物"
    cf_pivot = extract_key_items(m.fetch_report("现金流量表", "年度"), CF_KEY_ITEMS)
    cf_yi = (cf_pivot / 1e8).round(2)
    if "购建固定资产_CAPEX_PP" in cf_yi and "购建无形资产及其他资产_CAPEX_INT" in cf_yi:
        cf_yi["CAPEX_合计"] = cf_yi["购建固定资产_CAPEX_PP"].fillna(0) + cf_yi["购建无形资产及其他资产_CAPEX_INT"].fillna(0)
    if "经营业务现金净额_OCF" in cf_yi and "CAPEX_合计" in cf_yi:
        cf_yi["FCF"] = cf_yi["经营业务现金净额_OCF"] - cf_yi["CAPEX_合计"]
    RESULT["ak_cashflow_yi"] = cf_yi.to_dict()
    print(cf_yi.to_string())
    bs_yi = (extract_key_items(m.fetch_report("资产负债表", "年度"), BS_KEY_ITEMS) / 1e8).round(2)
    RESULT["ak_bs_yi"] = bs_yi.to_dict()
    print(bs_yi.to_string())
    ic_yi = (extract_key_items(m.fetch_report("利润表", "年度"), IC_KEY) / 1e8).round(2)
    RESULT["ak_income_yi"] = ic_yi.to_dict()
    print(ic_yi.to_string())
except Exception as e:
    print(f"  akshare 财务: ❌ {e}")

out = _PROJ / "cache" / "juzi_02367_hk_data.json"
out.write_text(json.dumps(RESULT, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
print(f"\n✅ 已保存: {out}")
