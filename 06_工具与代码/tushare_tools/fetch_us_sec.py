#!/usr/bin/env python3
"""美股财务数据拉取（SEC EDGAR XBRL 官方免费接口，无需 key）
用法: python3 fetch_us_sec.py MCD YUM
输出: cache/US_{SYM}_sec.json

单位：营收/利润等按公司原报（MCD/YUM 为美元），统一转「百万美元(MM USD)」。
shares 转「百万股」。市值 = 价格 × 流通股（粗估，价格为拉取时点）。
"""
import sys
import json
import time
import requests
from pathlib import Path

CACHE = Path(__file__).resolve().parent / "cache"
CACHE.mkdir(parents=True, exist_ok=True)
HDR = {"User-Agent": "luzilong research luzilong@example.com", "Accept": "application/json"}

CIK_MAP = {
    "MCD": ("0000063908", "McDonald's Corporation"),
    "YUM": ("0001041061", "Yum! Brands, Inc."),
}

# 价格（拉取时点快照，单位 USD/股）—— 用于估算市值/PE
PRICE_SNAPSHOT = {"MCD": 270.64, "YUM": 153.28}
# 流通股快照（百万股，2025 年报稀释股数）—— 避免 XBRL 单位缩放歧义
SHARES_MM_SNAPSHOT = {"MCD": 716.4, "YUM": 285.0}


def get_cik(sym):
    if sym.upper() in CIK_MAP:
        return CIK_MAP[sym.upper()]
    r = requests.get("https://www.sec.gov/files/company_tickers.json", headers=HDR, timeout=40)
    r.raise_for_status()
    d = r.json()
    for k, v in d.items():
        if v["ticker"] == sym.upper():
            return str(v["cik_str"]).zfill(10), v.get("title")
    return None, None


def concept(cik, tag):
    url = f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik}/us-gaap/{tag}.json"
    r = requests.get(url, headers=HDR, timeout=25)
    r.raise_for_status()
    return r.json()


def _annual_values(data):
    res = {}
    for unit, frames in data.get("units", {}).items():
        for item in frames:
            if item.get("form") in ("10-K",) and item.get("fp") == "FY":
                fy = item.get("fy"); val = item.get("val")
                if fy and val is not None:
                    res[fy] = (unit, val)
    return res


def _annual_shares(data):
    res = {}
    for unit, frames in data.get("units", {}).items():
        if unit != "shares":
            continue
        for item in frames:
            if item.get("form") == "10-K" and item.get("fp") == "FY":
                fy = item.get("fy"); val = item.get("val")
                if fy and val is not None:
                    res[fy] = val
    return res


