#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A股周度数据刷新通用脚本（参数化，覆盖 宁德时代/长江电力/中国神华 等）

按 dayOne 知识库 A 股数据规范：核心财务/估值数据必须来自 Tushare Pro API。
复用 tushare_tools/config.py 的 token 加载逻辑（.env 中 TUSHARE_TOKEN）。

用法：
  python3 fetch_ashare_weekly.py --ts-code 600900.SH --name 长江电力 --out-subdir cyp_weekly
  python3 fetch_ashare_weekly.py --ts-code 601088.SH --name 中国神华 --out-subdir shenhua_weekly
  python3 fetch_ashare_weekly.py --ts-code 300750.SZ --name 宁德时代 --out-subdir catl_weekly

接口：
  pro.daily_basic  -> PE_TTM / PB / PS_TTM / 股息率 / 总市值
  pro.daily        -> 近 1 年日线：52 周区间 / 本周 / 本月 / 年初至今动量 / 量能
  pro.fina_indicator -> ROE / tr_yoy / netprofit_yoy
  pro.income       -> 营收 / 归母净利

输出：06_工具与代码/tushare_tools/cache/<out-subdir>/metrics.json
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import tushare as ts

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import tushare_cfg  # noqa: E402


def pct(a, b):
    if a is None or b is None or b == 0:
        return None
    return round((a / b - 1.0) * 100, 2)


def f(v):
    try:
        if v is None or pd.isna(v):
            return None
        return float(v)
    except Exception:
        return None


