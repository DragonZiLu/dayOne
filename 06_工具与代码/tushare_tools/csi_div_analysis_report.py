#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
单指数 DDM 分析报告生成器
=========================
对每个标的输出一份独立、面向决策的分析报告：
  一、当前估值   二、历史轨迹   三、预测力检验   四、成分结构   五、结论

口径要点（2026-11 修订）：
  - 历史分位主口径 = **PIT 滚动 3 年**（每月只用其前 36 期定切点），全历史分位作附注
  - IC / ICIR / 五分位同样用 **PIT 3 年相对水位** 作因子，原始偏离度作对照
    原因：绝对偏离度含有"长期水位差异"的时间趋势，会把一次性水位差算成 IC

支持：
  000922.CSI  中证红利
  H30269.CSI  红利低波
  930955.CSI  红利低波100
  hs300_x10   Hs300-X10 组合（a-quant 纸面策略）

用法：
  python3 csi_div_analysis_report.py 000922.CSI
  python3 csi_div_analysis_report.py all
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

_HERE = Path(__file__).parent
sys.path.insert(0, str(_HERE))

CACHE = _HERE.parent / "cache" / "csi_div_ddm"
OUT = _HERE / "output" / "ddm"

META = {
    "000922.CSI": dict(name="中证红利", tag="000922", tr="H00922.CSI",
                       n=100, freq="每年 12 月", sorter="三年平均股息率 Top100",
                       weight="股息率加权（单股≤10%、100亿以下≤0.5%）"),
    "H30269.CSI": dict(name="红利低波", tag="h30269", tr="H20269.CSI",
                       n=50, freq="每年 12 月", sorter="股息率前75 → 波动率最低50",
                       weight="股息率加权（单股≤15%）"),
    "930955.CSI": dict(name="红利低波100", tag="930955", tr="H20955.CSI",
                       n=100, freq="每季 3/6/9/12 月", sorter="股息率/波动率排序 Top100",
                       weight="股息率/波动率加权（单行业中证二级≤20%）"),
    "hs300_x10": dict(name="Hs300-X10", tag="hs300_x10", tr="H00300.CSI",
                      n=30, freq="每年 12 月", sorter="沪深300内 三年平均股息率 Top30",
                      weight="股息率加权（无单股上限）"),
}

R, G_CAP, G_FIXED = 0.08, 0.03, 0.03
WIN = 36                      # PIT 滚动窗口（月）


def load_y10() -> pd.DataFrame:
    fp = CACHE / "cn_10y.parquet"
    if not fp.exists():
        return pd.DataFrame(columns=["ym", "y10"])
    b = pd.read_parquet(fp)
    return b.groupby("ym").tail(1)[["ym", "y10"]]


def load_names() -> dict:
    import json
    fp = CACHE / "stock_names.json"
    if fp.exists():
        return json.loads(fp.read_text())
    import tushare as ts
    from config import tushare_cfg
    pro = ts.pro_api(tushare_cfg.token)
    frames = [pro.stock_basic(exchange="", list_status=s, fields="ts_code,name") for s in "LDP"]
    nm = pd.concat(frames).drop_duplicates("ts_code")
    d = dict(zip(nm["ts_code"], nm["name"]))
    fp.write_text(json.dumps(d, ensure_ascii=False))
    return d


def verdict(x: float) -> str:
    if x > 0.10:
        return "明显低估"
    if x > 0.02:
        return "小幅低估"
    if x > -0.10:
        return "接近公允"
    if x > -0.20:
        return "小幅高估"
    return "明显高估"


def pit_rank(arr, win: int = WIN) -> np.ndarray:
    """当前值在过去 win 期中的分位（0~100）——PIT 3 年相对水位。"""
    a = np.asarray(arr, dtype=float)
    out = np.full(len(a), np.nan)
    for i in range(win, len(a)):
        h = a[i - win:i]
        if np.isnan(h).any():
            continue
        out[i] = (h <= a[i]).mean() * 100
    return out


def pit_group(arr, win: int = WIN) -> np.ndarray:
    """PIT 五分组：用前 win 期的 20/40/60/80 分位定档。"""
    a = np.asarray(arr, dtype=float)
    out = np.full(len(a), np.nan)
    for i in range(win, len(a)):
        h = a[i - win:i]
        if np.isnan(h).any():
            continue
        c = np.quantile(h, [0.2, 0.4, 0.6, 0.8])
        x = a[i]
        out[i] = 1 if x <= c[0] else 2 if x <= c[1] else 3 if x <= c[2] else 4 if x <= c[3] else 5
    return out


