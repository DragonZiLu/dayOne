#!/usr/bin/env python3
"""高鑫零售 06808.HK 补充数据：中期三表 + 实时/历史行情 + 估值分位
可复现脚本，输出缓存 JSON。
"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import akshare as ak
import pandas as pd

CACHE = Path(__file__).resolve().parent / "cache"
CACHE.mkdir(exist_ok=True)
CODE = "06808"
NAME = "高鑫零售"

CF_KEY = {
    "003999": "经营业务现金净额_OCF", "005005": "购建固定资产_CAPEX_PP",
    "005007": "购建无形资产_CAPEX_INT", "011999": "期末现金",
    "010999": "现金净额变动", "007999": "融资业务现金净额",
}
BS_KEY = {
    "004002010": "现金及等价物", "004002011": "短期存款", "004002013": "短期金融资产_公允价值",
    "004002001": "存货", "004002999": "流动资产合计", "004011010": "短期贷款",
    "004011006": "融资租赁负债_流动", "004020005": "融资租赁负债_非流动",
    "004025999": "总负债", "004030999": "股东权益", "004028999": "净资产",
    "004009999": "总资产", "004011999": "流动负债合计",
}
IC_KEY = {
    "004001001": "营业额", "004007999": "毛利", "004010999": "经营溢利",
    "004012999": "净利润", "004025002": "归母净利润",
}

def pivot_report(symbol, indicator, key):
    df = ak.stock_financial_hk_report_em(stock=CODE, symbol=symbol, indicator=indicator)
    df = df.copy()
    df["item_id"] = df["STD_ITEM_CODE"].astype(str).str.strip().str.lstrip("'").str.zfill(6)
    d = df[df["item_id"].isin(key.keys())].copy()
    d["item_name"] = d["item_id"].map(key)
    d["report_date"] = pd.to_datetime(d["REPORT_DATE"]).dt.strftime("%Y-%m-%d")
    d["value"] = pd.to_numeric(d["AMOUNT"], errors="coerce")
    return d.pivot_table(index="report_date", columns="item_name", values="value", aggfunc="first").sort_index()

def main():
    out = {"stock": f"{CODE}.HK", "name": NAME, "generated_at": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")}
    for ind, tag in [("中期", "interim"), ("年度", "annual")]:
        try:
            ic = pivot_report("利润表", ind, IC_KEY) / 1e8
            cf = pivot_report("现金流量表", ind, CF_KEY) / 1e8
            bs = pivot_report("资产负债表", ind, BS_KEY) / 1e8
            out[f"income_{tag}_yi"] = ic.round(3).to_dict()
            out[f"cashflow_{tag}_yi"] = cf.round(3).to_dict()
            out[f"balancesheet_{tag}_yi"] = bs.round(3).to_dict()
            print(f"\n=== 利润表({ind}, 亿) ===\n{ic.round(2).to_string()}")
            print(f"\n=== 现金流({ind}, 亿) ===\n{cf.round(2).to_string()}")
            print(f"\n=== 资产负债({ind}, 亿) ===\n{bs.round(2).to_string()}")
        except Exception as e:
            print(f"[WARN] {ind} 财报拉取失败: {e}")

    # 实时行情
    try:
        spot = ak.stock_hk_spot_em()
        row = spot[spot["代码"] == CODE]
        out["spot"] = row.to_dict("records")
        print(f"\n=== 实时行情 ===\n{row.to_string()}")
    except Exception as e:
        print(f"[WARN] spot 失败: {e}")

    # 历史行情（前复权，5年+）
    try:
        hist = ak.stock_hk_hist(symbol=CODE, period="day", start_date="20210101", end_date="20261208", adjust="hfq")
        hist["date"] = pd.to_datetime(hist["日期"]).dt.strftime("%Y-%m-%d")
        out["hist_tail"] = hist.tail(5)[["date", "开盘", "收盘", "最高", "最低", "成交量"]].to_dict("records")
        yend = hist.groupby(hist["date"].str[:4])["收盘"].last().round(3)
        out["year_end_close_hfq"] = yend.to_dict()
        print(f"\n=== 年末收盘价(前复权) ===\n{yend.to_string()}")
        close = float(hist["收盘"].iloc[-1])
        out["latest_close_hfq"] = close
        print(f"\n最新前复权收盘: {close}")
    except Exception as e:
        print(f"[WARN] hist 失败: {e}")

    p = CACHE / f"{NAME}_{CODE}_detail.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"\n✅ 已保存: {p}")

if __name__ == "__main__":
    main()
