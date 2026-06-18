#!/usr/bin/env python3
"""
DayOne 个股/基金调研 Harness — 主入口

职责：运行数据抓取（Tushare），LLM 工作由 CodeBuddy 助手完成。

用法:
    # 股票
    python harness.py 比亚迪           # 完整流程
    python harness.py 比亚迪 --skip-search  # 跳过搜索任务

    # 基金
    python harness.py --fund 510300          # 基金代码
    python harness.py --fund 沪深300ETF       # 基金名称

    # 归档
    python harness.py --archive 002594.SZ           # 股票
    python harness.py --archive 510300.OF --fund    # 基金

工作流:
    1. Planner → spec.json（Tushare 查股票/基金）
    2. Sprint 1 → data.json（Tushare 数据）+ 保存 LLM 任务
    3. ⏸️  助手执行 LLM 任务（搜索/撰写/质检/验收）
    4. --archive → 归档报告
"""

import sys
import json
import shutil
from pathlib import Path
from datetime import datetime

_PROJECT_ROOT = Path(__file__).parent.parent.parent
_HARNESS_DIR = Path(__file__).parent
_WORKSPACE_DIR = _HARNESS_DIR / "workspace"

sys.path.insert(0, str(_HARNESS_DIR))
from planner import run_planner, run_fund_planner
from generator import (
    run_sprint1, run_sprint2, run_sprint3,
    run_sprint1_fund, run_sprint2_fund, run_sprint3_fund,
)
from evaluator import run_evaluator


# ============================================================
# 数据准备阶段
# ============================================================

