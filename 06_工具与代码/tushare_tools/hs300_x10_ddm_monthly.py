#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Hs300-X10 月末 DDM 扫描（与红利指数同频）
==========================================
策略每年 12 月调样一次，但**调样间隔内持仓固定**，因此可以对每个月末都算一次估值，
得到约 130 期月度序列（而不是只有 11 个年度点）。

权重：从信号日目标权重出发，按价格漂移到当月（未再平衡的真实持仓）
价格：a-quant 纸面账本 data/daily.parquet（本地，不调接口）
DPS/ROE：Tushare 全历史，ann_date ≤ 月末（PIT）

输出：output/ddm/hs300_x10_ddm_monthly.csv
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

AQ = Path("/Users/luzilong/Work/a-quant/output/paper/hs300_x10")
SIGNAL_DIR = AQ / "signals"
CACHE = _HERE.parent / "cache" / "csi_div_ddm"
OUT = _HERE / "output" / "ddm"
R, G_CAP = 0.08, 0.03   # R 由命令行覆盖


def annual_dps(div: pd.DataFrame, as_of: str) -> float:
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


def main(r_rate: float = 0.08):
    global R
    R = r_rate
    pro = ts.pro_api(tushare_cfg.token)

    files = sorted(SIGNAL_DIR.glob("*_basket.csv"))
    baskets = {f.name[:10].replace("-", ""): pd.read_csv(f) for f in files}
    print(f"调样 {len(baskets)} 期：{sorted(baskets)}")

    # 分红 / 财务
    cache_div, cache_fina = CACHE / "x10_div.parquet", CACHE / "x10_fina.parquet"
    if cache_div.exists() and cache_fina.exists():
        div_all = pd.read_parquet(cache_div)
        fina_all = pd.read_parquet(cache_fina)
        print("📦 分红/财务命中缓存")
    else:
        codes = sorted({c for b in baskets.values() for c in b.ts_code})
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
    div_g = dict(list(div_all.groupby("ts_code")))
    fina_g = dict(list(fina_all.groupby("ts_code")))

    # 本地日行情
    dp = pd.read_parquet(AQ / "data" / "daily.parquet", columns=["ts_code", "trade_date", "close"])
    dp["trade_date"] = pd.to_datetime(dp["trade_date"]).dt.strftime("%Y%m%d")
    dp = dp.dropna(subset=["close"])
    px_map = dp.set_index(["trade_date", "ts_code"])["close"]
    # 每月最后交易日
    months = pd.Series(sorted(dp["trade_date"].unique()))
    month_end = months.groupby(months.str[:6]).max().to_dict()
    print(f"📦 本地行情 {len(dp)} 行，{len(month_end)} 个月末")

    sig_dates = sorted(baskets)
    rows = []
    for si, sd in enumerate(sig_dates):
        b = baskets[sd].copy()
        nd = sig_dates[si + 1] if si + 1 < len(sig_dates) else "99999999"
        # 该周期覆盖的月末（含信号日当月，到下一信号日之前）
        ms = [m for m in sorted(month_end) if sd[:6] <= m and month_end[m] < nd]
        p0 = {}
        for c in b.ts_code:
            k = (sd, c)
            if k in px_map.index and px_map.loc[k] > 0:
                p0[c] = float(px_map.loc[k])
        b = b[b.ts_code.isin(p0)].copy()
        b["base_price"] = b.ts_code.map(p0)
        b["shares"] = b.weight / b.base_price      # 持仓份额（正比）

        for m in ms:
            d = month_end[m]
            det = []
            total_mvw = 0.0
            for r in b.itertuples():
                k = (d, r.ts_code)
                if k not in px_map.index:
                    continue
                price = float(px_map.loc[k])
                if not np.isfinite(price) or price <= 0:
                    continue
                mvw = r.shares * price               # 市值（漂移后）
                total_mvw += mvw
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
                det.append(dict(ts_code=r.ts_code, mvw=mvw, upside=up, dv=dps / price))
            det = pd.DataFrame(det)
            if det.empty:
                continue
            w = det.mvw.sum()
            rows.append(dict(
                trade_date=d, signal_date=sd, ym=m,
                n_constituent=len(b), n_valid=len(det),
                cover_w=(det.mvw.sum() / total_mvw * 100) if total_mvw > 0 else np.nan,
                upside_w=(det.mvw * det.upside).sum() / w,
                upside_ew=det.upside.mean(),
                upside_med=det.upside.median(),
                dv_w=(det.mvw * det.dv).sum() / w * 100,
            ))
        print(f"   {sd} 周期：{len(ms)} 个月末")

    df = pd.DataFrame(rows).drop_duplicates("trade_date").sort_values("trade_date")
    fp = OUT / f"hs300_x10_ddm_monthly_r{int(round(r_rate*100))}.csv"
    df.to_csv(fp, index=False, encoding="utf-8-sig")
    print(f"\n💾 {fp}（{len(df)} 个月末，{df.trade_date.iloc[0]} ~ {df.trade_date.iloc[-1]}）")
    print(df[["trade_date", "n_valid", "cover_w", "upside_w", "dv_w"]].tail(12).to_string(index=False))


if __name__ == "__main__":
    import sys
    _r = float(sys.argv[1]) / 100 if len(sys.argv) > 1 else 0.08
    main(_r)
