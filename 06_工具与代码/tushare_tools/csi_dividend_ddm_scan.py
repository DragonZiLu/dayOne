#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
中证红利指数（000922.CSI）DDM 月末估值扫描
=============================================
对每个月末的指数成分股逐只计算戈登 DDM 内在价值，再按指数权重聚合，
得到「指数整体高估/低估水平」的时间序列。

模型
----
    V = D1 / (r - g) = DPS_年度 * (1 + g) / (r - g)
    upside = V / P - 1

    r  = 8%（用户指定，可 --r 覆盖）
    DPS_年度 = 最近一个完整会计年度、已公告（ann_date <= 月末）的税后每股分红合计
               （中期 + 年度合并；不用滚动 365 天，避免年度分红除权前 DPS 腰斩）
    g  = ROE_年报 * (1 - payout)   截断到 [0, --g-cap]
         payout = DPS_年度 / EPS_年报
         ROE/EPS 取 ann_date <= 月末 的最新报告期（年报优先，缺失用季报年化）
         缺失财务数据时回退到固定 g（--g-fixed）

关键恒等式（报告里会用到）
------------------------
    V/P = 股息率 / (r - g)
    所以 g=3%、r=8% 时，公允股息率 = 5%。股息率高于 5% → 低估。

数据源：Tushare Pro（index_weight / daily_basic / dividend / fina_indicator / index_daily）
缓存：06_工具与代码/cache/csi_div_ddm/

用法
----
    python3 csi_dividend_ddm_scan.py                    # 增量扫描全部月度
    python3 csi_dividend_ddm_scan.py --start 2015-01    # 指定起点
    python3 csi_dividend_ddm_scan.py --only 2026-10     # 只算一个月（调试）
    python3 csi_dividend_ddm_scan.py --r 0.08 --g-cap 0.05
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

_HERE = Path(__file__).parent
sys.path.insert(0, str(_HERE))

try:
    import tushare as ts
    from config import tushare_cfg
except ImportError as e:  # pragma: no cover
    print(f"❌ 依赖缺失: {e}")
    sys.exit(1)

INDEX_CODE = "000922.CSI"
# 支持的指数：代码 → (缓存标签, 全收益指数)
IDX_MAP = {
    "000922.CSI": ("000922", "H00922.CSI"),   # 中证红利
    "H30269.CSI": ("h30269", "H20269.CSI"),   # 红利低波（50只）
    "930955.CSI": ("930955", "H20955.CSI"),   # 红利低波100
}
IDX = {"code": INDEX_CODE, "tag": "000922", "tr": "H00922.CSI"}
CACHE_DIR = _HERE.parent / "cache" / "csi_div_ddm"
OUT_DIR = _HERE / "output" / "ddm"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)

SLEEP = 0.12          # 基础限速
RETRY = 3


# ═══════════════════════════════════════════════════════════
# 基础工具
# ═══════════════════════════════════════════════════════════

def init_pro():
    if not tushare_cfg.token:
        print("❌ TUSHARE_TOKEN 未配置（06_工具与代码/tushare_tools/.env）")
        sys.exit(1)
    pro = ts.pro_api(tushare_cfg.token)
    test = pro.trade_cal(exchange="SSE", start_date="20260101", end_date="20260105")
    if test is None or test.empty:
        print("❌ Tushare 连接失败")
        sys.exit(1)
    print("✅ Tushare 连接成功")
    return pro


def call(fn, desc: str = "api", **kw):
    """带重试的接口调用。成功返回 DataFrame（可为空），彻底失败返回 None。"""
    for i in range(RETRY):
        try:
            time.sleep(SLEEP)
            df = fn(**kw)
            return df if df is not None else pd.DataFrame()
        except Exception as e:  # noqa: BLE001
            if i == RETRY - 1:
                print(f"  ⚠️ {desc} 失败: {e}")
                return None
            time.sleep(2 + i * 2)


# ═══════════════════════════════════════════════════════════
# 1. 指数成分权重（每月末）
# ═══════════════════════════════════════════════════════════

