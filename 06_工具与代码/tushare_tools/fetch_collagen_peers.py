#!/usr/bin/env python3
"""重组胶原蛋白同业财务拉取：华熙生物/敷尔佳/锦波生物/创尔生物
用法: python3 fetch_collagen_peers.py
"""
import sys, json
from pathlib import Path
_PROJ = Path(__file__).resolve().parent
sys.path.insert(0, str(_PROJ))

import pandas as pd
from tushare_helper import init_pro
pro = init_pro()

PEERS = [
    ("688363.SH", "华熙生物"),
    ("301371.SZ", "敷尔佳"),
    ("920982.BJ", "锦波生物"),
    ("831187.BJ", "创尔生物"),
]

RESULT = {"peers": []}

def try_call(name, fn):
    try:
        df = fn()
        if df is None or (hasattr(df, 'empty') and df.empty):
            print(f"  {name}: empty/None")
            return None
        return df
    except Exception as e:
        print(f"  {name}: ❌ {e}")
        return None

for code, name in PEERS:
    print(f"\n=== {name} ({code}) ===")
    peer = {"code": code, "name": name}

    # 基本信息
    df_b = try_call("basic", lambda c=code: pro.stock_basic(ts_code=c))
    if df_b is not None and len(df_b) > 0:
        peer["basic"] = df_b.to_dict("records")[0]

    # 日线最新（取最近5个交易日判断最新股价）
    df_d = try_call("daily", lambda c=code: pro.daily(ts_code=c, start_date="20260801", end_date="20260813"))
    if df_d is not None and len(df_d) > 0:
        df_d = df_d.sort_values("trade_date")
        last = df_d.iloc[-1]
        peer["quote"] = {
            "latest_date": last["trade_date"],
            "close": float(last["close"]),
        }
        # 52周高低
        df_1y = try_call("daily_1y", lambda c=code: pro.daily(ts_code=c, start_date="20250813", end_date="20260813"))
        if df_1y is not None and len(df_1y) > 0:
            peer["quote"]["high_52w"] = float(df_1y["high"].max())
            peer["quote"]["low_52w"] = float(df_1y["low"].min())

    # 财务指标 - fina_indicator（PE/PB/ROE等）
    df_fina = try_call("fina_indicator", lambda c=code: pro.fina_indicator(ts_code=c))
    if df_fina is not None and len(df_fina) > 0:
        df_fina = df_fina.sort_values("end_date", ascending=False)
        peer["fina_recent"] = df_fina.head(8).to_dict("records")

    # 利润表（年度，近5年）
    df_inc = try_call("income", lambda c=code: pro.income(ts_code=c, period="20251231"))
    if df_inc is not None and len(df_inc) > 0:
        peer["income_2025"] = df_inc.head(3).to_dict("records")
    df_inc_all = try_call("income_all", lambda c=code: pro.income(ts_code=c))
    if df_inc_all is not None:
        df_inc_all = df_inc_all.sort_values("end_date", ascending=False)
        peer["income_recent"] = df_inc_all.head(20).to_dict("records")

    # 现金流量表
    df_cf = try_call("cashflow", lambda c=code: pro.cashflow(ts_code=c))
    if df_cf is not None:
        df_cf = df_cf.sort_values("end_date", ascending=False)
        peer["cashflow_recent"] = df_cf.head(20).to_dict("records")

    # 资产负债表
    df_bs = try_call("balancesheet", lambda c=code: pro.balancesheet(ts_code=c))
    if df_bs is not None:
        df_bs = df_bs.sort_values("end_date", ascending=False)
        peer["bs_recent"] = df_bs.head(20).to_dict("records")

    RESULT["peers"].append(peer)

# 汇率
try:
    import akshare as ak
    fx = ak.currency_boc_safe()
    t = fx[["日期", "港元"]].dropna(subset=["港元"]).tail(1).iloc[0]
    RESULT["fx_hkd_cny"] = {"rate": round(float(t["港元"]) / 100, 5), "date": str(t["日期"])}
except Exception as e:
    print(f"FX: ❌ {e}")

out = _PROJ / "cache" / "collagen_peers_data.json"
out.write_text(json.dumps(RESULT, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
print(f"\n✅ 已保存: {out}")
