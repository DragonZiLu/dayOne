#!/usr/bin/env python3
"""
LLM 桥接工具 — 为 CodeBuddy 助手准备上下文

不使用外部 API，而是将 LLM 任务保存为标准格式文件。
CodeBuddy 助手读取任务文件后，使用自身能力（web_search/web_fetch/生成）完成工作。

任务文件格式:
- {task_name}_task.json  → 任务定义（system_prompt + user_message）
- {task_name}_done.json   → 完成标记
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Optional

HARNESS_DIR = Path(__file__).parent


# ============================================================
# Prompt 加载
# ============================================================

def load_prompt(prompt_name: str) -> str:
    """
    加载 prompts/ 目录下的 prompt 文件

    参数:
        prompt_name: 文件名（不含 .md 后缀），如 'sprint1', 'sprint2', 'sprint3', 'evaluator'

    返回:
        prompt 内容字符串
    """
    prompt_path = HARNESS_DIR / "prompts" / f"{prompt_name}.md"
    if not prompt_path.exists():
        raise FileNotFoundError(f"Prompt 文件不存在: {prompt_path}")
    return prompt_path.read_text(encoding='utf-8')


# ============================================================
# 任务管理
# ============================================================

def write_system_prompt(task_dir: Path, task_name: str) -> str:
    """
    将 prompt 文件复制到任务目录，返回内容
    """
    content = load_prompt(task_name)
    dest = task_dir / f"{task_name}_system_prompt.md"
    dest.write_text(content, encoding='utf-8')
    return content


def save_task_context(
    task_dir: Path,
    task_name: str,
    user_message: str,
    system_prompt: str = "",
) -> Path:
    """
    保存 LLM 任务上下文

    参数:
        task_dir: 任务目录（如 workspace/002594.SZ/）
        task_name: 任务名（如 'sprint1_search', 'sprint2_report', 'sprint3_qc', 'evaluator'）
        user_message: 用户消息（即需要 LLM 处理的内容）
        system_prompt: 系统提示（可空，默认从 prompts/ 加载）

    返回:
        保存的任务上下文 JSON 路径
    """
    task_path = task_dir / f"{task_name}_task.json"

    task = {
        "task_name": task_name,
        "created_at": datetime.now().isoformat(),
        "system_prompt": system_prompt,
        "user_message": user_message,
    }

    with open(task_path, 'w', encoding='utf-8') as f:
        json.dump(task, f, ensure_ascii=False, indent=2)

    print(f"   📋 任务已保存: {task_path}")
    return task_path


def mark_task_done(task_dir: Path, task_name: str, result: str):
    """
    标记任务完成，保存结果

    参数:
        task_dir: 任务目录
        task_name: 任务名
        result: LLM 生成的文本结果
    """
    done_path = task_dir / f"{task_name}_done.json"
    done = {
        "task_name": task_name,
        "completed_at": datetime.now().isoformat(),
        "result_preview": result[:200] + "..." if len(result) > 200 else result,
    }
    with open(done_path, 'w', encoding='utf-8') as f:
        json.dump(done, f, ensure_ascii=False, indent=2)


def check_task_done(task_dir: Path, task_name: str) -> bool:
    """检查任务是否已完成"""
    return (task_dir / f"{task_name}_done.json").exists()


# ============================================================
# Sprint 专用上下文构建器
# ============================================================

def build_sprint1_context(spec: dict, data: dict) -> str:
    """构建 Sprint 1 搜索任务的 user_message"""
    from generator import _format_financial_brief

    name = spec.get('name', '')
    ts_code = spec.get('ts_code', '')
    industry = spec.get('industry', '')
    hints = spec.get('focus_hints', [])
    fin_summary = _format_financial_brief(data.get("financial_summary", {}))

    return f"""请为以下股票进行行业调研：

## 股票信息
- 名称：{name}
- 代码：{ts_code}
- 行业：{industry}
- 市场：{spec.get('market', 'A股')}
- 重点关注：{', '.join(hints)}

## 财务数据摘要（来自 Tushare Pro API）
{fin_summary}

## 任务
使用 web_search 和 web_fetch 工具搜索上述股票所在行业的最新信息，按照 sprint1 prompt 的输出格式生成调研笔记，保存为 search_notes.md。

搜索要点：
1. 行业背景（近2年趋势、政策、供需）
2. 主要竞争对手（含当前 PE，必须标注来源和日期）
3. 近期重大事件（并购、新产品、监管、业绩预告）
4. 行业估值锚（可比公司 PE 范围）
"""


def build_sprint2_context(spec: dict, data: dict, search_notes: str) -> str:
    """构建 Sprint 2 报告撰写的 user_message"""
    from generator import _format_financial_detailed

    fin_summary = _format_financial_detailed(data)

    return f"""请为以下股票撰写深度调研报告：

## 股票基本信息
```json
{json.dumps(spec, ensure_ascii=False, indent=2)}
```

## 财务数据（来自 Tushare Pro API）
{fin_summary}

## 行业调研笔记
{search_notes}

## 任务
按照 sprint2_system_prompt.md 的要求，撰写完整的个股深度调研报告（Markdown格式），保存为 report_draft.md。

核心要求：
- 五大框架全部打分（费雪/霍华德马克斯/卡拉曼/西格尔/帕伯莱）
- 估值三视角（水位+中枢+同行+买卖区间）
- 所有财务数字必须标注「（来自Tushare）」
- 投资结论必须「买入候选/观察名单/排除」三选一
"""


def build_sprint3_context(
    spec: dict,
    data_path: str,
    draft: str,
    revision: str = "",
) -> str:
    """构建 Sprint 3 质检的 user_message"""
    data_json = ""
    if Path(data_path).exists():
        raw = Path(data_path).read_text(encoding='utf-8')
        data_json = raw[:3000]

    prefix = f"## 修订指令\n{revision}\n\n" if revision else ""

    return f"""{prefix}请对以下报告初稿进行质检和完善，保存为 report_final.md：

