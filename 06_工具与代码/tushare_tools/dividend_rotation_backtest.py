#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
红利轮动回测：PIT 3 年分位剔除 Q1 + X10 常驻
=============================================
规则：
  每月末，对中证红利/红利低波/红利低波100 计算 PIT 3 年分位
  - 分位 > 20%（不在最贵 Q1）→ 纳入
  - 分位 ≤ 20%（Q1）→ 剔除
  无论筛选结果如何，Hs300-X10 始终持有
  等权持有，每月末再平衡

口径：
  - 防前视：t 月末用截至 t 的信息定权重，持有 t+1 月
  - 低波100 的 PIT 需 36 期历史，2020-05 前无法判断 → 不纳入
  - 收益：各指数全收益 + X10 纸面净值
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
START = "201611"          # 回测起点（X10 建仓后一年，保证有 PIT 样本）

IDX = {"中证红利": "H00922.CSI", "红利低波": "H20269.CSI", "红利低波100": "H20955.CSI"}
TAGS = {"中证红利": "000922", "红利低波": "h30269", "红利低波100": "930955"}


def pit_rank(a, win=WIN):
    a = np.asarray(a, float)
    out = np.full(len(a), np.nan)
    for i in range(win, len(a)):
        out[i] = (a[i - win:i] <= a[i]).mean() * 100
    return out


def load_index_monthly(pro, code: str) -> pd.Series:
    fp = CACHE / f"mret_{code}.parquet"
    if fp.exists():
        d = pd.read_parquet(fp)
    else:
        d = pro.index_daily(ts_code=code, start_date="20100101",
                            end_date=pd.Timestamp.today().strftime("%Y%m%d"))
        d = d.sort_values("trade_date")[["trade_date", "close"]]
        d["trade_date"] = d["trade_date"].astype(str)
        d.to_parquet(fp, index=False)
    d["ym"] = d["trade_date"].str[:6]
    me = d.groupby("ym").tail(1).set_index("ym")["close"].sort_index()
    return me.pct_change()


