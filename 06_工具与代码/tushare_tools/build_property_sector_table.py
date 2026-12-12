#!/usr/bin/env python3
"""港股物业板块横向对比表生成器
从 cache/property_sector_all_financials.json 提取 6 家 2021-2025 关键指标，
输出 CSV + Markdown 表，覆盖 V2 决策树两个判定指标：
- 基础物管毛利率 3 年趋势（用综合毛利率近似，年报正文细分毛利率待 Stage 2 补）
- 收现/收入比 3 年趋势（OCF近似 / 销售商品收到的现金若有则用）
"""
import json
import pandas as pd
from pathlib import Path

CACHE = Path(__file__).resolve().parent / "cache"
data = json.loads((CACHE / "property_sector_all_financials.json").read_text())

YEARS = ["2021-12-31", "2022-12-31", "2023-12-31", "2024-12-31", "2025-12-31"]


def get_df(d, key):
    """从公司字典取某报表的 DataFrame"""
    raw = d.get(key, {})
    df = pd.DataFrame(raw)
    if df.empty:
        return pd.DataFrame()
    return df.sort_index()


records = []  # 每行一家公司一年

for code, d in data.items():
    name = d["name"]
    ic = get_df(d, "income_annual_yi")
    bs = get_df(d, "balancesheet_annual_yi")
    cf = get_df(d, "cashflow_annual_yi")

    for y in YEARS:
        if ic is None or y not in ic.index:
            continue
        rec = {"公司": name, "代码": code, "年度": y[:4]}

        # 利润表
        rec["营收"] = ic.at[y, "营业额"] if "营业额" in ic.columns else None
        rec["毛利"] = ic.at[y, "毛利"] if "毛利" in ic.columns else None
        rec["归母净利润"] = ic.at[y, "归母净利润"] if "归母净利润" in ic.columns else None
        rec["净利润"] = ic.at[y, "净利润"] if "净利润" in ic.columns else None
        rec["毛利率%"] = round(rec["毛利"] / rec["营收"] * 100, 2) if rec.get("毛利") and rec.get("营收") else None

        # 资产负债表
        if not bs.empty and y in bs.index:
            rec["应收账款"] = bs.at[y, "应收帐款"] if "应收帐款" in bs.columns else None
            rec["货币资金"] = bs.at[y, "现金及等价物"] if "现金及等价物" in bs.columns else None
            rec["短期存款"] = bs.at[y, "短期存款"] if "短期存款" in bs.columns else None
            rec["总资产"] = bs.at[y, "总资产"] if "总资产" in bs.columns else None
            rec["净资产"] = bs.at[y, "净资产"] if "净资产" in bs.columns else None
            rec["总负债"] = bs.at[y, "总负债"] if "总负债" in bs.columns else None
            rec["短期贷款"] = bs.at[y, "短期贷款"] if "短期贷款" in bs.columns else None
            rec["合同负债_流动"] = bs.at[y, "合同负债_流动"] if "合同负债_流动" in bs.columns else None
            # 应收/营收
            if rec.get("应收账款") and rec.get("营收"):
                rec["应收/营收%"] = round(rec["应收账款"] / rec["营收"] * 100, 2)

        # 现金流量表
        if not cf.empty and y in cf.index:
            rec["OCF"] = cf.at[y, "经营业务现金净额_OCF"] if "经营业务现金净额_OCF" in cf.columns else None
            rec["CAPEX"] = cf.at[y, "CAPEX_合计"] if "CAPEX_合计" in cf.columns else None
            rec["FCF"] = cf.at[y, "FCF"] if "FCF" in cf.columns else None
            rec["销售收现"] = cf.at[y, "销售商品提供劳务收到的现金"] if "销售商品提供劳务收到的现金" in cf.columns else None
            # OCF/净利润
            if rec.get("OCF") and rec.get("净利润"):
                rec["OCF/净利润"] = round(rec["OCF"] / rec["净利润"], 2)
            # 收现/收入比（若销售收现科目有值）
            if rec.get("销售收现") and rec.get("营收"):
                rec["收现/收入"] = round(rec["销售收现"] / rec["营收"], 2)

        records.append(rec)

df = pd.DataFrame(records)

# 保存 CSV
csv_out = CACHE / "property_sector_compare_table.csv"
df.to_csv(csv_out, index=False)
print(f"✅ CSV: {csv_out}")

# 打印汇总（按公司分组）
print("\n" + "=" * 100)
print("港股物业板块横向对比表（2021-2025，单位：亿元，人民币）")
print("=" * 100)
cols_show = ["公司", "年度", "营收", "毛利", "毛利率%", "归母净利润", "OCF", "OCF/净利润",
             "应收账款", "应收/营收%", "货币资金", "净资产", "FCF"]
print(df[cols_show].to_string(index=False))

# 输出 Markdown 表
md_lines = []
md_lines.append("# 港股物业板块横向对比表（2021-2025）\n")
md_lines.append("> 单位：亿元人民币（原始财报为港元，akshare 接口已按报告币种提取，需注意部分公司以人民币为报告币种）\n")
md_lines.append("\n## 综合财务对比\n")
md_lines.append(df[cols_show].to_markdown(index=False))
md_lines.append("\n\n## V2 关键判定指标\n")
# 基础毛利率 3 年趋势（用综合毛利率近似）
gm = df.pivot(index="公司", columns="年度", values="毛利率%")
md_lines.append("\n### 综合毛利率 3 年趋势（%）\n")
md_lines.append(gm.to_markdown())
md_lines.append("\n\n### OCF/净利润（<1 说明在垫资）\n")
ocf_np = df.pivot(index="公司", columns="年度", values="OCF/净利润")
md_lines.append(ocf_np.to_markdown())
md_lines.append("\n\n### 应收/营收（%）\n")
ar_rev = df.pivot(index="公司", columns="年度", values="应收/营收%")
md_lines.append(ar_rev.to_markdown())
if "收现/收入" in df.columns:
    md_lines.append("\n\n### 收现/收入比（V2 死亡螺旋判定，<0.95 且下滑=恶化）\n")
    cs_rev = df.pivot(index="公司", columns="年度", values="收现/收入")
    md_lines.append(cs_rev.to_markdown())
else:
    md_lines.append("\n\n> 注：「收现/收入比」科目在港股财报科目表中未覆盖（003001 不存在），需从年报正文披露的收缴率补充，Stage 2 专项处理。\n")

md_out = CACHE / "property_sector_compare_table.md"
md_out.write_text("\n".join(str(x) for x in md_lines), encoding="utf-8")
print(f"\n✅ Markdown: {md_out}")
