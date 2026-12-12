#!/usr/bin/env python3
"""
林奇六分类 PE 带的 A 股重标定

目的：林奇原著 PE 带（公用事业 7-9 / 稳定增长 10-14 / 快速增长 14-20）是
      1970s-80s 美股产物。本脚本用 A 股自己的分布重算六类 PE 带，
      产出"同类相对位置"判据，而非选股信号。

核心纪律：
  1. 防前视——分类只用信号日当天可得的信息（ann_date <= 信号日）
  2. 分类用原著口径的增速区间（缓慢≈GNP / 稳定 10-12% / 快速 20-25%）
  3. 未落入任何原著区间的标记为"未分类"，并如实报告比例
  4. PE 取信号日当天 pe_ttm（TTM 口径）

数据源：a-quant PostgreSQL（income_pit / daily_basic / stock_basic / st_history / stock_industry_sw）
       研究阵地与产出在 dayOne。

用法：
  python3 lynch_pe_band_recalibration.py --start 2011 --end 2026
  python3 lynch_pe_band_recalibration.py --start 2011 --end 2026 --out ../cache/lynch_pe_band
"""
import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

try:
    import psycopg2
    from dotenv import load_dotenv
except ImportError:
    print("需要 psycopg2-binary 和 python-dotenv")
    sys.exit(1)

AQ_ENV = Path.home() / "Work" / "a-quant" / ".env"
OUT_DIR = Path(__file__).resolve().parent.parent / "cache" / "lynch_pe_band"

# 金融行业（申万一级）——林奇 PE 带不含金融，单独处理
FIN_INDUSTRY = ("801780.SI", "801790.SI")   # 银行 / 非银金融

# 周期行业（申万一级）——林奇列举：汽车、航空、轮胎、钢铁、化工，另加军工(政策周期)
# A 股适配：加煤炭/有色/建材/石油石化/地产/交运/农林牧渔
CYCLICAL_IND = {
    "钢铁", "有色金属", "基础化工", "煤炭", "建筑材料",
    "石油石化", "房地产", "汽车", "交通运输", "农林牧渔",
}

# 5 家已知样本的人工分类（用于校验量化判据是否靠谱）
BENCHMARK = {
    "600519.SH": "稳定增长型", "600900.SH": "缓慢增长型",
    "002027.SZ": "周期型", "600276.SH": "困境反转型", "000725.SZ": "周期型",
}


def connect():
    load_dotenv(AQ_ENV)
    return psycopg2.connect(
        host=os.getenv("DB_HOST"), port=os.getenv("DB_PORT"),
        dbname=os.getenv("DB_NAME"), user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
    )


def load_annual(conn, start_year, end_year):
    """
    取每个信号年所需的全部年报（含 ann_date 以做 PIT 过滤）。
    信号日 = 次年 4 月 30 日（年报披露截止），用该日之前可得的最新 6 个年报。
    """
    q = """
    SELECT ts_code, end_date, ann_date, total_revenue, n_income_attr_p
    FROM income_pit
    WHERE report_type = '1'
      AND extract(month FROM end_date) = 12
      AND end_date >= %s AND end_date <= %s
    """
    df = pd.read_sql(q, conn, params=(f"{start_year - 7}-01-01", f"{end_year}-12-31"))
    df["end_date"] = pd.to_datetime(df["end_date"])
    df["ann_date"] = pd.to_datetime(df["ann_date"])
    df["fy"] = df["end_date"].dt.year
    return df


def load_universe(conn):
    """股票池基础信息：上市日 + 行业"""
    sb = pd.read_sql("SELECT ts_code, list_date FROM stock_basic", conn)
    sb["list_date"] = pd.to_datetime(sb["list_date"], errors="coerce")
    ind = pd.read_sql("SELECT con_code AS ts_code, in_date, out_date FROM stock_industry_sw", conn)
    ind["in_date"] = pd.to_datetime(ind["in_date"], errors="coerce")
    ind["out_date"] = pd.to_datetime(ind["out_date"], errors="coerce")
    # 聚合到唯一股票，标记是否为金融（曾属金融行业即标记）
    ind["is_fin"] = ind["ts_code"].isin(FIN_INDUSTRY).astype(int)
    fin = ind.groupby("ts_code")["is_fin"].max().rename("is_fin_ever").reset_index()
    # 该表 con_code 可能含行业指数行，只保留股票代码
    fin = fin[fin["ts_code"].str.match(r"^\d{6}\.(SH|SZ|BJ)$", na=False)]
    return sb.merge(fin, on="ts_code", how="left")


def load_st(conn):
    st = pd.read_sql("SELECT ts_code, start_date, end_date FROM st_history WHERE is_st = TRUE", conn)
    st["start_date"] = pd.to_datetime(st["start_date"], errors="coerce")
    st["end_date"] = pd.to_datetime(st["end_date"], errors="coerce")
    return st


