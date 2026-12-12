#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
中证红利 DDM 偏离度 → 未来 6 个月 / 1 年 / 3 年收益检验
=======================================================
输入：csi_div_ddm_monthly_*.csv（月末扫描结果）
      中证红利全收益指数 H00922.CSI 日线（Tushare，带缓存）
输出：Markdown 报告 + CSV

口径：
  - 收益 = 全收益指数（含分红再投）t+h / t - 1
  - 偏离度越高（越低估）→ 若 DDM 有效，未来收益应越高，二者应正相关
  - 3 年同时给累计与年化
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

CACHE = _HERE.parent / "cache" / "csi_div_ddm"
OUT = _HERE / "output" / "ddm"
OUT.mkdir(parents=True, exist_ok=True)

IDX_TR = "H00922.CSI"      # 全收益（由 main 按指数覆盖）
IDX_PR = "000922.CSI"      # 价格指数
OUT_TAG = "000922"
IDX_MAP = {
    "000922.CSI": ("000922", "H00922.CSI"),
    "H30269.CSI": ("h30269", "H20269.CSI"),
    "930955.CSI": ("930955", "H20955.CSI"),
}

HORIZONS = [(6, "fwd_6m", "未来 6 个月"), (12, "fwd_12m", "未来 1 年"), (36, "fwd_36m", "未来 3 年")]


def load_index(pro, code: str) -> pd.DataFrame:
    fp = CACHE / f"idx_{code}.parquet"
    if fp.exists():
        return pd.read_parquet(fp)
    d = pro.index_daily(ts_code=code, start_date="20080101",
                        end_date=pd.Timestamp.today().strftime("%Y%m%d"))
    if d is None or d.empty:
        raise RuntimeError(f"未取到 {code}")
    d = d.sort_values("trade_date")[["trade_date", "close"]]
    d["trade_date"] = d["trade_date"].astype(str)
    d.to_parquet(fp, index=False)
    return d


def analyze(v: pd.DataFrame, col: str) -> dict:
    """对一个持有期做 IC + 五分位（Q1 最贵 → Q5 最便宜）。"""
    ic = v["upside_w"].corr(v[col], method="spearman")
    if len(v) < 25:                      # 样本过少不做分组
        return {"ic": ic, "g": None, "n": len(v), "v": v}
    v = v.copy()
    v["q"] = pd.qcut(v["upside_w"], 5, labels=False) + 1
    g = v.groupby("q").agg(
        n=(col, "size"),
        偏离=("upside_w", "mean"),
        均值=(col, "mean"),
        中位=(col, "median"),
        胜率=(col, lambda s: (s > 0).mean()),
        最差=(col, "min"),
        最好=(col, "max"),
    )
    return {"ic": ic, "g": g, "n": len(v), "v": v}


