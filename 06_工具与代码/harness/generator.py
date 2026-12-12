#!/usr/bin/env python3
"""
Generator Agent — 数据准备和任务调度

Sprint 1: 抓取 Tushare 数据 + 保存搜索任务
Sprint 2: 保存报告撰写任务
Sprint 3: 保存质检任务

LLM 工作由 CodeBuddy 助手完成（读取任务文件 → 生成内容 → 写入文件）
"""

import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional

_HARNESS_DIR = Path(__file__).parent
_TOOLS_DIR = _HARNESS_DIR.parent / "tushare_tools"
sys.path.insert(0, str(_HARNESS_DIR))
sys.path.insert(0, str(_TOOLS_DIR))

from run_tushare import fetch_for_harness
from llm_client import (
    save_task_context,
    mark_task_done,
    check_task_done,
    write_system_prompt,
    load_prompt,
)


# ============================================================
# Sprint 1: 数据收集
# ============================================================

def run_sprint1(spec: Dict[str, Any], workspace_dir: Path) -> Dict[str, Any]:
    """
    Sprint 1: 抓取 Tushare 财务数据 + 保存搜索任务
    """
    ts_code = spec["ts_code"]
    name = spec["name"]
    stock_dir = workspace_dir / ts_code

    print(f"\n{'='*60}")
    print(f"🏃 Sprint 1: 数据收集 — {name} ({ts_code})")
    print(f"{'='*60}")

    result = {
        "ts_code": ts_code,
        "sprint1_time": datetime.now().isoformat(),
        "data_json": None,
    }

    # Step 1: Tushare 数据抓取（Python）
    print("\n📊 Step 1: 抓取 Tushare 财务数据...")
    try:
        data_path = fetch_for_harness(ts_code, workspace_dir)
        result["data_json"] = str(data_path)
        print(f"   ✅ 财务数据已保存")
    except Exception as e:
        print(f"   ❌ Tushare 数据抓取失败: {e}")
        result["error"] = f"Tushare 失败: {e}"
        _save_sprint_result(result, stock_dir, "sprint1_done.json")
        return result

    # Step 1.5: 生成 Stock X-Ray 定量透视卡（100% 物理只读扫描 a-quant 静态信号 + 本地缓存）
    print("\n🔬 Step 1.5: 生成 Stock X-Ray 定量透视卡（只读扫描 a-quant 信号）...")
    try:
        from stock_xray import render_markdown as render_xray_md
        xray_md = render_xray_md(ts_code)
        xray_path = stock_dir / "xray_card.md"
        xray_path.write_text(xray_md, encoding="utf-8")
        result["xray_card"] = str(xray_path)
        print(f"   ✅ Stock X-Ray 透视卡已保存: {xray_path.name}")
    except Exception as e:
        print(f"   ⚠️ Stock X-Ray 生成跳过: {e}")

    # Step 2: 写入系统 prompt
    write_system_prompt(stock_dir, "sprint1")

    # Step 3: 保存搜索任务（由 CodeBuddy 助手执行）
    print("\n🔍 Step 2: 保存搜索任务...")
    from llm_client import build_sprint1_context
    with open(data_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    user_msg = build_sprint1_context(spec, data)
    save_task_context(stock_dir, "sprint1_search", user_msg)

    _save_sprint_result(result, stock_dir, "sprint1_done.json")
    print(f"\n⏸️  Sprint 1 数据准备完成，等待 CodeBuddy 助手执行搜索任务")

    return result


# ============================================================
# Sprint 2: 报告撰写
# ============================================================

def run_sprint2(spec: Dict[str, Any], workspace_dir: Path) -> Dict[str, Any]:
    """
    Sprint 2: 保存报告撰写任务
    """
    ts_code = spec["ts_code"]
    name = spec["name"]
    stock_dir = workspace_dir / ts_code

    print(f"\n{'='*60}")
    print(f"✍️  Sprint 2: 分析撰写 — {name} ({ts_code})")
    print(f"{'='*60}")

    result = {
        "ts_code": ts_code,
        "sprint2_time": datetime.now().isoformat(),
    }

    # 检查前置条件
    data_path = stock_dir / "data.json"
    search_path = stock_dir / "search_notes.md"

    if not data_path.exists():
        result["error"] = "data.json 不存在，请先运行 Sprint 1"
        _save_sprint_result(result, stock_dir, "sprint2_done.json")
        return result

    # 加载数据
    with open(data_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    search_notes = ""
    if search_path.exists():
        search_notes = search_path.read_text(encoding='utf-8')

    # 写入系统 prompt
    write_system_prompt(stock_dir, "sprint2")

    # 保存任务
    from llm_client import build_sprint2_context
    user_msg = build_sprint2_context(spec, data, search_notes)
    save_task_context(stock_dir, "sprint2_report", user_msg)

    _save_sprint_result(result, stock_dir, "sprint2_done.json")
    print(f"\n⏸️  Sprint 2 任务已保存，等待 CodeBuddy 助手撰写报告")

    return result


# ============================================================
# Sprint 3: 质检完善
# ============================================================

def run_sprint3(
    spec: Dict[str, Any],
    workspace_dir: Path,
    revision: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Sprint 3: 保存质检任务
    """
    ts_code = spec["ts_code"]
    name = spec["name"]
    stock_dir = workspace_dir / ts_code

    print(f"\n{'='*60}")
    print(f"🔍 Sprint 3: 质检完善 — {name} ({ts_code})")
    if revision:
        print(f"   📝 修订模式")
    print(f"{'='*60}")

    result = {
        "ts_code": ts_code,
        "sprint3_time": datetime.now().isoformat(),
    }

    # 检查前置条件
    draft_path = stock_dir / "report_draft.md"
    data_path = stock_dir / "data.json"

    if not draft_path.exists():
        # 检查是否有 report_final.md（来自修订循环）
        final_path = stock_dir / "report_final.md"
        if final_path.exists():
            draft_path = final_path
        else:
            result["error"] = "无报告可质检，请先完成 Sprint 2"
            _save_sprint_result(result, stock_dir, "sprint3_done.json")
            return result

    draft = draft_path.read_text(encoding='utf-8')

    # 写入系统 prompt
    write_system_prompt(stock_dir, "sprint3")

    # 保存任务
    from llm_client import build_sprint3_context
    user_msg = build_sprint3_context(spec, str(data_path), draft, revision or "")
    save_task_context(stock_dir, "sprint3_qc", user_msg)

    _save_sprint_result(result, stock_dir, "sprint3_done.json")
    print(f"\n⏸️  Sprint 3 任务已保存，等待 CodeBuddy 助手质检")

    return result


# ============================================================
# 辅助函数
# ============================================================

def _save_sprint_result(result: dict, stock_dir: Path, filename: str):
    with open(stock_dir / filename, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)


def _format_financial_brief(financial_summary: dict) -> str:
    """生成简要财务摘要"""
    lines = ["| 年份 | 营收(亿) | 归母净利(亿) | ROE(%) | FCF(亿) | 负债率(%) |",
             "|------|----------|-------------|--------|---------|----------|"]
    for year in sorted(financial_summary.keys()):
        d = financial_summary[year]
        rev = _safe_div(d.get('revenue'), 1e8)
        np_ = _safe_div(d.get('net_profit'), 1e8)
        roe = d.get('roe', 'N/A')
        fcf = _safe_div(d.get('fcf'), 1e8)
        debt = d.get('debt_ratio', 'N/A')
        lines.append(f"| {year} | {_fmt(rev)} | {_fmt(np_)} | {_fmt(roe)} | {_fmt(fcf)} | {_fmt(debt)} |")
    return "\n".join(lines)


def _format_financial_detailed(data: dict) -> str:
    """生成详细财务摘要"""
    basic = data.get("basic_info", {})
    fin = data.get("financial_summary", {})

    lines = [
        "## 当前估值（Tushare 实时数据）",
        f"- PE(TTM): {basic.get('pe_ttm', 'N/A')}",
        f"- PB: {basic.get('pb', 'N/A')}",
        f"- PS(TTM): {basic.get('ps_ttm', 'N/A')}",
        f"- 股息率: {basic.get('dv_ttm', 'N/A')}%",
        f"- 总市值: {basic.get('total_mv', 'N/A')} 万元",
        f"- 数据日期: {basic.get('trade_date', 'N/A')}",
        "",
        "## 近5年财务数据（每年数据来自 Tushare 年报）",
        "| 年份 | 营收(亿) | 归母净利(亿) | ROE(%) | OCF(亿) | CapEx(亿) | FCF(亿) | 负债率(%) | 净现比 |",
        "|------|----------|-------------|--------|---------|----------|---------|----------|--------|",
    ]
    for year in sorted(fin.keys()):
        d = fin[year]
        lines.append(
            f"| {year} | {_fmt(_safe_div(d.get('revenue'), 1e8))} | "
            f"{_fmt(_safe_div(d.get('net_profit'), 1e8))} | {_fmt(d.get('roe'))} | "
            f"{_fmt(_safe_div(d.get('ocf'), 1e8))} | {_fmt(_safe_div(d.get('capex'), 1e8))} | "
            f"{_fmt(_safe_div(d.get('fcf'), 1e8))} | {_fmt(d.get('debt_ratio'))} | "
            f"{_fmt(d.get('ocf_to_np'))} |"
        )

    # 分红数据
    div_data = data.get("dividend_data", [])
    if div_data:
        lines.extend([
            "",
            "## 分红记录",
            "| 年度 | 进度 | 送转比例 | 派息价格 |",
            "|------|------|----------|---------|",
        ])
        for d in div_data[:10]:
            end_date = str(d.get('end_date', ''))[:4]
            lines.append(
                f"| {end_date} | {d.get('div_proc', '')} | "
                f"{d.get('stk_bo_rate', '')} | {d.get('stk_bo_price', '')} |"
            )

    return "\n".join(lines)


def _safe_div(val, divisor, default='N/A'):
    if val is None:
        return default
    try:
        return round(float(val) / divisor, 2)
    except (TypeError, ValueError):
        return default


def _fmt(val):
    if val is None or val == 'N/A':
        return 'N/A'
    if isinstance(val, float):
        return f"{val:.2f}"
    return str(val)


# ============================================================
# 基金 Sprint 任务（V1.0）
# ============================================================

from run_fund import fetch_fund_for_harness


def run_sprint1_fund(spec: Dict[str, Any], workspace_dir: Path) -> Dict[str, Any]:
    """
    基金版 Sprint 1: 抓取 Tushare 基金数据 + 保存搜索任务
    """
    ts_code = spec["ts_code"]
    name = spec["name"]
    fund_dir = workspace_dir / ts_code

    print(f"\n{'='*60}")
    print(f"🏃 Sprint 1(基金): 数据收集 — {name} ({ts_code})")
    print(f"{'='*60}")

    result = {
        "ts_code": ts_code,
        "asset_type": "fund",
        "sprint1_time": datetime.now().isoformat(),
        "data_json": None,
    }

    # Step 1: Tushare 基金数据抓取
    print("\n📊 Step 1: 抓取 Tushare 基金数据...")
    try:
        data_path = fetch_fund_for_harness(ts_code, workspace_dir)
        result["data_json"] = str(data_path)
        print(f"   ✅ 基金数据已保存")
    except Exception as e:
        print(f"   ❌ 基金数据抓取失败: {e}")
        result["error"] = f"Tushare fund 失败: {e}"
        _save_sprint_result(result, fund_dir, "sprint1_done.json")
        return result

    # Step 2: 写入系统 prompt（基金版）
    write_system_prompt(fund_dir, "sprint1_fund")

    # Step 3: 保存搜索任务
    print("\n🔍 Step 2: 保存搜索任务...")
    with open(data_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    from llm_client import build_sprint1_fund_context
    user_msg = build_sprint1_fund_context(spec, data)
    save_task_context(fund_dir, "sprint1_search", user_msg)

    _save_sprint_result(result, fund_dir, "sprint1_done.json")
    print(f"\n⏸️  Sprint 1(基金) 数据准备完成，等待 CodeBuddy 助手执行搜索任务")

    return result


def run_sprint2_fund(spec: Dict[str, Any], workspace_dir: Path) -> Dict[str, Any]:
    """
    基金版 Sprint 2: 保存报告撰写任务
    """
    ts_code = spec["ts_code"]
    name = spec["name"]
    fund_dir = workspace_dir / ts_code

    print(f"\n{'='*60}")
    print(f"✍️  Sprint 2(基金): 分析撰写 — {name} ({ts_code})")
    print(f"{'='*60}")

    result = {
        "ts_code": ts_code,
        "asset_type": "fund",
        "sprint2_time": datetime.now().isoformat(),
    }

    data_path = fund_dir / "data.json"
    search_path = fund_dir / "search_notes.md"

    if not data_path.exists():
        result["error"] = "data.json 不存在，请先运行 Sprint 1"
        _save_sprint_result(result, fund_dir, "sprint2_done.json")
        return result

    with open(data_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    search_notes = ""
    if search_path.exists():
        search_notes = search_path.read_text(encoding='utf-8')

    # 写入系统 prompt（基金版）
    write_system_prompt(fund_dir, "sprint2_fund")

    from llm_client import build_sprint2_fund_context
    user_msg = build_sprint2_fund_context(spec, data, search_notes)
    save_task_context(fund_dir, "sprint2_report", user_msg)

    _save_sprint_result(result, fund_dir, "sprint2_done.json")
    print(f"\n⏸️  Sprint 2(基金) 任务已保存，等待 CodeBuddy 助手撰写报告")

    return result


def run_sprint3_fund(
    spec: Dict[str, Any],
    workspace_dir: Path,
    revision: Optional[str] = None,
) -> Dict[str, Any]:
    """
    基金版 Sprint 3: 保存质检任务
    """
    ts_code = spec["ts_code"]
    name = spec["name"]
    fund_dir = workspace_dir / ts_code

    print(f"\n{'='*60}")
    print(f"🔍 Sprint 3(基金): 质检完善 — {name} ({ts_code})")
    if revision:
        print(f"   📝 修订模式")
    print(f"{'='*60}")

    result = {
        "ts_code": ts_code,
        "asset_type": "fund",
        "sprint3_time": datetime.now().isoformat(),
    }

    draft_path = fund_dir / "report_draft.md"
    data_path = fund_dir / "data.json"

    if not draft_path.exists():
        final_path = fund_dir / "report_final.md"
        if final_path.exists():
            draft_path = final_path
        else:
            result["error"] = "无报告可质检，请先完成 Sprint 2"
            _save_sprint_result(result, fund_dir, "sprint3_done.json")
            return result

    draft = draft_path.read_text(encoding='utf-8')

    # 写入系统 prompt（基金版）
    write_system_prompt(fund_dir, "sprint3_fund")

    from llm_client import build_sprint3_fund_context
    user_msg = build_sprint3_fund_context(spec, str(data_path), draft, revision or "")
    save_task_context(fund_dir, "sprint3_qc", user_msg)

    _save_sprint_result(result, fund_dir, "sprint3_done.json")
    print(f"\n⏸️  Sprint 3(基金) 任务已保存，等待 CodeBuddy 助手质检")

    return result


def _format_fund_data_brief(data: dict) -> str:
    """生成基金数据简要摘要"""
    basic = data.get("basic_info", {})
    nav = data.get("nav_summary", {})
    managers = data.get("manager_info", [])

    lines = [
        "## 基金基本信息（来自 Tushare）",
        f"- 名称: {basic.get('name', 'N/A')}",
        f"- 代码: {basic.get('ts_code', 'N/A')}",
        f"- 类型: {basic.get('type', 'N/A')}",
        f"- 投资类型: {basic.get('invest_type', 'N/A')}",
        f"- 管理公司: {basic.get('management', 'N/A')}",
        f"- 成立日期: {basic.get('found_date', 'N/A')}",
        f"- 管理费率: {basic.get('m_fee', 'N/A')}%",
        f"- 托管费率: {basic.get('c_fee', 'N/A')}%",
        f"- 总费率(TER): {basic.get('ter', 'N/A')}%",
        f"- 申购费: {basic.get('purchase_fee', 'N/A')}%",
        f"- 赎回费: {basic.get('redeem_fee', 'N/A')}%",
        f"- 基准: {basic.get('benchmark', 'N/A')}",
        "",
        "## 最新净值（来自 Tushare）",
        f"- 净值日期: {nav.get('nav_date', 'N/A')}",
        f"- 单位净值: {nav.get('unit_nav', 'N/A')}",
        f"- 累计净值: {nav.get('accum_nav', 'N/A')}",
    ]

    if managers:
        lines.extend([
            "",
            "## 基金经理（来自 Tushare）",
        ])
        for m in managers[:5]:
            lines.append(
                f"- {m.get('name', '?')} | "
                f"任职: {m.get('begin_date', '?')} → {m.get('end_date', '?')} | "
                f"回报: {m.get('return_rate', '?')}%"
            )

    # 持仓摘要
    portfolio = data.get("portfolio", [])
    if portfolio:
        lines.extend([
            "",
            "## 前5大重仓（来自 Tushare）",
            "| 序号 | 名称 | 占净值比(%) | 市值(万元) |",
            "|------|------|-----------|--------|",
        ])
        for i, item in enumerate(portfolio[:5]):
            lines.append(
                f"| {i+1} | {item.get('name', '?')} | "
                f"{item.get('ratio', '?')} | {item.get('mkv', '?')} |"
            )

    return "\n".join(lines)


if __name__ == "__main__":
    print("Generator 由 harness.py 调用")
