#!/usr/bin/env python3
"""港股物业管理板块 6 只标的批量财务拉取
基于 akshare 东财港股财务接口（同 fetch_hk_financials.py 的范式）
覆盖：华润万象生活01209 / 中海物业02669 / 保利物业06049 / 绿城服务02869 / 万物云02602 / 碧桂园服务06098
报表：年度(2021-2025) + 半年(用于 2026H1 校验)
字段：利润表/资产负债表/现金流量表 关键科目，统一换算为「亿元」
用法: python3 fetch_hk_property_sector.py
"""
import sys, json, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
import akshare as ak

CACHE_DIR = Path(__file__).resolve().parent / "cache"
CACHE_DIR.mkdir(exist_ok=True)

# 标的清单（6位代码, 中文名, ts_code 后缀）
TARGETS = [
    ("01209", "华润万象生活"),
    ("02669", "中海物业"),
    ("06049", "保利物业"),
    ("02869", "绿城服务"),
    ("02602", "万物云"),
    ("06098", "碧桂园服务"),
]

# 复用 fetch_hk_financials 的科目映射（与 yuewen 范式一致）
CF_KEY_ITEMS = {
    "003999": "经营业务现金净额_OCF",
    "005005": "购建固定资产_CAPEX_PP",
    "005007": "购建无形资产及其他资产_CAPEX_INT",
    "005999": "投资业务现金净额",
    "007999": "融资业务现金净额",
    "011001": "期初现金",
    "011999": "期末现金",
    "010999": "现金净额变动",
    # 补充：收到的物业费现金（用于「收现/收入比」交叉验证收缴率）
    # 若该科目在港股财报披露则取，否则后续从年报正文补充
    "003001": "销售商品提供劳务收到的现金",  # 东财港股通用科目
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
    # 补充：合同负债（预收物业费，对应收/预收模式分析）
    "004011005": "合同负债_流动",
}
IC_KEY = {
    "004001001": "营业额",
    "004001999": "营运收入",
    "004007999": "毛利",
    "004010999": "经营溢利",
    "004012001": "所得税",
    "004012999": "净利润",
    "004025001": "少数股东损益",
    "004025002": "归母净利润",
}


def fetch_report(stock_code, report_type, indicator):
    """拉取单只标的单个报表
    indicator: '年度' or '半年'
    """
    print(f"  获取 {stock_code} {report_type}（{indicator}）...")
    df = ak.stock_financial_hk_report_em(stock=stock_code, symbol=report_type, indicator=indicator)
    return df


def extract_key_items(df, key_map):
    if df is None or len(df) == 0:
        return pd.DataFrame()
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


def process_one(code, name):
    print(f"\n========== {name} {code}.HK ==========")
    result = {"stock": f"{code}.HK", "name": name,
              "generated_at": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")}

    # 年度
    try:
        cf_y = extract_key_items(fetch_report(code, "现金流量表", "年度"), CF_KEY_ITEMS)
        cf_y = (cf_y / 1e8).round(2)
        if "购建固定资产_CAPEX_PP" in cf_y and "购建无形资产及其他资产_CAPEX_INT" in cf_y:
            cf_y["CAPEX_合计"] = cf_y["购建固定资产_CAPEX_PP"].fillna(0) + cf_y["购建无形资产及其他资产_CAPEX_INT"].fillna(0)
        if "经营业务现金净额_OCF" in cf_y and "CAPEX_合计" in cf_y:
            cf_y["FCF"] = cf_y["经营业务现金净额_OCF"] - cf_y["CAPEX_合计"]
        result["cashflow_annual_yi"] = cf_y.to_dict()
        print("  [年度现金流]\n" + cf_y.to_string())
    except Exception as e:
        print(f"  年度现金流: ❌ {e}")

    try:
        bs_y = (extract_key_items(fetch_report(code, "资产负债表", "年度"), BS_KEY_ITEMS) / 1e8).round(2)
        result["balancesheet_annual_yi"] = bs_y.to_dict()
        print("  [年度资产负债]\n" + bs_y.to_string())
    except Exception as e:
        print(f"  年度资产负债: ❌ {e}")

    try:
        ic_y = (extract_key_items(fetch_report(code, "利润表", "年度"), IC_KEY) / 1e8).round(2)
        result["income_annual_yi"] = ic_y.to_dict()
        print("  [年度利润]\n" + ic_y.to_string())
    except Exception as e:
        print(f"  年度利润: ❌ {e}")

    # 半年（用于 2026H1 / 2025H1 同比校验）
    try:
        cf_h = (extract_key_items(fetch_report(code, "现金流量表", "半年"), CF_KEY_ITEMS) / 1e8).round(2)
        result["cashflow_half_yi"] = cf_h.to_dict()
        print("  [半年现金流] rows=" + str(len(cf_h)))
    except Exception as e:
        print(f"  半年现金流: ❌ {e}")

    try:
        ic_h = (extract_key_items(fetch_report(code, "利润表", "半年"), IC_KEY) / 1e8).round(2)
        result["income_half_yi"] = ic_h.to_dict()
        print("  [半年利润] rows=" + str(len(ic_h)))
    except Exception as e:
        print(f"  半年利润: ❌ {e}")

    out = CACHE_DIR / f"property_{name}_{code}_financials.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"  ✅ 已保存: {out}")
    return result


def main():
    all_results = {}
    for code, name in TARGETS:
        try:
            all_results[f"{code}.HK"] = process_one(code, name)
        except Exception as e:
            print(f"\n❌ {name} {code} 拉取失败: {e}")
        time.sleep(1.5)  # akshare 速率控制

    # 汇总文件
    summary = CACHE_DIR / "property_sector_all_financials.json"
    summary.write_text(json.dumps(all_results, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"\n✅ 全部完成，汇总文件: {summary}")


if __name__ == "__main__":
    main()
