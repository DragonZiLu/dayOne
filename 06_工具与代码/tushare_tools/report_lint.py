#!/usr/bin/env python3
"""研究报告版式检查器（Report Lint）

目的：防止「同样说按 V3.3 模板写，但生成出来的报告结构各不相同」。
以 `宁德时代_300750_深度调研_202612.md` 为版式基准样本，
检查一份个股深度调研报告是否具备 12 节骨架、六大师打分、V4-8a 证伪、
同行横向表、口径声明，以及是否残留未填写占位符。

用法：
  python3 report_lint.py <报告.md> [更多报告...]
  python3 report_lint.py --recent 202612        # 检查当月全部 *_深度调研_*.md
  python3 report_lint.py --all                  # 检查全部 *_深度调研_*.md
  python3 report_lint.py --all --warn-only      # 只报告不阻断（老报告追溯用）

退出码：0 = 全部通过；1 = 有报告缺失必需章节或含未填占位符。
"""
import argparse
import re
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]  # dayOne/
_REPORT_DIR = _ROOT / "03_市场调研"

# (名称, 正则, 是否必需)
REQUIRED = [
    ("报告标题（# …深度调研报告）", r"^#\s+.*深度调研报告", True),
    ("分析基准日 / 数据来源", r"基准日[\s\S]{0,200}数据来源|数据来源[\s\S]{0,200}基准日", True),
    ("核心结论先行（Executive Summary）", r"核心结论先行|Executive Summary", True),
    ("分析前置：信息丰富度", r"分析前置|信息丰富度", True),
    ("Stock X-Ray 定量透视卡", r"Stock X-Ray|X-Ray", True),
    ("快速否决清单（8 条红线）", r"快速否决清单", True),
    ("一、公司核心定位", r"^##\s*一、", True),
    ("二、财务核心", r"^##\s*二、", True),
    ("单季反解（Q3 = 9M − H1）", r"单季反解", True),
    ("ROE 与杜邦拆解", r"杜邦", True),
    ("负债率与财务安全性", r"财务安全性", True),
    ("分红与股东回报", r"分红", True),
    ("5 年 FCF / 企业价值（EV）", r"FCF\s*(/|与)?\s*(企业价值|EV)", True),
    ("三、核心护城河", r"^##\s*三、", True),
    ("系统动力学 R/B 回路", r"系统动力学|增强回路", True),
    ("四、管理层与资本配置", r"^##\s*四、", True),
    ("五、五大外部冲击", r"^##\s*五、", True),
    ("六、芒格逆向检验", r"^##\s*六、", True),
    ("七、利他主义透镜", r"^##\s*七、", True),
    ("八、估值定价", r"^##\s*八、", True),
    ("当前估值水位（TTM vs 前瞻）", r"估值水位", True),
    ("同行估值与盈利质量横向对比", r"同行[\s\S]{0,40}(估值|对比)[\s\S]{0,20}(盈利|质量)|同行估值", True),
    ("三情景估值与概率加权", r"三情景", True),
    ("买入 / 持有 / 减仓区间", r"买入\s*/\s*持有|买入区间|操作区间", True),
    ("V4-8a 机械证伪触发器", r"V4-8a|机械证伪", True),
    ("九、大师框架综合评分", r"^##\s*九、", True),
    ("十、镜子测试", r"镜子测试", True),
    ("十一、核心总结", r"^##\s*十一、", True),
    ("附录 A：横向对比标准表头", r"^##\s*附录\s*A", True),
    ("数据/口径声明", r"口径[\s\S]{0,20}声明|口径与数据声明|数据与口径", False),
]

# 六大必需（CLAUDE.md §3.1 Step 4）+ 两位可选（哲学库有、但不在标准评分表内）
MASTERS_REQUIRED = ["费雪", "霍华德", "卡拉曼", "西格尔", "帕伯莱", "多尔西"]
MASTERS_OPTIONAL = ["林奇", "邓普顿"]

# 章节出现顺序（按 §一~§十一 + 附录 A），出现逆序视为版式漂移
ORDER = [
    ("一", r"^##\s*一、"),
    ("二", r"^##\s*二、"),
    ("三", r"^##\s*三、"),
    ("四", r"^##\s*四、"),
    ("五", r"^##\s*五、"),
    ("六", r"^##\s*六、"),
    ("七", r"^##\s*七、"),
    ("八", r"^##\s*八、"),
    ("九", r"^##\s*九、"),
    ("十", r"^##\s*十、"),
    ("十一", r"^##\s*十一、"),
    ("附录A", r"^##\s*附录\s*A"),
]

PLACEHOLDERS = ["＿＿", "____", "TBD", "待补", "待填", "此处填", "（待定）"]
MIN_CHARS = 6000
MIN_YI = 10  # 至少出现 10 次「亿」，防止空泛报告

