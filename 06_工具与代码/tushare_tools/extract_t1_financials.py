"""
从 weekly_harness 缓存提取 T1 标的财务数据，并按需补充 Tushare 数据。
生成 per-stock JSON 缓存文件。
"""
import sys
import json
import time
import os
from pathlib import Path
import pandas as pd

# ── 配置 ──
WEEKLY_DATA = Path.home() / "Work" / "weekly_harness" / "data" / "fcf_financials"
DAYONE_CACHE = Path(__file__).parent.parent / "cache" / "t1_financials"
DAYONE_CACHE.mkdir(parents=True, exist_ok=True)

# ── T1 标的清单（需要拉取财务数据的，不含已有研报的） ──
# 从 ZZ800_T1_分工清单.md 提取 📝 标记的标的
T1_NEW_CODES = [
    # 元器件
    "000100.SZ", "000050.SZ", "000733.SZ",
    # 电气设备
    "688819.SH", "000400.SZ",
    # 化学制药
    "002773.SZ",
    # 软件服务
    "300803.SZ", "002410.SZ", "300033.SZ",
    # 汽车配件
    "600660.SH", "601799.SH",
    # 半导体
    "300223.SZ", "688396.SH", "002156.SZ",
    # 医疗保健
    "002044.SZ", "002223.SZ", "300760.SZ",
    # 化工原料
    "601216.SH", "000792.SZ", "000830.SZ",
    # 煤炭开采
    "601001.SH", "601699.SH", "600546.SH",
    # 家用电器
    "000651.SZ", "002032.SZ", "603195.SH",
    # 火力发电
    "600863.SH", "600642.SH", "600578.SH",
    # 食品
    "000895.SZ", "300146.SZ", "603345.SH",
    # 互联网
    "603444.SH", "002517.SZ", "002558.SZ",
    # 石油开采
    "600583.SH", "601808.SH",
    # 农药化肥
    "600486.SH",
    # 铝
    "000933.SZ", "601600.SH", "600219.SH",
    # 通信设备
    "600131.SH", "300627.SZ", "688002.SH",
    # 医药商业
    "603939.SH", "600511.SH",
    # 专用机械
    "688188.SH", "601608.SH", "002008.SZ",
    # 中成药
    "000999.SZ", "600085.SH",
    # 特种钢
    "000708.SZ", "600295.SH", "002318.SZ",
    # 普钢
    "600282.SH",
    # 黄金
    "000975.SZ", "600988.SH", "600489.SH",
    # IT设备
    "002415.SZ", "002236.SZ", "002152.SZ",
    # 生物制药
    "300122.SZ", "002007.SZ", "300601.SZ",
    # 空运
    "603885.SH", "600029.SH", "600115.SH",
    # 电信运营
    "600050.SH", "601728.SH",
    # 港口
    "601880.SH", "601018.SH", "601298.SH",
    # 铜
    "601168.SH", "603979.SH",
    # 水运
    "600026.SH",
    # 摩托车
    "603766.SH", "603129.SH", "603529.SH",
    # 新型电力
    "600483.SH", "600032.SH", "601016.SH",
    # 其他建材
    "000786.SZ", "002372.SZ", "002271.SZ",
    # 饲料
    "000876.SZ", "301498.SZ", "002385.SZ",
    # 农业综合
    "002299.SZ", "300498.SZ",
    # 仓储物流
    "002120.SZ",
    # 影视音像
    "002739.SZ", "600637.SH", "600959.SH",
    # 工程机械
    "600031.SH", "000425.SZ", "000157.SZ",
    # 出版业
    "601019.SH", "601928.SH", "601921.SH",
    # 家居用品
    "603833.SH", "603816.SH", "001221.SZ",
    # 化纤
    "002064.SZ", "000301.SZ", "300699.SZ",
    # 铅锌
    "600497.SH", "000426.SZ", "000060.SZ",
    # 航空
    "600862.SH", "000738.SZ", "688563.SH",
    # 水力发电
    "600886.SH", "600025.SH",
    # 机械基件
    "603699.SH", "300718.SZ", "688017.SH",
    # 小金属
    "002756.SZ", "600549.SH", "000629.SZ",
    # 广告包装
    "002027.SZ", "002831.SZ",
    # 环境保护
    "300140.SZ", "603568.SH",
    # 石油加工
    "600346.SH", "600028.SH",
    # 染料涂料
    "603737.SH",
    # 服饰
    "600398.SH", "300979.SZ",
    # 船舶
    "600482.SH", "600764.SH",
    # 水泥
    "600585.SH", "600801.SH",
    # 供气供热
    "600803.SH", "601139.SH",
    # 汽车整车
    "600104.SH",
    # 日用化工
    "603605.SH", "300957.SZ",
    # 路桥
    "001965.SZ", "000429.SZ",
    # 啤酒
    "000729.SZ", "002461.SZ",
    # 化工机械
    "002353.SZ", "002430.SZ",
    # 电器仪表
    "300012.SZ", "300124.SZ",
    # 软饮料
    "603156.SH", "605499.SH",
    # 水务
    "600008.SH", "000598.SZ",
    # 玻璃
    "600176.SH", "002080.SZ",
    # 旅游景点
    "300144.SZ",
    # 商品城
    "600415.SH",
    # 文教休闲
    "603899.SH",
    # 百货
    "000785.SZ",
    # 塑料
    "600143.SH",
    # 酒店餐饮
    "600754.SH",
    # 橡胶
    "601118.SH",
    # 旅游服务
    "601888.SH",
    # 红黄酒
    "002568.SZ",
    # 陶瓷
    "300285.SZ",
    # 汽车服务
    "601965.SH",
    # 建筑工程
    "600820.SH",
]