def load_weights(pro, refresh: bool = False) -> pd.DataFrame:
    """index_weight 按年分段拉取（单次 7000 行会截断），取每月最后一条快照。"""
    fp = CACHE_DIR / f"weights_{IDX['tag']}.parquet"
    if fp.exists() and not refresh:
        df = pd.read_parquet(fp)
        print(f"📦 权重缓存 {len(df)} 行，{df['trade_date'].str[:6].nunique()} 个月")
        return df

    print("📊 拉取中证红利历史成分权重（按年分段）...")
    frames = []
    this_year = pd.Timestamp.today().year
    for y in range(2008, this_year + 1):
        d = call(pro.index_weight, desc=f"index_weight {y}",
                 index_code=IDX["code"], start_date=f"{y}0101", end_date=f"{y}1231")
        if d is None or d.empty:
            continue
        frames.append(d)
        print(f"   {y}: {len(d)} 行 / {d['trade_date'].str[:6].nunique()} 个月")
    if not frames:
        raise RuntimeError("未取到任何成分权重")

    df = pd.concat(frames, ignore_index=True)
    df["trade_date"] = df["trade_date"].astype(str)
    df = df.drop_duplicates(["trade_date", "con_code"])
    # 每月保留最后一个交易日快照（正常只有一个）
    df["ym"] = df["trade_date"].str[:6]
    last = df.groupby("ym")["trade_date"].transform("max")
    df = df[df["trade_date"] == last].copy()
    df["weight"] = pd.to_numeric(df["weight"], errors="coerce")
    df = df.dropna(subset=["weight"])
    df.to_parquet(fp, index=False)
    print(f"💾 权重缓存 → {fp}（{len(df)} 行 / {df['ym'].nunique()} 个月）")
    return df


def load_index_daily(pro, refresh: bool = False) -> pd.DataFrame:
    fp = CACHE_DIR / f"index_daily_{IDX['tag']}.parquet"
    if fp.exists() and not refresh:
        return pd.read_parquet(fp)
    for code in [IDX["code"]]:
        d = call(pro.index_daily, desc=f"index_daily {code}", ts_code=code,
                 start_date="20080101", end_date=pd.Timestamp.today().strftime("%Y%m%d"))
        if d is not None and not d.empty:
            d["trade_date"] = d["trade_date"].astype(str)
            d = d.sort_values("trade_date")
            d.to_parquet(fp, index=False)
            print(f"💾 指数行情 → {fp}（{len(d)} 行，{code}）")
            return d
    print("⚠️ 未取到指数行情，报告将缺少点位列")
    return pd.DataFrame(columns=["trade_date", "close"])


# ═══════════════════════════════════════════════════════════
# 2. 月末行情快照（收盘价）
# ═══════════════════════════════════════════════════════════

def load_prices(pro, weights: pd.DataFrame, refresh: bool = False) -> pd.DataFrame:
    """月末收盘快照，按日期增量补齐（避免只跑子区间时污染全量缓存）。"""
    fp = CACHE_DIR / f"prices_{IDX['tag']}.parquet"
    old = pd.DataFrame() if refresh or not fp.exists() else pd.read_parquet(fp)

    dates = sorted(weights["trade_date"].unique())
    have = set(old["trade_date"]) if not old.empty else set()
    todo = [d for d in dates if d not in have]
    if not todo:
        print(f"📦 行情缓存命中 {len(old)} 行（{len(have)} 个月末）")
        return old

    print(f"📊 拉取 {len(todo)} 个月末的全市场行情快照（已有 {len(have)} 个）...")
    frames = [old] if not old.empty else []
    for i, d in enumerate(todo, 1):
        snap = call(pro.daily_basic, desc=f"daily_basic {d}", trade_date=d,
                    fields="ts_code,close,total_mv,total_share,dv_ttm,pe_ttm,pb")
        if snap is None or snap.empty:
            continue
        codes = set(weights.loc[weights["trade_date"] == d, "con_code"])
        snap = snap[snap["ts_code"].isin(codes)].copy()
        snap["trade_date"] = d
        frames.append(snap)
        if i % 20 == 0 or i == len(todo):
            print(f"   {i}/{len(todo)} ({d})")
            pd.concat(frames, ignore_index=True).to_parquet(fp, index=False)
    df = pd.concat(frames, ignore_index=True)
    df.to_parquet(fp, index=False)
    print(f"💾 行情缓存 → {fp}（{len(df)} 行）")
    return df


# ═══════════════════════════════════════════════════════════
# 3. 分红（逐股，带增量缓存）
# ═══════════════════════════════════════════════════════════