def roll_ic(df: pd.DataFrame, col: str, y: str = "fwd_12m", win: int = WIN) -> np.ndarray:
    d = df.dropna(subset=[col, y]).reset_index(drop=True)
    ics = []
    for i in range(win, len(d) + 1):
        w = d.iloc[i - win:i]
        if w[col].nunique() < 8:
            continue
        ics.append(w[col].corr(w[y], method="spearman"))
    return np.array(ics)


def _quant_block(v: pd.DataFrame, g_pit: pd.DataFrame, g_all: pd.DataFrame) -> list:
    """五分位表格（PIT 主口径 + 全局对照）。"""
    A = []
    A.append("| 分组 | 期数 | 收益均值 | 中位 | 正收益占比 |")
    A.append("|---|---:|---:|---:|---:|")
    for q, x in g_pit.iterrows():
        A.append(f"| Q{int(q)} | {int(x['n'])} | **{x['mean']*100:+.1f}%** | "
                 f"{x['med']*100:+.1f}% | {x['win']*100:.0f}% |")
    A.append("")
    seq = g_pit["mean"].values
    mono = all(seq[k] <= seq[k + 1] for k in range(len(seq) - 1)) if len(seq) == 5 else False
    peak = int(g_pit["mean"].idxmax())
    sp = (g_pit.loc[5, "mean"] - g_pit.loc[1, "mean"]) * 100
    sp_all = (g_all.loc[5, "mean"] - g_all.loc[1, "mean"]) * 100
    A.append(f"> Q5−Q1 = **{sp:+.1f}pp**（PIT）；"
             f"{'✅ 单调递增' if mono else f'⚠️ 不单调（最高在 Q{peak}）'}。"
             f"全局分组对照 {sp_all:+.1f}pp（含前视偏差）。")
    A.append("")
    return A, sp, mono


