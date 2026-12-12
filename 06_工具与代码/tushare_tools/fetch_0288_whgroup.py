#!/usr/bin/env python3
"""万洲国际 00288.HK 数据拉取（东财报表 + 腾讯行情 + 雪球快照）"""
import json, requests
from pathlib import Path
import pandas as pd

CACHE = Path(__file__).resolve().parent / "cache"
CODE5 = "00288"
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
res = {}

# ---------- 1. 行情（腾讯前复权 + 不复权） ----------
for adj in ["qfq", ""]:
    u = f"https://web.ifzq.gtimg.cn/appstock/app/hkfqkline/get?param=hk{CODE5},day,,,1800,{adj}"
    try:
        j = requests.get(u, headers=UA, timeout=30).json()
        data = j["data"][f"hk{CODE5}"]
        key = "qfqday" if adj == "qfq" else "day"
        rows = data.get(key) or data.get("day")
        df = pd.DataFrame([r[:6] for r in rows], columns=["date", "open", "close", "high", "low", "vol"])
        df.to_csv(CACHE / f"万洲国际_00288_px_{adj or 'raw'}.csv", index=False)
        print(adj or "raw", len(df), "last:", df.iloc[-1].to_dict())
        res[f"px_{adj or 'raw'}"] = df.iloc[-1].to_dict()
    except Exception as e:
        print("px err", adj, e)

# ---------- 2. 雪球快照 ----------
s = requests.Session(); s.headers.update(UA); s.get("https://xueqiu.com/", timeout=15)
try:
    qd = s.get(f"https://stock.xueqiu.com/v5/stock/quote.json?symbol={CODE5}&extend=detail", timeout=15).json()["data"]["quote"]
    res["quote"] = qd
    print("\n快照:", {k: qd.get(k) for k in ["name","current","percent","market_capital","pe_ttm","pb","dividend_yield","dividend","high52w","low52w","total_shares","currency","timestamp"]})
except Exception as e:
    print("xq err", e)

# ---------- 3. 东财三大报表 ----------
url = "https://datacenter.eastmoney.com/securities/api/data/v1/get"
def get_report(name, extra_cols=""):
    p = {"reportName": name,
         "columns": "SECUCODE,SECURITY_CODE,REPORT_DATE,REPORT_TYPE,FISCAL_YEAR,STD_ITEM_CODE,STD_ITEM_NAME,AMOUNT" + extra_cols,
         "filter": f'(SECUCODE="{CODE5}.HK")', "pageNumber": "1", "pageSize": "500",
         "sortTypes": "-1,1", "sortColumns": "REPORT_DATE,STD_ITEM_CODE", "source": "F10", "client": "PC"}
    r = requests.get(url, params=p, headers=UA, timeout=30)
    return pd.DataFrame(r.json()["result"]["data"])

def to_pivot(df, annual_only=True):
    df = df.copy()
    df["type"] = df["REPORT_TYPE"].str.strip()
    if annual_only:
        df = df[df["type"] == "年报"]
    else:
        df = df[df["type"].isin(["年报", "中报"])]
    df["dt"] = pd.to_datetime(df["REPORT_DATE"]).dt.strftime("%Y-%m-%d")
    df["item"] = df["STD_ITEM_NAME"].str.strip()
    df["val"] = pd.to_numeric(df["AMOUNT"], errors="coerce")
    pv = df.pivot_table(index=["dt", "type"], columns="item", values="val", aggfunc="first") / 1e8
    return pv.round(2)

reports = {"现金流量表": "RPT_HKF10_FN_CASHFLOW_PC",
           "利润表": "RPT_HKF10_FN_INCOME_PC",
           "资产负债表": "RPT_HKF10_FN_BALANCE_PC"}
for nm, rn in reports.items():
    try:
        pv = to_pivot(get_report(rn, ",START_DATE"), annual_only=False)
        pv.to_csv(CACHE / f"万洲国际_00288_{nm}.csv", encoding="utf-8-sig")
        print(f"\n===== {nm}（亿，年报+中报）=====")
        print(pv.to_string())
        res[nm] = pv.reset_index().to_dict("records")
    except Exception as e:
        print(nm, "err", e)

(CACHE / "万洲国际_00288_data.json").write_text(json.dumps(res, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
print("\nSAVED")
