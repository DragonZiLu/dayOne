#!/usr/bin/env python3
"""
板块龙头 PE(TTM) 历史分位批量计算
- 从「板块龙头PB历史分位_202608.md」解析所有龙头代码/名称/所属板块
- 通过 Tushare daily_basic.pe_ttm 拉取 2016-01 ~ 2026-08-04 日频 PE 序列
- 计算当前 PE、10年分位、历史最低/最高/中位
- 输出 CSV (output/sector_leader_pe_202608.csv) 与补充 Markdown 片段
"""
import os
import re
import sys
import time
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try:
    import tushare as ts
    from config import tushare_cfg
except ImportError as e:
    print(f"❌ 导入失败: {e}")
    sys.exit(1)

import pandas as pd

PROJ = Path(__file__).parent
REPORT = PROJ.parent.parent / "04_行业与专题研究" / "板块龙头PB历史分位_202608.md"
OUT_CSV = PROJ / "output" / "sector_leader_pe_202608.csv"
OUT_MD = PROJ / "output" / "sector_leader_pe_202608_fragment.md"

START = "20160101"
END = "20260804"

# ---- 解析报告，提取 板块 / 名称 / 代码 ----
def parse_report(path: Path):
    sector = None
    rows = []
    sec_re = re.compile(r"^##\s+(.*)$")
    line_re = re.compile(r"^\|\s*(.+?)\s*\|\s*([0-9]{6}\.[A-Z]{2})\s*\|")
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = sec_re.match(line.strip())
            if m:
                s = m.group(1).strip()
                if s not in ("〇、各板块 PB 分位概览（龙头均值）",) and not s.startswith("附："):
                    sector = s
                continue
            if sector and sector.startswith("附："):
                continue
            lm = line_re.match(line.strip())
            if lm:
                name, code = lm.group(1).strip(), lm.group(2).strip()
                # 跳过表头行
                if name in ("龙头",) or "当前 PB" in name:
                    continue
                rows.append((sector, name, code))
    return rows

def init_pro():
    if not tushare_cfg.token:
        print("❌ TUSHARE_TOKEN 未配置")
        sys.exit(1)
    return ts.pro_api(tushare_cfg.token)

def fetch_pe_series(pro, ts_code):
    """拉取 pe_ttm 日频序列，分年拉取避免单次上限"""
    frames = []
    for y in range(2016, 2027):
        sd = f"{y}0101"
        ed = f"{y}1231" if y < 2026 else END
        for _ in range(3):
            try:
                df = pro.daily_basic(ts_code=ts_code, start_date=sd, end_date=ed,
                                     fields="trade_date,pe_ttm")
                if df is not None and not df.empty:
                    frames.append(df)
                break
            except Exception as e:
                time.sleep(1.0)
    if not frames:
        return None
    df = pd.concat(frames, ignore_index=True)
    df = df.dropna(subset=["pe_ttm"])
    df = df[df["pe_ttm"] > 0]  # 剔除亏损/异常 PE
    df = df.sort_values("trade_date")
    return df

def main():
    rows = parse_report(REPORT)
    print(f"解析到 {len(rows)} 只龙头")
    pro = init_pro()
    results = []
    for i, (sector, name, code) in enumerate(rows):
        sys.stdout.write(f"[{i+1}/{len(rows)}] {name} {code} ... ")
        sys.stdout.flush()
        df = fetch_pe_series(pro, code)
        if df is None or df.empty:
            print("无数据")
            results.append(dict(sector=sector, name=name, code=code,
                                cur_pe=None, pct=None, lo=None, hi=None, med=None, n=0))
            time.sleep(0.3)
            continue
        cur = df.iloc[-1]["pe_ttm"]
        series = df["pe_ttm"].values
        pct = float((series <= cur).mean() * 100)
        lo = float(series.min()); hi = float(series.max()); med = float(pd.Series(series).median())
        print(f"PE={cur:.1f} 分位={pct:.1f}%")
        results.append(dict(sector=sector, name=name, code=code,
                            cur_pe=round(cur, 1), pct=round(pct, 1),
                            lo=round(lo, 1), hi=round(hi, 1), med=round(med, 1), n=len(series)))
        time.sleep(0.35)
    out = pd.DataFrame(results)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    print(f"\n✅ CSV 已写入: {OUT_CSV}")

    # 输出补充 Markdown 片段
    lines = ["# 板块龙头 PE(TTM) 历史分位（截至 2026-08-04）", ""]
    lines.append("> 数据来源：Tushare `daily_basic.pe_ttm`（PE TTM），历史分位以近 10 年（2016-01 ~ 2026-08）日频 PE 序列计算。分位含义同 PB 报告（0%=最便宜，100%=最贵）。PE 为负（亏损）的交易日已剔除。")
    lines.append("")
    lines.append("> 判定标准：≤20% 历史低位（🟢）｜21-40% 偏低（🟡）｜41-60% 中性（⚪）｜61-80% 偏高（🟠）｜≥80% 历史高位（🔴）")
    lines.append("")
    cur_sec = None
    for _, r in out.iterrows():
        if r["sector"] != cur_sec:
            cur_sec = r["sector"]
            lines.append(f"## {cur_sec}")
            lines.append("")
            lines.append("| 龙头 | 代码 | 当前 PE | 10年分位 | 历史最低 | 历史最高 | 历史中位 | 水位判断 |")
            lines.append("|---|---|---:|---:|---:|---:|---:|---|")
        pct = r["pct"]
        if pd.isna(pct):
            judge = "—"
        elif pct <= 20: judge = "🟢 历史低位"
        elif pct <= 40: judge = "🟡 偏低"
        elif pct <= 60: judge = "⚪ 中性"
        elif pct <= 80: judge = "🟠 偏高"
        else: judge = "🔴 历史高位"
        cur = "—" if pd.isna(r["cur_pe"]) else f'{r["cur_pe"]:.1f}'
        lo = "—" if pd.isna(r["lo"]) else f'{r["lo"]:.1f}'
        hi = "—" if pd.isna(r["hi"]) else f'{r["hi"]:.1f}'
        med = "—" if pd.isna(r["med"]) else f'{r["med"]:.1f}'
        pcts = "—" if pd.isna(pct) else f'{pct:.1f}%'
        lines.append(f'| {r["name"]} | {r["code"]} | {cur} | {pcts} | {lo} | {hi} | {med} | {judge} |')
    lines.append("")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"✅ Markdown 片段已写入: {OUT_MD}")

if __name__ == "__main__":
    main()