def _incremental_fetch(pro, codes: List[str], cache_name: str,
                       fetcher, refresh: bool = False) -> pd.DataFrame:
    fp = CACHE_DIR / f"{cache_name}.parquet"
    done_fp = CACHE_DIR / f"{cache_name}_done.json"

    old = pd.read_parquet(fp) if fp.exists() else pd.DataFrame()
    done = set(json.loads(done_fp.read_text())) if done_fp.exists() else set()
    if refresh:
        old, done = pd.DataFrame(), set()
    # 只信任确有记录的股票：修复历史上把网络失败误记为「已完成」的脏标记
    if not old.empty:
        done &= set(old["ts_code"].unique())

    todo = [c for c in codes if c not in done]
    if todo:
        print(f"📊 {cache_name}: 待拉 {len(todo)} 只（已有 {len(done)} 只）")
        frames = [old] if not old.empty else []
        failed = 0
        for i, code in enumerate(todo, 1):
            d = fetcher(code)
            if d is None:                      # 接口失败：不标记完成，下次重试
                failed += 1
                if i % 50 == 0 or i == len(todo):
                    print(f"   {i}/{len(todo)}")
                continue
            if not d.empty:
                frames.append(d)
            done.add(code)
            if i % 50 == 0 or i == len(todo):
                print(f"   {i}/{len(todo)}")
                pd.concat(frames, ignore_index=True).to_parquet(fp, index=False)
                done_fp.write_text(json.dumps(sorted(done)))
        out = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
        out.to_parquet(fp, index=False)
        done_fp.write_text(json.dumps(sorted(done)))
        if failed:
            print(f"  ⚠️ {failed} 只接口失败，将在下次运行重试")
    else:
        out = old
        print(f"📦 {cache_name}: 全部命中缓存（{len(done)} 只）")
    return out


def load_dividends(pro, codes: List[str], refresh: bool = False) -> pd.DataFrame:
    def fetch(code):
        d = call(pro.dividend, desc=f"dividend {code}", ts_code=code)
        if d is None:
            return None
        if d.empty:
            return d
        keep = ["ts_code", "end_date", "ann_date", "div_proc",
                "cash_div", "cash_div_tax", "ex_date"]
        d = d[[c for c in keep if c in d.columns]].copy()
        return d

    df = _incremental_fetch(pro, codes, f"dividends_{IDX['tag']}", fetch, refresh)
    if df.empty:
        return df
    for c in ["end_date", "ann_date", "ex_date"]:
        if c in df.columns:
            df[c] = df[c].astype(str).replace({"nan": None, "None": None})
    print(f"✅ 分红记录 {len(df)} 条（实施 {int((df['div_proc'] == '实施').sum())} 条）")
    return df


# ═══════════════════════════════════════════════════════════
# 4. 财务指标（ROE / EPS，逐股）
# ═══════════════════════════════════════════════════════════

def load_fina(pro, codes: List[str], refresh: bool = False) -> pd.DataFrame:
    def fetch(code):
        d = call(pro.fina_indicator, desc=f"fina {code}", ts_code=code,
                 start_date="20000101",
                 fields="ts_code,end_date,ann_date,roe,eps")
        return d

    df = _incremental_fetch(pro, codes, f"fina_{IDX['tag']}", fetch, refresh)
    if df.empty:
        return df
    for c in ["end_date", "ann_date"]:
        df[c] = df[c].astype(str).replace({"nan": None, "None": None})
    df = df.dropna(subset=["ann_date"])
    df = df.sort_values(["ts_code", "end_date", "ann_date"])
    df = df.drop_duplicates(["ts_code", "end_date"], keep="last")
    print(f"✅ 财务记录 {len(df)} 条 / {df['ts_code'].nunique()} 只")
    return df


# ═══════════════════════════════════════════════════════════
# 5. DDM 计算
# ═══════════════════════════════════════════════════════════