def fetch(sym):
    cik, name = get_cik(sym)
    if not cik:
        raise ValueError(f"找不到 {sym} 的 CIK")
    print(f"  {sym} CIK={cik} name={name}")
    out = {"symbol": sym, "cik": cik, "name": name,
           "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
           "price_snapshot": PRICE_SNAPSHOT.get(sym)}

    tags = {
        "revenue": "Revenues",
        "netIncome": "NetIncomeLoss",
        "operatingIncome": "OperatingIncomeLoss",
        "ocf": "NetCashProvidedByUsedInOperatingActivities",
        "capex": "PaymentsToAcquirePropertyPlantAndEquipment",
        "assets": "Assets",
        "liabilities": "Liabilities",
        "equity": "StockholdersEquity",
        "ebit": "OperatingIncomeLoss",
    }
    collected = {}
    for key, tag in tags.items():
        try:
            collected[key] = _annual_values(concept(cik, tag))
        except Exception as e:
            print(f"    ⚠️ {key}({tag}): {e}")
            collected[key] = {}

    # 负债兜底：用 总资产 - 股东权益（当单一 Liabilities 标签缺失时，MCD 即如此）
    if not collected.get("liabilities"):
        try:
            merged = {}
            for y in set(collected.get("assets", {})) | set(collected.get("equity", {})):
                a = collected.get("assets", {}).get(y, (None, 0))[1]
                e = collected.get("equity", {}).get(y, (None, 0))[1]
                if a is not None and e is not None:
                    merged[y] = ("USD", a - e)
            collected["liabilities"] = merged
        except Exception as e:
            print(f"    ⚠️ liabilities fallback: {e}")

    # 分红（普通股股息）
    dividends = {}
    try:
        d = concept(cik, "CommonStockDividendsCashPaid")
        for unit, frames in d.get("units", {}).items():
            for item in frames:
                if item.get("form") == "10-K" and item.get("fp") == "FY":
                    dividends[item["fy"]] = (unit, item["val"])
    except Exception as e:
        print(f"    ⚠️ dividends: {e}")

    years = sorted({y for v in collected.values() for y in v.keys()}, reverse=True)[:8]

    # 流通股（稀释）—— 优先快照，避免 XBRL 单位缩放歧义
    shares = {}
    snap = SHARES_MM_SNAPSHOT.get(sym)
    if snap:
        for y in years:
            shares[y] = snap * 1e6  # 转回股数，保持下游 /1e6 逻辑一致
    else:
        try:
            shares = _annual_shares(concept(cik, "WeightedAverageNumberOfDilutedSharesOutstanding"))
        except Exception as e:
            print(f"    ⚠️ shares: {e}")

    rows = []
    for y in years:
        row = {"year": y}
        for key in tags:
            if y in collected[key]:
                unit, val = collected[key][y]
                row[f"{key}_mm"] = round(val / 1e6, 1)
        if y in shares:
            row["shares_dil_mm"] = round(shares[y] / 1e6, 1)
        if y in dividends:
            unit, val = dividends[y]
            row["dividends_paid_mm"] = round(val / 1e6, 1)
        rows.append(row)

    # 派生指标
    price = PRICE_SNAPSHOT.get(sym)
    for row in rows:
        rev = row.get("revenue_mm"); ni = row.get("netIncome_mm")
        ocf = row.get("ocf_mm"); capex = row.get("capex_mm")
        eq = row.get("equity_mm"); assets = row.get("assets_mm")
        if rev and ni is not None:
            row["netMargin_pct"] = round(ni / rev * 100, 1)
        if ocf is not None and capex is not None:
            row["fcf_mm"] = round(ocf - abs(capex), 1)
        if assets and ni is not None:
            row["roa_pct"] = round(ni / assets * 100, 1)
        # ROE 用期初+期末平均权益（避免负权益失真）
        if eq is not None:
            # 找上一年权益
            idx = years.index(y)
            prev_eq = rows[idx + 1].get("equity_mm") if idx + 1 < len(rows) else None
            if prev_eq is not None:
                avg_eq = (eq + prev_eq) / 2
                if avg_eq != 0:
                    row["roe_avg_pct"] = round(ni / avg_eq * 100, 1)
        # 市值/PE 估算（仅最新年）
        if price and row.get("shares_dil_mm"):
            mcap = price * row["shares_dil_mm"] * 1e6
            row["mktcap_mm_est"] = round(mcap / 1e6, 1)
            if ni:
                row["pe_est"] = round(mcap / (ni * 1e6), 1)
            if row.get("fcf_mm"):
                row["p_fcf_est"] = round(mcap / (row["fcf_mm"] * 1e6), 1)
    out["annual"] = rows
    return out


def main():
    syms = sys.argv[1:] or ["MCD", "YUM"]
    for sym in syms:
        try:
            print(f"\n=== 拉取 {sym} ===")
            data = fetch(sym)
            outf = CACHE / f"US_{sym}_sec.json"
            outf.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            if data["annual"]:
                a = data["annual"][0]
                print(f"  最新年 {a['year']}: 营收={a.get('revenue_mm')} 净利={a.get('netIncome_mm')} 净利率={a.get('netMargin_pct')} ROA={a.get('roa_pct')} 估值估算PE={a.get('pe_est')}")
            print(f"  已保存: {outf}")
        except Exception as e:
            print(f"  ⚠️ {sym} 失败: {e}")


if __name__ == "__main__":
    main()