def main():
    pro = ts.pro_api(tushare_cfg.token)

    # ── 各标的月度收益 ──
    rets = {}
    for name, code in IDX.items():
        rets[name] = load_index_monthly(pro, code)

    nav = pd.read_csv("/Users/luzilong/Work/a-quant/output/paper/hs300_x10/ledger/nav.csv",
                      parse_dates=["date"])
    nav["ym"] = nav["date"].dt.strftime("%Y%m")
    nav_m = nav.groupby("ym").tail(1).set_index("ym")["nav"].sort_index()
    rets["Hs300-X10"] = nav_m.pct_change()

    # ── PIT 分位（用偏离度月末序列）──
    pit = {}
    for name, tag in TAGS.items():
        m = pd.read_csv(OUT / f"csi_div_ddm_monthly_r8_gcap3_{tag}.csv", dtype={"trade_date": str})
        m = m.sort_values("trade_date")
        s = pd.Series(pit_rank(m["upside_w"].values, WIN), index=m["trade_date"].str[:6])
        pit[name] = s

    # ── 回测 ──
    months = sorted(set(nav_m.index) & set(rets["中证红利"].index))
    months = [x for x in months if x >= START]
    print(f"回测 {months[0]} ~ {months[-1]}，{len(months)} 个月")

    rows = []
    for i in range(len(months) - 1):
        t, nxt = months[i], months[i + 1]
        hold, excluded = ["Hs300-X10"], []
        for name in TAGS:
            p = pit[name].get(t, np.nan)
            if not np.isfinite(p):
                excluded.append(f"{name}(无样本)")
                continue
            if p > 20:
                hold.append(name)
            else:
                excluded.append(f"{name}(Q1:{p:.0f}%)")
        w = 1.0 / len(hold)
        r = 0.0
        for n in hold:
            v = rets[n].get(nxt, np.nan)
            if np.isfinite(v):
                r += w * v
        rows.append(dict(ym=nxt, n=len(hold), hold="+".join(hold), ret=r,
                         excl=";".join(excluded)))

    df = pd.DataFrame(rows).set_index("ym")
    df["nav"] = (1 + df["ret"]).cumprod()

    # ── 基准 ──
    def stat(s: pd.Series, name: str):
        n = len(s)
        total = (1 + s).prod() - 1
        ann = (1 + total) ** (12 / n) - 1
        vol = s.std() * np.sqrt(12)
        nav_ = (1 + s).cumprod()
        dd = (nav_ / nav_.cummax() - 1).min()
        return dict(name=name, ann=ann, vol=vol, sharpe=ann / vol if vol else np.nan,
                    mdd=dd, total=total)

    base_rows = [stat(df["ret"], "轮动组合")]
    eq4 = sum(rets[k] for k in rets) / 4
    eq4 = eq4.reindex(df.index).dropna()
    base_rows.append(stat(eq4, "等权四只（不筛选）"))
    for k in rets:
        s = rets[k].reindex(df.index).dropna()
        base_rows.append(stat(s, k))
    hs300 = load_index_monthly(pro, "H00300.CSI").reindex(df.index).dropna()
    base_rows.append(stat(hs300, "沪深300全收益"))

    B = pd.DataFrame(base_rows).set_index("name")

    # ── 输出 ──
    L = []
    A = L.append
    A("# 红利轮动回测：PIT 剔除 Q1 + X10 常驻\n")
    A(f"> 区间 **{df.index[0]} ~ {df.index[-1]}**（{len(df)} 个月）｜ 每月末再平衡 ｜ 等权\n")
    A("**规则**：每月末对三只红利指数算 PIT 3 年分位；分位 > 20%（不在最贵 Q1）则纳入，"
      "等于或低于 20% 剔除；Hs300-X10 始终持有；剩余标的等权。\n")

    A("## 一、绩效对比\n")
    A("| 组合 | 年化 | 波动 | Sharpe | 最大回撤 | 累计 |")
    A("|---|---:|---:|---:|---:|---:|")
    for n, r in B.iterrows():
        A(f"| {n} | **{r['ann']*100:.2f}%** | {r['vol']*100:.2f}% | "
          f"{r['sharpe']:.3f} | {r['mdd']*100:.2f}% | {r['total']*100:+.1f}% |")
    A("")

    A("## 二、持仓分布\n")
    vc = df["n"].value_counts().sort_index()
    A("| 持仓数 | 月数 | 占比 |")
    A("|---|---:|---:|")
    for k, v in vc.items():
        A(f"| {int(k)} | {int(v)} | {v/len(df)*100:.0f}% |")
    A("")
    A("**被剔除次数**：\n")
    from collections import Counter
    cnt = Counter()
    for x in df["excl"]:
        for item in str(x).split(";"):
            if item:
                cnt[item.split("(")[0]] += 1
    A("| 标的 | 被剔除月数 |")
    A("|---|---:|")
    for k, v in cnt.most_common():
        A(f"| {k} | {v} |")
    A("")

    A("## 三、逐年收益\n")
    yr = df["ret"].groupby(df.index.str[:4]).apply(lambda s: (1 + s).prod() - 1)
    eq_y = eq4.groupby(eq4.index.str[:4]).apply(lambda s: (1 + s).prod() - 1)
    A("| 年份 | 轮动组合 | 等权四只 | 差额 |")
    A("|---|---:|---:|---:|")
    for y in yr.index:
        e = eq_y.get(y, np.nan)
        A(f"| {y} | **{yr[y]*100:+.2f}%** | {e*100:+.2f}% | {(yr[y]-e)*100:+.2f}pp |")
    A("")

    A("## 四、口径与局限\n")
    A("- 防前视：t 月末用截至 t 的信息定权重，持有 t+1 月；PIT 分位只用其前 36 期")
    A("- 低波100 的 PIT 需 36 期历史，**2020-05 前无法判断 → 不纳入**（不是视为合格）")
    A("- X10 收益为纸面账本（含 16bp 成本、冲击 20bp）；指数为全收益（不含交易成本）")
    A("- 月度再平衡的摩擦未单独计入（指数部分按 0 成本处理，实际会略低）")
    A("- 样本仅 10 年，且 2023-2025 红利单边占优，结论受区间影响")
    A("")

    path = OUT / "backtest_rotation_q1.md"
    path.write_text("\n".join(L), encoding="utf-8")
    df.to_csv(OUT / "backtest_rotation_q1.csv", encoding="utf-8-sig")

    print("\n" + "=" * 66)
    print(f"{'组合':<20} {'年化':>8} {'波动':>8} {'Sharpe':>8} {'MDD':>9}")
    for n, r in B.iterrows():
        print(f"{n:<20} {r['ann']*100:>7.2f}% {r['vol']*100:>7.2f}% "
              f"{r['sharpe']:>8.3f} {r['mdd']*100:>8.2f}%")
    print("=" * 66)
    print(f"持仓数分布: {vc.to_dict()}")
    print(f"💾 {path}")


if __name__ == "__main__":
    main()