def build_index(code: str) -> str:
    meta = META[code]
    tag, name = meta["tag"], meta["name"]

    m = pd.read_csv(OUT / f"csi_div_ddm_monthly_r8_gcap3_{tag}.csv", dtype={"trade_date": str})
    m = m.sort_values("trade_date").reset_index(drop=True)
    fw = pd.read_csv(OUT / f"csi_div_ddm_fwd_{tag}.csv", dtype={"trade_date": str})
    detail = pd.read_csv(OUT / f"csi_div_ddm_detail_{m['trade_date'].iloc[-1]}_r8_gcap3_{tag}.csv")

    m["ym"] = m["trade_date"].str[:6]
    m = m.merge(load_y10(), on="ym", how="left")
    m["spread"] = m["dv_w"] - m["y10"]

    cur = m.iloc[-1]
    rank_series = pit_rank(m["upside_w"].values, WIN)
    grp_series = pit_group(m["upside_w"].values, WIN)
    pct_pit = rank_series[-1] if np.isfinite(rank_series[-1]) else float("nan")
    grp_pit = int(grp_series[-1]) if np.isfinite(grp_series[-1]) else 0
    pct_all = (m["upside_w"] <= cur["upside_w"]).mean() * 100
    h36 = m["upside_w"].values[-(WIN + 1):-1]

    v = fw.dropna(subset=["upside_w", "fwd_12m"]).copy().sort_values("trade_date").reset_index(drop=True)
    v["pit"] = pit_rank(v["upside_w"].values, WIN)

    # 原值口径（对照）
    ic12_raw = v["upside_w"].corr(v["fwd_12m"], method="spearman")
    v6 = fw.dropna(subset=["upside_w", "fwd_6m"]).copy().sort_values("trade_date").reset_index(drop=True)
    v6["pit"] = pit_rank(v6["upside_w"].values, WIN)
    ic6_raw = v6["upside_w"].corr(v6["fwd_6m"], method="spearman")

    # PIT 口径（主）
    vp = v.dropna(subset=["pit"])
    ic12 = vp["pit"].corr(vp["fwd_12m"], method="spearman")
    v6p = v6.dropna(subset=["pit"])
    ic6 = v6p["pit"].corr(v6p["fwd_6m"], method="spearman")

    ics_pit = roll_ic(v, "pit")
    icir = ics_pit.mean() / ics_pit.std() if len(ics_pit) > 1 else float("nan")
    ics_raw = roll_ic(v, "upside_w")
    icir_raw = ics_raw.mean() / ics_raw.std() if len(ics_raw) > 1 else float("nan")

    is_p = vp[vp["trade_date"] < "202001"]
    oos_p = vp[vp["trade_date"] >= "202001"]
    ic_is = is_p["pit"].corr(is_p["fwd_12m"], method="spearman") if len(is_p) > 10 else float("nan")
    ic_oos = oos_p["pit"].corr(oos_p["fwd_12m"], method="spearman") if len(oos_p) > 10 else float("nan")

    # 五分位
    v["q_pit"] = pit_group(v["upside_w"].values, WIN)
    g_pit = v.dropna(subset=["q_pit"]).groupby("q_pit")["fwd_12m"].agg(
        ["size", "mean", "median", lambda x: (x > 0).mean()])
    g_pit.columns = ["n", "mean", "med", "win"]
    v["q_all"] = pd.qcut(v["upside_w"], 5, labels=False) + 1
    g_all = v.groupby("q_all")["fwd_12m"].agg(["size", "mean"])
    q_lines, spread, mono = _quant_block(vp, g_pit, g_all)

    d = detail[detail["upside"].notna()].sort_values("upside", ascending=False)
    nm = load_names()

    L = []
    A = L.append
    A(f"# {name}（{code}）DDM 估值分析\n")
    A(f"> 数据截止 **{cur['trade_date']}** ｜ 样本 {len(m)} 个月末（{m['trade_date'].iloc[0][:6]} 起）｜ "
      f"成分 {meta['n']} 只 ｜ 调样 {meta['freq']}\n")

    A("## 一句话\n")
    A(f"当前偏离度 **{cur['upside_w']*100:+.1f}%**（{verdict(cur['upside_w'])}）；"
      f"**PIT 滚动 3 年分位 {pct_pit:.0f}%**（全历史 {pct_all:.0f}%），落在近三年 **Q{grp_pit}** 档。"
      f"股息率 {cur['dv_w']:.2f}%，利差 **{cur['spread']:+.2f}pp**。"
      f"以 3 年相对水位为因子，未来 1 年 **IC {ic12:+.3f}、ICIR {icir:+.2f}**。\n")

    A("## 一、当前估值\n")
    A("| 指标 | 数值 | 参照 |")
    A("|---|---:|---|")
    A(f"| 加权偏离度 | **{cur['upside_w']*100:+.1f}%** | 公允 = 0% |")
    A(f"| 等权偏离度 | {cur['upside_ew']*100:+.1f}% | |")
    A(f"| 中位偏离度 | {cur['upside_med']*100:+.1f}% | |")
    A(f"| **PIT 3 年分位** | **{pct_pit:.0f}%（Q{grp_pit}）** | 近 36 个月 {h36.min()*100:+.1f}% ~ {h36.max()*100:+.1f}% |")
    A(f"| 全历史分位（附注）| {pct_all:.0f}% | {len(m)} 期，含 2009-2011 极端值 |")
    A(f"| 加权股息率 | **{cur['dv_w']:.2f}%** | 公允锚 {(R-G_CAP)*100:.1f}%（r−g）|")
    A(f"| 10Y 国债 | {cur['y10']:.2f}% | |")
    A(f"| 股息率−国债利差 | **{cur['spread']:+.2f}pp** | 历史中位 {m['spread'].median():+.2f}pp |")
    A(f"| 加权 PE（调和）| {cur['pe_w']:.2f} | |")
    A(f"| 加权 g | {cur['g_w']*100:.2f}% | 上限 {G_CAP*100:.0f}% |")
    A(f"| 有效覆盖 | {cur['n_valid']}/{cur['n_constituent']}（{cur['cover_w']:.0f}%）| |")
    A("")
    A("> **为什么主用 PIT**：全样本分位会拿 2026 年的数据给 2016 年定位置（前视偏差），"
      "且被 2008-2011 的极端值压低中枢。PIT 只与**过去 36 个月**比较，更贴近“当下是否异常”。\n")

    A("## 二、历史轨迹（近 24 期）\n")
    A("| 月末 | 加权偏离 | 股息率 | 利差 | PE |")
    A("|---|---:|---:|---:|---:|")
    for x in m.tail(24).itertuples():
        A(f"| {x.trade_date[:6]} | {x.upside_w*100:+.1f}% | {x.dv_w:.2f}% | {x.spread:+.2f}pp | {x.pe_w:.2f} |")
    A("")

    A("## 三、预测力检验\n")
    A("| 指标 | PIT 3年水位（主） | 偏离度原值（对照） |")
    A("|---|---:|---:|")
    A(f"| IC（未来 6 个月）| {ic6:+.3f} | {ic6_raw:+.3f} |")
    A(f"| **IC（未来 1 年）** | **{ic12:+.3f}** | {ic12_raw:+.3f} |")
    A(f"| 滚动 IC 均值 | {ics_pit.mean():+.3f} | {ics_raw.mean():+.3f} |")
    A(f"| 滚动 IC std | {ics_pit.std():.3f} | {ics_raw.std():.3f} |")
    A(f"| **ICIR** | **{icir:+.2f}** | {icir_raw:+.2f} |")
    A(f"| 正 IC 窗口占比 | {(ics_pit>0).mean()*100:.0f}% | {(ics_raw>0).mean()*100:.0f}% |")
    A(f"| 有效样本 | {len(vp)} | {len(v)} |")
    A("")
    if np.isfinite(ic_is):
        A(f"> IS IC（~2019）{ic_is:+.3f} ｜ OOS IC（2020+）{ic_oos:+.3f}"
          f"（{'同号，稳' if np.sign(ic_is)==np.sign(ic_oos) else '⚠️ 异号，不可外推'}）\n")
    else:
        A(f"> PIT 样本始于 {vp['trade_date'].iloc[0][:6]}，2020 年前无有效样本，IS/OOS 不可分；"
          f"OOS IC {ic_oos:+.3f}\n")
    A("> 原值口径含“长期水位差异”的时间趋势（如 2008-2011 的绝对低估会同时抬高偏离度与后续收益），"
      "会把一次性水位差算成 IC。PIT 3 年水位挤掉这部分水分。\n")

    A("### 五分位（PIT 滚动 3 年分组，未来 1 年）\n")
    L.extend(q_lines)

    A("## 四、成分结构（当前期）\n")
    A(f"有效 {len(d)} 只。**最被 DDM 判为便宜的 10 只**：\n")
    A("| 代码 | 名称 | 权重 | 价格 | DPS_年度 | 股息率 | ROE | g | 偏离 |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for x in d.head(10).itertuples():
        A(f"| {x.ts_code} | {nm.get(x.ts_code, '-')} | {x.weight:.2f}% | {x.close:.2f} | "
          f"{x.dps_ttm:.3f} | {x.dv_ttm:.2f}% | {x.roe:.1f}% | {x.g*100:.1f}% | {x.upside*100:+.1f}% |")
    A("")
    A("**最被 DDM 判为贵的 10 只**：\n")
    A("| 代码 | 名称 | 权重 | 价格 | DPS_年度 | 股息率 | ROE | g | 偏离 |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for x in d.tail(10).iloc[::-1].itertuples():
        A(f"| {x.ts_code} | {nm.get(x.ts_code, '-')} | {x.weight:.2f}% | {x.close:.2f} | "
          f"{x.dps_ttm:.3f} | {x.dv_ttm:.2f}% | {x.roe:.1f}% | {x.g*100:.1f}% | {x.upside*100:+.1f}% |")
    A("")

    A("## 五、结论\n")
    A(f"1. **估值**：{verdict(cur['upside_w'])}（{cur['upside_w']*100:+.1f}%）；"
      f"PIT 3 年分位 **{pct_pit:.0f}%（Q{grp_pit}）**，全历史 {pct_all:.0f}%——"
      f"相对近三年{'偏贵' if pct_pit < 50 else '偏便宜'}。")
    if np.isfinite(ic_is):
        io_txt = f"IS/OOS {ic_is:+.2f}/{ic_oos:+.2f}" + ("（同号）" if np.sign(ic_is) == np.sign(ic_oos) else "（异号）")
    else:
        io_txt = f"PIT 样本始于 {vp['trade_date'].iloc[0][:6]}，IS/OOS 不可分（OOS IC {ic_oos:+.2f}）"
    A(f"2. **信号有效性**：PIT 水位 IC **{ic12:+.3f}**、ICIR **{icir:+.2f}**；"
      f"原值口径 IC {ic12_raw:+.3f}、ICIR {icir_raw:+.2f}（含趋势水分）。{io_txt}。")
    sp_all = (g_all.loc[5, "mean"] - g_all.loc[1, "mean"]) * 100
    A(f"3. **五分位**：PIT Q5−Q1 **{spread:+.1f}pp**，{'单调' if mono else '不单调'}；"
      f"全局口径 {sp_all:+.1f}pp。")
    A(f"4. **用法**：权重微调参考；PIT 警戒线为近三年 Q1（当前 {'已进入' if grp_pit == 1 else '未进入'}）。")
    A("")
    A("## 六、口径\n")
    A(f"- 选样：{meta['sorter']}；加权：{meta['weight']}；调样：{meta['freq']}")
    A(f"- DDM：V = DPS ×(1+g)/(r−g)，r={R*100:.0f}%，g=ROE×留存率截断至 {G_CAP*100:.0f}%，"
      "亏损/EPS 缺失取 g=0，股息率<0.5% 不参与")
    A("- DPS_年度：最近完整会计年度、已公告（ann_date ≤ 月末）的税后每股分红合计，中期+年度合并并去重")
    A(f"- 收益基准：{meta['tr']}（全收益，含分红再投）")
    A(f"- 分位与分组：**PIT 滚动 {WIN} 个月**（每月只用其前 {WIN} 期分布）；IC/ICIR 同样以 PIT 分位为因子")
    A("- 局限：成分权重为当期实际值（后视）；PIT 窗口前 36 期不参与统计；"
      "DDM 绝对值对 r/g/DPS 敏感，只宜作相对比较")
    A("")

    path = OUT / f"analysis_{tag}.md"
    path.write_text("\n".join(L), encoding="utf-8")
    print(f"OK {name}: {cur['upside_w']*100:+.1f}%  PIT分位 {pct_pit:.0f}% (Q{grp_pit})  "
          f"IC(pit) {ic12:+.3f} ICIR {icir:+.2f}  -> {path.name}")
    return str(path)


def build_x10() -> str:
    m = pd.read_csv(OUT / "hs300_x10_ddm_monthly.csv", dtype={"trade_date": str})
    m = m.sort_values("trade_date").reset_index(drop=True)

    nav = pd.read_csv("/Users/luzilong/Work/a-quant/output/paper/hs300_x10/ledger/nav.csv",
                      parse_dates=["date"])
    nav["ymd"] = nav["date"].dt.strftime("%Y%m%d")
    nav = nav.drop_duplicates("ymd").set_index("ymd")["nav"]

    def fwd_ret(dstr, months=12):
        base = nav[nav.index <= dstr]
        if base.empty:
            return float("nan")
        t0 = base.index[-1]
        tg = (pd.Timestamp(t0) + pd.DateOffset(months=months)).strftime("%Y%m%d")
        after = nav[nav.index >= tg]
        return after.iloc[0] / base.iloc[-1] - 1 if len(after) else float("nan")

    m["fwd_12m"] = m["trade_date"].map(lambda x: fwd_ret(x, 12))
    m["fwd_6m"] = m["trade_date"].map(lambda x: fwd_ret(x, 6))
    m["pit"] = pit_rank(m["upside_w"].values, WIN)

    cur = m.iloc[-1]
    cur_up = cur["upside_w"]
    rank_series = pit_rank(m["upside_w"].values, WIN)
    grp_series = pit_group(m["upside_w"].values, WIN)
    pct_pit = rank_series[-1]
    grp_pit = int(grp_series[-1]) if np.isfinite(grp_series[-1]) else 0
    pct_all = (m["upside_w"] <= cur_up).mean() * 100
    h36 = m["upside_w"].values[-(WIN + 1):-1]

    v = m.dropna(subset=["upside_w", "fwd_12m"]).reset_index(drop=True)
    vp = v.dropna(subset=["pit"])
    ic12 = vp["pit"].corr(vp["fwd_12m"], method="spearman")
    ic12_raw = v["upside_w"].corr(v["fwd_12m"], method="spearman")
    v6p = m.dropna(subset=["fwd_6m", "pit"])
    ic6 = v6p["pit"].corr(v6p["fwd_6m"], method="spearman")
    v6r = m.dropna(subset=["fwd_6m"])
    ic6_raw = v6r["upside_w"].corr(v6r["fwd_6m"], method="spearman")

    ics_pit = roll_ic(v, "pit")
    icir = ics_pit.mean() / ics_pit.std() if len(ics_pit) > 1 else float("nan")
    ics_raw = roll_ic(v, "upside_w")
    icir_raw = ics_raw.mean() / ics_raw.std() if len(ics_raw) > 1 else float("nan")

    is_p = vp[vp["trade_date"] < "202001"]
    oos_p = vp[vp["trade_date"] >= "202001"]
    ic_is = is_p["pit"].corr(is_p["fwd_12m"], method="spearman") if len(is_p) > 10 else float("nan")
    ic_oos = oos_p["pit"].corr(oos_p["fwd_12m"], method="spearman") if len(oos_p) > 10 else float("nan")

    v["q_pit"] = pit_group(v["upside_w"].values, WIN)
    g_pit = v.dropna(subset=["q_pit"]).groupby("q_pit")["fwd_12m"].agg(
        ["size", "mean", "median", lambda x: (x > 0).mean()])
    g_pit.columns = ["n", "mean", "med", "win"]
    v["q_all"] = pd.qcut(v["upside_w"], 5, labels=False) + 1
    g_all = v.groupby("q_all")["fwd_12m"].agg(["size", "mean"])
    q_lines, spread, mono = _quant_block(vp, g_pit, g_all)

    d = pd.read_csv(OUT / "hs300_x10_ddm_current.csv")
    dv = d[d["upside"].notna()].copy()
    nm = load_names()
    y10 = load_y10().iloc[-1]["y10"]
    cur_dv = cur["dv_w"]

    big4 = ["601988.SH", "601939.SH", "601288.SH", "601398.SH"]
    nb = dv[~dv["code"].isin(big4)]
    b4 = dv[dv["code"].isin(big4)]
    up_nb = (nb["weight"] * nb["upside"]).sum() / nb["weight"].sum()
    up_b4 = (b4["weight"] * b4["upside"]).sum() / b4["weight"].sum()

    L = []
    A = L.append
    A("# Hs300-X10 组合 DDM 估值分析\n")
    A(f"> 数据截止 **{cur['trade_date']}** ｜ a-quant 纸面策略 ｜ 样本 {len(m)} 个月末"
      f"（{m['trade_date'].iloc[0][:6]} 起）｜ 每年 12 月调样，间隔内持仓固定、权重按价格漂移\n")

    A("## 一句话\n")
    A(f"当前偏离度 **{cur_up*100:+.1f}%**（{verdict(cur_up)}）；"
      f"**PIT 3 年分位 {pct_pit:.0f}%**（全历史 {pct_all:.0f}%），落在近三年 **Q{grp_pit}** 档。"
      f"股息率 {cur_dv:.2f}%，利差 **{cur_dv-y10:+.2f}pp**。"
      f"以 3 年相对水位为因子，未来 1 年 **IC {ic12:+.3f}、ICIR {icir:+.2f}**。\n")

    A("## 一、当前估值\n")
    A("| 指标 | 数值 | 参照 |")
    A("|---|---:|---|")
    A(f"| 加权偏离度 | **{cur_up*100:+.1f}%** | 公允 = 0% |")
    A(f"| 等权偏离度 | {cur['upside_ew']*100:+.1f}% | |")
    A(f"| 中位偏离度 | {cur['upside_med']*100:+.1f}% | |")
    A(f"| **PIT 3 年分位** | **{pct_pit:.0f}%（Q{grp_pit}）** | 近 36 个月 {h36.min()*100:+.1f}% ~ {h36.max()*100:+.1f}% |")
    A(f"| 全历史分位（附注）| {pct_all:.0f}% | {len(m)} 期 |")
    A(f"| 加权股息率 | **{cur_dv:.2f}%** | 公允锚 {(R-G_CAP)*100:.1f}%（r−g）|")
    A(f"| 10Y 国债 | {y10:.2f}% | |")
    A(f"| 股息率−国债利差 | **{cur_dv-y10:+.2f}pp** | |")
    A(f"| 有效覆盖 | {int(cur['n_valid'])}/{int(cur['n_constituent'])}（{cur['cover_w']:.0f}%）| |")
    A("")

    A("## 二、与红利指数对比\n")
    A("| 标的 | 当前偏离 | PIT 3年分位 | 股息率 | 利差 | IC(PIT) | ICIR(PIT) |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    A(f"| **Hs300-X10** | **{cur_up*100:+.1f}%** | {pct_pit:.0f}%（Q{grp_pit}）| {cur_dv:.2f}% | "
      f"{cur_dv-y10:+.2f}pp | {ic12:+.3f} | {icir:+.2f} |")
    A("| 红利低波 H30269 | −8.7% | 0%（Q1）| 4.65% | +3.04pp | +0.407 | +2.70 |")
    A("| 红利低波100 930955 | −9.4% | 50%（Q3）| 4.85% | +3.24pp | +0.453 | +6.07 |")
    A("| 中证红利 000922 | −19.9% | 3%（Q1）| 4.12% | +2.51pp | +0.189 | +1.37 |")
    A("")
    A("> X10 与中证红利的差异主要来自 `DPS 同比 <1.0 剔除`："
      "中证红利 2026 年因煤炭/水泥分红崩塌被拉低 13pp。\n")

    A("## 三、历史轨迹（近 24 期）\n")
    A("| 月末 | 加权偏离 | 等权 | 股息率 | 未来1年（纸面）|")
    A("|---|---:|---:|---:|---:|")
    for x in m.tail(24).itertuples():
        f12 = f"{x.fwd_12m*100:+.1f}%" if pd.notna(x.fwd_12m) else "—"
        A(f"| {x.trade_date[:6]} | **{x.upside_w*100:+.1f}%** | {x.upside_ew*100:+.1f}% | "
          f"{x.dv_w:.2f}% | {f12} |")
    A("")

    A("## 四、预测力检验\n")
    A("| 指标 | PIT 3年水位（主） | 偏离度原值（对照） |")
    A("|---|---:|---:|")
    A(f"| IC（未来 6 个月）| {ic6:+.3f} | {ic6_raw:+.3f} |")
    A(f"| **IC（未来 1 年）** | **{ic12:+.3f}** | {ic12_raw:+.3f} |")
    A(f"| 滚动 IC 均值 | {ics_pit.mean():+.3f} | {ics_raw.mean():+.3f} |")
    A(f"| 滚动 IC std | {ics_pit.std():.3f} | {ics_raw.std():.3f} |")
    A(f"| **ICIR** | **{icir:+.2f}** | {icir_raw:+.2f} |")
    A(f"| 正 IC 窗口占比 | {(ics_pit>0).mean()*100:.0f}% | {(ics_raw>0).mean()*100:.0f}% |")
    A(f"| 有效样本 | {len(vp)} | {len(v)} |")
    A("")
    if np.isfinite(ic_is):
        A(f"> IS IC（~2019）{ic_is:+.3f} ｜ OOS IC（2020+）{ic_oos:+.3f}"
          f"（{'同号，稳' if np.sign(ic_is)==np.sign(ic_oos) else '⚠️ 异号，不可外推'}）\n")
    else:
        A(f"> PIT 样本始于 {vp['trade_date'].iloc[0][:6]}，2020 年前无有效样本，IS/OOS 不可分；"
          f"OOS IC {ic_oos:+.3f}\n")

    A("### 五分位（PIT 滚动 3 年分组，未来 1 年）\n")
    L.extend(q_lines)

    A("## 五、成分结构（当前期）\n")
    v2 = dv.sort_values("upside", ascending=False)
    A("**最便宜 10 只**\n")
    A("| 代码 | 名称 | 权重 | 股息率 | DPS | ROE | g | 偏离 |")
    A("|---|---|---:|---:|---:|---:|---:|---:|")
    for x in v2.head(10).itertuples():
        A(f"| {x.code} | {nm.get(x.code, '-')} | {x.weight*100:.1f}% | {x.dv:.2f}% | {x.dps:.3f} | "
          f"{x.roe:.1f}% | {x.g*100:.1f}% | {x.upside*100:+.1f}% |")
    A("")
    A("**最贵 10 只**\n")
    A("| 代码 | 名称 | 权重 | 股息率 | DPS | ROE | g | 偏离 |")
    A("|---|---|---:|---:|---:|---:|---:|---:|")
    for x in v2.tail(10).iloc[::-1].itertuples():
        A(f"| {x.code} | {nm.get(x.code, '-')} | {x.weight*100:.1f}% | {x.dv:.2f}% | {x.dps:.3f} | "
          f"{x.roe:.1f}% | {x.g*100:.1f}% | {x.upside*100:+.1f}% |")
    A("")
    A("### 结构拆解（按信号日权重）\n")
    A("| 分组 | 只数 | 权重 | 加权偏离 |")
    A("|---|---:|---:|---:|")
    A(f"| 全组合 | {len(dv)} | 100% | **{(dv['weight']*dv['upside']).sum()/dv['weight'].sum()*100:+.1f}%** |")
    A(f"| 四大行（中/建/农/工）| {len(b4)} | {b4['weight'].sum()*100:.0f}% | **{up_b4*100:+.1f}%** |")
    A(f"| 剔除四大行 | {len(nb)} | {nb['weight'].sum()*100:.0f}% | **{up_nb*100:+.1f}%** |")
    A("")
    A("> 组合的“贵”几乎全由四大行贡献：A 股口径股息率仅 1.7%~3.6%，"
      "在 r=8%/g=3% 下必然被判大幅高估；剔除后其余 26 只接近公允。\n")

    A("## 六、结论\n")
    A(f"1. **估值**：{verdict(cur_up)}（{cur_up*100:+.1f}%）；PIT 3 年分位 **{pct_pit:.0f}%（Q{grp_pit}）**，"
      f"全历史 {pct_all:.0f}%。")
    A(f"2. **信号有效性**：PIT 水位 IC **{ic12:+.3f}**、ICIR **{icir:+.2f}**；"
      f"原值 IC {ic12_raw:+.3f}、ICIR {icir_raw:+.2f}。IS/OOS {ic_is:+.2f}/{ic_oos:+.2f}。")
    A(f"3. **五分位**：PIT Q5−Q1 **{spread:+.1f}pp**，{'单调' if mono else '不单调'}。")
    A(f"4. **结构**：银行 13 席占 41% 权重；四大行（{b4['weight'].sum()*100:.0f}% 权重、"
      f"偏离 {up_b4*100:+.1f}%）贡献全部“高估”，其余 26 只仅 {up_nb*100:+.1f}%。")
    A(f"5. **口径提醒**：估值序列用漂移权重，成分表用信号日权重；"
      f"中位 {cur['upside_med']*100:+.1f}% 与加权 {cur_up*100:+.1f}% 差 "
      f"{abs(cur['upside_med']-cur_up)*100:.0f}pp，看加权会高估安全边际。")
    A("")
    A("## 七、口径\n")
    A("- 母池：沪深300 时点成分 → 日均成交额≥5000万 → 三年连续分红且净利>0 → 支付率∈(0,1) "
      "→ 剔除 DPS 同比下降 → 三年平均股息率 Top30 → 股息率加权")
    A(f"- DDM：V = DPS ×(1+g)/(r−g)，r={R*100:.0f}%，g=ROE×留存率截断至 {G_CAP*100:.0f}%；"
      "DPS 取最近完整会计年度且 ann_date ≤ 月末")
    A(f"- 权重：信号日目标权重起步，按价格漂移至当月；分位与 IC 均为 **PIT {WIN} 个月** 口径")
    A("- 价格取自 a-quant 纸面账本 `data/daily.parquet`；收益取自 `ledger/nav.csv`")
    A("- 局限：未来收益为纸面账本收益（含执行成本），与指数收益不可直接横比；"
      "DDM 对 r/g/DPS 敏感，仅宜作相对比较")
    A("")

    path = OUT / "analysis_hs300_x10.md"
    path.write_text("\n".join(L), encoding="utf-8")
    print(f"OK Hs300-X10: {cur_up*100:+.1f}%  PIT分位 {pct_pit:.0f}% (Q{grp_pit})  "
          f"IC(pit) {ic12:+.3f} ICIR {icir:+.2f}  -> {path.name}")
    return str(path)


def main(arg: str):
    if arg == "all":
        for c in ["000922.CSI", "H30269.CSI", "930955.CSI"]:
            build_index(c)
        build_x10()
    elif arg in META:
        if arg == "hs300_x10":
            build_x10()
        else:
            build_index(arg)
    else:
        print(f"未知标的：{arg}，可选 all / {list(META)}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "all")
