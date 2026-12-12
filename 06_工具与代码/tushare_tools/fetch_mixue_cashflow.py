#!/usr/bin/env python3
"""蜜雪集团 2097.HK 现金流与资产负债表数据提取
通过 AkShare 东方财富港股财务报表接口获取，用于 FCF/EV 计算
"""
import sys
import json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import akshare as ak
import pandas as pd

CACHE_DIR = Path(__file__).resolve().parent / "cache"
CACHE_DIR.mkdir(exist_ok=True)

STOCK = "02097"

# 关键现金流量表项目（按东方财富科目编号）
CF_KEY_ITEMS = {
    "003999": "经营业务现金净额_OCF",
    "005005": "购建固定资产_CAPEX_PP",
    "005007": "购建无形资产及其他资产_CAPEX_INT",
    "005999": "投资业务现金净额",
    "007999": "融资业务现金净额",
    "011001": "期初现金",
    "011999": "期末现金",
    "010999": "现金净额变动",
}

# 关键资产负债表项目（东方财富港股科目编号）
BS_KEY_ITEMS = {
    "004002010": "现金及等价物",
    "004002011": "短期存款",
    "004002013": "短期金融资产_公允价值",
    "004002001": "存货",
    "004002003": "应收帐款",
    "004002005": "预付款按金及其他应收款",
    "004002999": "流动资产合计",
    "004011010": "短期贷款",
    "004011006": "融资租赁负债_流动",
    "004011001": "应付帐款",
    "004011999": "流动负债合计",
    "004020005": "融资租赁负债_非流动",
    "004020010": "其他非流动负债",
    "004020999": "非流动负债合计",
    "004025999": "总负债",
    "004030999": "股东权益",
    "004027999": "少数股东权益",
    "004028999": "净资产",
    "004036999": "总权益",
    "004009999": "总资产",
}


def fetch_report(report_type: str, indicator: str = "年度"):
    """获取三大报表之一"""
    print(f"\n=== 获取 {report_type}（{indicator}）===")
    df = ak.stock_financial_hk_report_em(stock=STOCK, symbol=report_type, indicator=indicator)
    print(f"  原始行数: {len(df)}")
    return df


def extract_key_items(df, key_map, value_col=None):
    """从长格式 DataFrame 提取关键科目，按报告期 pivot
    东方财富港股报表列: SECUCODE, SECURITY_CODE, REPORT_DATE, STD_ITEM_CODE, STD_ITEM_NAME, AMOUNT
    """
    id_col = "STD_ITEM_CODE"
    name_col = "STD_ITEM_NAME"
    date_col = "REPORT_DATE"
    val_col = "AMOUNT"

    print(f"  科目编号列: {id_col}, 名称列: {name_col}, 报告期列: {date_col}, 数值列: {val_col}")

    # 过滤关键科目（STD_ITEM_CODE 可能有前导零，统一为字符串）
    df = df.copy()
    df["item_id"] = df[id_col].astype(str).str.strip().str.lstrip("'").str.zfill(6)
    df_filt = df[df["item_id"].isin(key_map.keys())].copy()
    df_filt["item_name"] = df_filt["item_id"].map(key_map)
    df_filt["report_date"] = pd.to_datetime(df_filt[date_col]).dt.strftime("%Y-%m-%d")
    df_filt["value"] = pd.to_numeric(df_filt[val_col], errors="coerce")

    # pivot: 行=报告期, 列=科目
    pivot = df_filt.pivot_table(index="report_date", columns="item_name",
                                values="value", aggfunc="first")
    return pivot.sort_index()


def main():
    result = {"stock": "02097.HK", "name": "蜜雪集团", "generated_at": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")}

    # 1) 现金流量表（年度）
    cf_df = fetch_report("现金流量表", "年度")
    cf_val_col = "AMOUNT"
    print(f"  现金流量表数值列: {cf_val_col}")
    cf_pivot = extract_key_items(cf_df, CF_KEY_ITEMS, cf_val_col)
    if not cf_pivot.empty:
        # 换算成亿元
        cf_pivot_yi = (cf_pivot / 1e8).round(2)
        print("\n=== 现金流量表关键科目（亿元 CNY）===")
        print(cf_pivot_yi.to_string())
        result["cashflow_annual_yi"] = cf_pivot_yi.to_dict()
        # CAPEX 合计 = 购建固定资产 + 购建无形资产
        if "购建固定资产_CAPEX_PP" in cf_pivot_yi.columns and "购建无形资产及其他资产_CAPEX_INT" in cf_pivot_yi.columns:
            cf_pivot_yi["CAPEX_合计"] = (cf_pivot_yi["购建固定资产_CAPEX_PP"].fillna(0)
                                        + cf_pivot_yi["购建无形资产及其他资产_CAPEX_INT"].fillna(0))
        if "经营业务现金净额_OCF" in cf_pivot_yi.columns and "CAPEX_合计" in cf_pivot_yi.columns:
            cf_pivot_yi["FCF"] = cf_pivot_yi["经营业务现金净额_OCF"] - cf_pivot_yi["CAPEX_合计"]
        print("\n=== 含 FCF ===")
        print(cf_pivot_yi.to_string())
        result["cashflow_with_fcf_yi"] = cf_pivot_yi.to_dict()

    # 2) 资产负债表（年度）
    bs_df = fetch_report("资产负债表", "年度")
    bs_val_col = "AMOUNT"
    print(f"  资产负债表数值列: {bs_val_col}")
    bs_pivot = extract_key_items(bs_df, BS_KEY_ITEMS, bs_val_col)
    if not bs_pivot.empty:
        bs_pivot_yi = (bs_pivot / 1e8).round(2)
        print("\n=== 资产负债表关键科目（亿元 CNY）===")
        print(bs_pivot_yi.to_string())
        result["balancesheet_annual_yi"] = bs_pivot_yi.to_dict()

    # 3) 同步获取现金流量表报告期（含中报）
    cf_q = fetch_report("现金流量表", "报告期")
    cf_q_pivot = extract_key_items(cf_q, CF_KEY_ITEMS, cf_val_col)
    if not cf_q_pivot.empty:
        cf_q_yi = (cf_q_pivot / 1e8).round(2)
        print("\n=== 现金流量表（报告期，含中报，亿元 CNY）===")
        print(cf_q_yi.to_string())
        result["cashflow_all_periods_yi"] = cf_q_yi.to_dict()

    # 4) 利润表（年度）用于营收/净利校验
    ic_df = fetch_report("利润表", "年度")
    # 提取营收、净利润
    ic_key = {"004001001": "营业额", "004001999": "营运收入", "004007999": "毛利",
              "004010999": "经营溢利", "004012001": "所得税", "004012999": "净利润",
              "004025001": "少数股东损益", "004025002": "归母净利润"}
    ic_val_col = "AMOUNT"
    ic_pivot = extract_key_items(ic_df, ic_key, ic_val_col)
    if not ic_pivot.empty:
        ic_pivot_yi = (ic_pivot / 1e8).round(2)
        print("\n=== 利润表关键科目（亿元 CNY）===")
        print(ic_pivot_yi.to_string())
        result["income_annual_yi"] = ic_pivot_yi.to_dict()

    # 保存
    out = CACHE_DIR / "mixue_2097_financials.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"\n✅ 已保存: {out}")


if __name__ == "__main__":
    main()
