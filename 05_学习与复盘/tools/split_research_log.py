#!/usr/bin/env python3
"""按季度拆分 research_log.md，主文件保留 2026-12 起记录（约最近一个月）。

用法：
    python3 05_学习与复盘/tools/split_research_log.py

规则：
- 以 `## YYYY-MM-DD` 作为条目边界，条目内容原样保留（仅重排顺序与修正旧目录路径）。
- 2026-12-01 及之后的条目留在主文件；更早条目按季度归档。
- 各分卷按日期升序；主文件末尾生成「全局方法论索引」。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOG = ROOT / "05_学习与复盘" / "research_log.md"

MAIN_FROM = "2026-12-01"
ARCHIVES = [
    ("research_log_2026Q2.md", "2026-05-01", "2026-06-30", "2026Q2", "2026-05 ~ 2026-06"),
    ("research_log_2026Q3.md", "2026-07-01", "2026-09-30", "2026Q3", "2026-07 ~ 2026-09"),
    ("research_log_2026Q4.md", "2026-10-01", "2026-11-30", "2026Q4", "2026-10 ~ 2026-11"),
]

PATH_FIXES = [
    ("03_市场调研/A股/食品/", "03_市场调研/A股/食品饮料/"),
    ("A股/食品/", "A股/食品饮料/"),
    ("03_市场调研/A股/港口/", "03_市场调研/A股/航运港口/"),
    ("A股/港口/", "A股/航运港口/"),
    ("03_市场调研/A股/煤炭开采/", "03_市场调研/A股/煤炭/"),
    ("A股/煤炭开采/", "A股/煤炭/"),
    ("03_市场调研/A股/汽车配件/", "03_市场调研/A股/汽车零部件/"),
    ("A股/汽车配件/", "A股/汽车零部件/"),
    ("03_市场调研/A股/医药流通/", "03_市场调研/A股/医药商业/"),
    ("A股/医药流通/", "A股/医药商业/"),
    ("03_市场调研/A股/电信运营商/", "03_市场调研/A股/电信运营/"),
    ("A股/电信运营商/", "A股/电信运营/"),
    ("03_市场调研/A股/农业综合/", "03_市场调研/A股/农业/"),
    ("A股/农业综合/", "A股/农业/"),
    ("03_市场调研/A股/家居纺织/", "03_市场调研/A股/家居用品/"),
    ("A股/家居纺织/", "A股/家居用品/"),
    ("03_市场调研/A股/有色/", "03_市场调研/A股/有色金属/"),
    ("A股/有色/", "A股/有色金属/"),
    ("03_市场调研/A股/03_科技板块/", "03_市场调研/A股/科技板块/"),
    ("A股/03_科技板块/", "A股/科技板块/"),
    ("03_市场调研/A股/科技/", "03_市场调研/A股/科技板块/"),
    ("A股/科技/", "A股/科技板块/"),
    ("03_市场调研/A股/02_家电/", "03_市场调研/A股/家用电器/"),
    ("A股/02_家电/", "A股/家用电器/"),
]

ENTRY_RE = re.compile(r"^## (\d{4}-\d{2}-\d{2})")
STRAY_TITLE = "# 知识库研究日志"


def fix_paths(text: str) -> str:
    for old, new in PATH_FIXES:
        text = text.replace(old, new)
    return text


def split_entries(text: str):
    lines = text.splitlines(keepends=True)
    blocks = []
    current = None
    for line in lines:
        m = ENTRY_RE.match(line)
        if m:
            if current:
                blocks.append(current)
            current = {"date": m.group(1), "lines": [line]}
        elif current:
            current["lines"].append(line)
    if current:
        blocks.append(current)

    for block in blocks:
        cleaned = [ln for ln in block["lines"] if ln.strip() != STRAY_TITLE]
        while cleaned and not cleaned[-1].strip():
            cleaned.pop()
        block["text"] = fix_paths("".join(cleaned).rstrip() + "\n")
    return blocks


def render_archive(name: str, title: str, span: str, blocks) -> str:
    head = (
        f"# 研究日志归档 · {title}\n\n"
        f"> 覆盖区间：{span}；自 `research_log.md` 拆分归档（2026-12-12），共 {len(blocks)} 条，按日期升序。\n"
        "> 新记录请继续写入 `research_log.md`，本文件只读。\n\n---\n\n"
    )
    return head + "\n".join(b["text"].rstrip() + "\n" for b in blocks)


def main() -> int:
    if not LOG.exists():
        print(f"missing {LOG}")
        return 1
    existing = [LOG.parent / name for name, *_ in ARCHIVES if (LOG.parent / name).exists()]
    if existing:
        print("archive files already exist, restore research_log.md from backup first:")
        for p in existing:
            print(f"  {p.name}")
        return 3
    text = fix_paths(LOG.read_text(encoding="utf-8"))
    blocks = split_entries(text)
    total = len(blocks)
    print(f"parsed entries: {total}")

    groups = {name: [] for name, *_ in ARCHIVES}
    main_blocks = []
    for b in blocks:
        placed = False
        for name, start, end, *_ in ARCHIVES:
            if start <= b["date"] <= end:
                groups[name].append(b)
                placed = True
                break
        if not placed:
            main_blocks.append(b)

    main_blocks.sort(key=lambda b: b["date"])
    for name, *_ in ARCHIVES:
        groups[name].sort(key=lambda b: b["date"])

    archive_written = 0
    index_rows = []
    index_items = []
    for name, start, end, title, span in ARCHIVES:
        selected = groups[name]
        if not selected:
            continue
        (LOG.parent / name).write_text(
            render_archive(name, title, span, selected), encoding="utf-8"
        )
        archive_written += len(selected)
        index_rows.append((name, span, len(selected)))
        for b in selected:
            if "方法论沉淀" in b["text"]:
                heading = b["text"].splitlines()[0].lstrip("#").strip()
                if "|" in heading:
                    heading = heading.split("|", 1)[1].strip()
                index_items.append((b["date"], heading, name))

    lines = [
        "# 知识库研究日志",
        "",
        f"> 每次完成较重要的研究后追加一条记录。本文件仅保留 {MAIN_FROM} 起的记录（{len(main_blocks)} 条）；",
        "> 历史记录按季度归档，见下方索引。新记录请直接追加到本文件末尾。",
        "",
        "## 归档索引",
        "",
        "| 分卷 | 覆盖区间 | 条目数 |",
        "|---|---|---:|",
    ]
    for name, span, count in index_rows:
        lines.append(f"| [{name}]({name}) | {span} | {count} |")
    lines += ["", "---", ""]
    lines.append("\n\n".join(b["text"].rstrip() for b in main_blocks))
    lines += ["", "---", "", "## 全局方法论索引", ""]
    lines.append("> 从各分卷中自动汇总含「方法论沉淀」的条目，便于复用。")
    lines.append("")
    for date, heading, name in sorted(index_items):
        lines.append(f"- {date} | {heading}（见 [{name}]({name})）")
    LOG.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")

    print(f"archived: {archive_written}; main: {len(main_blocks)}; index items: {len(index_items)}")
    if archive_written + len(main_blocks) != total:
        print("ERROR: entry count mismatch")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
