#!/usr/bin/env python3
"""汇丰控股 0005.HK 财务数据拉取与估值验算
- 行情：Tushare hk_daily（注意频次 1次/小时）
- 财务：HSBC 官方年报/中报（以美元报告，需手动维护关键数据）
- 估值：financial_rigor.py 验算 PE/PB/三情景

用法：
    python3 fetch_hsbc_hk.py           # 拉取最新行情 + 验算估值
    python3 fetch_hsbc_hk.py --history  # 拉取近 2 年历史行情（注意频次限制）
"""
import sys
import json
import argparse
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tushare_helper import init_pro

CACHE_DIR = Path(__file__).resolve().parent / "cache"
CACHE_DIR.mkdir(exist_ok=True)

# HSBC 关键财务数据（来自官方年报/中报，美元口径）
# 来源：HSBC 2025 Annual Results quick read + 2026 H1 Interim Report
HSBC_FINANCIALS = {
    "stock": "00005.HK",
    "name": "汇丰控股",
    "currency_report": "USD",
    "currency_price": "HKD",
    "fx_hkd_usd": 7.84,  # xueqiu 口径使用 7.84
    "annual": {
        # year: {revenue_bn, pbt_reported_bn, pbt_ex_notable_bn, pat_bn, eps_usd, bvps_usd,
        #        dps_usd, rote_pct, rote_ex_notable_pct, cet1_pct, nim_pct}
        2020: {"revenue_bn": 504, "pbt_reported_bn": 8.8, "pbt_ex_notable_bn": 12.2,
               "pat_bn": 5.5, "eps_usd": 0.27, "bvps_usd": 9.80, "dps_usd": 0.15,
               "rote_pct": 4.1, "rote_ex_notable_pct": 8.4, "cet1_pct": 15.9, "nim_pct": 1.32},
        2021: {"revenue_bn": 496, "pbt_reported_bn": 18.9, "pbt_ex_notable_bn": 18.4,
               "pat_bn": 14.7, "eps_usd": 0.74, "bvps_usd": 9.88, "dps_usd": 0.25,
               "rote_pct": 12.1, "rote_ex_notable_pct": 12.4, "cet1_pct": 15.8, "nim_pct": 1.19},
        2022: {"revenue_bn": 517, "pbt_reported_bn": 17.5, "pbt_ex_notable_bn": 24.1,
               "pat_bn": 14.8, "eps_usd": 0.74, "bvps_usd": 9.88, "dps_usd": 0.32,
               "rote_pct": 11.4, "rote_ex_notable_pct": 14.7, "cet1_pct": 14.4, "nim_pct": 1.20},
        2023: {"revenue_bn": 572, "pbt_reported_bn": 30.3, "pbt_ex_notable_bn": 30.1,
               "pat_bn": 24.4, "eps_usd": 1.30, "bvps_usd": 10.13, "dps_usd": 0.61,
               "rote_pct": 17.5, "rote_ex_notable_pct": 16.8, "cet1_pct": 14.6, "nim_pct": 1.66},
        2024: {"revenue_bn": 676, "pbt_reported_bn": 32.3, "pbt_ex_notable_bn": 32.4,
               "pat_bn": 23.4, "eps_usd": 1.24, "bvps_usd": 10.27, "dps_usd": 0.87,
               "rote_pct": 14.5, "rote_ex_notable_pct": 17.1, "cet1_pct": 13.6, "nim_pct": 1.56},
        2025: {"revenue_bn": 710, "pbt_reported_bn": 29.9, "pbt_ex_notable_bn": 36.6,
               "pat_bn": 21.1, "eps_usd": 1.21, "bvps_usd": 10.34, "dps_usd": 0.75,
               "rote_pct": 13.3, "rote_ex_notable_pct": 17.2, "cet1_pct": 14.9, "nim_pct": 1.55},
    },
    "interim_2026h1": {
        "revenue_bn": 37.74, "pbt_reported_bn": 19.52, "pbt_ex_notable_bn": 20.40,
        "pat_bn": 15.32, "eps_usd": 0.85, "bvps_usd": 10.08, "tbvps_usd": 9.36,
        "dps_interim_usd": 0.20, "rote_annualised_pct": 18.2, "rote_ex_notable_annualised_pct": 19.1,
        "cet1_pct": 14.1, "nim_pct": 1.61, "cost_income_pct": 46.2,
        "buyback_new_bn": 1.0,  # 2026-08-04 公告 $1bn 新回购
        "notable_items": {
            "malta_sale_loss_bn": 0.3, "restructuring_bn": 0.3, "uk_life_sale_loss_bn": 0.2,
        },
    },
    "segment_2026h1_pbt_bn": {  # constant currency
        "hong_kong": 5.14, "uk": None, "cib": None, "iwpb": None,  # UK/CIB/IWPB 需补全
    },
    "year_end_prices_hkd": {
        2021: 46.9, 2022: 48.55, 2023: 63.0, 2024: 75.8, 2025: 122.4,
    },
    "current_price_hkd": 162.3,  # 2026-08-18 快照
    "current_metrics": {
        "pe_ttm": 14.78, "pe_2025": 17.20, "pe_2026e": 12.24,
        "pb": 2.05, "pb_xueqiu": 1.81,
        "dividend_yield_ttm": 3.62, "dps_ttm_hkd": 5.88,
        "eps_ttm_hkd": 10.98, "bvps_hkd": 79.0,
        "market_cap_hkd_bn": 27883, "shares_bn": 17.18,
        "ytd_pct": 37.63, "high52w": 169.7, "low52w": 98.45,
    },
    "strategic_targets_2026_2028": {
        "rote_target_pct": 17, "revenue_growth_target_2028_pct": 5,
        "dividend_payout_target_pct": 50, "banking_nii_2026_bn": 46,
        "cet1_target_range_pct": "14-14.5", "opex_growth_target_pct": 1,
        "simplification_savings_bn": 2.0,  # 上调自 1.5
    },
    "major_events": {
        "2024_05_special_dividend_usd": 0.21,
        "2025_09_new_ceo": "Georges Elhedery",
        "2026_01_hangseng_privatisation": "完成，$0.5bn 协同预期 2028 末",
        "2026_08_new_buyback_bn": 1.0,
        "2026_h1_stablecoin_licence_hk": "获香港首张稳定币发行牌照",
        "disposals_2025_2026": [
            "UK 寿险", "南非", "斯里兰卡", "孟加拉零售（wind-down）",
            "印尼零售", "HSBC Life Singapore", "澳洲零售", "埃及零售",
        ],
    },
}