def _dps_annual(div: pd.DataFrame, as_of: str) -> Dict[str, float]:
    """最近一个「完整会计年度」的税后每股分红合计（已公告，ann_date ≤ as_of）。

    按 end_date 年度归组，中期 + 年度合并。相比滚动 365 天窗口，
    可避免「年度分红尚未除权、只抓到中期」导致 DPS 腰斩
    （A 股银行 2024 年起改中期+年度两次分红后尤其明显）。
    """
    if div.empty:
        return {}
    d = div[(div["div_proc"] == "实施") & div["ann_date"].notna()].copy()
    d["cash_div_tax"] = pd.to_numeric(d["cash_div_tax"], errors="coerce")
    d = d[d["cash_div_tax"] > 0]
    d = d[d["ann_date"] <= as_of]           # 只用当时已公告的记录（PIT）
    # Tushare 同一笔分红可能返回多条「实施」记录（ann_date 不同、金额相同），
    # 不去重会导致年度 DPS 翻倍
    d = d.drop_duplicates(subset=["ts_code", "end_date", "ex_date", "cash_div_tax"])
    if d.empty:
        return {}
    d["fy"] = d["end_date"].str[:4]
    d["mon"] = d["end_date"].str[4:6]
    # 以「含 12 月记录」的最大年度为准，保证取到的是完整年度而非半年度
    annual = d[d["mon"] == "12"]
    fy_max = (annual if not annual.empty else d).groupby("ts_code")["fy"].max()
    pick = d.merge(fy_max.rename("fymax"), left_on="ts_code", right_index=True)
    pick = pick[pick["fy"] == pick["fymax"]]
    return pick.groupby("ts_code")["cash_div_tax"].sum().to_dict()


def _financials_asof(fina: pd.DataFrame, as_of: str) -> Dict[str, Tuple[float, float]]:
    """截至 as_of 可得的最新 ROE(%) / EPS（年报优先，缺年报用季报年化）。"""
    if fina.empty:
        return {}
    d = fina[fina["ann_date"] <= as_of]
    if d.empty:
        return {}
    d = d.copy()
    d["mon"] = d["end_date"].str[4:6]
    d["roe"] = pd.to_numeric(d["roe"], errors="coerce")
    d["eps"] = pd.to_numeric(d["eps"], errors="coerce")
    d = d.dropna(subset=["roe"])

    annual = d[d["mon"] == "12"].sort_values("end_date").groupby("ts_code").tail(1)
    out = {r.ts_code: (float(r.roe), float(r.eps) if pd.notna(r.eps) else np.nan)
           for r in annual.itertuples() if pd.notna(r.roe)}

    # 无年报者用最新季报年化
    rest = d[~d["ts_code"].isin(out.keys())].sort_values("end_date").groupby("ts_code").tail(1)
    q_map = {"03": 4, "06": 2, "09": 4 / 3, "12": 1}
    for r in rest.itertuples():
        ann = q_map.get(r.mon)
        if ann:
            out[r.ts_code] = (float(r.roe) * ann,
                              float(r.eps) * ann if pd.notna(r.eps) else np.nan)
    return out


def ddm_upside(price: float, dps: float, roe: Optional[float], eps: Optional[float],
               r: float, g_cap: float, g_fixed: float, style: str,
               dv_min: float = 0.0) -> Tuple[float, float, str]:
    """返回 (upside, g, note)。upside = V/P - 1。"""
    if price is None or not np.isfinite(price) or price <= 0:
        return np.nan, np.nan, "no_price"
    if dps is None or not np.isfinite(dps) or dps <= 0:
        return np.nan, np.nan, "no_dividend"
    if dps / price < dv_min:                # 股息率过低，DDM 无经济意义
        return np.nan, np.nan, "low_yield"

    if style == "fixed":
        g = g_fixed
    else:
        if (roe is not None and np.isfinite(roe) and 0 < roe < 100
                and eps is not None and np.isfinite(eps) and eps > 0):
            payout = float(np.clip(dps / eps, 0.0, 1.5))
            g = float(np.clip(roe / 100.0 * (1 - payout), 0.0, g_cap))
        else:
            # 亏损或 EPS 缺失：不给正增长（否则会给亏损股算出虚假价值）
            g = 0.0

    if g >= r - 0.005:                      # 分母过薄，模型失效
        return np.nan, g, "g_too_close_r"
    v = dps * (1 + g) / (r - g)
    return v / price - 1, g, "ok"


G_CAPS = (0.00, 0.03, 0.04, 0.05)


