#!/usr/bin/env python3
"""dayOne 个股定量透视镜 (Stock X-Ray) — 零副作用、单向只读桥接工具

设计原则（安全红线）：
  1. 对 ~/Work/a-quant 采取 100% 物理只读（Zero-Side-Effect Read-Only）：
     - 严禁 import a-quant 下的任何 Python 模块（防止触发回测重跑或覆盖报告）
     - 严禁向 a-quant 目录写入任何文件
     - 仅以标准库只读模式 ("r") 扫描 a-quant/output/paper/*/signals/*.csv 静态快照
  2. 结合 dayOne 本地 cache/{ts_code}_research_data.json 与 weekly_harness 932368 全样本排名，
     在 1 秒内生成可直接粘贴至《通用个股深度分析模板（V3.3）》的定量体检卡。

用法：
  python3 06_工具与代码/tushare_tools/stock_xray.py 000333.SZ
  python3 06_工具与代码/tushare_tools/stock_xray.py 600585.SH 000895.SZ
  python3 06_工具与代码/tushare_tools/stock_xray.py 00700.HK
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
CACHE_DIR = TOOLS_DIR / "cache"
AQUANT_PAPER_DIR = Path.home() / "Work" / "a-quant" / "output" / "paper"
HARNESS_FCF_UNIVERSE = (
    Path.home()
    / "Work"
    / "weekly_harness"
    / "output"
    / "zz800_fcf_full_universe"
    / "rankings_2015_2026.json"
)

# a-quant 核心在役产线静态信号目录映射（纯只读扫描）
AQUANT_LINES: List[Tuple[str, str, str]] = [
    ("L1-权威", "a1v2_planb_ind20_revok", "质量&成长（ROE∩ROCE_STAB5 + 贴3年高点）"),
    ("L1-卫星", "a1v2_planb_ind20_revok_g1gd1_ncap_signat_indcash", "质量&成长 + G1盈余惊喜"),
    ("L2-费雪P8", "leg_p8g32_eqpk60", "肯尼斯·费雪超级强势股（PSR/市研率/利润率）"),
    ("L2-费雪V2E", "leg_v2e_nm05dual", "费雪价值成长双门槛"),
    ("L3-YQ1权威", "a1v2_yield_q1_revok_ind15_blcf3adv_signat", "深度价值（质量池+扣非E/P+股息+红线剔除）"),
    ("L3-YQ1实盘", "a1v2_yield_q1_revok_ind15_blcf3adv_topn20_signat", "深度价值 TopN20 实盘档"),
    ("L4-A股FCF", "zz800_fcf_b_paper", "中证800自由现金流 Top50（FCF/EV）"),
    ("L4-港股FCF", "hk_fcf_800_b_top30", "港股通自由现金流 Top30（FCF/EV）"),
    ("L5-红利基准", "hs300_x10", "沪深300高股息基准 Top30（dy3）"),
]


def normalize_code(raw: str) -> str:
    code = raw.strip().upper()
    if "." in code:
        prefix, suffix = code.split(".", 1)
        if suffix == "HK" and len(prefix) < 5:
            prefix = prefix.zfill(5)
        return f"{prefix}.{suffix}"
    if len(code) == 5 and code.isdigit():
        return f"{code}.HK"
    if len(code) == 6 and code.isdigit():
        if code.startswith(("6", "9")):
            return f"{code}.SH"
        if code.startswith(("0", "2", "3")):
            return f"{code}.SZ"
        if code.startswith(("4", "8")):
            return f"{code}.BJ"
    return code


def _read_csv_match(csv_path: Path, target_codes: set) -> Optional[Dict[str, str]]:
    try:
        with csv_path.open("r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                c = (row.get("ts_code") or row.get("code") or "").strip().upper()
                if c in target_codes:
                    return row
    except Exception:
        return None
    return None


def scan_aquant_signals_readonly(ts_code: str) -> List[Dict[str, Any]]:
    """纯只读扫描 a-quant/output/paper/<line>/signals/ 下的 CSV 快照。"""
    prefix = ts_code.split(".")[0]
    suffix = ts_code.split(".")[-1]
    target_codes = {ts_code}
    if suffix == "HK":
        target_codes.add(f"{prefix.zfill(5)}.HK")
        target_codes.add(f"{prefix.lstrip('0') or '0'}.HK")

    results = []
    if not AQUANT_PAPER_DIR.exists():
        return results

    for line_tag, folder, desc in AQUANT_LINES:
        sig_dir = AQUANT_PAPER_DIR / folder / "signals"
        if not sig_dir.is_dir():
            continue

        # 优先扫描标准日期信号 YYYY-MM-DD.csv；若无则扫描 *_basket.csv
        std_csvs = sorted(
            p for p in sig_dir.glob("*.csv") if not p.name.endswith("_basket.csv")
        )
        basket_csvs = sorted(sig_dir.glob("*_basket.csv"))
        scan_list = std_csvs if std_csvs else basket_csvs
        if not scan_list:
            continue

        total_periods = len(scan_list)
        hit_dates: List[str] = []
        latest_date = scan_list[-1].stem.replace("_basket", "")
        latest_hit: Optional[Dict[str, str]] = None

        for p in scan_list:
            dt = p.stem.replace("_basket", "")
            matched = _read_csv_match(p, target_codes)
            if matched is not None:
                hit_dates.append(dt)
                if dt == latest_date:
                    latest_hit = matched

        # 若最新一期有对应 _basket.csv，补充读取详细字段（rank, fcf_yield, dy3, pq 等）
        basket_detail = None
        latest_basket = sig_dir / f"{latest_date}_basket.csv"
        if latest_basket.is_file():
            basket_detail = _read_csv_match(latest_basket, target_codes)
            if latest_hit is None and basket_detail is not None:
                latest_hit = basket_detail

        detail_row = basket_detail or latest_hit or {}
        extra_notes = []
        if "rank" in detail_row and detail_row["rank"]:
            extra_notes.append(f"rank=#{detail_row['rank']}")
        if "weight" in detail_row and detail_row["weight"]:
            try:
                extra_notes.append(f"权重={float(detail_row['weight'])*100:.2f}%")
            except ValueError:
                pass
        if "fcf_yield" in detail_row and detail_row["fcf_yield"]:
            try:
                extra_notes.append(f"FCF/EV={float(detail_row['fcf_yield'])*100:.2f}%")
            except ValueError:
                pass
        if "dy3" in detail_row and detail_row["dy3"]:
            try:
                extra_notes.append(f"3年均股息率={float(detail_row['dy3'])*100:.2f}%")
            except ValueError:
                pass
        if "pq" in detail_row and detail_row["pq"]:
            try:
                extra_notes.append(f"PQ={float(detail_row['pq']):.3f}")
            except ValueError:
                pass

        results.append(
            {
                "line": line_tag,
                "folder": folder,
                "desc": desc,
                "latest_date": latest_date,
                "in_latest": latest_hit is not None,
                "hit_count": len(hit_dates),
                "total_periods": total_periods,
                "last_hit_date": hit_dates[-1] if hit_dates else "从未入选",
                "detail": "｜".join(extra_notes) if extra_notes else "—",
            }
        )
    return results


def lookup_932368_universe(ts_code: str) -> Optional[Dict[str, Any]]:
    """只读查询 weekly_harness 中证800 FCF 全样本最新一期分位。"""
    if not HARNESS_FCF_UNIVERSE.is_file():
        return None
    try:
        data = json.loads(HARNESS_FCF_UNIVERSE.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not data:
            return None
        latest_key = sorted(data.keys())[-1]
        rows = data[latest_key]
        if not isinstance(rows, list) or not rows:
            return None
        total = len(rows)
        top50_threshold = (
            rows[min(49, total - 1)].get("fcf_yield") if total >= 1 else None
        )
        for idx, r in enumerate(rows, start=1):
            if str(r.get("ts_code", "")).upper() == ts_code:
                fy = r.get("fcf_yield")
                pct = round((1.0 - (idx - 1) / total) * 100, 1)
                gap_pp = (
                    round((fy - top50_threshold) * 100, 2)
                    if (fy is not None and top50_threshold is not None)
                    else None
                )
                return {
                    "period": latest_key,
                    "rank": idx,
                    "total": total,
                    "percentile_top": pct,
                    "fcf_yield_pct": round(fy * 100, 2) if fy is not None else None,
                    "top50_threshold_pct": (
                        round(top50_threshold * 100, 2)
                        if top50_threshold is not None
                        else None
                    ),
                    "gap_vs_top50_pp": gap_pp,
                }
    except Exception:
        return None
    return None


def analyze_local_cache(ts_code: str) -> Optional[Dict[str, Any]]:
    """读取 dayOne 本地 cache/{ts_code}_research_data.json，计算风控闸门与 FCF 指标。"""
    cache_file = CACHE_DIR / f"{ts_code}_research_data.json"
    if not cache_file.is_file():
        return None
    try:
        d = json.loads(cache_file.read_text(encoding="utf-8"))
    except Exception:
        return None

    basic = d.get("basic_info") or {}
    annual = d.get("annual") or {}
    fina = d.get("fina_indicator") or {}
    quarterly = d.get("quarterly") or {}

    years = sorted(annual.keys())
    roes: List[float] = []
    annual_rows = []
    for y in years[-5:]:
        inc = (annual.get(y) or {}).get("income") or {}
        cf = (annual.get(y) or {}).get("cashflow") or {}
        bs = (annual.get(y) or {}).get("balance") or {}
        fi = fina.get(y) or {}

        rev = inc.get("total_revenue") or inc.get("revenue")
        np_attr = inc.get("n_income_attr_p") or inc.get("net_profit")
        ocf = cf.get("n_cashflow_act")
        capex = cf.get("c_pay_acq_const_fiolta")
        fcf = (ocf - capex) if (ocf is not None and capex is not None) else None
        assets = bs.get("total_assets")
        liab = bs.get("total_liab")
        cash = bs.get("money_cap")
        roe = fi.get("roe_dt") or fi.get("roe")
        if roe is not None:
            roes.append(float(roe))

        # 应计项 Accrual = (归母净利 - OCF) / 总资产（a-quant 核心排雷因子，越低越健康，>0.05 需警惕）
        accrual = (
            (np_attr - ocf) / assets
            if (np_attr is not None and ocf is not None and assets)
            else None
        )
        ocf_np = (ocf / np_attr) if (ocf is not None and np_attr and np_attr > 0) else None
        debt_ratio = (
            fi.get("debt_to_assets")
            if fi.get("debt_to_assets") is not None
            else ((liab / assets * 100) if (liab is not None and assets) else None)
        )

        annual_rows.append(
            {
                "year": y,
                "rev_yi": round(rev / 1e8, 2) if rev is not None else None,
                "np_yi": round(np_attr / 1e8, 2) if np_attr is not None else None,
                "ocf_yi": round(ocf / 1e8, 2) if ocf is not None else None,
                "capex_yi": round(capex / 1e8, 2) if capex is not None else None,
                "fcf_yi": round(fcf / 1e8, 2) if fcf is not None else None,
                "cash_yi": round(cash / 1e8, 2) if cash is not None else None,
                "roe_pct": round(float(roe), 2) if roe is not None else None,
                "debt_pct": round(float(debt_ratio), 2) if debt_ratio is not None else None,
                "ocf_np": round(ocf_np, 2) if ocf_np is not None else None,
                "accrual_pct": round(accrual * 100, 2) if accrual is not None else None,
            }
        )

    roe_mean = round(sum(roes) / len(roes), 2) if roes else None
    roe_std = (
        round(
            math.sqrt(sum((x - sum(roes) / len(roes)) ** 2 for x in roes) / len(roes)),
            2,
        )
        if len(roes) >= 2
        else None
    )
    roe_stab = (
        round(roe_mean / roe_std, 2)
        if (roe_mean is not None and roe_std and roe_std > 0)
        else None
    )

    return {
        "basic": basic,
        "annual_rows": annual_rows,
        "roe_mean_5y": roe_mean,
        "roe_std_5y": roe_std,
        "roe_stab5_proxy": roe_stab,
        "quarters": sorted(quarterly.keys()),
    }


def render_markdown(ts_code: str) -> str:
    signals = scan_aquant_signals_readonly(ts_code)
    u932368 = lookup_932368_universe(ts_code)
    local = analyze_local_cache(ts_code)

    name = (local["basic"].get("name") if local else None) or ts_code
    ind = (local["basic"].get("industry") if local else None) or "—"
    lines = [
        f"## 🔬 Stock X-Ray 定量透视卡：{name}（{ts_code}｜行业：{ind}）",
        "",
        "> 数据源：`a-quant/output/paper/` 静态信号快照（100% 物理只读）+ `dayOne` 本地财务缓存",
        "",
        "### 1. `a-quant` 在役五大产线信号扫描（只读快照）",
        "",
        "| 产线 | 策略说明 | 最新信号期 | 当前在池 | 历史命中/总期数 | 最近入选期 | 落盘指标明细 |",
        "|:---|:---|:---:|:---:|:---:|:---:|:---|",
    ]
    for s in signals:
        status = "✅ **在池**" if s["in_latest"] else "—"
        lines.append(
            f"| **{s['line']}** | {s['desc']} | `{s['latest_date']}` | {status} | "
            f"{s['hit_count']}/{s['total_periods']} | `{s['last_hit_date']}` | {s['detail']} |"
        )

    if u932368:
        lines += [
            "",
            f"- **中证800 自由现金流指数（932368）全样本定位（`{u932368['period']}`）**："
            f"第 **{u932368['rank']} / {u932368['total']}** 名（前 **{100 - u932368['percentile_top']:.1f}%**），"
            f"`FCF/EV = {u932368['fcf_yield_pct']}%`（Top50 入选线 `{u932368['top50_threshold_pct']}%`，"
            f"差值 `{u932368['gap_vs_top50_pp']:+.2f}pp`）。",
        ]

    if local and local["annual_rows"]:
        lines += [
            "",
            "### 2. 近 5 年核心现金流、质量稳定性与 `a-quant` 风控闸门自检",
            "",
            f"- **5 年 ROE 均值 / 波动 / 稳定性（`ROE_STAB5` 代理）**："
            f"均值 **{local['roe_mean_5y']}%**｜标准差 **{local['roe_std_5y']}%**｜均值/标准差 = **{local['roe_stab5_proxy']}** "
            f"（`a-quant` 铁律：护城河是二元准入门槛，均值>15% 且稳定性高即通过质量关）",
            f"- **本地已缓存季报期**：`{', '.join(local['quarters']) if local['quarters'] else '无'}` "
            f"（⚠️ 定稿前请核对是否已覆盖最新披露季报）",
            "",
            "| 年份 | 营收(亿) | 归母净利(亿) | OCF(亿) | CAPEX(亿) | 名义FCF(亿) | 净现比(OCF/净利) | ROE(%) | 资产负债率(%) | 应计项 Accrual(%) |",
            "|:---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for r in local["annual_rows"]:
            acc_str = f"{r['accrual_pct']}%" if r["accrual_pct"] is not None else "—"
            if r["accrual_pct"] is not None and r["accrual_pct"] > 5.0:
                acc_str += " ⚠️偏高"
            lines.append(
                f"| {r['year']} | {r['rev_yi']} | {r['np_yi']} | {r['ocf_yi']} | "
                f"{r['capex_yi']} | **{r['fcf_yi']}** | {r['ocf_np']} | "
                f"{r['roe_pct']}% | {r['debt_pct']}% | {acc_str} |"
            )
    else:
        lines += [
            "",
            f"> 💡 提示：本地尚未发现 `cache/{ts_code}_research_data.json`。请先运行：",
            f"> `python3 06_工具与代码/tushare_tools/fetch.py --code {ts_code} --years 2020 2021 2022 2023 2024 2025 --quarters 20260930 20260630 20260331 --fina --stk-div`",
        ]

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="dayOne 个股定量透视镜（只读桥接 a-quant 静态信号）")
    parser.add_argument("codes", nargs="+", help="股票代码，如 000333.SZ 600585.SH 00700.HK")
    parser.add_argument("--md-out", type=str, default=None, help="可选：将 Markdown 结果保存至指定文件")
    args = parser.parse_args()

    blocks = [render_markdown(normalize_code(c)) for c in args.codes]
    output = "\n\n---\n\n".join(blocks) + "\n"
    print(output)
    if args.md_out:
        Path(args.md_out).write_text(output, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
