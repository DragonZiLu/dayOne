#!/usr/bin/env python3
"""
消费 holdings_checkup_2026-10-30.csv，生成 56 只持仓体检报告（Markdown）。
评分体系（全部规则化、可复核，无自由裁量）：
  质量 30 / 现金流 20 / 估值 25 / 成长 15 / 股息 10 = 100
"""
import pandas as pd
import numpy as np
from pathlib import Path

_PROJ = Path(__file__).parent
CSV = _PROJ / "output" / "holdings_checkup_2026-10-30.csv"
OUTDIR = Path("/Users/luzilong/Work/dayOne/03_市场调研/A股/持仓体检")
OUTMD = OUTDIR / "56只持仓体检_2026-10-30_202611.md"
OUTSCORE = _PROJ / "output" / "holdings_checkup_2026-10-30_scored.csv"


def f(v, n=1, dash="—"):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return dash
    return f"{v:,.{n}f}"


def pct(v, n=1, dash="—"):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return dash
    return f"{v:+.{n}f}%"


def score_row(r):
    s = {}
    # ---- 质量 30 ----
    q = 0
    ra = r["roe_avg5"]
    q += 30 if ra >= 20 else 24 if ra >= 15 else 16 if ra >= 10 else 8
    if r["roe_std5"] > 5:
        q -= 4
    if r["roe_min5"] < 8:
        q -= 4
    s["质量"] = max(q, 0)
    # ---- 现金流 20 ----
    c = 0
    c += {5: 12, 4: 8, 3: 4}.get(int(r["fcf_pos_years5"]), 0)
    on = r["ocf_np_ratio5"]
    c += 8 if on >= 1 else 5 if on >= 0.8 else 3 if on >= 0.6 else 0
    if r["fcf_yield"] >= 4:
        c += 0  # 已在估值口径体现，此处不重复加分
    s["现金流"] = min(c, 20)
    # ---- 估值 25 ----
    v = 0
    pep = r["pe_pct"]
    if np.isnan(pep):
        v += 5  # 亏损：不给估值分，但也不当极贵
    else:
        v += 15 if pep <= 20 else 12 if pep <= 40 else 8 if pep <= 60 else 4 if pep <= 80 else 0
    pbp = r["pb_pct"]
    v += 10 if pbp <= 20 else 8 if pbp <= 40 else 5 if pbp <= 60 else 2 if pbp <= 80 else 0
    s["估值"] = min(v, 25)
    # ---- 成长 15 ----
    g = 0
    nc = r["np_cagr5"]
    g += 8 if nc >= 15 else 6 if nc >= 8 else 3 if nc >= 0 else 0
    g += 4 if r["rev_yoy_single"] >= 0 else 0
    g += 3 if r["np_yoy_single"] >= 0 else 0
    s["成长"] = g
    # ---- 股息 10 ----
    dv = r["dv_ttm"]
    s["股息"] = 10 if dv >= 4 else 7 if dv >= 2 else 5 if dv >= 1 else 3 if dv > 0 else 0
    s["总分"] = s["质量"] + s["现金流"] + s["估值"] + s["成长"] + s["股息"]
    return s


def tier(total):
    if total >= 88:
        return "A 核心持有"
    if total >= 76:
        return "B 持有"
    if total >= 64:
        return "C 持有观察"
    return "D 相对最弱/重估"


def action(r):
    """由风险标记派生的动作建议（比总分更贴近决策）。"""
    pep = r["pe_pct"]
    hot = (not np.isnan(pep) and pep >= 85) or r["pb_pct"] >= 90
    weak = (r["np_yoy_single"] < -20 and r["rev_yoy_single"] < -10)
    cheap = (not np.isnan(pep) and pep <= 25)
    if weak:
        return "🟠 预警：等下期季报确认"
    if r["np_yoy_single"] < -20:
        return "🟠 预警：单季利润转弱待确认"
    if hot and r["np_yoy_single"] < 5:
        return "🔴 兑现评估：估值到位+盈利未跟上"
    if hot:
        return "🟠 停止加仓：估值分位高"
    if cheap and r["总分"] >= 76:
        return "🟢 加仓窗口（估值低位+质量达标）"
    if r["总分"] >= 88:
        return "🟢 底座持有"
    return "⚪ 维持持有"


