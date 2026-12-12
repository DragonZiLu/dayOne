#!/usr/bin/env python3
"""第二步（批量版）：按月批量查询 daily_basic 市值，筛选 50亿+ 的公司。

用法：python3 screen_3x_2yr_step2.py [--mv-min 50]
"""
import argparse, json, os, sys, time
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro

INPUT = Path(__file__).parent / "cache" / "screen_3x_2yr_results.json"
OUTPUT = Path(__file__).parent / "cache" / "screen_3x_2yr_mv50plus.json"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mv-min", type=float, default=50, help="市值下限（亿），默认50")
    args = parser.parse_args()

    with open(INPUT, encoding="utf-8") as f:
        candidates = json.load(f)

    print(f"候选股: {len(candidates)} 只")
    print(f"筛选条件: 起点市值 ≥ {args.mv_min} 亿\n")

    # 按月份分组
    by_month = defaultdict(list)
    for c in candidates:
        m = c["start_date"][:7]  # YYYY-MM
        by_month[m].append(c)

    print(f"涉及 {len(by_month)} 个月份，将按月批量查询 daily_basic...\n")

    pro = init_pro()

    # 为每个月缓存市值查询结果
    mv_cache = {}
    months_sorted = sorted(by_month.keys())

    for mi, month in enumerate(months_sorted):
        stocks = by_month[month]
        # 用该月15号作为查询日期（避免月初/月末边界问题）
        q_date = f"{month.replace('-', '')}15"
        print(f"  [{mi+1}/{len(months_sorted)}] {month} ({len(stocks)}只) ...", end=" ", flush=True)

        try:
            # 查询该日所有股票市值（不限制 ts_code 以覆盖所有候选）
            df = pro.daily_basic(trade_date=q_date,
                                 fields="ts_code,total_mv")
            if df is not None and not df.empty:
                for _, row in df.iterrows():
                    ts = row["ts_code"]
                    mv = float(row["total_mv"]) / 1e4  # 万元→亿
                    mv_cache[ts] = mv
                print(f"获取 {len(df)} 条")
            else:
                print(f"无数据（非交易日，尝试推后）")
                # 尝试前后几天
                for offset in [1, -1, 2, -2, 3, -3, 4, -4, 5]:
                    alt_date = (datetime.strptime(q_date, "%Y%m%d") + timedelta(days=offset)).strftime("%Y%m%d")
                    df = pro.daily_basic(trade_date=alt_date,
                                         fields="ts_code,total_mv")
                    if df is not None and not df.empty:
                        for _, row in df.iterrows():
                            mv_cache[row["ts_code"]] = float(row["total_mv"]) / 1e4
                        print(f"改用 {alt_date}，获取 {len(df)} 条")
                        break
        except Exception as e:
            print(f"错误: {e}")

        # 速率控制（200次/分钟，55次不需要sleep，但保守一点）
        if (mi + 1) % 10 == 0:
            time.sleep(1)

    # 为每个候选股匹配市值
    enriched = []
    for c in candidates:
        ts = c["ts_code"]
        mv = mv_cache.get(ts)
        c["start_mv_yi"] = round(mv, 2) if mv else None
        enriched.append(c)

    # 筛选 50亿+
    filtered = [c for c in enriched
                if c.get("start_mv_yi") and c["start_mv_yi"] >= args.mv_min]
    filtered.sort(key=lambda x: x["ret_2yr_pct"], reverse=True)

    # 保存
    os.makedirs(OUTPUT.parent, exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(filtered, f, ensure_ascii=False, indent=2)

    # 输出
    print(f"\n{'='*95}")
    print(f" 结果：起点市值 ≥ {args.mv_min} 亿 + 2年3倍+（按收益降序）")
    print(f"{'='*95}")
    print(f"共 {len(filtered)} 只\n")

    hdr = f"{'排名':<5} {'代码':<12} {'名称':<10} {'行业':<14} {'2年收益%':>8} {'起点市值(亿)':>11} {'起点日期':<12} {'终点日期':<12}"
    print(hdr)
    print("-" * len(hdr))
    for i, c in enumerate(filtered[:80], 1):
        print(f"{i:<5} {c['ts_code']:<12} {c['name']:<10} {c['industry']:<14} "
              f"{c['ret_2yr_pct']:>7.0f}% {c['start_mv_yi']:>10.1f} {c['start_date']:<12} {c['end_date']:<12}")

    if len(filtered) > 80:
        print(f"\n... (仅显示前80条，共{len(filtered)}条)")
    print(f"\n完整结果: {OUTPUT}")

    # 统计概览
    by_industry = defaultdict(list)
    for c in filtered:
        by_industry[c["industry"]].append(c)
    print(f"\n行业分布:")
    for ind, items in sorted(by_industry.items(), key=lambda x: -len(x[1])):
        print(f"  {ind}: {len(items)} 只")


if __name__ == "__main__":
    main()
