#!/usr/bin/env python3
"""台积电(TSM) 财务数据拉取：SEC EDGAR XBRL (20-F, IFRS 口径，单位 TWD)
用法: python3 fetch_tw_tsm_sec.py
输出: cache/TW_TSM_sec.json
说明：台积电为外国私人发行人，报送 20-F，采用 IFRS，XBRL 命名空间为 ifrs-full。
      报表币别为台币(TWD)；ADR(TSM) 1 ADS = 5 普通股(2330.TW)。
"""
import json, time, requests
from pathlib import Path

CACHE = Path(__file__).resolve().parent / "cache"
CACHE.mkdir(parents=True, exist_ok=True)
HDR = {"User-Agent": "luzilong research luzilong@example.com", "Accept": "application/json"}
CIK = "0001046179"  # Taiwan Semiconductor Manufacturing Company Limited

TAGS = {
    "revenue":            ["Revenue"],
    "grossProfit":        ["GrossProfit"],
    "operatingProfit":    ["ProfitLossFromOperatingActivities", "OperatingProfitLoss"],
    "pretaxProfit":       ["ProfitLossBeforeTax"],
    "netIncome":          ["ProfitLoss"],
    "netIncomeParent":    ["ProfitLossAttributableToOwnersOfParent"],
    "eps":                ["EarningsPerShareBasic", "EarningsPerShare"],
    "ocf":                ["CashFlowsFromUsedInOperatingActivities"],
    "capex":              ["PurchaseOfPropertyPlantAndEquipment",
                           "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities"],
    "depreciation":       ["DepreciationAndAmortisationExpense"],
    "dividendsPaid":      ["DividendsPaidClassifiedAsFinancingActivities", "DividendsPaid"],
    "assets":             ["Assets"],
    "currentAssets":      ["CurrentAssets"],
    "cash":               ["CashAndCashEquivalents"],
    "currentLiab":        ["CurrentLiabilities"],
    "noncurrentLiab":     ["NoncurrentLiabilities"],
    "liabilities":        ["Liabilities"],
    "equity":             ["EquityAttributableToOwnersOfParent", "Equity"],
    "shortBorrow":        ["CurrentPortionOfLongtermBorrowings", "ShorttermBorrowings"],
    "longBorrow":         ["LongtermBorrowings"],
    "leaseLiab":          ["LeaseLiabilities"],
    "inventories":        ["Inventories"],
    "sharesIssued":       ["NumberOfSharesIssuedAndFullyPaid"],
}


def _frames(fact, unit="TWD"):
    out = {}
    for item in fact.get("units", {}).get(unit, []):
        # 只取年报(20-F)年度口径
        if item.get("form") not in ("20-F", "20-F/A"):
            continue
        fy, end, val = item.get("fy"), item.get("end"), item.get("val")
        if fy and val is not None:
            out[int(fy)] = {"val": val, "end": end, "fy": fy}
    return out


def fetch():
    d = requests.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{CIK}.json",
                     headers=HDR, timeout=90).json()
    f = d["facts"]["ifrs-full"]
    out = {"symbol": "TSM", "name": d.get("entityName"), "cik": CIK,
           "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
           "note": "20-F / IFRS / TWD"}
    series = {}
    for key, candidates in TAGS.items():
        got = {}
        for tag in candidates:
            if tag in f:
                got = _frames(f[tag])
                if got:
                    out.setdefault("tag_used", {})[key] = tag
                    break
        series[key] = got
    years = sorted({y for s in series.values() for y in s}, reverse=True)[:8]
    rows = []
    for y in sorted(years):
        row = {"fy": y, "end": series["revenue"].get(y, {}).get("end")}
        for key, s in series.items():
            if y in s:
                row[key] = s[y]["val"]
        rows.append(row)

    # 派生指标（全部 TWD）
    for i, row in enumerate(rows):
        prev = rows[i - 1] if i > 0 else None
        if prev and prev.get("revenue") and row.get("revenue"):
            row["rev_yoy_pct"] = round((row["revenue"] / prev["revenue"] - 1) * 100, 2)
        if row.get("revenue") and row.get("grossProfit"):
            row["grossMargin_pct"] = round(row["grossProfit"] / row["revenue"] * 100, 2)
        if row.get("revenue") and row.get("operatingProfit"):
            row["opMargin_pct"] = round(row["operatingProfit"] / row["revenue"] * 100, 2)
        if row.get("revenue") and row.get("netIncomeParent"):
            row["netMargin_pct"] = round(row["netIncomeParent"] / row["revenue"] * 100, 2)
        if row.get("ocf") is not None and row.get("capex") is not None:
            row["fcf"] = row["ocf"] - abs(row["capex"])
            if row.get("netIncomeParent"):
                row["fcf_over_ni"] = round(row["fcf"] / row["netIncomeParent"], 3)
        if row.get("ocf") is not None and row.get("netIncomeParent"):
            row["ocf_over_ni"] = round(row["ocf"] / row["netIncomeParent"], 3)
        eq = row.get("equity")
        if eq and row.get("netIncomeParent"):
            row["roe_end_pct"] = round(row["netIncomeParent"] / eq * 100, 2)
            if prev and prev.get("equity"):
                avg = (eq + prev["equity"]) / 2
                row["roe_avg_pct"] = round(row["netIncomeParent"] / avg * 100, 2)
        if row.get("assets") and row.get("liabilities"):
            row["debtRatio_pct"] = round(row["liabilities"] / row["assets"] * 100, 2)
        if row.get("capex") and row.get("revenue"):
            row["capex_over_rev_pct"] = round(abs(row["capex"]) / row["revenue"] * 100, 2)
        if row.get("inventories") and row.get("revenue"):
            row["invDays"] = round(row["inventories"] / row["revenue"] * 365, 1)
    out["annual"] = rows
    return out


if __name__ == "__main__":
    data = fetch()
    (CACHE / "TW_TSM_sec.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{data['name']}")
    for r in data["annual"]:
        print(r)
    print("saved cache/TW_TSM_sec.json")