def prepare(user_input: str, skip_search: bool = False, is_fund: bool = False):
    """
    数据准备：Planner + Sprint 1（Tushare 数据）+ 保存 LLM 任务

    不执行任何 LLM 调用，所有 LLM 任务留给 CodeBuddy 助手。
    """
    asset_label = "基金" if is_fund else "个股"
    print("=" * 60)
    print(f"🚀 DayOne {asset_label}调研 Harness — 数据准备")
    print(f"   输入: {user_input}")
    print(f"   时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    # ---- Planner ----
    if is_fund:
        spec = run_fund_planner(user_input, _WORKSPACE_DIR)
    else:
        spec = run_planner(user_input, _WORKSPACE_DIR)

    if "error" in spec:
        print(f"\n❌ {spec['error']}")
        return spec
    ts_code = spec["ts_code"]
    name = spec["name"]
    asset_dir = _WORKSPACE_DIR / ts_code
    asset_type = spec.get("asset_type", "stock")

    # ---- Sprint 1: Tushare 数据 + 搜索任务 ----
    if asset_type == "fund":
        s1 = run_sprint1_fund(spec, _WORKSPACE_DIR)
    else:
        s1 = run_sprint1(spec, _WORKSPACE_DIR)
    if "error" in s1:
        print(f"\n⚠️  Sprint 1 数据抓取异常: {s1['error']}")

    # ---- Sprint 2: 报告撰写任务 ----
    if asset_type == "fund":
        s2 = run_sprint2_fund(spec, _WORKSPACE_DIR)
    else:
        s2 = run_sprint2(spec, _WORKSPACE_DIR)
    if "error" in s2:
        print(f"\n⚠️  Sprint 2 任务异常: {s2['error']}")

    # ---- Sprint 3: 质检任务 ----
    if asset_type == "fund":
        s3 = run_sprint3_fund(spec, _WORKSPACE_DIR)
    else:
        s3 = run_sprint3(spec, _WORKSPACE_DIR)
    if "error" in s3:
        print(f"\n⚠️  Sprint 3 任务异常: {s3['error']}")

    # ---- Evaluator: 验收任务 ----
    run_evaluator(spec, _WORKSPACE_DIR)

    # ---- 输出助手指令 ----
    prompt_suffix = "_fund" if asset_type == "fund" else ""
    print(f"\n{'='*60}")
    print(f"📋 数据准备完成！请复制以下指令给 CodeBuddy 助手：")
    print(f"{'='*60}")
    print(f"""
---
## DayOne Harness — 执行 LLM 任务 ({asset_label})

请为 **{name} ({ts_code})** 完成以下任务。工作目录: `{asset_dir}`

### Task 1: {'行业' if asset_type == 'stock' else '市场'}搜索 → search_notes.md
- 读取 `{asset_dir}/sprint1{prompt_suffix}_system_prompt.md`（系统提示）
- 读取 `{asset_dir}/sprint1_search_task.json`（任务上下文）
- 使用 web_search / web_fetch 工具搜索{'行业' if asset_type == 'stock' else '基金市场'}信息
- 将结果写入 `{asset_dir}/search_notes.md`

### Task 2: 报告撰写 → report_draft.md
- 读取 `{asset_dir}/sprint2{prompt_suffix}_system_prompt.md`
- 读取 `{asset_dir}/sprint2_report_task.json`
- 生成深度{'调研' if asset_type == 'stock' else '分析'}报告，写入 `{asset_dir}/report_draft.md`

### Task 3: 质检完善 → report_final.md
- 读取 `{asset_dir}/sprint3{prompt_suffix}_system_prompt.md`
- 读取 `{asset_dir}/sprint3_qc_task.json`
- 自查补全，写入 `{asset_dir}/report_final.md`

### Task 4: 验收 → eval_result.json
- 读取 `{asset_dir}/evaluator{prompt_suffix}_system_prompt.md`
- 读取 `{asset_dir}/evaluator_task.json`
- 验收，将 JSON 写入 `{asset_dir}/eval_result.json`

### Task 5: 如果验收通过
```
python harness.py --archive {ts_code}{' --fund' if asset_type == 'fund' else ''}
```
---
""")


# ============================================================
# 归档阶段
# ============================================================

def archive(ts_code: str, is_fund: bool = False):
    """
    归档最终报告到 03_市场调研/ + 更新研究日志
    """
    asset_dir = _WORKSPACE_DIR / ts_code
    asset_label = "基金" if is_fund else "个股"

    # 读取 spec
    spec_path = asset_dir / "spec.json"
    if not spec_path.exists():
        print(f"❌ spec.json 不存在: {spec_path}")
        return

    with open(spec_path, 'r', encoding='utf-8') as f:
        spec = json.load(f)

    name = spec["name"]
    report_dir = spec.get("report_dir", "基金/其他" if is_fund else "A股/综合")

    # 读取 eval
    eval_path = asset_dir / "eval_result.json"
    if not eval_path.exists():
        print(f"❌ eval_result.json 不存在，请先完成验收")
        return

    with open(eval_path, 'r', encoding='utf-8') as f:
        ev = json.load(f)

    if not ev.get("pass"):
        print(f"❌ 验收未通过 (评分: {ev.get('score')}/100)，无法归档")
        print(f"   未通过项: {ev.get('failed_items', [])}")
        return

    # 目标目录
    target_dir = _PROJECT_ROOT / "03_市场调研" / report_dir
    target_dir.mkdir(parents=True, exist_ok=True)

    # 文件名
    year_month = datetime.now().strftime("%Y%m")
    safe_code = ts_code.replace('.', '')
    if is_fund:
        filename = f"{name}_{safe_code}_基金分析_{year_month}.md"
    else:
        filename = f"{name}_{safe_code}_深度调研_{year_month}.md"
    target_path = target_dir / filename

    # 复制
    final_path = asset_dir / "report_final.md"
    if not final_path.exists():
        print(f"❌ report_final.md 不存在")
        return

    shutil.copy2(final_path, target_path)
    print(f"\n📁 报告已归档: {target_path}")
    print(f"   评分: {ev.get('score')}/100")

    # 更新研究日志
    _update_research_log(spec, target_path, ev.get("score", "N/A"), is_fund=is_fund)

    # 更新运行日志
    log_path = asset_dir / "run_log.md"
    log_lines = [
        f"# 运行日志 — {name} ({ts_code}) [{asset_label}]",
        f"- 归档时间: {datetime.now().isoformat()}",
        f"- 评分: {ev.get('score')}/100",
        f"- 归档路径: {target_path}",
    ]
    log_path.write_text("\n".join(log_lines) + "\n", encoding='utf-8')

    print(f"✅ 归档完成")


def _update_research_log(spec: dict, report_path: Path, score, is_fund: bool = False):
    """更新研究日志"""
    log_path = _PROJECT_ROOT / "05_学习与复盘" / "research_log.md"

    name = spec.get("name", "")
    ts_code = spec.get("ts_code", "")
    asset_label = "基金分析" if is_fund else "深度调研"

    # 尝试提取结论
    conclusion = "见报告"
    final_path = report_path
    if final_path.exists():
        text = final_path.read_text(encoding='utf-8')
        if is_fund:
            for kw in ['可买入', '可持有', '应替换', '应回避']:
                if kw in text:
                    conclusion = kw
                    break
        else:
            if '买入候选' in text:
                conclusion = '买入候选'
            elif '观察名单' in text:
                conclusion = '观察名单'
            elif '排除' in text:
                conclusion = '排除'

    relative = str(report_path.relative_to(_PROJECT_ROOT))
    entry = f"""
## {datetime.now().strftime('%Y-%m-%d')} | {name} ({ts_code}) {asset_label}

**研究触发**：Harness 自动触发
**核心结论**：{conclusion}
**评估评分**：{score}/100
**投资判断**：[{conclusion}]
**文件**：`{relative}`

---
"""
    existing = log_path.read_text(encoding='utf-8') if log_path.exists() else "# DayOne 研究日志\n\n"
    if f"## {datetime.now().strftime('%Y-%m-%d')} | {name}" not in existing:
        log_path.write_text(existing + entry, encoding='utf-8')
        print(f"📝 研究日志已更新: {log_path}")


# ============================================================
# CLI
# ============================================================

def main():
    # 归档模式
    if "--archive" in sys.argv:
        idx = sys.argv.index("--archive")
        is_fund = "--fund" in sys.argv
        if idx + 1 < len(sys.argv):
            ts_code = sys.argv[idx + 1]
            archive(ts_code, is_fund=is_fund)
        else:
            print("用法: python harness.py --archive <ts_code> [--fund]")
            print("示例: python harness.py --archive 002594.SZ")
            print("      python harness.py --archive 510300.OF --fund")
        return

    # 数据准备模式
    if len(sys.argv) < 2:
        print("用法:")
        print("  python harness.py <股票名称>               # 个股调研")
        print("  python harness.py --fund <基金名称或代码>   # 基金分析")
        print("  python harness.py --archive <ts_code> [--fund]  # 归档")
        print()
        print("示例:")
        print("  python harness.py 比亚迪")
        print("  python harness.py --fund 沪深300ETF")
        print("  python harness.py --fund 510300")
        print("  python harness.py --archive 002594.SZ")
        print("  python harness.py --archive 510300.OF --fund")
        return

    is_fund = sys.argv[1] == "--fund"
    if is_fund:
        if len(sys.argv) < 3:
            print("请提供基金名称或代码")
            print("示例: python harness.py --fund 沪深300ETF")
            return
        user_input = sys.argv[2]
    else:
        user_input = sys.argv[1]

    skip_search = "--skip-search" in sys.argv
    prepare(user_input, skip_search=skip_search, is_fund=is_fund)


if __name__ == "__main__":
    main()
