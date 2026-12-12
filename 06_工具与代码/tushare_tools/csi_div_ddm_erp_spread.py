#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
中证红利股息率 − 10Y 国债收益率 利差序列
=========================================
数据源：
  股息率  —— csi_div_ddm_monthly_*.csv 的 dv_w（成分股 dv_ttm 加权）
  10Y国债 —— akshare bond_zh_us_rate（中债国债收益率曲线），带本地缓存

输出：
  - 月度利差序列（含当前分位）
  - 利差五分位 → 未来 1 年收益（检验预测力）
  - Markdown 报告 + CSV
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
OUT.mkdir(parents=True, exist_ok=True)

BOND_COL = "中国国债收益率10年"


def load_y10() -> pd.DataFrame:
    fp = CACHE / "cn_10y.parquet"
    if fp.exists():
        return pd.read_parquet(fp)
    import akshare as ak
    df = ak.bond_zh_us_rate(start_date="20080101")
    df = df[["日期", BOND_COL]].dropna().rename(columns={"日期": "date", BOND_COL: "y10"})
    df["date"] = pd.to_datetime(df["date"])
    df["ym"] = df["date"].dt.strftime("%Y%m")
    df.to_parquet(fp, index=False)
    return df


def main(csv_name: str = "csi_div_ddm_monthly_r8_gcap3.csv"):
    m = pd.read_csv(OUT / csv_name, dtype={"trade_date": str}).sort_values("trade_date")
    m["ym"] = m["trade_date"].str[:6]

    b = load_y10()
    bm = b.groupby("ym").tail(1)[["ym", "y10"]]
    m = m.merge(bm, on="ym", how="left")

    m["spread"] = m["dv_w"] - m["y10"]

    # 未来收益（复用 fwd.csv）
    f = pd.read_csv(OUT / "csi_div_ddm_fwd.csv", dtype={"trade_date": str})
    f = f[["trade_date", "fwd_6m", "fwd_12m", "fwd_36m"]]
    m = m.merge(f, on="trade_date", how="left")

    v = m.dropna(subset=["spread"]).copy()
    cur = v.iloc[-1]
    pct = (v["spread"] <= cur["spread"]).mean() * 100

    # 利差分位 → 未来收益
    r = v.dropna(subset=["fwd_12m"]).copy()
    ic = r["spread"].corr(r["fwd_12m"], method="spearman")
    r["q"] = pd.qcut(r["spread"], 5, labels=False) + 1
    g = r.groupby("q").agg(n=("fwd_12m", "size"), sp=("spread", "mean"),
                           mean=("fwd_12m", "mean"), med=("fwd_12m", "median"),
                           win=("fwd_12m", lambda s: (s > 0).mean()),
                           mn=("fwd_12m", "min"), mx=("fwd_12m", "max"))

    L = []
    A = L.append
    A("# 中证红利股息率 − 10Y 国债收益率 利差\n")
    A(f"> 数据截止 **{cur['trade_date']}** ｜ 股息率取成分股 dv_ttm 加权 ｜ "
      f"10Y 国债 {cur['y10']:.2f}%（中债）\n")

    A("## 一、当前水平\n")
    A("| 指标 | 数值 |")
    A("|---|---:|")
    A(f"| 加权股息率 | **{cur['dv_w']:.2f}%** |")
    A(f"| 10Y 国债收益率 | **{cur['y10']:.2f}%** |")
    A(f"| 利差 | **{cur['spread']:.2f}pp** |")
    A(f"| 历史分位 | {pct:.1f}% |")
    A(f"| 历史均值 | {v['spread'].mean():.2f}pp |")
    A(f"| 历史中位 | {v['spread'].median():.2f}pp |")
    A(f"| 历史区间 | {v['spread'].min():.2f} ~ {v['spread'].max():.2f}pp |")
    A("")
    A("> 利差 = 股息率 − 无风险利率，衡量**持有红利资产相对国债的现金回报补偿**。"
      "利差越高，红利资产相对债券越有吸引力。\n")

    A("## 二、近 24 期序列\n")
    A("| 月末 | 股息率 | 10Y国债 | 利差 | 分位 | 未来1年 |")
    A("|---|---:|---:|---:|---:|---:|")
    for x in v.tail(24).itertuples():
        p = (v["spread"] <= x.spread).mean() * 100
        f12 = f"{x.fwd_12m*100:+.1f}%" if pd.notna(x.fwd_12m) else "—"
        A(f"| {x.trade_date[:6]} | {x.dv_w:.2f}% | {x.y10:.2f}% | **{x.spread:+.2f}pp** | "
          f"{p:.0f}% | {f12} |")
    A("")

    A("## 三、2026 年逐月\n")
    y = v[v["trade_date"].str[:4] == "2026"]
    A("| 月末 | 股息率 | 10Y国债 | 利差 |")
    A("|---|---:|---:|---:|")
    for x in y.itertuples():
        A(f"| {x.trade_date[:6]} | {x.dv_w:.2f}% | {x.y10:.2f}% | **{x.spread:+.2f}pp** |")
    A("")
    if len(y) > 1:
        A(f"年内利差变化：{y['spread'].iloc[0]:+.2f}pp → {y['spread'].iloc[-1]:+.2f}pp "
          f"（{y['spread'].iloc[-1]-y['spread'].iloc[0]:+.2f}pp）"
          f"；其中股息率 {y['dv_w'].iloc[-1]-y['dv_w'].iloc[0]:+.2f}pp、"
          f"国债 {y['y10'].iloc[-1]-y['y10'].iloc[0]:+.2f}pp。\n")

    A("## 四、利差 → 未来 1 年收益（检验）\n")
    A(f"样本 {len(r)} 期，Spearman IC = **{ic:+.3f}**\n")
    A("| 分组 | 期数 | 利差均值 | 未来1年均值 | 中位 | 正收益占比 | 最差 | 最好 |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|")
    for q, row in g.iterrows():
        A(f"| Q{int(q)} | {int(row['n'])} | {row['sp']:+.2f}pp | **{row['mean']*100:+.1f}%** | "
          f"{row['med']*100:+.1f}% | {row['win']*100:.0f}% | {row['mn']*100:+.1f}% | {row['mx']*100:+.1f}% |")
    A("")
    seq = g["mean"].values
    mono = all(seq[i] <= seq[i + 1] for i in range(len(seq) - 1))
    A(f"> {'✅ 五组单调递增：利差越高，未来收益越好。' if mono else '⚠️ 五组不单调，利差的排序能力有限。'}")
    A(f"> Q5−Q1 = {(g.loc[5,'mean']-g.loc[1,'mean'])*100:+.1f}pp/年\n")

    A("## 五、局限\n")
    A("1. 股息率用 dv_ttm（Tushare 近 12 个月口径），受年度/中期分红除权时点影响，"
      "个别月份会跳变（如 6-7 月成分调整与除权高峰）。")
    A("2. 10Y 国债取月末最后一个交易日，与股息率同日对齐。")
    A("3. 利差是**相对**指标：利差高可能是股息率高（好），也可能是国债低（利率环境），"
      "两者含义不同，需结合绝对股息率一起看。")
    A("")

    path = OUT / "csi_div_ddm_spread_report.md"
    path.write_text("\n".join(L), encoding="utf-8")
    v[["trade_date", "dv_w", "y10", "spread", "fwd_6m", "fwd_12m", "fwd_36m"]].to_csv(
        OUT / "csi_div_ddm_spread.csv", index=False, encoding="utf-8-sig")

    print(f"💾 报告 → {path}")
    print(f"💾 明细 → {OUT / 'csi_div_ddm_spread.csv'}")
    print(f"\n当前：股息率 {cur['dv_w']:.2f}% − 国债 {cur['y10']:.2f}% = "
          f"**{cur['spread']:.2f}pp**（历史分位 {pct:.0f}%）")
    print(f"历史：均值 {v['spread'].mean():.2f}pp / 中位 {v['spread'].median():.2f}pp / "
          f"区间 {v['spread'].min():.2f}~{v['spread'].max():.2f}pp")
    print(f"IC vs 未来1年 = {ic:+.3f}；Q5−Q1 = "
          f"{(g.loc[5,'mean']-g.loc[1,'mean'])*100:+.1f}pp")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "csi_div_ddm_monthly_r8_gcap3.csv")