def main(idx: str = "000922.CSI", r_pct: int = 8):
    global IDX_TR, IDX_PR, OUT_TAG
    OUT_TAG, IDX_TR = IDX_MAP[idx]
    IDX_PR = idx
    csv_name = f"csi_div_ddm_monthly_r{r_pct}_gcap3_{OUT_TAG}.csv"
    print(f"📌 指数 {idx}（全收益 {IDX_TR}）")
    pro = ts.pro_api(tushare_cfg.token)

    m = pd.read_csv(OUT / csv_name)
    m["trade_date"] = m["trade_date"].astype(str)
    m = m.sort_values("trade_date").reset_index(drop=True)

    tr = load_index(pro, IDX_TR).rename(columns={"close": "idx_tr"})
    pr = load_index(pro, IDX_PR).rename(columns={"close": "idx_pr"})
    for df in (tr, pr):
        df["ym"] = df["trade_date"].str[:6]
    tr_last = tr.groupby("ym").tail(1)[["ym", "idx_tr"]]
    pr_last = pr.groupby("ym").tail(1)[["ym", "idx_pr"]]

    m["ym"] = m["trade_date"].str[:6]
    m = m.merge(tr_last, on="ym", how="left").merge(pr_last, on="ym", how="left")

    for h, col, _ in HORIZONS:
        m[col] = m["idx_tr"].shift(-h) / m["idx_tr"] - 1
    m["fwd_12m_px"] = m["idx_pr"].shift(-12) / m["idx_pr"] - 1

    SPLIT = "202001"                     # IS/OOS 分界（含 2020-01 起为 OOS）
    res = {}
    seg = {}
    for h, col, label in HORIZONS:
        v = m.dropna(subset=["upside_w", col])
        res[h] = analyze(v, col)
        a = v[v["trade_date"] < SPLIT]
        b = v[v["trade_date"] >= SPLIT]
        seg[h] = {"IS": analyze(a, col) if len(a) else None,
                  "OOS": analyze(b, col) if len(b) else None}
        ic_oos = seg[h]["OOS"]["ic"] if seg[h]["OOS"] else float("nan")
        print(f"{label}: 全样本 {res[h]['n']} 期 IC={res[h]['ic']:+.3f} | "
              f"IS {len(a)} 期 IC={seg[h]['IS']['ic']:+.3f} | "
              f"OOS {len(b)} 期 IC={ic_oos:+.3f}")

    cur = m.iloc[-1]
    cur_up = cur["upside_w"]
    ordered = m["upside_w"].dropna().sort_values()
    pctile = (ordered <= cur_up).mean() * 100

    # ── 报告 ──
    L = []
    A = L.append
    A("# 中证红利 DDM 偏离度 → 未来 6 个月 / 1 年 / 3 年收益\n")
    A(f"> 收益口径：中证红利**全收益**指数（{IDX_TR}），含分红再投 ｜ "
      f"扫描区间 {m['trade_date'].iloc[0]} ~ {m['trade_date'].iloc[-1]}\n")
    A("**逻辑**：偏离度 = 内在价值/价格 − 1，越正越低估。若 DDM 有预测力，"
      "偏离度与未来收益应**正相关**。\n")

    A("## 一、三档持有期横向对比\n")
    A("| 持有期 | 样本期数 | 样本区间 | Spearman IC | Q1(最贵)均值 | Q3 | Q5(最便宜)均值 | Q5−Q1 |")
    A("|---|---:|---|---:|---:|---:|---:|---:|")
    for h, col, label in HORIZONS:
        r = res[h]
        g = r["g"]
        span = f"{r['v']['trade_date'].iloc[0][:6]}~{r['v']['trade_date'].iloc[-1][:6]}"
        q1, q3, q5 = g.loc[1, "均值"], g.loc[3, "均值"], g.loc[5, "均值"]
        A(f"| {label} | {r['n']} | {span} | **{r['ic']:+.3f}** | {q1*100:+.1f}% | "
          f"{q3*100:+.1f}% | {q5*100:+.1f}% | {(q5-q1)*100:+.1f}pp |")
    A("")

    A("## 二、IS / OOS 拆分（分界 2020-01）\n")
    A("| 持有期 | 段 | 期数 | 区间 | Spearman IC | Q1(最贵) | Q3 | Q5(最便宜) | Q5−Q1 |")
    A("|---|---|---:|---|---:|---:|---:|---:|---:|")
    for h, col, label in HORIZONS:
        for k in ["IS", "OOS"]:
            r = seg[h].get(k)
            if r is None or r["n"] == 0:
                continue
            span = f"{r['v']['trade_date'].iloc[0][:6]}~{r['v']['trade_date'].iloc[-1][:6]}"
            if r["g"] is None:
                A(f"| {label} | {k} | {r['n']} | {span} | {r['ic']:+.3f} | — | — | — | — |")
            else:
                g = r["g"]
                A(f"| {label} | {k} | {r['n']} | {span} | **{r['ic']:+.3f}** | "
                  f"{g.loc[1,'均值']*100:+.1f}% | {g.loc[3,'均值']*100:+.1f}% | "
                  f"{g.loc[5,'均值']*100:+.1f}% | {(g.loc[5,'均值']-g.loc[1,'均值'])*100:+.1f}pp |")
    A("")
    A("> **判断标准**：IS 与 OOS 符号相同、量级接近 → 稳健；符号相反 → 区间依赖，不可外推。\n")
    A("> ⚠️ **样本重叠警告**：3 年期 OOS 只有约 4 年（2020-01~2023-10），"
      "而每期收益覆盖 36 个月，实际独立观测仅约 1 个；1 年期 OOS 约 6 年、独立观测约 6 个。"
      "OOS 的 IC 数值必须打折看，符号比大小更重要。\n")

    A("## 三、各持有期五分位明细\n")
    for h, col, label in HORIZONS:
        r = res[h]
        g = r["g"]
        unit = "年化" if h == 36 else ""
        A(f"### {label}\n")
        if h == 36:
            A("> 3 年期同时给累计与年化（几何）。\n")
            A("| 分组 | 期数 | 偏离度均值 | 累计均值 | 累计中位 | 年化中位 | 正收益占比 | 最差 | 最好 |")
            A("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
        else:
            A("| 分组 | 期数 | 偏离度均值 | 均值 | 中位 | 正收益占比 | 最差 | 最好 |")
            A("|---|---:|---:|---:|---:|---:|---:|---:|")
        for q in range(1, 6):
            row = g.loc[q]
            if h == 36:
                ann = (1 + row["中位"]) ** (1 / 3) - 1
                A(f"| Q{q} | {int(row['n'])} | {row['偏离']*100:+.1f}% | "
                  f"**{row['均值']*100:+.1f}%** | {row['中位']*100:+.1f}% | {ann*100:+.1f}% | "
                  f"{row['胜率']*100:.0f}% | {row['最差']*100:+.1f}% | {row['最好']*100:+.1f}% |")
            else:
                A(f"| Q{q} | {int(row['n'])} | {row['偏离']*100:+.1f}% | "
                  f"**{row['均值']*100:+.1f}%** | {row['中位']*100:+.1f}% | "
                  f"{row['胜率']*100:.0f}% | {row['最差']*100:+.1f}% | {row['最好']*100:+.1f}% |")
        seq = g["均值"].values
        peak = int(g["均值"].idxmax())
        mono = all(seq[i] <= seq[i + 1] for i in range(len(seq) - 1))
        A("")
        if mono:
            A("> ✅ 五组单调递增。\n")
        else:
            A(f"> ⚠️ 不单调：最高收益在 Q{peak}（{g.loc[peak,'均值']*100:+.1f}%），"
              f"Q5 为 {g.loc[5,'均值']*100:+.1f}%。\n")

    A("## 四、当前水平\n")
    A(f"| | 数值 |")
    A(f"|---|---:|")
    A(f"| 最新偏离度（{cur['trade_date']}） | **{cur_up*100:+.1f}%** |")
    A(f"| 历史分位 | {pctile:.1f}% |")
    for h, col, label in HORIZONS:
        v = res[h]["v"]
        near = v[(v["upside_w"] >= cur_up - 0.05) & (v["upside_w"] <= cur_up + 0.05)]
        if len(near):
            ann = ((1 + near[col].median()) ** (1 / (h / 12)) - 1) if h >= 12 else np.nan
            extra = f"（年化 {ann*100:+.1f}%）" if h == 36 else ""
            A(f"| 同区间历史 {label} 中位（{len(near)} 期） | {near[col].median()*100:+.1f}%{extra} |")
    A("")

    # ── 滚动 IC（36 个月窗口，1 年期） ──
    ROLL_WIN = 36
    v1 = m.dropna(subset=["upside_w", "fwd_12m"]).sort_values("trade_date").reset_index(drop=True)
    roll = []
    for i in range(ROLL_WIN, len(v1) + 1):
        w = v1.iloc[i - ROLL_WIN:i]
        if w["upside_w"].nunique() < 10:
            continue
        roll.append({"end": w["trade_date"].iloc[-1],
                     "ic": w["upside_w"].corr(w["fwd_12m"], method="spearman")})
    rd = pd.DataFrame(roll)
    rd.to_csv(OUT / f"csi_div_ddm_roll_ic_{OUT_TAG}_r{r_pct}.csv", index=False, encoding="utf-8-sig")

    A("## 五、滚动 IC 监控（36 个月窗口，1 年期收益）\n")
    if len(rd):
        third = max(1, len(rd) // 3)
        early_ic = rd["ic"].iloc[:third].mean()
        mid_ic = rd["ic"].iloc[third:2 * third].mean()
        late_ic = rd["ic"].iloc[-third:].mean()
        A(f"共 {len(rd)} 个滚动窗口（{rd['end'].iloc[0][:6]} ~ {rd['end'].iloc[-1][:6]}）。\n")
        A("| 分段 | 窗口数 | IC 均值 |")
        A("|---|---:|---:|")
        A(f"| 前 1/3 | {third} | {early_ic:+.3f} |")
        A(f"| 中 1/3 | {third} | {mid_ic:+.3f} |")
        A(f"| 后 1/3 | {third} | **{late_ic:+.3f}** |")
        A(f"| 全部 | {len(rd)} | {rd['ic'].mean():+.3f}（std {rd['ic'].std():.3f}） |")
        A("")
        A(f"- 正 IC 窗口占比：**{(rd['ic'] > 0).mean()*100:.0f}%**")
        A(f"- 最近 3 个窗口 IC：{' / '.join(f'{x:+.3f}' for x in rd['ic'].tail(3))}")
        decay = late_ic - early_ic
        if late_ic < 0.1:
            verdict_roll = "⚠️ 最近窗口 IC 已接近 0，信号可能失效"
        elif decay < -0.15:
            verdict_roll = "⚠️ 明显衰减（后 1/3 比前 1/3 低 0.15 以上）"
        elif decay < 0:
            verdict_roll = "🟡 小幅衰减"
        else:
            verdict_roll = "🟢 未衰减"
        A(f"- 衰减判断：**{verdict_roll}**（后 1/3 − 前 1/3 = {decay:+.3f}）")
        A("")
        A("| 窗口末端 | 滚动 IC |")
        A("|---|---:|")
        for r in rd.iloc[::6].itertuples():
            A(f"| {r.end[:6]} | {r.ic:+.3f} |")
        A(f"| {rd['end'].iloc[-1][:6]} | {rd['ic'].iloc[-1]:+.3f} |")
        A("")
        A("> 每个滚动窗口内仍是 12 个月滚动收益，36 个月窗口约含 3 个独立观测，"
          "所以 IC 本身波动很大；看**趋势方向**，不要看单个窗口的数值。\n")
    else:
        A("样本不足，未计算。\n")

    A("## 六、结论与局限\n")
    A("1. **持有期越长，IC 越高但样本越少**：3 年 IC 用的是更少、更早的样本"
      "（不含 2024-2026 行情），且滚动重叠使有效独立样本进一步缩水。")
    A("2. **单调性比 IC 更重要**：IC 只说明秩相关方向，若五分位不单调，"
      "说明指标只在某一端（通常是「极贵」端）有效，不能用于选「最便宜」。")
    A("3. **3 年收益受单轮牛熊主导**：36 个月足以覆盖一轮完整周期，"
      "个别起点（如 2014 年中、2018 年底）的后续 3 年会主导整组均值。")
    A("4. DDM 绝对值对 r、g、DPS 三重敏感，本检验只回答「相对高低是否与后续收益同向」。")
    A("")

    path = OUT / f"csi_div_ddm_fwd_report_{OUT_TAG}_r{r_pct}.md"
    path.write_text("\n".join(L), encoding="utf-8")

    cols = ["trade_date", "upside_w", "upside_ew", "dv_w", "pe_w", "g_w",
            "idx_tr", "fwd_6m", "fwd_12m", "fwd_36m", "fwd_12m_px"]
    m[cols].dropna(subset=["upside_w"]).to_csv(
        OUT / f"csi_div_ddm_fwd_{OUT_TAG}_r{r_pct}.csv", index=False, encoding="utf-8-sig")

    print(f"\n💾 报告 → {path}")
    print(f"💾 明细 → {OUT / 'csi_div_ddm_fwd.csv'}")
    for h, col, label in HORIZONS:
        r = res[h]
        g = r["g"]
        print(f"{label:10s} IC {r['ic']:+.3f} | Q1 {g.loc[1,'均值']*100:+.1f}%  "
              f"Q3 {g.loc[3,'均值']*100:+.1f}%  Q5 {g.loc[5,'均值']*100:+.1f}%  "
              f"价差 {(g.loc[5,'均值']-g.loc[1,'均值'])*100:+.1f}pp")


if __name__ == "__main__":
    _i = sys.argv[1] if len(sys.argv) > 1 else "000922.CSI"
    _r = int(float(sys.argv[2])) if len(sys.argv) > 2 else 8
    main(_i, _r)
