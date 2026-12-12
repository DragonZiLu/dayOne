#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Hs300-X10 历史篮子 DDM 回算
===========================
对 a-quant 纸面策略的 11 期历史篮子（每年 12 月信号日），
用**信号日可得信息**（价格、已公告分红、已公告年报）逐期计算 DDM 偏离度。

输出：output/ddm/hs300_x10_ddm_history.csv
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

_HERE = Path(__file__).parent
sys.path.insert(0, str(_HERE))

import tushare as ts
from config import tushare_cfg

SIGNAL_DIR = Path("/Users/luzilong/Work/a-quant/output/paper/hs300_x10/signals")
CACHE = _HERE.parent / "cache" / "csi_div_ddm"
OUT = _HERE / "output" / "ddm"
R, G_CAP = 0.08, 0.03


def annual_dps(div: pd.DataFrame, as_of: str) -> float:
    """最近完整会计年度、ann_date ≤ as_of 的税后每股分红合计（中期+年度，去重）。"""
    if div is None or div.empty:
        return np.nan
    d = div[(div.div_proc == "实施") & div.ann_date.notna()].copy()
    d["cash_div_tax"] = pd.to_numeric(d["cash_div_tax"], errors="coerce")
    d = d[d["cash_div_tax"] > 0]
    d = d[d["ann_date"] <= as_of]
    if d.empty:
        return np.nan
    d = d.drop_duplicates(subset=["end_date", "ex_date", "cash_div_tax"])
    d["fy"] = d["end_date"].str[:4]
    d["mon"] = d["end_date"].str[4:6]
    ann = d[d.mon == "12"]
    if ann.empty:
        return np.nan
    fy = ann["fy"].max()
    return float(d[d.fy == fy]["cash_div_tax"].sum())


def latest_annual(fina: pd.DataFrame, as_of: str):
    """ann_date ≤ as_of 的最新**年报** ROE / EPS。"""
    if fina is None or fina.empty:
        return np.nan, np.nan
    d = fina[fina.ann_date <= as_of].copy()
    d = d[d.end_date.str[4:6] == "12"]
    d["roe"] = pd.to_numeric(d["roe"], errors="coerce")
    d["eps"] = pd.to_numeric(d["eps"], errors="coerce")
    d = d.dropna(subset=["roe"]).sort_values("end_date")
    if d.empty:
        return np.nan, np.nan
    last = d.iloc[-1]
    return float(last.roe), (float(last.eps) if pd.notna(last.eps) else np.nan)


def main():
    pro = ts.pro_api(tushare_cfg.token)
    files = sorted(SIGNAL_DIR.glob("*_basket.csv"))
    print(f"篮子 {len(files)} 期：{[f.name[:10] for f in files]}")

    baskets = {f.name[:10].replace("-", ""): pd.read_csv(f) for f in files}
    codes = sorted({c for b in baskets.values() for c in b.ts_code})
    print(f"历史成分去重 {len(codes)} 只")

    # 分红 / 财务（逐股，带简单文件缓存）
    cache_div = CACHE / "x10_div.parquet"
    cache_fina = CACHE / "x10_fina.parquet"
    if cache_div.exists() and cache_fina.exists():
        div_all = pd.read_parquet(cache_div)
        fina_all = pd.read_parquet(cache_fina)
        print("📦 分红/财务命中缓存")
    else:
        divs, finas = [], []
        for i, c in enumerate(codes, 1):
            d = pro.dividend(ts_code=c)
            if d is not None and not d.empty:
                divs.append(d)
            f = pro.fina_indicator(ts_code=c, start_date="20120101",
                                   fields="ts_code,end_date,ann_date,roe,eps")
            if f is not None and not f.empty:
                finas.append(f)
            if i % 30 == 0:
                print(f"   {i}/{len(codes)}")
        div_all = pd.concat(divs, ignore_index=True)
        fina_all = pd.concat(finas, ignore_index=True)
        div_all.to_parquet(cache_div, index=False)
        fina_all.to_parquet(cache_fina, index=False)

    for c in ["end_date", "ann_date", "ex_date"]:
        if c in div_all.columns:
            div_all[c] = div_all[c].astype(str).replace({"nan": None})
    for c in ["end_date", "ann_date"]:
        if c in fina_all.columns:
            fina_all[c] = fina_all[c].astype(str).replace({"nan": None})

    # 本地日行情（a-quant 纸面账本的 data/daily.parquet，避免重复调接口）
    dp = pd.read_parquet(SIGNAL_DIR.parent / "data" / "daily.parquet",
                         columns=["ts_code", "trade_date", "close", "adj_factor"])
    dp["trade_date"] = pd.to_datetime(dp["trade_date"]).dt.strftime("%Y%m%d")
    px_map = dp.set_index(["trade_date", "ts_code"])["close"]
    print(f"📦 本地行情 {len(dp)} 行，{dp.trade_date.min()} ~ {dp.trade_date.max()}")

    div_g = {k: v for k, v in div_all.groupby("ts_code")}
    fina_g = {k: v for k, v in fina_all.groupby("ts_code")}

    rows = []
    for i, (d, b) in enumerate(sorted(baskets.items()), 1):
        recs = []
        for r in b.itertuples():
            key = (d, r.ts_code)
            if key not in px_map.index:
                continue
            price = float(px_map.loc[key])
            if not np.isfinite(price) or price <= 0:
                continue
            dps = annual_dps(div_g.get(r.ts_code), d)
            roe, eps = latest_annual(fina_g.get(r.ts_code), d)
            if not np.isfinite(dps) or dps <= 0 or dps / price < 0.005:
                continue
            if np.isfinite(roe) and np.isfinite(eps) and eps > 0 and 0 < roe < 100:
                payout = float(np.clip(dps / eps, 0, 1.5))
                g = float(np.clip(roe / 100 * (1 - payout), 0, G_CAP))
            else:
                g = 0.0
            if g >= R - 0.005:
                continue
            up = dps * (1 + g) / (R - g) / price - 1
            recs.append(dict(weight=r.weight, upside=up, dv=dps / price))

        det = pd.DataFrame(recs)
        if det.empty:
            continue
        w = det.weight.sum()
        rows.append(dict(
            trade_date=d,
            n_valid=len(det),
            n_constituent=len(b),
            cover_w=w,
            upside_w=(det.weight * det.upside).sum() / w,
            upside_ew=det.upside.mean(),
            upside_med=det.upside.median(),
            dv_w=(det.weight * pd.to_numeric(det.dv, errors="coerce")).sum() / w,
        ))
        print(f"   {i}/{len(baskets)} {d}: {rows[-1]['upside_w']*100:+.1f}%（{len(det)}/{len(b)}）")

    df = pd.DataFrame(rows)
    fp = OUT / "hs300_x10_ddm_history.csv"
    df.to_csv(fp, index=False, encoding="utf-8-sig")
    print(f"\n💾 {fp}")
    print(df[["trade_date", "n_valid", "upside_w", "upside_ew", "dv_w"]].to_string(index=False))


if __name__ == "__main__":
    main()
