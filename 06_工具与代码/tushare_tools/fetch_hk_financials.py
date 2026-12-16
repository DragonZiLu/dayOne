#!/usr/bin/env python3
"""港股财务报表通用拉取（蜜雪/古茗等）：现金流+资产负债表+利润表，用于 FCF/EV 计算
用法: python3 fetch_hk_financials.py <代码6位> <名称>
例:  python3 fetch_hk_financials.py 01364 古茗
"""
import sys
import json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import akshare as ak
import pandas as pd

CACHE_DIR = Path(__file__).resolve().parent / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

STOCK = sys.argv[1] if len(sys.argv) > 1 else "01364"
NAME = sys.argv[2] if len(sys.argv) > 2 else STOCK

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
IC_KEY = {"004001001": "营业额", "004001999": "营运收入", "004007999": "毛利",
          "004010999": "经营溢利", "004012001": "所得税", "004012999": "净利润",
          "004025001": "少数股东损益", "004025002": "归母净利润"}


def fetch_report(report_type, indicator="年度"):
    print(f"\n=== 获取 {report_type}（{indicator}）===")
    df = ak.stock_financial_hk_report_em(stock=STOCK, symbol=report_type, indicator=indicator)
    return df


def extract_key_items(df, key_map):
    id_col, name_col, date_col, val_col = "STD_ITEM_CODE", "STD_ITEM_NAME", "REPORT_DATE", "AMOUNT"
    df = df.copy()
    df["item_id"] = df[id_col].astype(str).str.strip().str.lstrip("'").str.zfill(6)
    df_filt = df[df["item_id"].isin(key_map.keys())].copy()
    df_filt["item_name"] = df_filt["item_id"].map(key_map)
    df_filt["report_date"] = pd.to_datetime(df_filt[date_col]).dt.strftime("%Y-%m-%d")
    df_filt["value"] = pd.to_numeric(df_filt[val_col], errors="coerce")
    pivot = df_filt.pivot_table(index="report_date", columns="item_name",
                                values="value", aggfunc="first")
    return pivot.sort_index()


def main():
    result = {"stock": f"{STOCK}.HK", "name": NAME, "generated_at": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")}

    cf_pivot = extract_key_items(fetch_report("现金流量表", "年度"), CF_KEY_ITEMS)
    cf_yi = (cf_pivot / 1e8).round(2)
    if "购建固定资产_CAPEX_PP" in cf_yi and "购建无形资产及其他资产_CAPEX_INT" in cf_yi:
        cf_yi["CAPEX_合计"] = cf_yi["购建固定资产_CAPEX_PP"].fillna(0) + cf_yi["购建无形资产及其他资产_CAPEX_INT"].fillna(0)
    if "经营业务现金净额_OCF" in cf_yi and "CAPEX_合计" in cf_yi:
        cf_yi["FCF"] = cf_yi["经营业务现金净额_OCF"] - cf_yi["CAPEX_合计"]
    result["cashflow_with_fcf_yi"] = cf_yi.to_dict()
    print(cf_yi.to_string())

    bs_yi = (extract_key_items(fetch_report("资产负债表", "年度"), BS_KEY_ITEMS) / 1e8).round(2)
    result["balancesheet_annual_yi"] = bs_yi.to_dict()
    print(bs_yi.to_string())

    ic_yi = (extract_key_items(fetch_report("利润表", "年度"), IC_KEY) / 1e8).round(2)
    result["income_annual_yi"] = ic_yi.to_dict()
    print(ic_yi.to_string())

    out = CACHE_DIR / f"{NAME}_{STOCK}_financials.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"\n✅ 已保存: {out}")


if __name__ == "__main__":
    main()
