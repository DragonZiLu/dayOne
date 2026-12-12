#!/usr/bin/env python3
"""获取泡泡玛特 09992.HK 历年年末收盘价（用于 5 年 FCF/EV 历史表的市值计算）"""
import sys
import json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import akshare as ak
import pandas as pd

CACHE_DIR = Path(__file__).resolve().parent / "cache"
CACHE_DIR.mkdir(exist_ok=True)

STOCK = "09992"
STOCK_NAME = "泡泡玛特"

# 已知总股本（亿股），来自公司年报与公开披露
# 泡泡玛特 2020 年 12 月 IPO 时发行约 1.332 亿股新股，上市后总股本约 13.32 亿股
# 历年无大额增发拆股，简化处理为 13.32 亿股（实际数据若有微调需修正）
TOTAL_SHARES_BILLION = 13.32

# 关键年末日期（YYYY-MM-DD）
YEAR_END_DATES = {
    2020: "2020-12-31",
    2021: "2021-12-31",
    2022: "2022-12-30",  # 12/31 为非交易日
    2023: "2023-12-29",  # 12/31 周日
    2024: "2024-12-31",
    2025: "2025-12-31",
}


def main():
    print(f"=== 获取 {STOCK_NAME} ({STOCK}.HK) 港股日线行情 ===")
    # akshare 港股日线: stock_hk_hist_em
    # 优先 stock_hk_daily (新浪源，稳定)，失败则降级 stock_hk_hist (东方财富)
    try:
        print("  尝试 stock_hk_daily (新浪) ...")
        df = ak.stock_hk_daily(symbol=STOCK, adjust="qfq")
        # 该接口返回全部历史，需要本地过滤日期
    except Exception as e:
        print(f"  ⚠️ stock_hk_daily 失败: {e}")
        print("  尝试 stock_hk_hist (东方财富) ...")
        df = ak.stock_hk_hist(symbol=STOCK, period="daily",
                              start_date="20201201", end_date="20260731",
                              adjust="qfq")  # 前复权
    print(f"  原始行数: {len(df)}")
    if df.empty:
        print("  ❌ 无数据返回")
        return

    # 列名适配
    print(f"  列名: {df.columns.tolist()}")

    # 找日期列
    date_col = "日期" if "日期" in df.columns else df.columns[0]
    close_col = "收盘" if "收盘" in df.columns else "close"

    df[date_col] = pd.to_datetime(df[date_col])
    df[close_col] = pd.to_numeric(df[close_col], errors="coerce")
    df = df.sort_values(date_col).reset_index(drop=True)

    # 查找每个年末最近一个交易日的收盘价
    print(f"\n=== 年末收盘价（前复权）===")
    result = {"stock": f"{STOCK}.HK", "name": STOCK_NAME,
              "total_shares_billion": TOTAL_SHARES_BILLION,
              "generated_at": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
              "year_end_prices": {}}

    for year, target_date in YEAR_END_DATES.items():
        target = pd.to_datetime(target_date)
        # 找 <= target 的最近交易日
        mask = df[date_col] <= target
        if mask.sum() == 0:
            print(f"  {year} ({target_date}): 无数据")
            continue
        nearest_row = df[mask].iloc[-1]
        price = float(nearest_row[close_col])
        date_actual = nearest_row[date_col].strftime("%Y-%m-%d")
        market_cap_hkd_b = price * TOTAL_SHARES_BILLION  # 亿港元
        # 人民币换算：港币/人民币 ≈ 0.91 (近年波动 0.88-0.92)
        # 使用 0.91 作为简化汇率
        market_cap_cny_b = market_cap_hkd_b * 0.91

        print(f"  {year} ({date_actual}): 收盘价 HK${price:.2f} | 市值 {market_cap_hkd_b:.2f} 亿港元 ≈ {market_cap_cny_b:.2f} 亿人民币")

        result["year_end_prices"][year] = {
            "date": date_actual,
            "close_hkd": round(price, 2),
            "market_cap_hkd_billion": round(market_cap_hkd_b, 2),
            "market_cap_cny_billion": round(market_cap_cny_b, 2),
            "fx_hkd_cny": 0.91,
        }

    # 同时获取最新（2026-07-31 附近）股价做校验
    print(f"\n=== 最新行情 ===")
    latest_row = df.iloc[-1]
    latest_price = float(latest_row[close_col])
    latest_date = latest_row[date_col].strftime("%Y-%m-%d")
    latest_mcap_hkd = latest_price * TOTAL_SHARES_BILLION
    latest_mcap_cny = latest_mcap_hkd * 0.91
    print(f"  最新日期: {latest_date}")
    print(f"  最新收盘价（前复权）: HK${latest_price:.2f}")
    print(f"  最新市值: {latest_mcap_hkd:.2f} 亿港元 ≈ {latest_mcap_cny:.2f} 亿人民币")
    result["latest"] = {
        "date": latest_date,
        "close_hkd_qfq": round(latest_price, 2),
        "market_cap_hkd_billion": round(latest_mcap_hkd, 2),
        "market_cap_cny_billion": round(latest_mcap_cny, 2),
    }

    out = CACHE_DIR / f"popmart_{STOCK}_year_end_prices.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"\n✅ 已保存: {out}")


if __name__ == "__main__":
    main()
