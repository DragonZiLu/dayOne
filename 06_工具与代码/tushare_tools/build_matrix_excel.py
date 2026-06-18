"""生成最终护城河分类矩阵 Excel"""
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from pathlib import Path

INPUT_CSV = Path(__file__).parent.parent.parent / "03_市场调研" / "ZZ800_护城河分类明细_202606.csv"
OUTPUT_XLSX = Path(__file__).parent.parent.parent / "03_市场调研" / "ZZ800护城河分类矩阵_202606.xlsx"

df = pd.read_csv(INPUT_CSV)
df = df.sort_values(["sw_industry", "fcf_ev"], ascending=[True, False])

MOAT_ORDER = ["极宽", "宽", "窄", "无"]
MOAT_COLORS = {
    "极宽": "1B5E20",
    "宽": "2E7D32",
    "窄": "FF8F00",
    "无": "C62828",
}

# ── Create workbook ──
wb = Workbook()

hdr_font = Font(bold=True, size=11)
hdr_fill = PatternFill("solid", fgColor="1A237E")
hdr_font_w = Font(bold=True, size=11, color="FFFFFF")
thin_border = Border(
    left=Side(style="thin"), right=Side(style="thin"),
    top=Side(style="thin"), bottom=Side(style="thin")
)

# ── Sheet 1: 交叉矩阵 ──
ws1 = wb.active
ws1.title = "护城河×行业交叉矩阵"

pivot = pd.crosstab(df["sw_industry"], df["moat"])
for m in MOAT_ORDER:
    if m not in pivot.columns:
        pivot[m] = 0
pivot = pivot[MOAT_ORDER]
pivot["合计"] = pivot.sum(axis=1)
pivot = pivot.sort_values("合计", ascending=False)

ws1.cell(row=1, column=1, value="ZZ800 护城河 × 申万一级行业交叉矩阵").font = Font(bold=True, size=14)
ws1.cell(row=2, column=1, value="数据日期: 2026-06-15 | 共338只 | 80个申万一级行业").font = Font(italic=True, size=10, color="666666")
ws1.merge_cells("A1:F1")

start_row = 4
headers = ["申万行业"] + MOAT_ORDER + ["合计"]
for c, h in enumerate(headers, 1):
    cell = ws1.cell(row=start_row, column=c, value=h)
    cell.font = hdr_font_w
    cell.fill = hdr_fill
    cell.alignment = Alignment(horizontal="center")
    cell.border = thin_border

row = start_row + 1
for industry, row_data in pivot.iterrows():
    ws1.cell(row=row, column=1, value=industry).border = thin_border
    for c, m in enumerate(MOAT_ORDER, 2):
        val = row_data[m]
        cell = ws1.cell(row=row, column=c, value=val)
        cell.border = thin_border
        cell.alignment = Alignment(horizontal="center")
        if val > 0:
            cell.fill = PatternFill("solid", fgColor=MOAT_COLORS[m] + "40")
    ws1.cell(row=row, column=len(headers), value=row_data["合计"]).border = thin_border
    row += 1

row += 1
ws1.cell(row=row, column=1, value="合计").font = Font(bold=True)
for c, m in enumerate(MOAT_ORDER, 2):
    total = pivot[m].sum()
    cell = ws1.cell(row=row, column=c, value=total)
    cell.font = Font(bold=True)
    cell.alignment = Alignment(horizontal="center")
ws1.cell(row=row, column=len(headers), value=pivot["合计"].sum()).font = Font(bold=True)

for c in range(1, len(headers)+1):
    ws1.column_dimensions[get_column_letter(c)].width = 14
ws1.column_dimensions['A'].width = 18

# ── Sheet 2: 全量明细 ──
ws2 = wb.create_sheet("全量338只明细")
detail_headers = ["排名", "代码", "名称", "申万行业", "FCF/EV%", "层级", "护城河",
                   "费雪", "霍华德", "卡拉曼", "西格尔", "帕伯莱", "平均", "结论", "来源"]

for c, h in enumerate(detail_headers, 1):
    cell = ws2.cell(row=1, column=c, value=h)
    cell.font = hdr_font_w
    cell.fill = hdr_fill
    cell.border = thin_border

rank = 1
for _, r in df.iterrows():
    row = rank + 1
    values = [rank, r["code"], r["name"], r["sw_industry"], f'{r["fcf_ev"]:.1f}%',
              r["tier"], r["moat"], r["费雪"], r["霍华德马克斯"], r["卡拉曼"],
              r["西格尔"], r["帕伯莱"], r["avg"], r["conclusion"], r["source"]]
    for c, v in enumerate(values, 1):
        cell = ws2.cell(row=row, column=c, value=v)
        cell.border = thin_border
        if c == 7:  # moat column
            moat = str(v)
            if moat in MOAT_COLORS:
                cell.fill = PatternFill("solid", fgColor=MOAT_COLORS[moat])
                cell.font = Font(color="FFFFFF", bold=True)
    rank += 1

for c in range(1, len(detail_headers)+1):
    ws2.column_dimensions[get_column_letter(c)].width = 13
ws2.column_dimensions['B'].width = 14
ws2.column_dimensions['C'].width = 12
ws2.column_dimensions['D'].width = 16
ws2.column_dimensions['N'].width = 14

ws2.auto_filter.ref = f"A1:{get_column_letter(len(detail_headers))}{len(df)+1}"

# ── Sheet 3: 统计 ──
ws3 = wb.create_sheet("统计汇总")
ws3.cell(row=1, column=1, value="护城河分类统计").font = Font(bold=True, size=14)

ws3.cell(row=3, column=1, value="等级").font = hdr_font
ws3.cell(row=3, column=2, value="数量").font = hdr_font
ws3.cell(row=3, column=3, value="占比").font = hdr_font

for i, m in enumerate(MOAT_ORDER):
    cnt = len(df[df["moat"] == m])
    ws3.cell(row=4+i, column=1, value=m).font = Font(bold=True, color=MOAT_COLORS[m])
    ws3.cell(row=4+i, column=2, value=cnt)
    ws3.cell(row=4+i, column=3, value=f"{cnt/len(df)*100:.1f}%")

ws3.cell(row=8, column=1, value="合计").font = Font(bold=True)
ws3.cell(row=8, column=2, value=len(df))

ws3.cell(row=10, column=1, value="平均五大师打分").font = hdr_font
for i, m in enumerate(MOAT_ORDER):
    avg = df[df["moat"] == m]["avg"].mean()
    ws3.cell(row=11+i, column=1, value=m).font = Font(bold=True, color=MOAT_COLORS[m])
    ws3.cell(row=11+i, column=2, value=round(avg, 1))

# T1 统计
ws3.cell(row=17, column=1, value="层级统计").font = hdr_font
ws3.cell(row=18, column=1, value="T1 (行业Top 3)")
ws3.cell(row=18, column=2, value=len(df[df["tier"]=="T1"]))
ws3.cell(row=19, column=1, value="T2 (4-10名)")
ws3.cell(row=19, column=2, value=len(df[df["tier"]=="T2"]))
ws3.cell(row=20, column=1, value="T3 (11名+)")  
ws3.cell(row=20, column=2, value=len(df[df["tier"]=="T3"]))

wb.save(OUTPUT_XLSX)
print(f"✅ Excel 已保存: {OUTPUT_XLSX}")
print(f"  Sheet 1: 护城河×行业交叉矩阵 ({len(pivot)} 行业)")
print(f"  Sheet 2: 全量{len(df)}只明细")
print(f"  Sheet 3: 统计汇总")