# 2026-12-16 起新增的第四节「资本配置与迂回生产」模块。
# 老报告不追溯：仅当报告分析基准日 >= 2026-12-16，或其正文已声明采用
# 「迂回生产 / 五去向 / 终审诊断卡」新结构时才强制检查，否则仅列为警告。
REQUIRED_V34 = [
    ("五去向增量资本配置解剖", r"五去向", True),
    ("行业资本周期象限（CCI × ΔHHI）", r"CCI[\s\S]{0,30}(象限|ΔHHI)|资本周期象限", True),
    ("六道生死硬闸", r"六道生死硬闸", True),
    ("资本配置终审诊断卡", r"终审诊断卡|One-Page Scorecard", True),
]
V34_EFFECTIVE_DATE = "2026-12-16"


def lint(path: Path, warn_only: bool) -> tuple[bool, list[str], list[str]]:
    text = path.read_text(encoding="utf-8")
    errors: list[str] = []
    warns: list[str] = []

    for name, pattern, required in REQUIRED:
        if not re.search(pattern, text, re.MULTILINE):
            (errors if required else warns).append(f"缺少：{name}")

    # 第四节新结构：按分析基准日或显式声明决定是否强制
    date_match = re.search(r"基准日[：:\s]*(\d{4}-\d{2}-\d{2})", text)
    report_date = date_match.group(1) if date_match else ""
    enforce_v34 = (
        report_date >= V34_EFFECTIVE_DATE
        or "迂回生产" in text
        or "五去向" in text
        or "终审诊断卡" in text
    )
    for name, pattern, _ in REQUIRED_V34:
        if not re.search(pattern, text, re.MULTILINE):
            if enforce_v34:
                errors.append(f"缺少：{name}（2026-12-16 起新版第四节）")
            else:
                warns.append(f"缺少（旧版豁免）：{name}")

    for m in MASTERS_REQUIRED:
        if m not in text:
            errors.append(f"缺少大师框架：{m}")
    for m in MASTERS_OPTIONAL:
        if m not in text:
            warns.append(f"未引用（可选）大师：{m}")

    # 顺序检查
    last_pos, last_name = -1, ""
    for name, pattern in ORDER:
        mt = re.search(pattern, text, re.MULTILINE)
        if not mt:
            continue
        pos = mt.start()
        if pos < last_pos:
            errors.append(f"章节顺序错误：§{name} 出现在 §{last_name} 之前")
        last_pos, last_name = pos, name

    for ph in PLACEHOLDERS:
        if ph in text:
            errors.append(f"残留未填占位符：{ph}")

    if len(text) < MIN_CHARS:
        errors.append(f"正文过短：{len(text)} 字符 < {MIN_CHARS}（疑似模板未展开）")
    if text.count("亿") < MIN_YI:
        warns.append(f"「亿」出现仅 {text.count('亿')} 次，量化密度偏低")

    if "stock_xray" not in text and "Stock X-Ray" not in text:
        warns.append("未引用 Stock X-Ray 结果")
    if "financial_rigor" not in text:
        warns.append("未声明 financial_rigor.py 验算")

    ok = not errors
    return ok, errors, warns


def main() -> int:
    ap = argparse.ArgumentParser(description="dayOne 调研报告版式检查器")
    ap.add_argument("paths", nargs="*", help="报告文件路径")
    ap.add_argument("--recent", help="检查含该年月（如 202612）的全部深度调研")
    ap.add_argument("--v33", action="store_true", help="仅检查声明为 V3.3 决策增强版的新报告（老报告不追溯）")
    ap.add_argument("--all", action="store_true", help="检查全部深度调研报告")
    ap.add_argument("--warn-only", action="store_true", help="只报告不阻断（退出码恒为 0）")
    args = ap.parse_args()

    files: list[Path] = [Path(p) for p in args.paths]
    if args.all or args.recent or args.v33:
        pattern = "*_深度调研_*.md"
        for f in sorted(_REPORT_DIR.rglob(pattern)):
            if args.recent and args.recent not in f.name:
                continue
            if args.v33:
                try:
                    txt = f.read_text(encoding="utf-8")
                except Exception:
                    continue
                if "Stock X-Ray" not in txt or "## 🚦" not in txt:
                    continue
            files.append(f)
    if not files:
        print("没有找到待检查的报告。用法: report_lint.py <报告.md> | --recent 202612 | --all")
        return 2

    failed = 0
    for f in files:
        if not f.exists():
            print(f"❌ {f}  文件不存在")
            failed += 1
            continue
        ok, errors, warns = lint(f, args.warn_only)
        status = "✅ PASS" if ok else "❌ FAIL"
        print(f"\n{status}  {f.relative_to(_ROOT) if f.is_relative_to(_ROOT) else f}")
        for e in errors:
            print(f"   - {e}")
        for w in warns:
            print(f"   ⚠ {w}")
        if not ok:
            failed += 1

    print(f"\n汇总：{len(files)} 份报告，{len(files) - failed} 通过，{failed} 未通过")
    return 0 if (args.warn_only or failed == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