def run(ts_code: str, name: str, out_subdir: str) -> int:
    pro = ts.pro_api(tushare_cfg.token)
    today = datetime.now()
    start = (today - timedelta(days=420)).strftime("%Y%m%d")
    end = today.strftime("%Y%m%d")

    out = {
        "generated_at": today.strftime("%Y-%m-%d %H:%M:%S"),
        "ts_code": ts_code,
        "name": name,
        "source": "tushare pro",
        "currency": "CNY",
    }

    # ---------------- 日线行情 ----------------
    daily = pro.daily(ts_code=ts_code, start_date=start, end_date=end)
    daily = daily.sort_values("trade_date").reset_index(drop=True)
    daily["dt"] = pd.to_datetime(daily["trade_date"], format="%Y%m%d")

    last = daily.iloc[-1]
    last_dt = last["dt"]
    close = f(last["close"])

    w52 = daily[daily["dt"] >= last_dt - timedelta(days=365)]
    hi52, lo52 = f(w52["high"].max()), f(w52["low"].min())

    def close_before(cutoff):
        s = daily[daily["dt"] < cutoff]
        return f(s.iloc[-1]["close"]) if not s.empty else None

    base_week = close_before(last_dt - timedelta(days=int(last_dt.weekday())))
    base_month = close_before(last_dt.replace(day=1))
    base_ytd = close_before(last_dt.replace(month=1, day=1))

    vol_last = f(last["vol"])
    vol_ma20 = f(daily["vol"].tail(20).mean())

    out["quote"] = {
        "trade_date": last_dt.strftime("%Y-%m-%d"),
        "close": close,
        "prev_close": f(last["pre_close"]),
        "chg_1d_pct": f(last["pct_chg"]),
        "high_52w": hi52,
        "low_52w": lo52,
        "pct_above_52w_low": pct(close, lo52),
        "pct_below_52w_high": pct(close, hi52),
        "wtd_pct": pct(close, base_week),
        "mtd_pct": pct(close, base_month),
        "ytd_pct": pct(close, base_ytd),
        "base_week_close": base_week,
        "base_month_close": base_month,
        "base_ytd_close": base_ytd,
        "ma20": round(f(daily["close"].tail(20).mean()), 2),
        "ma60": round(f(daily["close"].tail(60).mean()), 2),
        "ma250": round(f(daily["close"].tail(250).mean()), 2) if len(daily) >= 250 else None,
        "volume_last_lots": vol_last,
        "volume_ma20_lots": round(vol_ma20, 0) if vol_ma20 else None,
        "volume_ratio_vs_ma20": round(vol_last / vol_ma20, 2) if vol_last and vol_ma20 else None,
        "amount_last_kcny": f(last["amount"]),
        "bars": int(len(daily)),
    }

    # ---------------- 估值 daily_basic ----------------
    db = pro.daily_basic(ts_code=ts_code, trade_date=last["trade_date"])
    if db is not None and not db.empty:
        r = db.iloc[0]
        out["valuation"] = {
            "trade_date": last_dt.strftime("%Y-%m-%d"),
            "close": f(r["close"]),
            "pe_ttm": f(r["pe_ttm"]),
            "pe": f(r["pe"]),
            "pb": f(r["pb"]),
            "ps_ttm": f(r["ps_ttm"]),
            "dv_ratio_pct": f(r["dv_ratio"]),
            "dv_ttm_pct": f(r["dv_ttm"]),
            "total_mv_yi": round(f(r["total_mv"]) / 10000, 2),
            "circ_mv_yi": round(f(r["circ_mv"]) / 10000, 2),
            "total_share_yi": round(f(r["total_share"]) / 10000, 4),
            "turnover_rate": f(r["turnover_rate"]),
        }

    # ---------------- 估值历史分位（近 5 年 PE_TTM / PB）----------------
    hist_start = (today - timedelta(days=365 * 5 + 10)).strftime("%Y%m%d")
    hist = pro.daily_basic(
        ts_code=ts_code, start_date=hist_start, end_date=end,
        fields="trade_date,pe_ttm,pb,dv_dm, dv_ttm",
    )
    if hist is not None and not hist.empty:
        h = hist.dropna(subset=["pe_ttm"])
        pe_now = out.get("valuation", {}).get("pe_ttm")
        pb_now = out.get("valuation", {}).get("pb")
        out["valuation_history_5y"] = {
            "samples": int(len(h)),
            "pe_ttm_mean": round(f(h["pe_ttm"].mean()), 2),
            "pe_ttm_median": round(f(h["pe_ttm"].median()), 2),
            "pe_ttm_min": round(f(h["pe_ttm"].min()), 2),
            "pe_ttm_max": round(f(h["pe_ttm"].max()), 2),
            "pe_ttm_percentile_now": round(float((h["pe_ttm"] < pe_now).mean() * 100), 1) if pe_now else None,
            "pb_mean": round(f(hist["pb"].mean()), 2),
            "pb_percentile_now": round(float((hist["pb"].dropna() < pb_now).mean() * 100), 1) if pb_now else None,
        }

    # ---------------- 财务指标 ----------------
    fi = pro.fina_indicator(
        ts_code=ts_code, start_date="20230101", end_date=end,
        fields=("ts_code,ann_date,end_date,roe,roe_waa,roe_dt,grossprofit_margin,netprofit_margin,"
                "debt_to_assets,tr_yoy,or_yoy,netprofit_yoy,dt_netprofit_yoy,eps,bps,ocfps"),
    )
    fin_list = []
    if fi is not None and not fi.empty:
        fi = fi.drop_duplicates(subset=["end_date"]).sort_values("end_date", ascending=False)
        for _, r in fi.head(12).iterrows():
            fin_list.append({k: (f(r[k]) if k not in ("end_date", "ann_date") else str(r[k]))
                             for k in fi.columns if k != "ts_code"})
    out["fina_indicator"] = fin_list
    out["fina_indicator_latest"] = fin_list[0] if fin_list else None

    # ---------------- 利润表 ----------------
    inc = pro.income(
        ts_code=ts_code, start_date="20230101", end_date=end,
        fields="ts_code,ann_date,end_date,report_type,total_revenue,revenue,operate_profit,n_income_attr_p,basic_eps",
    )
    inc_list = []
    if inc is not None and not inc.empty:
        inc = inc[inc["report_type"] == "1"].drop_duplicates(subset=["end_date"])
        inc = inc.sort_values("end_date", ascending=False)
        for _, r in inc.head(12).iterrows():
            inc_list.append({
                "end_date": str(r["end_date"]),
                "ann_date": str(r["ann_date"]),
                "revenue_yi": round(f(r["revenue"]) / 1e8, 2) if f(r["revenue"]) else None,
                "total_revenue_yi": round(f(r["total_revenue"]) / 1e8, 2) if f(r["total_revenue"]) else None,
                "operate_profit_yi": round(f(r["operate_profit"]) / 1e8, 2) if f(r["operate_profit"]) else None,
                "n_income_attr_p_yi": round(f(r["n_income_attr_p"]) / 1e8, 2) if f(r["n_income_attr_p"]) else None,
                "basic_eps": f(r["basic_eps"]),
            })
    out["income"] = inc_list
    out["income_latest"] = inc_list[0] if inc_list else None

    OUT_DIR = Path(__file__).resolve().parent / "cache" / out_subdir
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    p = OUT_DIR / "metrics.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    q, v = out["quote"], out.get("valuation", {})
    print(f"=== {name} {ts_code} ===")
    print(f"  行情 {q['trade_date']}: 收盘={q['close']} 52W=[{q['low_52w']}, {q['high_52w']}] "
          f"周={q['wtd_pct']}% 月={q['mtd_pct']}% YTD={q['ytd_pct']}%")
    print(f"  估值: PE_TTM={v.get('pe_ttm')} PB={v.get('pb')} 股息率TTM={v.get('dv_ttm_pct')}% "
          f"总市值={v.get('total_mv_yi')}亿")
    if out.get("valuation_history_5y"):
        h = out["valuation_history_5y"]
        print(f"  5年分位: PE均值={h['pe_ttm_mean']} 当前分位={h['pe_ttm_percentile_now']}%")
    if out["fina_indicator_latest"]:
        fl = out["fina_indicator_latest"]
        print(f"  最新财报 {fl['end_date']}: ROE={fl.get('roe')}% 营收YoY={fl.get('tr_yoy')}% "
              f"归母净利YoY={fl.get('netprofit_yoy')}%")
    if out["income_latest"]:
        il = out["income_latest"]
        print(f"  利润表 {il['end_date']}(公告{il['ann_date']}): 营收={il['revenue_yi']}亿 "
              f"归母净利={il['n_income_attr_p_yi']}亿")
    print(f"\n✅ 已落盘: {p}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="A股周度数据刷新（参数化）")
    ap.add_argument("--ts-code", required=True, help="如 600900.SH / 601088.SH / 300750.SZ")
    ap.add_argument("--name", required=True, help="公司名，仅用于打印")
    ap.add_argument("--out-subdir", required=True, help="cache 子目录，如 cyp_weekly / shenhua_weekly / catl_weekly")
    args = ap.parse_args()
    return run(args.ts_code, args.name, args.out_subdir)


if __name__ == "__main__":
    sys.exit(main())