def compute(weights: pd.DataFrame, prices: pd.DataFrame, div: pd.DataFrame,
            fina: pd.DataFrame, r: float, g_cap: float, g_fixed: float,
            g_caps: Tuple[float, ...] = G_CAPS, dv_min: float = 0.005) -> pd.DataFrame:
    dates = sorted(weights["trade_date"].unique())
    px_idx = prices.set_index(["trade_date", "ts_code"])

    rows = []
    for i, d in enumerate(dates, 1):
        w = weights[weights["trade_date"] == d][["con_code", "weight"]].copy()
        dps_map = _dps_annual(div, d)
        fin_map = _financials_asof(fina, d)

        recs = []
        for row in w.itertuples(index=False):
            code, wt = row.con_code, float(row.weight)
            if (d, code) not in px_idx.index:
                continue
            px = px_idx.loc[(d, code)]
            price = float(px["close"]) if pd.notna(px["close"]) else np.nan
            rv = fin_map.get(code, (np.nan, np.nan))
            dps = dps_map.get(code)
            u, g, note = ddm_upside(price, dps, rv[0], rv[1], r, g_cap, g_fixed,
                                    "sustainable", dv_min)
            rec = dict(trade_date=d, ts_code=code, weight=wt, close=price,
                       total_mv=px["total_mv"], dv_ttm=px["dv_ttm"],
                       pe_ttm=px["pe_ttm"], pb=px["pb"],
                       dps_ttm=dps, roe=rv[0], eps=rv[1],
                       g=g, upside=u, note=note)
            # g 上限敏感性（同一只股票一次算完，避免重复取数）
            for gc in g_caps:
                uu, _, _ = ddm_upside(price, dps, rv[0], rv[1], r, gc, g_fixed,
                                      "sustainable", dv_min)
                rec[f"u_g{int(gc * 100)}"] = uu
            rec["u_gfix"] = ddm_upside(price, dps, None, None, r, g_cap, g_fixed,
                                       "fixed", dv_min)[0]
            recs.append(rec)

        det = pd.DataFrame(recs)
        if det.empty:
            continue
        valid = det[det["upside"].notna()]
        wsum = valid["weight"].sum()
        if not wsum:
            continue

        # 组合 PE 用调和平均（E/P 加权），算术平均会被个别高 PE 股扭曲
        pe = pd.to_numeric(det["pe_ttm"], errors="coerce")
        m = pe.notna() & (pe > 0)
        pe_w = (det.loc[m, "weight"].sum() / (det.loc[m, "weight"] / pe[m]).sum()) if m.any() else np.nan

        out = dict(
            trade_date=d,
            n_constituent=len(det),
            n_valid=len(valid),
            cover_w=wsum,
            upside_w=(valid["weight"] * valid["upside"]).sum() / wsum,
            upside_ew=valid["upside"].mean(),
            upside_med=valid["upside"].median(),
            dv_w=(det["weight"] * pd.to_numeric(det["dv_ttm"], errors="coerce")).sum() / det["weight"].sum(),
            g_w=(valid["weight"] * valid["g"]).sum() / wsum,
            pe_w=pe_w,
        )
        for gc in g_caps:
            col = f"u_g{int(gc * 100)}"
            v = det[det[col].notna()]
            out[f"upside_w_g{int(gc * 100)}"] = (
                (v["weight"] * v[col]).sum() / v["weight"].sum() if len(v) and v["weight"].sum() else np.nan)
        vf = det[det["u_gfix"].notna()]
        out["upside_w_gfix"] = ((vf["weight"] * vf["u_gfix"]).sum() / vf["weight"].sum()
                                if len(vf) and vf["weight"].sum() else np.nan)
        rows.append(out)
        if i % 20 == 0 or i == len(dates):
            print(f"   计算 {i}/{len(dates)} ({d})")

    return pd.DataFrame(rows)


# ═══════════════════════════════════════════════════════════
# 6. 报告
# ═══════════════════════════════════════════════════════════

