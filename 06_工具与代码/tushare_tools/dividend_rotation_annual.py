#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
红利轮动 · 年度版（每年 4 月底评估，持仓一年）
==============================================
为什么是 4 月底：A 股年报披露截止 4/30，此时用**最新已披露年报**算 DDM，
比 12 月调样再用上年年报更及时，也避免"年报未出就用"的前视。

规则：
  每年 4 月末，对三只红利指数算 PIT 3 年分位
  - 分位 > 20%（不在 Q1 最贵档）→ 纳入
  - ≤ 20% → 剔除
  Hs300-X10 始终持有；等权；持有到次年 4 月末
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

OUT = _HERE / "output" / "ddm"
CACHE = _HERE.parent / "cache" / "csi_div_ddm"
WIN = 36
Y0, Y1 = 2017, 2026

IDX = {"中证红利": "H00922.CSI", "红利低波": "H20269.CSI", "红利低波100": "H20955.CSI"}
TAG = {"中证红利": "000922", "红利低波": "h30269", "红利低波100": "930955"}


def pit_rank(a, win=WIN):
    a = np.asarray(a, float)
    out = np.full(len(a), np.nan)
    for i in range(win, len(a)):
        out[i] = (a[i - win:i] <= a[i]).mean() * 100
    return out


def month_end_close(pro, code):
    fp = CACHE / f"mret_{code}.parquet"
    d = pd.read_parquet(fp) if fp.exists() else None
    if d is None:
        d = pro.index_daily(ts_code=code, start_date="20100101",
                            end_date=pd.Timestamp.today().strftime("%Y%m%d"))
        d = d.sort_values("trade_date")[["trade_date", "close"]]
        d["trade_date"] = d["trade_date"].astype(str)
        d.to_parquet(fp, index=False)
    d["ym"] = d["trade_date"].str[:6]
    return d.groupby("ym").tail(1).set_index("ym")["close"].sort_index()