def fetch_price(ts_code="00005.HK", start_date="20260101", end_date=None):
    """获取最新行情（注意频次：1 次/小时）"""
    pro = init_pro()
    if end_date is None:
        end_date = datetime.now().strftime("%Y%m%d")
    try:
        df = pro.hk_daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
        df = df.sort_values("trade_date")
        print(f"\n=== {ts_code} 行情（{start_date} - {end_date}）===")
        print(f"最新交易日: {df.iloc[-1]['trade_date']}")
        print(f"  收盘: {df.iloc[-1]['close']} HKD")
        print(f"  最高: {df.iloc[-1]['high']}")
        print(f"  最低: {df.iloc[-1]['low']}")
        print(f"  涨跌幅: {df.iloc[-1]['pct_chg']}%")
        if len(df) >= 60:
            df_52w = df.tail(min(252, len(df)))
            print(f"\n52周区间: {df_52w['low'].min()} - {df_52w['high'].max()}")
        return df
    except Exception as e:
        print(f"⚠️ Tushare hk_daily 频次限制或错误：{e}")
        print("（频次 1 次/小时，建议稍后重试）")
        return None


def verify_valuation():
    """验算当前估值（基于缓存财务数据 + 当前股价）"""
    p = HSBC_FINANCIALS["current_price_hkd"]
    eps_2025_usd = HSBC_FINANCIALS["annual"][2025]["eps_usd"]
    eps_2026_h1_usd = HSBC_FINANCIALS["interim_2026h1"]["eps_usd"]
    fx = HSBC_FINANCIALS["fx_hkd_usd"]

    eps_2025_hkd = eps_2025_usd * fx
    eps_2026e_hkd = eps_2026_h1_usd * 2 * fx  # 年化
    bvps_hkd = HSBC_FINANCIALS["interim_2026h1"]["bvps_usd"] * fx
    dps_ttm_hkd = HSBC_FINANCIALS["annual"][2025]["dps_usd"] * fx

    print(f"\n=== 估值验算（基于 HSBC 官方数据，FX={fx} HKD/USD）===")
    print(f"当前股价: {p} HKD")
    print(f"2025 EPS: ${eps_2025_usd} = HK${eps_2025_hkd:.2f}")
    print(f"2026E EPS（H1×2）: ${eps_2026_h1_usd*2} = HK${eps_2026e_hkd:.2f}")
    print(f"BVPS (2026 H1): ${HSBC_FINANCIALS['interim_2026h1']['bvps_usd']} = HK${bvps_hkd:.2f}")
    print(f"DPS TTM (2025): ${HSBC_FINANCIALS['annual'][2025]['dps_usd']} = HK${dps_ttm_hkd:.2f}")
    print(f"\nPE 2025: {p/eps_2025_hkd:.2f}x")
    print(f"PE 2026E: {p/eps_2026e_hkd:.2f}x")
    print(f"PB: {p/bvps_hkd:.2f}x")
    print(f"股息率: {dps_ttm_hkd/p*100:.2f}%")
    # shares_bn = 17.18 (billion)，转亿需 ×10；市值(亿) = 价格 × 股本(亿) = 162.3 × 171.8
    market_cap_yi = p * HSBC_FINANCIALS['current_metrics']['shares_bn'] * 10
    print(f"\n市值: {market_cap_yi:,.0f} 亿港元（约 {market_cap_yi/10000:.2f} 万亿 HKD）")

    # 三情景估值
    print(f"\n=== 三情景估值（2026E EPS = HK${eps_2026e_hkd:.2f}，3 年）===")
    print(f"  乐观（10% 增, 14x PE）: HK${eps_2026e_hkd * 1.10**3 * 14:.1f}")
    print(f"  中性（5% 增, 11x PE）: HK${eps_2026e_hkd * 1.05**3 * 11:.1f}")
    print(f"  悲观（0% 增, 8x PE）: HK${eps_2026e_hkd * 8:.1f}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", action="store_true", help="拉取近 2 年历史行情（注意频次）")
    args = parser.parse_args()

    # 保存财务数据到缓存
    out = CACHE_DIR / "HSBC_00005_financials.json"
    out.write_text(json.dumps(HSBC_FINANCIALS, ensure_ascii=False, indent=2, default=str),
                   encoding="utf-8")
    print(f"✅ HSBC 财务数据已保存: {out}")

    # 验算估值
    verify_valuation()

    # 拉取行情（可选）
    if args.history:
        fetch_price(start_date="20240101")
    else:
        print("\n（如需拉取最新行情，使用 --history 参数；Tushare hk_daily 频次 1 次/小时）")


if __name__ == "__main__":
    main()