def write_report(monthly: pd.DataFrame, detail: pd.DataFrame, idx: pd.DataFrame,
                 r: float, g_cap: float, g_fixed: float, tag: str = "") -> Path:
    last = monthly.iloc[-1]
    d0 = last["trade_date"]

    # 附指数点位
    if not idx.empty:
        idx = idx.set_index("trade_date")["close"]
        monthly = monthly.copy()
        monthly["index_close"] = monthly["trade_date"].map(idx)

    n_obs = len(monthly)
    enough = n_obs >= 12                     # 样本不足 12 期时分位无意义
    pct = {
        k: (float((monthly[k].dropna() <= monthly[k].dropna().iloc[-1]).mean() * 100)
            if enough and monthly[k].notna().any() else float("nan"))
        for k in ["upside_w", "upside_ew", "dv_w", "pe_w"]
        if k in monthly
    }

    def _pct_txt(k: str) -> str:
        v = pct.get(k, float("nan"))
        return "—" if not np.isfinite(v) else f"{v:.1f}%"

    L = []
    A = L.append
    A(f"# 中证红利指数 DDM 月末估值扫描（r={r*100:.0f}%）\n")
    A(f"> 数据截止 **{d0}** ｜ 成分 {int(last['n_constituent'])} 只，"
      f"有效估值 {int(last['n_valid'])} 只（权重覆盖 {last['cover_w']:.1f}%）｜ "
      f"区间 {monthly['trade_date'].iloc[0]} ~ {d0}，共 {len(monthly)} 个月末\n")

    A("## 一、最新一期结论\n")
    verdict = "低估" if last["upside_w"] > 0.05 else ("高估" if last["upside_w"] < -0.05 else "接近公允")
    A(f"| 指标 | 数值 |")
    A(f"|---|---:|")
    A(f"| 权重加权偏离度（主口径） | **{last['upside_w']*100:+.1f}%** |")
    A(f"| 等权偏离度 | {last['upside_ew']*100:+.1f}% |")
    A(f"| 中位数偏离度 | {last['upside_med']*100:+.1f}% |")
    A(f"| 固定 g={g_fixed*100:.0f}% 口径 | {last['upside_w_gfix']*100:+.1f}% |")
    A(f"| 加权股息率 | {last['dv_w']:.2f}% |")
    A(f"| 加权 PE(TTM) | {last['pe_w']:.2f} |")
    A(f"| 加权 g | {last['g_w']*100:.2f}% |")
    A(f"| 历史分位（加权偏离度） | {_pct_txt('upside_w')} |")
    A("")
    if enough:
        A(f"**判定：{verdict}。** 加权偏离度 {last['upside_w']*100:+.1f}%，"
          f"处于 {n_obs} 个月历史的 {pct.get('upside_w', float('nan')):.0f}% 分位。")
    else:
        A(f"**判定：{verdict}。** 加权偏离度 {last['upside_w']*100:+.1f}%"
          f"（样本仅 {n_obs} 期，不计算历史分位）。")
    A("")
    A("### 关键锚点\n")
    A(f"DDM 恒等式：`V/P = 股息率 / (r - g)`。r={r*100:.0f}%、g={g_cap*100:.0f}% 时，"
      f"**公允股息率 = {(r-g_cap)*100:.1f}%**。")
    A(f"当前加权股息率 {last['dv_w']:.2f}%，"
      f"{'高于' if last['dv_w'] > (r-g_fixed)*100 else '低于'}该锚 "
      f"{abs(last['dv_w'] - (r-g_fixed)*100):.2f}pp。")
    A("")

    A("## 二、g 上限敏感性（r=%.0f%%，主口径 g_cap=%.0f%%）\n" % (r * 100, g_cap * 100))
    A("| g 上限 | 当前加权偏离度 | 历史分位 | 对应公允股息率 |")
    A("|---|---:|---:|---:|")
    for gc in G_CAPS:
        col = f"upside_w_g{int(gc * 100)}"
        if col in monthly:
            s = monthly[col].dropna()
            if len(s):
                p = float((s <= s.iloc[-1]).mean() * 100)
                A(f"| {gc*100:.0f}% | {s.iloc[-1]*100:+.1f}% | {p:.1f}% | {(r-gc)*100:.1f}% |")
    if "upside_w_gfix" in monthly and pd.notna(last.get("upside_w_gfix", np.nan)):
        A(f"| 固定 {g_fixed*100:.0f}% | {last['upside_w_gfix']*100:+.1f}% | - | {(r-g_fixed)*100:.1f}% |")
    A("")
    A(f"> **读法**：g 上限越接近 r，分母越薄、估值越被放大。g=5% 与 r=8% 只差 3pp，"
      f"任何高股息股都会被算出近 2 倍价值——那是模型伪影，不是低估。"
      f"主口径取 g_cap={g_cap*100:.0f}%，对应公允股息率 {(r-g_cap)*100:.1f}%。\n")

    A("## 三、最近 12 期时间序列\n")
    A("| 月末 | 指数 | 加权偏离 | 等权偏离 | 加权股息率 | 加权PE | 加权g | 覆盖 |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|")
    tail = monthly.tail(12)
    for row in tail.itertuples():
        ic = f"{row.index_close:.0f}" if hasattr(row, "index_close") and pd.notna(row.index_close) else "-"
        A(f"| {row.trade_date} | {ic} | {row.upside_w*100:+.1f}% | {row.upside_ew*100:+.1f}% | "
          f"{row.dv_w:.2f}% | {row.pe_w:.2f} | {row.g_w*100:.2f}% | {row.cover_w:.0f}% |")
    A("")

    A("## 四、历史分布\n")
    A("| 指标 | 均值 | 中位 | 最低 | 最高 | 当前 | 分位 |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    fmts = {
        "upside_w": ("加权偏离度", lambda x: f"{x*100:+.1f}%"),
        "upside_ew": ("等权偏离度", lambda x: f"{x*100:+.1f}%"),
        "dv_w": ("加权股息率", lambda x: f"{x:.2f}%"),
        "pe_w": ("加权PE", lambda x: f"{x:.2f}"),
    }
    for k, (name, f) in fmts.items():
        s = monthly[k].dropna()
        if s.empty:
            continue
        A(f"| {name} | {f(s.mean())} | {f(s.median())} | {f(s.min())} | {f(s.max())} | "
          f"{f(s.iloc[-1])} | {_pct_txt(k)} |")
    A("")

    A("## 五、最新一期明细（偏离度极值）\n")
    det = detail[detail["trade_date"] == d0].copy()
    det = det[det["upside"].notna()].sort_values("upside", ascending=False)
    A("### 最被低估 15 只\n")
    A("| 代码 | 权重 | 价格 | DPS_年度 | ROE | g | 内在价值 | 偏离 |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|")
    for row in det.head(15).itertuples():
        v = row.close * (1 + row.upside)
        A(f"| {row.ts_code} | {row.weight:.2f}% | {row.close:.2f} | {row.dps_ttm:.3f} | "
          f"{row.roe:.1f}% | {row.g*100:.1f}% | {v:.2f} | {row.upside*100:+.1f}% |")
    A("")
    A("### 最被高估 15 只\n")
    A("| 代码 | 权重 | 价格 | DPS_年度 | ROE | g | 内在价值 | 偏离 |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|")
    for row in det.tail(15).iloc[::-1].itertuples():
        v = row.close * (1 + row.upside)
        A(f"| {row.ts_code} | {row.weight:.2f}% | {row.close:.2f} | {row.dps_ttm:.3f} | "
          f"{row.roe:.1f}% | {row.g*100:.1f}% | {v:.2f} | {row.upside*100:+.1f}% |")
    A("")

    A("## 六、口径与局限\n")
    A("1. **成分是当期实际权重（后视）**：每月用指数公司公布的月末真实成分与权重，"
      "不是当时可预知的名单。用于「估值水平监控」没问题，若当交易信号使用会有幸存者偏差。")
    A("2. **DPS_年度** 取最近一个完整会计年度、已公告（ann_date ≤ 月末）的税后每股分红合计，"
      "中期与年度分红合并。不用滚动 365 天，是为避免「年度分红尚未除权、只抓到中期」"
      "导致 DPS 腰斩（A 股银行 2024 年起改中期 + 年度两次分红后尤其明显）。"
      "无分红或股息率 < 0.5% 的股票不参与估值，覆盖率见上表。")
    A("3. **g** 用 ROE×留存率并截断到 [0, %.0f%%]，避免 r−g 过薄导致估值爆炸；"
      "缺财务数据的股票回退到固定 g=%.0f%%。" % (g_cap * 100, g_fixed * 100))
    A("4. **DDM 对不分红、高杠杆、周期性公司天然失真**。银行权重约两成，"
      "其 ROE×留存率推得 g 偏高，会系统性抬高估值——这是模型性质，不是数据错误。")
    A("5. 单阶段戈登模型不区分成长期与成熟期，对高增长/衰退公司都过于简化，"
      "**只能作为横向/纵向比较的相对指标，不宜当绝对内在价值**。")
    A("")

    path = OUT_DIR / f"csi_div_ddm_report_{IDX['tag']}{('_' + tag) if tag else ''}.md"
    path.write_text("\n".join(L), encoding="utf-8")
    return path


