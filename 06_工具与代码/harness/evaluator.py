#!/usr/bin/env python3
"""
Evaluator Agent — 保存验收任务

LLM 验收工作由 CodeBuddy 助手完成。
"""

import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any

_HARNESS_DIR = Path(__file__).parent
sys.path.insert(0, str(_HARNESS_DIR))

from llm_client import save_task_context, write_system_prompt


def run_evaluator(spec: Dict[str, Any], workspace_dir: Path) -> Dict[str, Any]:
    """
    保存 Evaluator 验收任务（自动判断资产类型：股票/基金）
    """
    ts_code = spec["ts_code"]
    name = spec["name"]
    asset_type = spec.get("asset_type", "stock")
    asset_dir = workspace_dir / ts_code

    print(f"\n{'='*60}")
    print(f"⚖️  Evaluator: 准备验收 — {name} ({ts_code}) [{asset_type}]")
    print(f"{'='*60}")

    # 检查文件
    final_path = asset_dir / "report_final.md"
    data_path = asset_dir / "data.json"

    if not final_path.exists():
        print(f"   ⚠️  report_final.md 不存在")
        return {
            "pass": False,
            "error": "report_final.md 不存在",
            "eval_time": datetime.now().isoformat(),
        }

    report = final_path.read_text(encoding='utf-8')
    with open(data_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # 根据资产类型选择不同的 prompt 和 context builder
    if asset_type == "fund":
        write_system_prompt(asset_dir, "evaluator_fund")
        from llm_client import build_evaluator_fund_context
        user_msg = build_evaluator_fund_context(spec, data, report)
    else:
        write_system_prompt(asset_dir, "evaluator")
        from llm_client import build_evaluator_context
        user_msg = build_evaluator_context(spec, data, report)

    save_task_context(asset_dir, "evaluator", user_msg)

    print(f"\n⏸️  Evaluator 任务已保存，等待 CodeBuddy 助手验收")

    return {
        "status": "pending",
        "eval_time": datetime.now().isoformat(),
    }


if __name__ == "__main__":
    print("Evaluator 由 harness.py 调用")