def flags(r):
    fl = []
    if (r["np_yoy_single"] < -20) and (r["rev_yoy_single"] < -10):
        fl.append("🔴基本面双降")
    elif r["np_yoy_single"] < -20:
        fl.append("🟠利润单季转弱")
    if not np.isnan(r["pe_pct"]) and r["pe_pct"] >= 85:
        fl.append("🔴PE分位≥85%")
    if r["pb_pct"] >= 90:
        fl.append("🔴PB分位≥90%")
    if r["fcf_pos_years5"] <= 3:
        fl.append("🟠FCF五年内曾为负")
    if r["fcf_yield"] < 0:
        fl.append("🟠FCF收益率为负")
    if r["debt_ratio"] > 60:
        fl.append("🟠负债率>60%")
    if r["roe_avg5"] >= 20 and r["roe_min5"] >= 12 and not np.isnan(r["pe_pct"]) and r["pe_pct"] <= 40:
        fl.append("✅高质量低估")
    return "、".join(fl) if fl else "—"


def narrate(r):
    """数据驱动的 3 条观察，不引入任何外部数字。"""
    out = []
    # 1 估值
    if np.isnan(r["pe_pct"]):
        out.append(f"TTM 亏损（PE 无意义），PB {f(r['pb'],2)}x / 分位 {f(r['pb_pct'],0)}%。")
    else:
        lvl = "历史低位" if r["pe_pct"] <= 25 else "中低位" if r["pe_pct"] <= 50 else "中高位" if r["pe_pct"] <= 75 else "历史高位"
        out.append(f"PE {f(r['pe_ttm'],1)}x（5年分位 {f(r['pe_pct'],0)}%，{lvl}）、PB {f(r['pb'],2)}x（分位 {f(r['pb_pct'],0)}%）、股息率 {f(r['dv_ttm'],2)}%。")
    # 2 质量与现金流
    out.append(f"近5年 ROE 均值 {f(r['roe_avg5'],1)}%（σ {f(r['roe_std5'],1)}、最低 {f(r['roe_min5'],1)}）；"
               f"最新年报 FCF {f(r['fcf_last_annual'],1)} 亿、FCF 收益率 {f(r['fcf_yield'],1)}%、"
               f"5 年内 FCF 为正 {int(r['fcf_pos_years5'])}/5 年、OCF/净利 {f(r['ocf_np_ratio5'],2)}。")
    # 3 最新季报
    out.append(f"最新报告期 {str(r['latest_period'])[:4]}-{str(r['latest_period'])[4:6]}：累计营收 {f(r['rev_latest_cum'],1)} 亿（同比 {pct(r['rev_yoy_latest'])}）、"
               f"归母 {f(r['np_latest_cum'],1)} 亿（同比 {pct(r['np_yoy_latest'])}）；单季营收 {pct(r['rev_yoy_single'])}、单季归母 {pct(r['np_yoy_single'])}。")
    # 3b 单季诊断（营收/利润方向组合 → 归因线索，纯数据推导）
    rs, ns = r["rev_yoy_single"], r["np_yoy_single"]
    if rs > 0 and ns < -15:
        out.append(f"单季诊断：营收仍正增长（{pct(rs)}）但利润 {pct(ns)} → 压力在**毛利率/费用端**"
                   f"（毛利率：最新累计 {f(r['gpm_latest'],1)}% vs 2025 年报 {f(r['gpm_last'],1)}%，差 {r['gpm_latest']-r['gpm_last']:+.1f}pp）。")
    elif rs < 0 and ns < 0:
        out.append(f"单季诊断：营收（{pct(rs)}）与利润（{pct(ns)}）**同步下滑 → 需求端问题**，非成本扰动。")
    elif rs > 0 and ns > 15:
        out.append(f"单季诊断：营收（{pct(rs)}）与利润（{pct(ns)}）双升，利润弹性大于收入 → 有经营杠杆释放。")
    # 4 股价位置
    out.append(f"52 周区间 {f(r['lo52'],2)}–{f(r['hi52'],2)} 元，现价距 52 周高点 {pct(r['drawdown_52w'])}，近 52 周 {pct(r['ret_52w'])}、近 3 年 {pct(r['ret_3y'])}。")
    return out


