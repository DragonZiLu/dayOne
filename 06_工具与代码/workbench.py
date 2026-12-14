#!/usr/bin/env python3
"""DayOne 个股深度投研工作台 (Single-Stock Research Workbench) — 统一 CLI 入口

核心定位：
  - a-quant = 横向全市场多因子实验与组合产线（100% 物理只读，零侵入）
  - dayOne  = 纵向单票深度穿透与人机协同决策工作台（6 步标准流水线）

子命令：
  1. prep   <代码> [--peers ...]  : Step 1 一键拉取最新财报 + 生成 Stock X-Ray 四镜穿透卡
  2. xray   <代码...>             : 秒级生成 Stock X-Ray 定量透视卡（a-quant L1~L5 + Penman + 六维排雷）
  3. lint   [路径... | --v33]     : Step 5 归档前运行 V3.3 报告版式门禁检查
  4. status                       : 查看工作台状态（V3.3 标杆报告库、最近研究日志、工具链自检）

用法示例：
  python3 06_工具与代码/workbench.py status
  python3 06_工具与代码/workbench.py xray 300750.SZ 000333.SZ
  python3 06_工具与代码/workbench.py prep 600519.SH --peers 000858.SZ 000568.SZ
  python3 06_工具与代码/workbench.py lint --v33
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

WORKBENCH_DIR = Path(__file__).resolve().parent
ROOT_DIR = WORKBENCH_DIR.parent
TOOLS_DIR = WORKBENCH_DIR / "tushare_tools"
REPORT_DIR = ROOT_DIR / "03_市场调研"
LOG_FILE = ROOT_DIR / "05_学习与复盘" / "research_log.md"

sys.path.insert(0, str(TOOLS_DIR))
from stock_xray import normalize_code  # noqa: E402


def cmd_prep(args: argparse.Namespace) -> int:
    code = normalize_code(args.code)
    suffix = code.split(".")[-1]
    print(f"🚀 [Step 1/6] 启动个股数据准备与定量透视: {code}")

    if suffix in ("SH", "SZ", "BJ"):
        fetch_cmd = [
            sys.executable,
            str(TOOLS_DIR / "fetch.py"),
            "--code",
            code,
            "--years",
            *args.years,
            "--quarters",
            *args.quarters,
            "--fina",
            "--stk-div",
        ]
        if args.peers:
            fetch_cmd += ["--peers", *[normalize_code(p) for p in args.peers]]
        rc = subprocess.call(fetch_cmd)
        if rc != 0:
            print(f"⚠️ fetch.py 返回非零状态码 ({rc})，继续尝试本地缓存透视...")
    elif suffix == "HK":
        hk_num = code.split(".")[0].zfill(5)
        name = args.name or hk_num
        fetch_cmd = [
            sys.executable,
            str(TOOLS_DIR / "fetch_hk_financials.py"),
            hk_num,
            name,
        ]
        subprocess.call(fetch_cmd)

    xray_cmd = [sys.executable, str(TOOLS_DIR / "stock_xray.py"), code]
    if args.md_out:
        xray_cmd += ["--md-out", args.md_out]
    return subprocess.call(xray_cmd)


def cmd_xray(args: argparse.Namespace) -> int:
    xray_cmd = [sys.executable, str(TOOLS_DIR / "stock_xray.py"), *args.codes]
    if args.md_out:
        xray_cmd += ["--md-out", args.md_out]
    return subprocess.call(xray_cmd)


def cmd_lint(args: argparse.Namespace) -> int:
    lint_cmd = [sys.executable, str(TOOLS_DIR / "report_lint.py")]
    if args.v33:
        lint_cmd.append("--v33")
    if args.recent:
        lint_cmd += ["--recent", args.recent]
    if args.all:
        lint_cmd.append("--all")
    if args.warn_only:
        lint_cmd.append("--warn-only")
    if args.paths:
        lint_cmd += args.paths
    if len(lint_cmd) == 2:
        lint_cmd.append("--v33")
    return subprocess.call(lint_cmd)


def cmd_status(_args: argparse.Namespace) -> int:
    print("=" * 72)
    print("🏛️  DayOne 个股深度投研工作台 (Single-Stock Research Workbench)")
    print("=" * 72)

    # 1. 统计 V3.3 标杆报告与全库报告
    all_reports = sorted(REPORT_DIR.rglob("*_深度调研_*.md"))
    v33_reports = []
    for p in all_reports:
        try:
            txt = p.read_text(encoding="utf-8")
            if "Stock X-Ray" in txt and "## 🚦" in txt:
                v33_reports.append(p)
        except Exception:
            pass

    print(f"\n📊 调研资产统计：全库深度调研 {len(all_reports)} 篇 ｜ V3.3 双核联动标杆报告 {len(v33_reports)} 篇")
    for p in v33_reports:
        print(f"   • {p.relative_to(ROOT_DIR)}")

    # 2. 最近 8 条研究日志
    if LOG_FILE.is_file():
        text = LOG_FILE.read_text(encoding="utf-8")
        headings = re.findall(r"^## (\d{4}-\d{2}-\d{2}[^\n]+)", text, re.MULTILINE)
        print(f"\n📝 最近个股调研日志（{LOG_FILE.relative_to(ROOT_DIR)}，共 {len(headings)} 条当月记录）：")
        for h in headings[-8:]:
            print(f"   • {h[:78]}{'...' if len(h) > 78 else ''}")

    # 3. 核心工具链状态
    print("\n⚙️  6 步流水线工具链自检：")
    tools = [
        ("Step 1 数据拉取", TOOLS_DIR / "fetch.py"),
        ("Step 1 四镜透视", TOOLS_DIR / "stock_xray.py"),
        ("Step 2 实证先验", ROOT_DIR / "02_选股框架与工具" / "A股量化实证先验与证伪护栏（a-quant联动）.md"),
        ("Step 2 财报四镜", ROOT_DIR / "02_选股框架与工具" / "个股财报评估与排雷实战指南（Penman+O'glove+Schilit+唐朝）.md"),
        ("Step 3 V3.3主模板", ROOT_DIR / "02_选股框架与工具" / "通用个股深度分析模板（V3.0 决策增强版）.md"),
        ("Step 3 精确验算", TOOLS_DIR / "financial_rigor.py"),
        ("Step 5 版式门禁", TOOLS_DIR / "report_lint.py"),
    ]
    for label, path in tools:
        mark = "✅" if path.exists() else "❌"
        print(f"   {mark} {label:<14}: {path.relative_to(ROOT_DIR)}")
    print("=" * 72)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="DayOne 个股深度投研工作台统一 CLI")
    sub = parser.add_subparsers(dest="cmd")

    p_prep = sub.add_parser("prep", help="Step 1: 一键拉取财报并生成 Stock X-Ray 透视卡")
    p_prep.add_argument("code", help="股票代码，如 300750.SZ / 00700.HK")
    p_prep.add_argument("--name", default=None, help="港股名称（可选）")
    p_prep.add_argument("--peers", nargs="*", default=[], help="同行对比代码列表")
    p_prep.add_argument(
        "--years",
        nargs="*",
        default=["2020", "2021", "2022", "2023", "2024", "2025"],
        help="年报年份列表",
    )
    p_prep.add_argument(
        "--quarters",
        nargs="*",
        default=["20260930", "20260630", "20260331", "20250930"],
        help="季报期列表",
    )
    p_prep.add_argument("--md-out", default=None, help="保存 X-Ray Markdown 路径")

    p_xray = sub.add_parser("xray", help="秒级生成 Stock X-Ray 定量透视卡")
    p_xray.add_argument("codes", nargs="+", help="一个或多个股票代码")
    p_xray.add_argument("--md-out", default=None, help="保存 X-Ray Markdown 路径")

    p_lint = sub.add_parser("lint", help="Step 5: 运行 V3.3 报告版式门禁检查")
    p_lint.add_argument("paths", nargs="*", help="指定报告路径")
    p_lint.add_argument("--v33", action="store_true", help="检查全部 V3.3 标杆报告（默认）")
    p_lint.add_argument("--recent", default=None, help="按年月筛选，如 202612")
    p_lint.add_argument("--all", action="store_true", help="检查全库报告")
    p_lint.add_argument("--warn-only", action="store_true", help="仅警告不阻断")

    sub.add_parser("status", help="查看工作台资产与工具链状态")

    args = parser.parse_args()
    if args.cmd == "prep":
        return cmd_prep(args)
    if args.cmd == "xray":
        return cmd_xray(args)
    if args.cmd == "lint":
        return cmd_lint(args)
    return cmd_status(args)


if __name__ == "__main__":
    sys.exit(main())