def main():
    pro = ts.pro_api(tushare_cfg.token)

    px = {n: month_end_close(pro, c) for n, c in IDX.items()}
    nav = pd.read_csv("/Users/luzilong/Work/a-quant/output/paper/hs300_x10/ledger/nav.csv",
                      parse_dates=["date"])
    nav["ym"] = nav["date"].dt.strftime("%Y%m")
    px["Hs300-X10"] = nav.groupby("ym").tail(1).set_index("ym")["nav"].sort_index()

    pits = {}
    for n, t in TAG.items():
        m = pd.read_csv(OUT / f"csi_div_ddm_monthly_r8_gcap3_{t}.csv", dtype={"trade_date": str})
        m = m.sort_values("trade_date")
        pits[n] = pd.Series(pit_rank(m["upside_w"].values), index=m["trade_date"].str[:6])

    aprils = [f"{y}04" for y in range(Y0, Y1 + 1)]
    rows = []
    for i in range(len(aprils) - 1):
        t, t2 = aprils[i], aprils[i + 1]
        hold, notes = ["Hs300-X10"], []
        for n in IDX:
            p = pits[n].get(t, np.nan)
            if not np.isfinite(p):
                notes.append(f"{n}(无样本)")
            elif p > 20:
                hold.append(n)
            else:
                notes.append(f"{n}(Q1 {p:.0f}%)")
        w = 1 / len(hold)
        r = 0.0
        for n in hold:
            a, b = px[n].get(t, np.nan), px[n].get(t2, np.nan)
            if np.isfinite(a) and np.isfinite(b):
                r += w * (b / a - 1)
        # 对照
        eq4 = 0.0
        for n in ["中证红利", "红利低波", "红利低波100", "Hs300-X10"]:
            a, b = px[n].get(t, np.nan), px[n].get(t2, np.nan)
            if np.isfinite(a) and np.isfinite(b):
                eq4 += 0.25 * (b / a - 1)
        x10r = px["Hs300-X10"][t2] / px["Hs300-X10"][t] - 1 if t in px["Hs300-X10"].index and \
            t2 in px["Hs300-X10"].index else np.nan
        rows.append(dict(period=f"{t}~{t2}", n=len(hold), hold="+".join(hold),
                         ret=r, eq4=eq4, x10=x10r, notes=";".join(notes)))

    df = pd.DataFrame(rows).set_index("period")

    L = []
    A = L.append
    A("# 红利轮动 · 每年 4 月底评估、持仓一年\n")
    A(f"> 评估日 {aprils[0]} ~ {aprils[-1]}，共 {len(df)} 个年度周期 ｜ 等权 ｜ 年报到 4/30 出全后才评估\n")
    A("**规则**：每年 4 月末对三只红利指数算 PIT 3 年分位；分位 > 20% 纳入，≤ 20%（Q1）剔除；"
      "Hs300-X10 始终持有；剩余等权，持有到次年 4 月末。\n")

    A("## 一、逐年结果\n")
    A("| 周期 | 持仓数 | 持仓 | 组合收益 | 等权四只 | 纯 X10 | 组合−等权 |")
    A("|---|---:|---|---:|---:|---:|---:|")
    for k, r in df.iterrows():
        A(f"| {k} | {int(r['n'])} | {r['hold']} | **{r['ret']*100:+.2f}%** | "
          f"{r['eq4']*100:+.2f}% | {r['x10']*100:+.2f}% | {(r['ret']-r['eq4'])*100:+.2f}pp |")
    A("")

    def stat(s, name):
        s = s.dropna()
        n = len(s)
        total = (1 + s).prod() - 1
        ann = (1 + total) ** (1 / n) - 1
        vol = s.std()
        nv = (1 + s).cumprod()
        dd = (nv / nv.cummax() - 1).min()
        return dict(name=name, ann=ann, vol=vol, sharpe=ann / vol if vol else np.nan,
                    mdd=dd, total=total, win=(s > 0).mean())

    B = [stat(df["ret"], "轮动组合（4月评估）"),
         stat(df["eq4"], "等权四只"),
         stat(df["x10"], "纯 X10")]
    for n in IDX:
        s = pd.Series([px[n][b] / px[n][a] - 1 for a, b in zip(aprils[:-1], aprils[1:])
                       if a in px[n].index and b in px[n].index], index=df.index[:len(aprils) - 1])
        B.append(stat(s, n))

    A("## 二、汇总（年度收益序列）\n")
    A("| 组合 | 年化 | 波动 | Sharpe | 最大回撤 | 累计 | 正收益年数 |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for r in B:
        A(f"| {r['name']} | **{r['ann']*100:.2f}%** | {r['vol']*100:.2f}% | {r['sharpe']:.3f} | "
          f"{r['mdd']*100:.2f}% | {r['total']*100:+.1f}% | {r['win']*100:.0f}% |")
    A("")

    A("## 三、被剔除记录\n")
    A("| 周期 | 剔除 |")
    A("|---|---|")
    for k, r in df.iterrows():
        if r["notes"]:
            A(f"| {k} | {r['notes']} |")
    A("")

    A("## 四、口径与局限\n")
    A("- **为什么 4 月底**：A 股年报披露截止 4/30，此时才能用最新年报算 ROE/DPS，"
      "避免「年报未出就用上年数据」的前视")
    A("- 低波100 的 PIT 需 36 期历史，**2020-05 前无值 → 不纳入**（不是视为合格）")
    A("- X10 收益为纸面账本（含 16bp 成本、冲击 20bp）；指数为全收益，未计交易成本")
    A("- **样本仅 9 个年度周期**，统计意义有限，只能看方向")
    A("- 年度调仓的换手低于月度，但反应更慢（估值恶化要等 4 个月才处理）")
    A("")

    path = OUT / "backtest_rotation_annual.md"
    path.write_text("\n".join(L), encoding="utf-8")
    df.to_csv(OUT / "backtest_rotation_annual.csv", encoding="utf-8-sig")

    print("\n" + "=" * 74)
    print(f"{'组合':<22} {'年化':>8} {'波动':>8} {'Sharpe':>8} {'MDD':>9} {'累计':>9}")
    for r in B:
        print(f"{r['name']:<22} {r['ann']*100:>7.2f}% {r['vol']*100:>7.2f}% "
              f"{r['sharpe']:>8.3f} {r['mdd']*100:>8.2f}% {r['total']*100:>8.1f}%")
    print("=" * 74)
    print(df[["n", "ret", "eq4", "x10"]].to_string())
    print(f"💾 {path}")


if __name__ == "__main__":
    main()
