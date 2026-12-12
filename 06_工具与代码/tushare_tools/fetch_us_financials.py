#!/usr/bin/env python3
"""美股财务数据拉取（Yahoo Finance v10 quoteSummary 端点）
用法: python3 fetch_us_financials.py MCD YUM
输出: cache/US_{SYM}_financials.json
注意：估值口径为美元；售价/市值单位美元，营收/利润单位百万美元。
"""
import sys
import json
import time
import requests
from pathlib import Path

CACHE = Path(__file__).resolve().parent / "cache"
CACHE.mkdir(parents=True, exist_ok=True)
HDR = {"User-Agent": "Mozilla/5.0"}


def _get(sym, module):
    url = f"https://query1.finance.yahoo.com/v10/finance/quoteSummary/{sym}?modules={module}"
    r = requests.get(url, headers=HDR, timeout=20)
    r.raise_for_status()
    d = r.json()
    return d["quoteSummary"]["result"][0].get(module, {})


def fetch(sym):
    out = {"symbol": sym, "generated_at": time.strftime("%Y-%m-%d %H:%M:%S")}
    # 估值与价格
    price = _get(sym, "price")
    summ = _get(sym, "summaryDetail")
    out["price"] = {
        "regularMarketPrice": price.get("regularMarketPrice", {}).get("raw"),
        "marketCap": price.get("marketCap", {}).get("raw"),
        "currency": price.get("currency"),
        "exchangeName": price.get("exchangeName"),
        "shortName": price.get("shortName"),
        "longName": price.get("longName"),
    }
    out["summaryDetail"] = {
        "trailingPE": summ.get("trailingPE", {}).get("raw"),
        "forwardPE": summ.get("forwardPE", {}).get("raw"),
        "dividendYield": summ.get("dividendYield", {}).get("raw"),
        "trailingAnnualDividendRate": summ.get("trailingAnnualDividendRate", {}).get("raw"),
        "payoutRatio": summ.get("payoutRatio", {}).get("raw"),
        "beta": summ.get("beta", {}).get("raw"),
        "priceToBook": summ.get("priceToBook", {}).get("raw"),
        "bookValue": summ.get("bookValue", {}).get("raw"),
        "fiftyTwoWeekHigh": summ.get("fiftyTwoWeekHigh", {}).get("raw"),
        "fiftyTwoWeekLow": summ.get("fiftyTwoWeekLow", {}).get("raw"),
    }
    # 利润表（年度）
    inc = _get(sym, "incomeStatementHistory")
    rows = inc.get("incomeStatementHistory", [])
    inc_years = []
    for row in rows:
        inc_years.append({
            "endDate": row.get("endDate", {}).get("fmt"),
            "totalRevenue": row.get("totalRevenue", {}).get("raw"),
            "costOfRevenue": row.get("costOfRevenue", {}).get("raw"),
            "grossProfit": row.get("grossProfit", {}).get("raw"),
            "operatingIncome": row.get("operatingIncome", {}).get("raw"),
            "netIncome": row.get("netIncome", {}).get("raw"),
            "ebit": row.get("ebit", {}).get("raw"),
            "interestExpense": row.get("interestExpense", {}).get("raw"),
        })
    out["incomeStatementHistory"] = inc_years
    # 现金流（年度）
    cf = _get(sym, "cashflowStatementHistory")
    rows = cf.get("cashflowStatementHistory", [])
    cf_years = []
    for row in rows:
        cf_years.append({
            "endDate": row.get("endDate", {}).get("fmt"),
            "operatingCashFlow": row.get("totalCashFromOperatingActivities", {}).get("raw"),
            "capex": row.get("capitalExpenditures", {}).get("raw"),
            "freeCashFlow": row.get("freeCashFlow", {}).get("raw"),
            "dividendsPaid": row.get("dividendsPaid", {}).get("raw"),
            "repurchaseOfStock": row.get("repurchaseOfStock", {}).get("raw"),
        })
    out["cashflowStatementHistory"] = cf_years
    # 资产负债表（年度）
    bs = _get(sym, "balanceSheetHistory")
    rows = bs.get("balanceSheetStatements", [])
    bs_years = []
    for row in rows:
        bs_years.append({
            "endDate": row.get("endDate", {}).get("fmt"),
            "totalAssets": row.get("totalAssets", {}).get("raw"),
            "totalLiab": row.get("totalLiab", {}).get("raw"),
            "totalStockholderEquity": row.get("totalStockholderEquity", {}).get("raw"),
            "longTermDebt": row.get("longTermDebt", {}).get("raw"),
            "cash": row.get("cash", {}).get("raw"),
            "shortTermInvestments": row.get("shortTermInvestments", {}).get("raw"),
            "totalDebt": row.get("totalDebt", {}).get("raw"),
        })
    out["balanceSheetHistory"] = bs_years
    # 关键财务指标
    kf = _get(sym, "defaultKeyStatistics")
    out["keyStatistics"] = {
        "returnOnEquity": kf.get("returnOnEquity", {}).get("raw"),
        "returnOnAssets": kf.get("returnOnAssets", {}).get("raw"),
        "profitMargins": kf.get("profitMargins", {}).get("raw"),
        "operatingMargins": kf.get("operatingMargins", {}).get("raw"),
        "grossMargins": kf.get("grossMargins", {}).get("raw"),
        "revenueGrowth": kf.get("revenueGrowth", {}).get("raw"),
        "earningsGrowth": kf.get("earningsGrowth", {}).get("raw"),
        "enterpriseValue": kf.get("enterpriseValue", {}).get("raw"),
        "ebitda": kf.get("ebitda", {}).get("raw"),
        "numberOfShares": kf.get("sharesOutstanding", {}).get("raw"),
    }
    return out


def main():
    syms = sys.argv[1:] or ["MCD", "YUM"]
    for sym in syms:
        try:
            print(f"\n=== 拉取 {sym} ===")
            data = fetch(sym)
            outf = CACHE / f"US_{sym}_financials.json"
            outf.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
            p = data.get("price", {})
            print(f"  名称: {p.get('shortName')} 价格: {p.get('regularMarketPrice')} 市值: {p.get('marketCap')}")
            print(f"  已保存: {outf}")
        except Exception as e:
            print(f"  ⚠️ {sym} 拉取失败: {e}")


if __name__ == "__main__":
    main()