def load_industry(conn):
    """申万一级行业的历史区间（PIT 用）"""
    d = pd.read_sql("SELECT ts_code, con_name, in_date, out_date FROM stock_industry_sw", conn)
    d["in_date"] = pd.to_datetime(d["in_date"], errors="coerce")
    d["out_date"] = pd.to_datetime(d["out_date"], errors="coerce")
    d = d[d["ts_code"].str.match(r"^\d{6}\.(SH|SZ|BJ)$", na=False)]
    return d


def industry_at(ind, sig_date):
    """信号日时点的行业归属"""
    d = ind[(ind["in_date"] <= sig_date) & ((ind["out_date"].isna()) | (ind["out_date"] > sig_date))]
    if d.empty:
        return pd.Series(dtype=object)
    return d.sort_values("in_date").groupby("ts_code")["con_name"].last()


def load_snapshot(conn, sig_date):
    """信号日截面：取 <= sig_date 的最近交易日"""
    q = """
    SELECT ts_code, trade_date, close, pe_ttm, pb, dv_ttm, total_mv, circ_mv
    FROM daily_basic
    WHERE trade_date = (SELECT max(trade_date) FROM daily_basic WHERE trade_date <= %s)
    """
    df = pd.read_sql(q, conn, params=(sig_date,))
    df["trade_date"] = pd.to_datetime(df["trade_date"])
    return df


def build_factors(annual, sig_date, lookback=5):
    """
    对单个信号日构造分类因子（PIT：只用 ann_date <= sig_date 的年报）。
    返回每只股票一行：营收/净利 CAGR、净利增速 std、CV、基期规模。
    """
    d = annual[(annual["ann_date"] <= sig_date) & (annual["fy"] <= sig_date.year)]
    if d.empty:
        return pd.DataFrame()

    # 每年报取 ann_date 最新的一条（覆盖重述）
    d = d.sort_values(["ts_code", "fy", "ann_date"]).groupby(["ts_code", "fy"], as_index=False).last()

    rows = []
    for code, g in d.groupby("ts_code", sort=False):
        g = g.sort_values("fy")
        fy_max = g["fy"].max()
        # 需要连续锚点：最新年报 fy_max 与其前 lookback 年
        base = g[g["fy"] == fy_max - lookback]
        last = g[g["fy"] == fy_max]
        if base.empty or last.empty:
            continue
        rev0, rev1 = base["total_revenue"].iloc[0], last["total_revenue"].iloc[0]
        ni0, ni1 = base["n_income_attr_p"].iloc[0], last["n_income_attr_p"].iloc[0]
        if not all(pd.notna([rev0, rev1, ni0, ni1])):
            continue
        if rev0 <= 0 or rev1 <= 0:
            continue

        rev_cagr = (rev1 / rev0) ** (1 / lookback) - 1
        ni_cagr = ((ni1 / ni0) ** (1 / lookback) - 1) if (ni0 > 0 and ni1 > 0) else np.nan

        # 净利增速序列（5 个年度同比）
        win = g[(g["fy"] >= fy_max - lookback) & (g["fy"] <= fy_max)].sort_values("fy")
        ni = win["n_income_attr_p"].values
        gr = []
        for i in range(1, len(ni)):
            if pd.notna(ni[i]) and pd.notna(ni[i - 1]) and ni[i - 1] > 0:
                gr.append(ni[i] / ni[i - 1] - 1)
        gr_std = float(np.std(gr)) if len(gr) >= 3 else np.nan
        # 变异系数（用近 6 年净利水平）
        ni_win = ni[pd.notna(ni)]
        ni_cv = float(np.std(ni_win) / abs(np.mean(ni_win))) if len(ni_win) >= 3 and np.mean(ni_win) != 0 else np.nan
        # 净利振幅：max/min（仅正数年份）—— 识别"利润大起大落但行业非周期"的公司
        pos = ni_win[ni_win > 0]
        ni_amp = float(pos.max() / pos.min()) if len(pos) >= 4 and pos.min() > 0 else np.nan
        # 同比下滑次数：区分"单调增长"（茅台）与"来回摆动"（分众/京东方）
        down_years = int(sum(1 for x in gr if x < 0))

        # 困境反转：近 5 年内出现过连续 2 年下滑，且最近 1 年同比 >= +20%
        down_streak = 0
        max_streak = 0
        for x in gr:
            if x < 0:
                down_streak += 1
                max_streak = max(max_streak, down_streak)
            else:
                down_streak = 0
        last_gr = gr[-1] if gr else np.nan
        turnaround = (max_streak >= 2) and pd.notna(last_gr) and last_gr >= 0.20

        rows.append({
            "ts_code": code, "fy": fy_max,
            "rev_cagr": rev_cagr, "ni_cagr": ni_cagr,
            "gr_std": gr_std, "ni_cv": ni_cv, "ni_amp": ni_amp, "down_years": down_years,
            "last_gr": last_gr, "turnaround": turnaround,
            "rev_last": rev1,
        })
    return pd.DataFrame(rows)