## 股票规格
```json
{json.dumps(spec, ensure_ascii=False)}
```

## 原始财务数据（用于核实数字）
```json
{data_json}
```

## 报告初稿
{draft}

## 任务
按照 sprint3_system_prompt.md 的清单逐项检查，发现问题立即补全。
"""


def build_evaluator_context(spec: dict, data: dict, report: str) -> str:
    """构建 Evaluator 验收的 user_message"""
    data_brief = {
        "basic_info": data.get("basic_info", {}),
        "financial_summary": data.get("financial_summary", {}),
    }
    data_json = json.dumps(data_brief, ensure_ascii=False, indent=2)

    return f"""请验收以下报告，按照 evaluator_system_prompt.md 的清单逐项判断：

## 股票信息
- 名称：{spec.get('name', '')}
- 代码：{spec.get('ts_code', '')}
- 行业：{spec.get('industry', '')}

## 财务数据（用于核实）
```json
{data_json[:3000]}
```

## 报告内容
{report[:40000]}

请返回 JSON 格式的验收结果。
"""


# ============================================================
# 基金专用上下文构建器（V1.0）
# ============================================================

def build_sprint1_fund_context(spec: dict, data: dict) -> str:
    """构建基金 Sprint 1 搜索任务的 user_message"""
    from generator import _format_fund_data_brief

    name = spec.get('name', '')
    ts_code = spec.get('ts_code', '')
    fund_type = spec.get('fund_type', '')
    hints = spec.get('focus_hints', [])
    fund_brief = _format_fund_data_brief(data)

    return f"""请为以下基金进行市场调研：

## 基金信息
- 名称：{name}
- 代码：{ts_code}
- 类型：{fund_type}
- 管理公司：{spec.get('management', '')}
- 重点关注：{', '.join(hints)}

## 基金数据摘要（来自 Tushare Pro API）
{fund_brief}

## 任务
使用 web_search 和 web_fetch 工具搜索该基金的市场口碑、同类排名和近期重大变化，按照 sprint1_fund_system_prompt.md 的输出格式生成调研笔记，保存为 search_notes.md。

搜索要点：
1. 同类基金排名与对比（近1年/3年/5年回报，费率对比）
2. 基金经理/公司的市场口碑
3. 近期重大变化（规模、策略、费率调整）
4. 博格视角检验（是否有更便宜的替代品？是否处于市场热推状态？）
"""


def build_sprint2_fund_context(spec: dict, data: dict, search_notes: str) -> str:
    """构建基金 Sprint 2 报告撰写的 user_message"""
    from generator import _format_fund_data_brief

    fund_brief = _format_fund_data_brief(data)

    return f"""请为以下基金撰写深度分析报告：

## 基金基本信息
```json
{json.dumps(spec, ensure_ascii=False, indent=2)}
```

## 基金数据（来自 Tushare Pro API）
{fund_brief}

## 市场调研笔记
{search_notes}

## 任务
按照 sprint2_fund_system_prompt.md 的要求，撰写完整的基金深度分析报告（Markdown格式），保存为 report_draft.md。

核心要求：
- F1-F6 六模块全部打分（/10 + 加权总分 /60）
- 10 年成本吞噬模拟（本基金 vs 最低费率替代品，这是博格最核心的武器）
- 替代品测试（标注最便宜的同类替代品名称+代码+费率）
- 所有数字必须标注来源「（来自 Tushare）」或「（来自网页搜索，日期）」
- 投资结论必须「可买入/可持有/应替换/应回避」四选一
- 如果 TER > 1.50%，必须明确标注「博格建议淘汰」
"""


def build_sprint3_fund_context(
    spec: dict,
    data_path: str,
    draft: str,
    revision: str = "",
) -> str:
    """构建基金 Sprint 3 质检的 user_message"""
    data_json = ""
    if Path(data_path).exists():
        raw = Path(data_path).read_text(encoding='utf-8')
        data_json = raw[:3000]

    prefix = f"## 修订指令\n{revision}\n\n" if revision else ""

    return f"""{prefix}请对以下基金报告初稿进行质检和完善，保存为 report_final.md：

## 基金规格
```json
{json.dumps(spec, ensure_ascii=False)}
```

## 原始基金数据（用于核实数字）
```json
{data_json}
```

## 报告初稿
{draft}

## 任务
按照 sprint3_fund_system_prompt.md 的清单逐项检查，发现问题立即补全。

特别注意：
- 10年成本吞噬模拟是否完成？
- 替代品测试是否完成？
- F1-F6 六模块是否全部打分？
"""


def build_evaluator_fund_context(spec: dict, data: dict, report: str) -> str:
    """构建基金 Evaluator 验收的 user_message"""
    data_brief = {
        "basic_info": data.get("basic_info", {}),
        "nav_summary": data.get("nav_summary", {}),
        "portfolio_top5": data.get("portfolio", [])[:5],
    }
    data_json = json.dumps(data_brief, ensure_ascii=False, indent=2)

    return f"""请验收以下基金报告，按照 evaluator_fund_system_prompt.md 的清单逐项判断：

## 基金信息
- 名称：{spec.get('name', '')}
- 代码：{spec.get('ts_code', '')}
- 类型：{spec.get('fund_type', '')}

## 基金数据（用于核实）
```json
{data_json[:3000]}
```

## 报告内容
{report[:40000]}

请返回 JSON 格式的验收结果。
"""