# ═══════════════════════════════════════════════════════════
# main
# ═══════════════════════════════════════════════════════════

def main():
    ap = argparse.ArgumentParser(description="中证红利 DDM 月末估值扫描")
    ap.add_argument("--r", type=float, default=0.08, help="折现率（默认 0.08）")
    ap.add_argument("--g-cap", type=float, default=0.03,
                    help="可持续增长率上限（默认 0.03，与 DCF 模板 g_stable 一致）")
    ap.add_argument("--g-fixed", type=float, default=0.03, help="缺财务时的固定 g / 对照口径（默认 0.03）")
    ap.add_argument("--index", type=str, default="000922.CSI", choices=list(IDX_MAP),
                    help="指数代码：000922.CSI 中证红利 / H30269.CSI 红利低波 / 930955.CSI 红利低波100")
    ap.add_argument("--dv-min", type=float, default=0.005,
                    help="股息率下限，低于该值不参与 DDM（默认 0.005）")
    ap.add_argument("--start", type=str, default=None, help="起点 YYYY-MM")
    ap.add_argument("--only", type=str, default=None, help="只算某月 YYYY-MM")
    ap.add_argument("--refresh", action="store_true", help="强制刷新缓存")
    args = ap.parse_args()

    global IDX
    _tag, _tr = IDX_MAP[args.index]
    IDX = {"code": args.index, "tag": _tag, "tr": _tr}
    print(f"📌 指数 {args.index}（缓存标签 {_tag}，全收益 {_tr}）")

    pro = init_pro()

    weights = load_weights(pro, refresh=args.refresh)
    if args.start:
        weights = weights[weights["ym"] >= args.start.replace("-", "")].copy()
    if args.only:
        ym = args.only.replace("-", "")
        weights = weights[weights["ym"] == ym].copy()
        if weights.empty:
            print(f"❌ 无 {args.only} 的权重数据")
            return

    codes = sorted(weights["con_code"].unique())
    print(f"🎯 区间 {weights['trade_date'].min()} ~ {weights['trade_date'].max()}，"
          f"{weights['ym'].nunique()} 个月末，历史成分 {len(codes)} 只")

    prices = load_prices(pro, weights, refresh=args.refresh)
    div = load_dividends(pro, codes, refresh=args.refresh)
    fina = load_fina(pro, codes, refresh=args.refresh)

    print("\n📐 计算 DDM ...")
    monthly = compute(weights, prices, div, fina, args.r, args.g_cap, args.g_fixed,
                      dv_min=args.dv_min)
    if monthly.empty:
        print("❌ 无结果")
        return

    idx = load_index_daily(pro)

    # 明细（最新一期）
    last_d = monthly["trade_date"].iloc[-1]
    w = weights[weights["trade_date"] == last_d][["con_code", "weight"]]
    px_idx = prices.set_index(["trade_date", "ts_code"])
    dps_map = _dps_annual(div, last_d)
    fin_map = _financials_asof(fina, last_d)
    recs = []
    for row in w.itertuples(index=False):
        code = row.con_code
        if (last_d, code) not in px_idx.index:
            continue
        px = px_idx.loc[(last_d, code)]
        rv = fin_map.get(code, (np.nan, np.nan))
        u, g, note = ddm_upside(float(px["close"]), dps_map.get(code), rv[0], rv[1],
                                args.r, args.g_cap, args.g_fixed, "sustainable", args.dv_min)
        recs.append(dict(trade_date=last_d, ts_code=code, weight=float(row.weight),
                         close=float(px["close"]), total_mv=px["total_mv"],
                         dv_ttm=px["dv_ttm"], pe_ttm=px["pe_ttm"], pb=px["pb"],
                         dps_ttm=dps_map.get(code), roe=rv[0], eps=rv[1],
                         g=g, upside=u, note=note))
    detail = pd.DataFrame(recs)

    tag = f"r{int(args.r*100)}_gcap{int(args.g_cap*100)}"
    if args.only:                       # 单月调试产物加后缀，避免覆盖全量结果
        tag += f"_only{args.only.replace('-', '')}"
    mpath = OUT_DIR / f"csi_div_ddm_monthly_{tag}_{IDX['tag']}.csv"
    dpath = OUT_DIR / f"csi_div_ddm_detail_{last_d}_{tag}_{IDX['tag']}.csv"
    monthly.to_csv(mpath, index=False, encoding="utf-8-sig")
    detail.to_csv(dpath, index=False, encoding="utf-8-sig")
    rpath = write_report(monthly, detail, idx, args.r, args.g_cap, args.g_fixed,
                         tag=tag if args.only else "")

    print(f"\n💾 月度序列 → {mpath}")
    print(f"💾 最新明细 → {dpath}")
    print(f"💾 报告 → {rpath}")
    print("\n" + "=" * 60)
    last = monthly.iloc[-1]
    print(f"  {last['trade_date']}  加权偏离 {last['upside_w']*100:+.1f}%  "
          f"等权 {last['upside_ew']*100:+.1f}%  股息率 {last['dv_w']:.2f}%  "
          f"覆盖 {last['cover_w']:.0f}%")
    print("=" * 60)


if __name__ == "__main__":
    main()