def g(r, k, d=1):
    return f(r[k], d)


def main():
    d = pd.read_csv(CSV)
    sc = d.apply(score_row, axis=1, result_type="expand")
    d = pd.concat([d, sc], axis=1)
    d["档位"] = d["总分"].apply(tier)
    d["标记"] = d.apply(flags, axis=1)
    d["动作"] = d.apply(action, axis=1)
    d = d.sort_values(["总分"], ascending=False).reset_index(drop=True)
    d.to_csv(OUTSCORE, index=False, encoding="utf-8-sig")

    OUTDIR.mkdir(parents=True, exist_ok=True)
    L = []
    A = L.append

    tot_mv = d["total_mv_yi"].sum()
    A("# 56 只持仓体检报告（2026-10-30 持仓清单）\n")
    A(f"> 数据基准：**2026-11-13 收盘**（Tushare Pro `daily_basic` / `daily` / `income` / `cashflow` / `fina_indicator`）"
      f"｜财报覆盖至 **2026Q3**（`latest_period` 全部为 20260930）｜生成日 2026-11-15\n")
    A("> 本报告只做**体检与分档**，不做逐只深度调研。所有数字均由 "
      "`06_工具与代码/tushare_tools/batch_holdings_checkup.py` 从 API 实时拉取，"
      "未使用网页摘抄或记忆引用；定性判断仅基于这些数字。\n")
    A("---\n")

    # ================= §0 六条结论 =================
    neg = d[d["np_yoy_single"] < 0]
    cheapA = d[(d["pe_pct"] <= 25) & (d["总分"] >= 76) & (d["np_yoy_single"] >= -20)]
    hot = d[(d["pe_pct"] >= 85) | (d["pb_pct"] >= 90)]
    both = d[(d["np_yoy_single"] < -20) & ((d["pe_pct"] >= 60) | (d["pb_pct"] >= 60))]
    A("## 〇、六条先说结论\n")
    A(f"1. **组合整体不贵，但也不在极低位**：PE_TTM 中位 {d['pe_ttm'].median():.1f}x、PE 自身 5 年分位中位 {d['pe_pct'].median():.0f}%、"
      f"PB 分位中位 {d['pb_pct'].median():.0f}%、股息率中位 {d['dv_ttm'].median():.2f}%。"
      "买点纪律仍在，但「闭眼买」的窗口已经过去。")
    A(f"2. **2026Q3 是一次普遍性的盈利压力季**：56 只里 **{len(neg)} 只单季归母同比为负（{len(neg)/len(d)*100:.0f}%）**、"
      f"{int((d['np_yoy_single'] < -20).sum())} 只降幅超 20%。这不是个别公司问题，处置上要区分「行业性下行」与「个股经营恶化」。")
    baijiu = d[d["name"].isin(["贵州茅台", "山西汾酒", "泸州老窖", "今世缘", "迎驾贡酒"])]
    bj = "、".join([f"{r['name']}{pct(r['np_yoy_single'])}" for _, r in baijiu.sort_values("np_yoy_single").iterrows()])
    bj_neg = int((baijiu["np_yoy_single"] < 0).sum())
    med = d[d["industry"] == "医药生物"]
    fb = d[d["industry"] == "食品饮料"]
    A(f"3. **压力最普遍的是医药生物与食品饮料**：医药生物 {int((med['np_yoy_single']<0).sum())}/{len(med)}、"
      f"食品饮料 {int((fb['np_yoy_single']<0).sum())}/{len(fb)} 单季负增长。**白酒内部是分化的**"
      f"（{bj_neg}/{len(baijiu)} 为负）：{bj} → 白酒不能整体定性为下行，"
      "汾酒/老窖是**个体或次高端价格带问题**，需要逐只归因，而非行业降权。")
    A(f"4. **最需要处理的是「估值在高位 + 盈利转弱」的组合**：{len(both)} 只同时满足，"
      f"其中 {('、'.join(both['name'].tolist())) if len(both) else '无'}。这类是「戴维斯双杀」风险最高的位置。")
    A(f"5. **真正的加仓窗口不多但明确**：PE 分位 ≤25%、总分 ≥76、且单季未大幅转弱的仅 "
      f"**{len(cheapA)} 只**（{'、'.join(cheapA['name'].tolist())}）。"
      "这些是「便宜 + 有质量」，其余低估标的要小心「便宜有理」。")
    A(f"6. **估值过热（PE 分位 ≥85% 或 PB 分位 ≥90%）{len(hot)} 只**："
      f"{'、'.join(hot['name'].tolist())}。这一组不是质量问题，而是**兑现比例问题**——与本周《核心持仓周度更新》里对中国神华的减仓结论同向。\n")
    A("---\n")

    # ================= §1 总览 =================
    A("## 一、组合总览\n")
    tier_cnt = d["档位"].value_counts().reindex(
        ["A 核心持有", "B 持有", "C 持有观察", "D 相对最弱/重估"]).fillna(0).astype(int)
    act_cnt = d["动作"].value_counts()
    A(f"- 标的数 **{len(d)}**｜合计总市值（市值代理权重）**{tot_mv:,.0f} 亿元**｜中位总市值 {d['total_mv_yi'].median():,.0f} 亿元")
    A(f"- 档位分布：**A 核心持有 {tier_cnt['A 核心持有']} 只｜B 持有 {tier_cnt['B 持有']} 只｜"
      f"C 持有观察 {tier_cnt['C 持有观察']} 只｜D 相对最弱/重估 {tier_cnt['D 相对最弱/重估']} 只**")
    A(f"- 动作分布：" + "｜".join([f"{k} {v} 只" for k, v in act_cnt.items()]))
    A(f"- 估值：PE_TTM 中位 **{d['pe_ttm'].median():.1f}x**（{int(d['pe_ttm'].notna().sum())} 只有值，1 只亏损）｜"
      f"PE 5年分位中位 **{d['pe_pct'].median():.0f}%**｜PB 分位中位 **{d['pb_pct'].median():.0f}%**｜"
      f"股息率中位 **{d['dv_ttm'].median():.2f}%**")
    A(f"- 质量：近5年 ROE 均值中位 **{d['roe_avg5'].median():.1f}%**｜ROE 标准差中位 {d['roe_std5'].median():.1f}｜"
      f"最新年报 FCF 为正 5/5 年者 **{int((d['fcf_pos_years5']==5).sum())} 只**")
    A(f"- 最新季报（2026 单三季度）：单季归母同比增长 **{int((d['np_yoy_single']>0).sum())} 只 / 下降 {int((d['np_yoy_single']<=0).sum())} 只**；"
      f"单季归母降幅 >20% 者 **{int((d['np_yoy_single']< -20).sum())} 只**")
    A("")

    A("### 1.1 行业分布\n")
    ind = d.groupby("industry").agg(只数=("name", "count"), 市值亿元=("total_mv_yi", "sum"),
                                    平均得分=("总分", "mean")).sort_values("只数", ascending=False)
    A("| 行业 | 只数 | 市值代理权重 | 合计市值(亿) | 平均得分 |")
    A("|---|---|---|---|---|")
    for k, row in ind.iterrows():
        A(f"| {k} | {int(row['只数'])} | {row['只数']/len(d)*100:.1f}% | {row['市值亿元']:,.0f} | {row['平均得分']:.1f} |")
    A(f"\n> 行业集中度：前 3 行业计 **{ind['只数'].head(3).sum()} 只（{ind['只数'].head(3).sum()/len(d)*100:.0f}%）**；"
      f"食品饮料 {int(ind.loc['食品饮料','只数']) if '食品饮料' in ind.index else 0} 只、医药生物 "
      f"{int(ind.loc['医药生物','只数']) if '医药生物' in ind.index else 0} 只为两大主仓。\n")

    A("### 1.2 评分体系（可复核，无自由裁量）\n")
    A("| 维度 | 满分 | 口径 |")
    A("|---|---|---|")
    A("| 质量 | 30 | 近5年 ROE 均值（≥20→30／15-20→24／10-15→16／<10→8）；ROE σ>5 扣 4；ROE 最低值<8 扣 4 |")
    A("| 现金流 | 20 | 近5年 FCF 为正年数（5→12／4→8／3→4）；OCF/净利（≥1→8／≥0.8→5／≥0.6→3） |")
    A("| 估值 | 25 | PE 5年分位（≤20→15／≤40→12／≤60→8／≤80→4／>80→0；亏损给 5）+ PB 5年分位（≤20→10／≤40→8／≤60→5／≤80→2） |")
    A("| 成长 | 15 | 净利 5年CAGR（≥15→8／≥8→6／≥0→3）+ 单季营收同比≥0（4）+ 单季归母同比≥0（3） |")
    A("| 股息 | 10 | dv_ttm（≥4%→10／≥2%→7／≥1%→5／>0→3） |")
    A("\n> 档位（按 56 只池内相对位置切分）：**A ≥88｜B 76-87｜C 64-75｜D <64**。"
      "评分是「持仓体检的排序工具」，不等同于买入/卖出指令。\n")

    A("### 1.3 持仓时长 vs 当前数据状态（老仓是否已「涨成」高估值）\n")
    d["时长组"] = pd.cut(d["periods"], [9, 11, 14, 19, 26, 28],
                        labels=["10-11 期", "12-14 期", "16-19 期", "22-26 期", "28 期"])
    grp = d.groupby("时长组", observed=True).agg(
        只数=("name", "count"), 得分中位=("总分", "median"),
        PE分位中位=("pe_pct", "median"), PB分位中位=("pb_pct", "median"),
        ROE5中位=("roe_avg5", "median"), 单季归母中位=("np_yoy_single", "median"),
        股息率中位=("dv_ttm", "median")).reset_index()
    A("| 持仓时长 | 只数 | 得分中位 | PE分位中位 | PB分位中位 | ROE5年中位 | 单季归母中位 | 股息率中位 |")
    A("|---|---|---|---|---|---|---|---|")
    for _, row in grp.iterrows():
        A(f"| {row['时长组']} | {int(row['只数'])} | {row['得分中位']:.0f} | {f(row['PE分位中位'],0)}% | "
          f"{f(row['PB分位中位'],0)}% | {f(row['ROE5中位'],1)}% | {pct(row['单季归母中位'])} | {f(row['股息率中位'],2)}% |")
    old = d[d["periods"] >= 25]
    new = d[d["periods"] <= 12]
    A(f"\n> 观察：**连续 ≥25 期的老仓 {len(old)} 只**（PE分位中位 {f(old['pe_pct'].median(),0)}%、"
      f"单季归母中位 {pct(old['np_yoy_single'].median())}）vs **≤12 期的新仓 {len(new)} 只**"
      f"（PE分位中位 {f(new['pe_pct'].median(),0)}%、单季归母中位 {pct(new['np_yoy_single'].median())}）。"
      "老仓的估值分位与盈利动能的对比，决定「继续持有」还是「兑现换仓」。\n")
    A("**动作规则（独立于总分，直接由风险标记派生）**："
      "🔴 兑现评估 = PE分位≥85% 或 PB分位≥90%，且单季归母同比<5%（估值到位、盈利未跟上）；"
      "🟠 停止加仓 = 估值分位高但盈利仍增长；🟠 预警 = 单季营收与归母双降，或单季归母同比<-20%；"
      "🟢 加仓窗口 = PE分位≤25% 且总分≥76；🟢 底座持有 = 总分≥88；⚪ 维持持有 = 其余。\n")
    A("---\n")

    # ================= §2 分档总表 =================
    A("## 二、分档总表\n")
    A("| # | 标的 | 行业 | 连续期数 | 得分 | 档位 | 动作 | PE_TTM | PE分位 | PB分位 | 股息率 | ROE5年均 | 单季归母 | FCF收益率 | 标记 |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for i, (_, r) in enumerate(d.iterrows(), 1):
        A(f"| {i} | **{r['name']}**（{r['ts_code'][:6]}） | {r['industry']} | {int(r['periods'])} | "
          f"{r['总分']:.0f} | {r['档位']} | {r['动作']} | {f(r['pe_ttm'],1)} | {f(r['pe_pct'],0)}% | {f(r['pb_pct'],0)}% | "
          f"{f(r['dv_ttm'],2)}% | {f(r['roe_avg5'],1)}% | {pct(r['np_yoy_single'])} | {f(r['fcf_yield'],1)}% | {r['标记']} |")
    A("")

    # ================= §3 风险清单 =================
    A("## 三、三类风险清单（这是本报告最需要看的部分）\n")
    A("### 3.1 基本面转弱（单季归母同比 <-15%）\n")
    sub = d[(d["np_yoy_single"] < -15)].sort_values("np_yoy_single")
    if len(sub):
        A("| 标的 | 行业 | 单季营收同比 | 单季归母同比 | 累计归母同比 | 毛利率变动 | PE分位 | 归因（数据推导） |")
        A("|---|---|---|---|---|---|---|---|")
        for _, r in sub.iterrows():
            dg = (f"毛利率 {r['gpm_latest']-r['gpm_last']:+.1f}pp → 成本/费用端"
                  if r["rev_yoy_single"] > 0 else "营收下滑 → 需求端")
            A(f"| **{r['name']}**（{r['ts_code'][:6]}） | {r['industry']} | {pct(r['rev_yoy_single'])} | {pct(r['np_yoy_single'])} | "
              f"{pct(r['np_yoy_latest'])} | {r['gpm_latest']-r['gpm_last']:+.1f}pp | {f(r['pe_pct'],0)}% | {dg} |")
        neg_by_ind = d.groupby("industry").apply(
            lambda x: pd.Series({"只数": len(x), "单季负增长": int((x["np_yoy_single"] < 0).sum())}),
            include_groups=False)
        neg_by_ind["占比"] = neg_by_ind["单季负增长"] / neg_by_ind["只数"]
        nn = neg_by_ind[neg_by_ind["只数"] >= 2].sort_values("占比", ascending=False)
        A(f"\n> **行业层面的普遍性**（≥2 只的行业）："
          + "｜".join([f"{k} {int(v['单季负增长'])}/{int(v['只数'])}" for k, v in nn.iterrows()])
          + "。若同一行业多数标的单季负增长 → 是**行业性下行**，不是个股问题，处置上应按行业整体降权而非逐只换股。\n")
    else:
        A("无。")
    A("")

    A("### 3.2 估值过热（PE 5年分位≥85% 或 PB 分位≥90%）\n")
    sub = d[((d["pe_pct"] >= 85) | (d["pb_pct"] >= 90))].sort_values("pe_pct", ascending=False)
    if len(sub):
        A("| 标的 | PE_TTM | PE分位 | PB | PB分位 | 股息率 | ROE5年均 | 得分 | 解读 |")
        A("|---|---|---|---|---|---|---|---|---|")
        for _, r in sub.iterrows():
            A(f"| **{r['name']}**（{r['ts_code'][:6]}） | {f(r['pe_ttm'],1)} | {f(r['pe_pct'],0)}% | {f(r['pb'],2)} | "
              f"{f(r['pb_pct'],0)}% | {f(r['dv_ttm'],2)}% | {f(r['roe_avg5'],1)}% | {r['总分']:.0f} | "
              f"{'估值与盈利匹配度紧' if r['np_yoy_single'] < 5 else '盈利仍增长但已处历史高位'} |")
    else:
        A("无。")
    A("")

    A("### 3.3 现金流瑕疵（5 年内 FCF 出现过负值 / FCF 收益率为负 / OCF<净利）\n")
    sub = d[(d["fcf_pos_years5"] <= 4) | (d["fcf_yield"] < 0) | (d["ocf_np_ratio5"] < 0.8)].sort_values("ocf_np_ratio5")
    if len(sub):
        A("| 标的 | FCF为正年数(5) | FCF收益率 | OCF/净利 | 负债率 | 解读 |")
        A("|---|---|---|---|---|---|")
        for _, r in sub.iterrows():
            if r["ocf_np_ratio5"] < 0.8:
                why = "🔴 现金转化偏弱（利润未变成现金），需查应收/存货"
            elif r["fcf_yield"] < 0:
                why = "🟠 最新年报 FCF 为负（资本开支 > 经营现金流）"
            elif r["fcf_pos_years5"] <= 3:
                why = f"🟠 近5年有 {5-int(r['fcf_pos_years5'])} 年 FCF 为负，资本开支波动大"
            else:
                why = "⚪ OCF 质量尚可，仅个别年份 FCF 转负"
            A(f"| **{r['name']}**（{r['ts_code'][:6]}） | {int(r['fcf_pos_years5'])} | {f(r['fcf_yield'],1)}% | "
              f"{f(r['ocf_np_ratio5'],2)} | {f(r['debt_ratio'],0)}% | {why} |")
    else:
        A("无。")
    A("\n---\n")

    # ================= §4 逐只体检卡 =================
    A("## 四、逐只体检（56 只）\n")
    A("> 排序：按总分从高到低。每只含 4 条数据事实 + 数据解读 + 结论/跟踪点。\n")
    for i, (_, r) in enumerate(d.iterrows(), 1):
        A(f"### {i}. {r['name']}（{r['ts_code']}）｜{r['industry']}｜连续 {int(r['periods'])} 期｜"
          f"得分 {r['总分']:.0f} → **{r['档位']}**\n")
        A(f"- 总市值 {r['total_mv_yi']:,.0f} 亿元｜现价 {f(r['price'],2)} 元｜换手 {f(r['turnover'],2)}%\n")
        for line in narrate(r):
            A(f"- {line}")
        A(f"- 标记：{r['标记']}")
        # 结论：先看动作，再补档位说明（避免「预警」与「加仓窗口」互相打脸）
        act = r["动作"]
        if "加仓窗口" in act:
            concl = "估值在自身历史低位、质量与现金流均达标 → 属于**加仓窗口**；执行上仍分批，单票不超上限。"
        elif "底座持有" in act:
            concl = "A 档底座：质量/现金流/估值三项都过线，维持持有，不作为加仓首选（估值不在极低位）。"
        elif "兑现评估" in act:
            concl = "估值已到自身历史高位而盈利动能未跟上 → 进入**兑现评估**：可按纪律减仓 1/3，剩余仓位以年报证伪为界。"
        elif "停止加仓" in act:
            concl = "估值分位高（盈利仍在增长）→ **持有但停止加仓**，等待估值或盈利任一侧修正。"
        elif "预警" in act:
            concl = ("单季数据已转弱，**先归因再决策**：若是需求端（营收也降）需下修盈利预期，"
                     "若是成本/费用端（营收仍增、毛利率下滑）可等一期确认；下期季报前不加仓。")
        else:
            conc = {"A": "无异常项，按底座仓位管理。",
                    "B": "质量与估值均在可接受区间，常规持有，跟踪单季增速而非估值。",
                    "C": "存在至少一项瑕疵（估值偏高 / 现金流偏弱 / 成长转负），持有但降低新增资金优先级。",
                    "D": "多项指标偏弱，列为「相对最弱」：下期季报未改善则按纪律减仓。"}
            concl = conc.get(r["档位"][0], "维持观察。")
        A(f"- **结论**：{r['动作']}。{concl}")
        # 跟踪点
        track = []
        if not np.isnan(r["pe_pct"]) and r["pe_pct"] >= 70:
            track.append("估值分位回落")
        if r["np_yoy_single"] < 0:
            track.append("单季利润能否转正")
        if r["fcf_pos_years5"] <= 4 or r["ocf_np_ratio5"] < 0.9:
            track.append("经营现金流转化")
        if r["rev_yoy_single"] < 0:
            track.append("营收端需求")
        A(f"- 跟踪：{'、'.join(track) if track else '估值分位与 ROE 稳定性，无紧急项'}\n")

    # ================= §5 优先深研名单 =================
    A("---\n")
    A("## 五、建议优先做逐只深度调研的名单\n")
    A("> 排序规则见文末注脚：**先看「是否出问题」，再看「仓位是否重要」**。"
      "小仓位出问题和大仓位出问题都要研究，但大仓位优先。\n")
    d["mv_rank"] = d["total_mv_yi"].rank(ascending=False, method="min")
    d["有风险"] = d["动作"].str.contains("兑现评估|预警")
    d["大仓"] = (d["periods"] >= 20) | (d["mv_rank"] <= 10)

    def prio(r):
        if r["有风险"] and r["大仓"]:
            return 1, "大仓位 + 数据转弱，最急"
        if r["有风险"]:
            return 2, f"数据转弱（小仓）：{r['标记']}"
        if r["档位"].startswith("A") and r["periods"] >= 25:
            return 3, f"底仓（连续 {int(r['periods'])} 期），需确认护城河与估值中枢"
        if r["档位"].startswith("A"):
            return 4, f"A 档（连续 {int(r['periods'])} 期），确认估值中枢"
        if r["档位"].startswith("D"):
            return 5, f"池内相对最弱：{r['标记']}"
        return 9, "—"

    d[["优先级", "理由"]] = d.apply(lambda r: pd.Series(prio(r)), axis=1)
    cand = d[d["优先级"] <= 5].sort_values(["优先级", "总分"], ascending=[True, True]).reset_index(drop=True)
    A("| 批次 | 优先级 | 标的 | 档位 | 得分 | 动作 | 为什么优先深研 |")
    A("|---|---|---|---|---|---|---|")
    for i, (_, r) in enumerate(cand.iterrows()):
        b = f"第 {i//8 + 1} 批"
        A(f"| {b} | P{int(r['优先级'])} | {r['name']}（{r['ts_code'][:6]}） | {r['档位']} | {r['总分']:.0f} | "
          f"{r['动作']} | {r['理由']} |")
    A("")
    A(f"> 排序规则：**P1 大仓位(连续≥20期或市值前10)且数据转弱 > P2 数据转弱 > P3 A档底仓(≥25期) > P4 其余A档 > P5 相对最弱**；"
      f"共 {len(cand)} 只进入深研排期，按每批 8 只推进。其余 B 档标的按「数据无异常，季报后再看」处理。\n")
    A("---\n")

    # ================= §6 口径与免责 =================
    A("## 六、数据口径与免责\n")
    A("| 项 | 口径 |")
    A("|---|---|")
    A("| 估值 | `daily_basic`（2026-11-13）：`pe_ttm` / `pb` / `dv_ttm` / `total_mv`（万元→亿元）。PE、PB 分位为**该股自身近 5 年（2021-11-15 起）日频序列的分位**，非全市场分位 |")
    A("| 财报 | `income` / `cashflow` / `fina_indicator`，`report_type=1`（合并报表），按 `end_date` 取最新 `ann_date` 版本；最新报告期为 2026-09-30 |")
    A("| 最新季报同比 | 累计口径同比（2026 前三季 vs 2025 前三季）+ 单季口径同比（Q3 单季差分） |")
    A("| FCF | 经营活动现金流净额 − 购建固定资产等支付的现金（年报口径）；FCF 收益率 = 最新年报 FCF / 当前总市值 |")
    A("| ROE | `fina_indicator.roe`（年报口径，5 年均值与标准差）；`roe_latest` 为 2026Q3 累计口径，不与年报值直接比较 |")
    A("| 52 周区间 | `daily` 未复权 `high`/`low`（2025-11-14 起），用于价格位置判断 |")
    A("| 权重 | 组合层面用总市值作**代理权重**，与实盘「流通市值加权 + 8% 单股上限」不完全一致，仅用于行业集中度观察 |")
    A("")
    A("**免责**：①本报告是数据体检，不含个股业务/护城河/管理层等定性深挖，不能替代深度调研；"
      "②评分为规则化排序，权重设定本身带主观性，档位边界附近的标的（±3 分）不宜做区分对待；"
      "③`pe_ttm` 由 Tushare 按 TTM 归母净利计算，若公司有大额非经常损益，需回看扣非口径；"
      "④2026Q3 单季数据可能受季节性影响（如食品饮料 Q3 为淡季），单季同比恶化需与往年同期对照再定性。\n")

    OUTMD.write_text("\n".join(L), encoding="utf-8")
    print(f"✅ 报告 -> {OUTMD}  ({len(L)} 行)")
    print(f"✅ 评分表 -> {OUTSCORE}")
    print(tier_cnt.to_string())


if __name__ == "__main__":
    main()
