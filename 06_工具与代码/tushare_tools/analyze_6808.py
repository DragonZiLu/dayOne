#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""高鑫零售 06808.HK 精确验算：净现金三口径 / PB分位 / FCF / 三情景估值"""
import json, sys
from pathlib import Path
import pandas as pd
_H = Path(__file__).resolve().parent
sys.path.insert(0, str(_H))
D = _H / "cache" / "hk_6808"
DETAIL = _H / "cache" / "高鑫零售_06808_detail.json"

fx = float(pd.read_csv(D / "fx_hkd_cny.csv").iloc[-1]["央行中间价"]) / 100  # HKD->CNY
price = 0.885  # HKEX 2026-12-08 13:28
shares = 95.405047  # 亿股
mcap_hkd = price * shares
mcap_cny = mcap_hkd * fx
print(f"汇率 HKD/CNY = {fx:.4f} (央行中间价 2026-12-08)")
print(f"现价 {price} HKD × {shares} 亿股 = 市值 {mcap_hkd:.2f} 亿 HKD = {mcap_cny:.2f} 亿 CNY")

d = json.load(open(DETAIL, encoding="utf-8"))
bs = d["balancesheet_interim_yi"]
cf = d["cashflow_interim_yi"]
ic = d["income_interim_yi"]

print("\n=== 净现金三口径（2026-09-30，亿 CNY）===")
def g(src, key, date):
    return src.get(key, {}).get(date)
cash = g(bs, "现金及等价物", "2026-09-30")
dep = g(bs, "短期存款", "2026-09-30")
fvn = g(bs, "短期金融资产_公允价值", "2026-09-30")
loan = g(bs, "短期贷款", "2026-09-30")
lease_cur = g(bs, "融资租赁负债_流动", "2026-09-30")
lease_ncur = g(bs, "融资租赁负债_非流动", "2026-09-30")
gross_cash = cash + dep + fvn
print(f"现金及等价物 {cash} + 短期存款 {dep} + 短期金融资产 {fvn} = 广义现金 {gross_cash:.2f}")
print(f"口径① 广义现金 − 短贷 {loan} = {gross_cash-loan:.2f}  (占市值 {(gross_cash-loan)/mcap_cny*100:.1f}%)")
print(f"口径② 口径① − 租赁负债({lease_cur}+{lease_ncur}) = {gross_cash-loan-lease_cur-lease_ncur:.2f}  (占市值 {(gross_cash-loan-lease_cur-lease_ncur)/mcap_cny*100:.1f}%)")
print(f"口径③ 公司披露净现金 105.20  (占市值 {105.20/mcap_cny*100:.1f}%)")
print(f"EV(口径①) = 市值 {mcap_cny:.2f} − 净现金 {gross_cash-loan:.2f} = {mcap_cny-(gross_cash-loan):.2f}  → 负EV")

print("\n=== FCF/EV 5年（负EV则失效）===")
years = ["20220331", "20230331", "20240403", "20250331", "20260331"]
ann_cf = json.load(open(_H / "cache" / "高鑫零售_06808_financials.json", encoding="utf-8"))["cashflow_with_fcf_yi"]
ann_bs = json.load(open(_H / "cache" / "高鑫零售_06808_financials.json", encoding="utf-8"))["balancesheet_annual_yi"]
for dt in ["2022-03-31", "2023-03-31", "2024-03-31", "2025-03-31", "2026-03-31"]:
    ocf = g(ann_cf, "经营业务现金净额_OCF", dt)
    capex_pp = g(ann_cf, "购建固定资产_CAPEX_PP", dt) or 0
    capex_int = g(ann_cf, "购建无形资产及其他资产_CAPEX_INT", dt) or 0
    fcf = ocf + capex_pp + capex_int  # capex为负数
    c = g(ann_bs, "现金及等价物", dt); dep_ = g(ann_bs, "短期存款", dt) or 0
    lv = g(ann_bs, "短期贷款", dt) or 0
    lc = g(ann_bs, "融资租赁负债_流动", dt) or 0; lnc = g(ann_bs, "融资租赁负债_非流动", dt) or 0
    netcash = c + dep_ + lv*0 - lv - lc - lnc  # 广义现金(现金+存款+金融资产略) - 有息
    print(f"{dt}: OCF {ocf:.2f} + CAPEX({capex_pp:.2f},{capex_int:.2f}) = FCF {fcf:.2f} | 净现金(口径②近似) {netcash:.2f} | FCF/市值 {fcf/mcap_cny*100:.1f}%")

print("\n=== PB 历史分位（百度估值，近10年）===")
pb = pd.read_csv(D / "ak_val10y_市净率.csv")
cur_pb = 0.434  # Tushare pb_ttm @2026-09-30
pct = (pb["value"] < cur_pb).mean() * 100
print(f"当前 PB(TTM) {cur_pb}x | 10年 min {pb.value.min():.2f} / median {pb.value.median():.2f} / max {pb.value.max():.2f} | 分位 {pct:.1f}%")
print(f"现价隐含 PB = {price} HKD × {fx:.4f} / BPS 1.6912 CNY = {price*fx/1.6912:.3f}x")

print("\n=== 三情景估值（PB锚 + 净现金底 + 正常化盈利）===")
bps = 1.6912  # 2026-09-30 BPS CNY
for name, pb_x, np_cny, pe in [("乐观 Bull", 0.80, 10.0, 18), ("中性 Base", 0.55, 4.0, 15), ("悲观 Bear", 0.38, 0.0, 12)]:
    pb_px = bps * pb_x / fx
    np_px = (np_cny / shares) / fx * pe if np_cny > 0 else 0
    print(f"{name}: PB {pb_x}x → {pb_px:.2f} HKD | 正常化净利 {np_cny}亿×PE{pe} → {np_px:.2f} HKD | 取 {(pb_px+np_px)/2 if np_px else pb_px:.2f} HKD (较现价 {((pb_px+np_px)/2 if np_px else pb_px)/price-1:+.1%})")

print("\n=== 股息可持续验算 ===")
for fy, dps in [("FY2025", 0.34), ("FY2026", 0.17), ("FY2027E", 0.17)]:
    print(f"{fy}: DPS {dps} HKD → 股息率 {dps/price*100:.2f}% | 派息总额 {dps*shares:.2f} 亿 HKD = {dps*shares*fx:.2f} 亿 CNY")
print(f"FY2027H1 归母亏损 −5.14 亿 CNY，中期派息 0.085 HKD × 95.4亿股 = {0.085*shares:.2f} 亿 HKD = {0.085*shares*fx:.2f} 亿 CNY（亏损派息）")