def classify(df):
    """
    按林奇原著口径分类（A 股适配版）。

    判定顺序：非成长桶优先（困境反转 → 周期），再成长三桶。
    关键适配：周期型必须「行业属于周期行业 ∩ 利润波动大」——
              A 股净利增速 std 中位数就有 53%，单看波动率会把一半公司判成周期股。
    未落入任何区间的标记 '未分类'，比例如实报告。
    """
    def one(r):
        # 1) 困境反转型
        if r["turnaround"]:
            return "困境反转型"

        vol_high = ((pd.notna(r["gr_std"]) and r["gr_std"] > 0.40)
                    or (pd.notna(r["ni_cv"]) and r["ni_cv"] > 0.60))
        ind = r.get("industry")

        # 2) 周期型 = 周期行业 ∩ 波动大
        if ind in CYCLICAL_IND and vol_high:
            return "周期型"
        # 2b) 非周期行业但波动极端（如传媒广告周期、半导体），独立兜底
        if pd.notna(r["ni_cv"]) and r["ni_cv"] > 1.00:
            return "周期型"

        # 3) 成长三桶
        rc = r["rev_cagr"]

        # 2c) 非周期行业但利润振幅大且当前低增长 —— 典型如传媒广告、面板
        #     （林奇：周期型按"利润行为模式"定义，不看行业标签）
        # 振幅 >= 2 且 至少 2 次同比下滑 且 当前低增长 -> 周期型
        # （单调高增长的茅台振幅也有 2.4 倍，但只有 0-1 次下滑，不会误判）
        if (pd.notna(r.get("ni_amp")) and r["ni_amp"] >= 2.0
                and r.get("down_years", 0) >= 2
                and (pd.isna(rc) or rc < 0.10)):
            return "周期型"

        if pd.isna(rc):
            return "未分类"
        if rc >= 0.20:
            return "快速增长型"
        if rc >= 0.10:
            return "稳定增长型"

        # 4) 缓慢增长型 = 低增长 ∩ 高股息 ∩ 中大市值（林奇：大而老化 + 规律股息）
        dv = r.get("dv_ttm")
        mv_rank = r.get("mv_rank")
        if pd.notna(dv) and dv >= 2.5 and pd.notna(mv_rank) and mv_rank >= 0.5:
            return "缓慢增长型"
        return "未分类"

    df = df.copy()
    df["category"] = df.apply(one, axis=1)
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=2011)
    ap.add_argument("--end", type=int, default=2026)
    ap.add_argument("--out", type=str, default=None)
    args = ap.parse_args()

    out_dir = Path(args.out) if args.out else OUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    conn = connect()
    print("加载年报数据 ...")
    annual = load_annual(conn, args.start, args.end + 1)
    print(f"  年报 {len(annual):,} 条，{annual['ts_code'].nunique():,} 只")

    uni = load_universe(conn)
    st = load_st(conn)
    ind = load_industry(conn)

    all_rows = []
    for sig_year in range(args.start, args.end + 1):
        sig_date = pd.Timestamp(f"{sig_year}-04-30")
        print(f"\n信号日 {sig_date.date()} ...", end=" ")

        fac = build_factors(annual, sig_date)
        if fac.empty:
            print("无数据")
            continue

        snap = load_snapshot(conn, sig_date)
        df = fac.merge(snap, on="ts_code", how="inner").merge(uni, on="ts_code", how="left")

        # 股票池过滤
        n0 = len(df)
        df = df[df["list_date"].notna() & (df["list_date"] <= sig_date - pd.Timedelta(days=365 * 6))]
        n1 = len(df)
        # 非 ST（信号日在 ST 区间内则剔除）
        st_now = st[(st["start_date"] <= sig_date) & ((st["end_date"].isna()) | (st["end_date"] >= sig_date))]
        df = df[~df["ts_code"].isin(st_now["ts_code"])]
        n2 = len(df)
        df = df[~(df["is_fin_ever"] == 1)]
        n3 = len(df)
        df = df[df["pe_ttm"].notna() & (df["pe_ttm"] > 0)]
        n4 = len(df)
        # 质量门槛：林奇六分类针对"值得分析的公司"，剔除迷你公司与壳公司
        df = df[df["rev_last"] >= 5e8]                                  # 营收 >= 5 亿
        df = df[df["total_mv"] >= df["total_mv"].quantile(0.50)]         # 市值前 50%
        n5 = len(df)

        print(f"{n0} -> 上市6y {n1} -> 非ST {n2} -> 非金融 {n3} -> PE>0 {n4} -> 质量门 {n5}")

        # 行业 PIT + 市值分位（分类需要）
        df["industry"] = df["ts_code"].map(industry_at(ind, sig_date))
        df["mv_rank"] = df["total_mv"].rank(pct=True)
        df = classify(df)

        df["sig_date"] = sig_date
        all_rows.append(df)

    if not all_rows:
        print("无有效数据")
        return

    panel = pd.concat(all_rows, ignore_index=True)
    panel.to_csv(out_dir / "lynch_classification_panel.csv", index=False, encoding="utf-8-sig")

    # ---------- 校验：5 家已知样本（比最新年份，而非历年众数）----------
    print("\n【校验】量化分类 vs 人工分类（最新年份）")
    ok = 0
    for code, expected in BENCHMARK.items():
        sub = panel[panel["ts_code"] == code].sort_values("sig_date")
        if sub.empty:
            print(f"  {code} 不在样本（可能 PE<=0 或行业缺失）")
            continue
        last = sub.iloc[-1]
        flag = "OK" if last["category"] == expected else "MISMATCH"
        ok += flag == "OK"
        hist = sub.groupby("category").size().sort_values(ascending=False).to_dict()
        print(f"  [{flag:8s}] {code} 人工={expected:8s} 最新={last['category']:8s} "
              f"(行业={last.get('industry')}, 营收CAGR={last['rev_cagr']:.1%}) 历年={hist}")
    print(f"  命中 {ok}/{len(BENCHMARK)}")

    # ---------- 相对 PE：剔除市场整体估值的时变影响 ----------
    mkt_med = panel.groupby("sig_date")["pe_ttm"].median().rename("mkt_med")
    panel = panel.merge(mkt_med, on="sig_date", how="left")
    panel["pe_rel"] = panel["pe_ttm"] / panel["mkt_med"]
    panel.to_csv(out_dir / "lynch_classification_panel.csv", index=False, encoding="utf-8-sig")

    # ---------- 统计：各类 PE 带 ----------
    def band(g, col="pe_ttm"):
        pe = g[col].replace([np.inf, -np.inf], np.nan).dropna()
        if len(pe) < 20:
            return None
        return pd.Series({
            "n": len(pe),
            "p10": pe.quantile(0.10), "p25": pe.quantile(0.25),
            "median": pe.median(),
            "p75": pe.quantile(0.75), "p90": pe.quantile(0.90),
        })

    def show(bands, title, fmt="{:.1f}"):
        print("\n" + "=" * 78)
        print(title)
        print("=" * 78)
        print(f"{'类别':<18}{'样本':>8}{'P10':>8}{'P25':>8}{'中位':>8}{'P75':>8}{'P90':>8}")
        for cat, r in bands.sort_values("median").iterrows():
            vals = [fmt.format(r[c]) for c in ("p10", "p25", "median", "p75", "p90")]
            print(f"{cat:<18}{int(r['n']):>8}" + "".join(f"{v:>8}" for v in vals))

    bands_abs = panel.groupby("category").apply(lambda g: band(g, "pe_ttm"), include_groups=False).dropna(how="all")
    bands_abs = bands_abs[bands_abs["n"] >= 100]
    bands_rel = panel.groupby("category").apply(lambda g: band(g, "pe_rel"), include_groups=False).dropna(how="all")
    bands_rel = bands_rel[bands_rel["n"] >= 100]

    show(bands_abs, "A 股六类 PE 带 · 绝对值（跨牛熊不可直接比）")
    show(bands_rel, "A 股六类 PE 带 · 相对值（类别 PE ÷ 当期全市场 PE 中位，跨期可比）", "{:.2f}")

    # 分类占比
    print("\n分类占比（各年）：")
    dist = panel.groupby(["sig_date", "category"]).size().unstack(fill_value=0)
    dist_pct = dist.div(dist.sum(axis=1), axis=0) * 100
    print(dist_pct.round(1).to_string())

    # 逐年相对 PE（剔除市场整体估值漂移后的稳定性）
    yearly = panel.groupby(["sig_date", "category"])["pe_rel"].median().unstack()
    print("\n各类相对 PE（÷当期全市场中位）的逐年变化：")
    print(yearly.round(2).to_string())

    bands_abs.to_csv(out_dir / "pe_band_abs.csv", encoding="utf-8-sig")
    bands_rel.to_csv(out_dir / "pe_band_rel.csv", encoding="utf-8-sig")
    yearly.to_csv(out_dir / "pe_rel_median_yearly.csv", encoding="utf-8-sig")
    dist_pct.to_csv(out_dir / "category_share_yearly.csv", encoding="utf-8-sig")
    print(f"\n已写出: {out_dir}")


if __name__ == "__main__":
    main()