print(f"共 {len(T1_NEW_CODES)} 只 T1 新标的需提取数据")

# ── 从 weekly_harness CSV 缓存提取 ──
YEARS = list(range(2020, 2026))

def load_csv(name: str, year: int) -> pd.DataFrame:
    """加载 weekly_harness 缓存 CSV"""
    path = WEEKLY_DATA / f"{name}_{year}.csv"
    if path.exists():
        df = pd.read_csv(path, dtype={"ts_code": str})
        return df[df["ts_code"].isin(T1_NEW_CODES)]
    return pd.DataFrame()

# 提取年度数据
all_income = []
all_cashflow = []
all_balance = []

for year in YEARS:
    inc = load_csv("income", year)
    cf = load_csv("cashflow", year)
    bs = load_csv("balance", year)
    
    if not inc.empty:
        inc["fiscal_year"] = year
        all_income.append(inc)
    if not cf.empty:
        cf["fiscal_year"] = year
        all_cashflow.append(cf)
    if not bs.empty:
        bs["fiscal_year"] = year
        all_balance.append(bs)

income_df = pd.concat(all_income, ignore_index=True) if all_income else pd.DataFrame()
cashflow_df = pd.concat(all_cashflow, ignore_index=True) if all_cashflow else pd.DataFrame()
balance_df = pd.concat(all_balance, ignore_index=True) if all_balance else pd.DataFrame()

print(f"收入数据: {len(income_df)} 行, {income_df['ts_code'].nunique()} 只股票")
print(f"现金流数据: {len(cashflow_df)} 行, {cashflow_df['ts_code'].nunique()} 只股票")
print(f"资产负债数据: {len(balance_df)} 行, {balance_df['ts_code'].nunique()} 只股票")

# ── 转为 per-stock JSON ──
records = {}

for code in T1_NEW_CODES:
    records[code] = {
        "income": [],
        "cashflow": [],
        "balance": [],
    }
    
    # 利润表
    inc_sub = income_df[income_df["ts_code"] == code].sort_values("fiscal_year")
    for _, row in inc_sub.iterrows():
        records[code]["income"].append({
            "year": int(row["fiscal_year"]),
            "revenue": float(row["revenue"]) if pd.notna(row.get("revenue")) else None,
            "operate_profit": float(row["operate_profit"]) if pd.notna(row.get("operate_profit")) else None,
            "invest_income": float(row["invest_income"]) if pd.notna(row.get("invest_income")) else None,
            "sell_exp": float(row["sell_exp"]) if pd.notna(row.get("sell_exp")) else None,
            "admin_exp": float(row["admin_exp"]) if pd.notna(row.get("admin_exp")) else None,
            "fin_exp": float(row["fin_exp"]) if pd.notna(row.get("fin_exp")) else None,
        })
    
    # 现金流
    cf_sub = cashflow_df[cashflow_df["ts_code"] == code].sort_values("fiscal_year")
    for _, row in cf_sub.iterrows():
        records[code]["cashflow"].append({
            "year": int(row["fiscal_year"]),
            "n_cashflow_act": float(row["n_cashflow_act"]) if pd.notna(row.get("n_cashflow_act")) else None,
            "c_pay_acq_const_fiolta": float(row["c_pay_acq_const_fiolta"]) if pd.notna(row.get("c_pay_acq_const_fiolta")) else None,
        })
    
    # 资产负债表
    bs_sub = balance_df[balance_df["ts_code"] == code].sort_values("fiscal_year")
    for _, row in bs_sub.iterrows():
        records[code]["balance"].append({
            "year": int(row["fiscal_year"]),
            "total_assets": float(row["total_assets"]) if pd.notna(row.get("total_assets")) else None,
            "total_liab": float(row["total_liab"]) if pd.notna(row.get("total_liab")) else None,
            "money_cap": float(row["money_cap"]) if pd.notna(row.get("money_cap")) else None,
        })

# ── 写入缓存 ──
for code, data in records.items():
    filepath = DAYONE_CACHE / f"{code.replace('.', '_')}.json"
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

print(f"\n✅ 已写入 {len(records)} 个缓存文件到 {DAYONE_CACHE}")

# 统计缺失数据
missing = [code for code, data in records.items() if not data["income"]]
if missing:
    print(f"\n⚠️ 以下 {len(missing)} 只股票无缓存数据（可能在 weekly_harness 中不存在）:")
    for c in missing:
        print(f"  {c}")
