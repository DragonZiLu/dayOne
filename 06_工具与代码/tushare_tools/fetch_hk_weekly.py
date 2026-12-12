#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
港股周度数据刷新脚本（腾讯 00700 / 美团 03690 / 泡泡玛特 09992 / 香港交易所 0388 / 蜜雪集团 02097）

数据源：复用用户已有的
  /Users/luzilong/Work/TradingAgents-CN/tradingagents/dataflows/providers/hk/improved_hk.py
（AkShare 港股日线 stock_hk_daily + 东方财富港股财务指标接口）

用 importlib 按文件路径加载该模块，绕过庞大的 tradingagents 包初始化：
  仅 stub 两个模块级依赖 tradingagents.config.runtime_settings / tradingagents.utils.logging_init

输出：06_工具与代码/tushare_tools/cache/hk_weekly/metrics.json
"""
from __future__ import annotations

import importlib.util
import json
import logging
import os
import sys
import types
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

IMPROVED_HK_PATH = Path(
    "/Users/luzilong/Work/TradingAgents-CN/tradingagents/dataflows/providers/hk/improved_hk.py"
)
OUT_DIR = Path(__file__).resolve().parent / "cache" / "hk_weekly"

TARGETS = [
    {"symbol": "00700", "name": "腾讯控股", "code": "0700.HK", "report_ccy": "CNY"},
    {"symbol": "03690", "name": "美团-W", "code": "3690.HK", "report_ccy": "CNY"},
    {"symbol": "09992", "name": "泡泡玛特", "code": "09992.HK", "report_ccy": "CNY"},
    {"symbol": "00388", "name": "香港交易所", "code": "0388.HK", "report_ccy": "HKD"},
    # 2026-11-18 加入跟踪（第十只）：蜜雪集团，财报人民币计价
    {"symbol": "02097", "name": "蜜雪集团", "code": "2097.HK", "report_ccy": "CNY"},
    # 2026-11-25 加入跟踪（第十一、十二只）：携程集团 / 腾讯音乐，财报均人民币计价
    {"symbol": "09961", "name": "携程集团-S", "code": "9961.HK", "report_ccy": "CNY"},
    {"symbol": "01698", "name": "腾讯音乐-SW", "code": "1698.HK", "report_ccy": "CNY"},
]


# --------------------------------------------------------------------------
# 1. Stub tradingagents 的模块级依赖，避免触发整包初始化
# --------------------------------------------------------------------------
def install_stubs() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    def _mk(name: str) -> types.ModuleType:
        m = types.ModuleType(name)
        m.__path__ = []  # 声明为 package，允许子模块挂载
        sys.modules[name] = m
        return m

    if "tradingagents" not in sys.modules:
        _mk("tradingagents")
        _mk("tradingagents.config")
        _mk("tradingagents.utils")

    rs = types.ModuleType("tradingagents.config.runtime_settings")

    def get_int(env_key: str, cfg_key: str, default: int) -> int:
        try:
            return int(os.getenv(env_key, default))
        except Exception:
            return default

    rs.get_int = get_int
    sys.modules["tradingagents.config.runtime_settings"] = rs

    li = types.ModuleType("tradingagents.utils.logging_init")
    li.get_logger = lambda *_a, **_k: logging.getLogger("hk_weekly")
    sys.modules["tradingagents.utils.logging_init"] = li


def load_improved_hk():
    spec = importlib.util.spec_from_file_location("improved_hk_standalone", IMPROVED_HK_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["improved_hk_standalone"] = mod
    spec.loader.exec_module(mod)
    return mod


# --------------------------------------------------------------------------
# 2. 行情计算
# --------------------------------------------------------------------------
def pct(a: float, b: float):
    """(a/b - 1) * 100，b 无效时返回 None"""
    if a is None or b is None or b == 0:
        return None
    return round((a / b - 1.0) * 100, 2)


def build_quote(symbol: str) -> dict:
    """用 ak.stock_hk_daily 取日线，计算价格与动量指标"""
    import akshare as ak

    df = ak.stock_hk_daily(symbol=symbol, adjust="")
    if df is None or df.empty:
        return {"error": "empty daily dataframe"}

    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)

    last = df.iloc[-1]
    last_date = last["date"]
    close = float(last["close"])

    # 52 周窗口
    w52 = df[df["date"] >= last_date - timedelta(days=365)]
    hi52 = float(w52["high"].max())
    lo52 = float(w52["low"].min())

    def close_before(cutoff: pd.Timestamp):
        """cutoff 之前（不含）最后一个交易日收盘价"""
        s = df[df["date"] < cutoff]
        return float(s.iloc[-1]["close"]) if not s.empty else None

    # 本周起点：本周一 00:00 之前的最后一个收盘
    week_start = last_date - timedelta(days=int(last_date.weekday()))
    base_week = close_before(week_start)
    # 本月起点
    month_start = last_date.replace(day=1)
    base_month = close_before(month_start)
    # 年初起点
    year_start = last_date.replace(month=1, day=1)
    base_ytd = close_before(year_start)

    vol_col = "volume" if "volume" in df.columns else None
    vol_last = float(last[vol_col]) if vol_col and pd.notna(last[vol_col]) else None
    vol_ma20 = float(df[vol_col].tail(20).mean()) if vol_col else None
    vol_ma60 = float(df[vol_col].tail(60).mean()) if vol_col else None

    return {
        "trade_date": last_date.strftime("%Y-%m-%d"),
        "close": round(close, 3),
        "prev_close": round(float(df.iloc[-2]["close"]), 3) if len(df) > 1 else None,
        "chg_1d_pct": pct(close, float(df.iloc[-2]["close"])) if len(df) > 1 else None,
        "high_52w": round(hi52, 3),
        "low_52w": round(lo52, 3),
        "pct_above_52w_low": pct(close, lo52),
        "pct_below_52w_high": pct(close, hi52),
        "wtd_pct": pct(close, base_week),
        "mtd_pct": pct(close, base_month),
        "ytd_pct": pct(close, base_ytd),
        "base_week_close": round(base_week, 3) if base_week else None,
        "base_month_close": round(base_month, 3) if base_month else None,
        "base_ytd_close": round(base_ytd, 3) if base_ytd else None,
        "ma20": round(float(df["close"].tail(20).mean()), 3),
        "ma60": round(float(df["close"].tail(60).mean()), 3),
        "ma250": round(float(df["close"].tail(250).mean()), 3) if len(df) >= 250 else None,
        "volume_last": vol_last,
        "volume_ma20": round(vol_ma20, 0) if vol_ma20 else None,
        "volume_ratio_vs_ma20": round(vol_last / vol_ma20, 2) if vol_last and vol_ma20 else None,
        "volume_ma60": round(vol_ma60, 0) if vol_ma60 else None,
        "bars": int(len(df)),
        "source": "akshare.stock_hk_daily (via improved_hk env)",
    }


def get_hkd_cny() -> dict:
    """国家外汇管理局中间价 HKD/CNY（akshare currency_boc_safe，港元为每100港元折人民币）"""
    import akshare as ak

    df = ak.currency_boc_safe()
    t = df[["日期", "港元"]].dropna(subset=["港元"]).tail(1).iloc[0]
    return {"rate_hkd_cny": round(float(t["港元"]) / 100, 5),
            "rate_date": str(t["日期"]),
            "source": "akshare.currency_boc_safe (SAFE 中间价)"}


def main() -> int:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--only",
        default="",
        help="逗号分隔的 code（如 9961.HK,1698.HK）：只刷新这些标的，其余沿用 metrics.json 已有记录",
    )
    args = ap.parse_args()
    only = {x.strip() for x in args.only.split(",") if x.strip()}
    targets = [t for t in TARGETS if not only or t["code"] in only]
    if not targets:
        print(f"[ERR] --only={args.only} 未匹配到 TARGETS 中的任何 code")
        return 2
    print(f"[TARGETS] {len(targets)} 只: {[t['code'] for t in targets]}")

    install_stubs()
    hk = load_improved_hk()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    try:
        fx = get_hkd_cny()
    except Exception as e:
        fx = {"rate_hkd_cny": None, "rate_date": None, "error": str(e)}
    print(f"[FX] HKD/CNY = {fx.get('rate_hkd_cny')} ({fx.get('rate_date')})")

    out = OUT_DIR / "metrics.json"
    prev_stocks: dict = {}
    if only and out.exists():
        try:
            prev_stocks = json.loads(out.read_text(encoding="utf-8")).get("stocks", {})
        except Exception:
            prev_stocks = {}

    result = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source_module": str(IMPROVED_HK_PATH),
        "refreshed_codes": [t["code"] for t in targets],
        "currency_note": ("行情为港币(HKD)；东财财务指标 EPS/BPS/营收/净利为公司列报币种："
                          "腾讯/美团/泡泡玛特/蜜雪/携程/腾讯音乐均为人民币，香港交易所(0388)为港币。"
                          "人民币计价者 PE/PB 须先把港币股价按 HKD/CNY 折成人民币再除每股指标"
                          "(直接港币价÷人民币EPS 会高估约15%)；港币计价者(0388)无需换汇。"),
        "fx": fx,
        "stocks": dict(prev_stocks),
    }

    for t in targets:
        sym = t["symbol"]
        print(f"\n=== {t['name']} ({t['code']}) ===")
        entry = {"name": t["name"], "code": t["code"], "symbol": sym}

        # 财务指标（东方财富）
        try:
            fin = hk.get_hk_financial_indicators(sym)
            entry["financial"] = fin or {}
            print(f"  财务: 报告期={fin.get('report_date')} EPS_TTM={fin.get('eps_ttm')} "
                  f"BPS={fin.get('bps')} ROE_AVG={fin.get('roe_avg')}")
        except Exception as e:
            entry["financial"] = {}
            entry["financial_error"] = str(e)
            print(f"  财务获取失败: {e}")

        # 行情
        try:
            q = build_quote(sym)
            entry["quote"] = q
            print(f"  行情: {q.get('trade_date')} 收盘={q.get('close')} "
                  f"52W=[{q.get('low_52w')}, {q.get('high_52w')}] YTD={q.get('ytd_pct')}%")
        except Exception as e:
            entry["quote"] = {}
            entry["quote_error"] = str(e)
            print(f"  行情获取失败: {e}")

        # 派生估值：raw（未换汇，仅供与历史记录对齐）+ fx_adj（汇率校正，正式口径）
        # 港股中腾讯/美团/泡泡玛特财报为人民币计价，需按 HKD/CNY 折人民币后再算 PE/PB；
        # 香港交易所（0388）财报即港币计价，PE/PB = 港币价 ÷ 港币每股指标，勿换汇。
        fin = entry.get("financial") or {}
        q = entry.get("quote") or {}
        close = q.get("close")
        eps_ttm, bps = fin.get("eps_ttm"), fin.get("bps")
        rate = fx.get("rate_hkd_cny")
        ccy = t.get("report_ccy", "CNY")
        close_cny = round(close * rate, 2) if close and rate else None
        if ccy == "HKD":
            entry["derived"] = {
                "pe_ttm_raw": round(close / eps_ttm, 2) if close and eps_ttm else None,
                "pb_raw": round(close / bps, 2) if close and bps else None,
                "report_ccy": "HKD",
                "pe_ttm_fx_adj": round(close / eps_ttm, 2) if close and eps_ttm else None,
                "pb_fx_adj": round(close / bps, 2) if close and bps else None,
                "note": "报表币种为 HKD，PE/PB = 港币价 ÷ 港币每股指标（勿做汇率校正）",
            }
        else:
            entry["derived"] = {
                "pe_ttm_raw": round(close / eps_ttm, 2) if close and eps_ttm else None,
                "pb_raw": round(close / bps, 2) if close and bps else None,
                "report_ccy": "CNY",
                "close_cny": close_cny,
                "pe_ttm_fx_adj": round(close_cny / eps_ttm, 2) if close_cny and eps_ttm else None,
                "pb_fx_adj": round(close_cny / bps, 2) if close_cny and bps else None,
                "note": ("raw = 港币价 ÷ 人民币每股指标（口径不一致，偏高）；"
                         "fx_adj = 港币价 × HKD/CNY ÷ 人民币每股指标（正确口径，报告采用此值）"),
            }
        entry["derived"]["rate_hkd_cny"] = rate
        if entry["derived"]["pe_ttm_fx_adj"]:
            print(f"  估值(汇率校正): PE={entry['derived']['pe_ttm_fx_adj']}x "
                  f"PB={entry['derived']['pb_fx_adj']}x  (raw PE={entry['derived']['pe_ttm_raw']}x)")
        result["stocks"][t["code"]] = entry

    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n✅ 已落盘: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
