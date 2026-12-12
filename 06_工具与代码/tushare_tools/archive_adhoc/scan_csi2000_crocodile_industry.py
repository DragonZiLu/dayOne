#!/usr/bin/env python3
"""
寒武纪鳄鱼 · 中证2000 行业低迷周期判断
对中证2000 Stage3 候选所属行业，拉同行业可比公司 2025 年报净利同比，
判断行业整体是否处于亏损/低迷周期（快速筛选器第③问）。

建筑工程/运输设备 已有 csi1000 结论（低迷），此处仅补 农药化肥/水力发电。
"""
import sys
import time
from pathlib import Path

import pandas as pd

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro, rate_limit_wait

WEEKLY = Path.home() / "Work" / "weekly_harness"
STOCK_BASIC = WEEKLY / "data" / "stock_basic.csv"
OUT_DIR = _PROJ / "csi2000_scan"

# 候选及其行业（需新判断的行业）
CANDIDATES = {
    "600731.SH": ("湖南海利", "农药化肥"),
    "002039.SZ": ("黔源电力", "水力发电"),
}

SAMPLE_PER_IND = 8


def main():
    pro = init_pro()
    sb = pd.read_csv(STOCK_BASIC)
    sb = sb[sb["list_status"] == "L"]

    rows = []
    for code, (name, ind) in CANDIDATES.items():
        peers = sb[sb["industry"] == ind]
        peers = peers[~peers["name"].str.contains("ST|退", na=False)]
        sample_codes = peers["ts_code"].tolist()
        sample_codes = [code] + [c for c in sample_codes if c != code]
        sample_codes = sample_codes[:SAMPLE_PER_IND]

        ind_rows = []
        for sc in sample_codes:
            try:
                d = pro.income(
                    ts_code=sc,
                    fields="ts_code,end_date,n_income_attr_p,ann_date",
                    start_date="20230101",
                )
                rate_limit_wait()
                if d is None or d.empty:
                    continue
                d = d[d["end_date"].astype(str).str.endswith("1231")].copy()
                d["year"] = d["end_date"].astype(str).str[:4].astype(int)
                d = d.drop_duplicates(subset=["year"], keep="last").sort_values("year")
                rec = {"ts_code": sc, "industry": ind}
                n = len(d)
                if n >= 3:
                    y25, y24, y23 = (d.iloc[-1]["n_income_attr_p"],
                                     d.iloc[-2]["n_income_attr_p"],
                                     d.iloc[-3]["n_income_attr_p"])
                    rec["np_2025"] = y25 / 1e8
                    rec["np_2024"] = y24 / 1e8
                    rec["np_2023"] = y23 / 1e8
                    rec["yoy_2025"] = (y25 / y24 - 1) * 100 if y24 and y24 > 0 else None
                    rec["yoy_2024"] = (y24 / y23 - 1) * 100 if y23 and y23 > 0 else None
                    rec["loss_2025"] = y25 < 0
                ind_rows.append(rec)
                time.sleep(0.2)
            except Exception as e:
                print(f"  ⚠️ {sc}: {e}")
                time.sleep(0.5)

        df_ind = pd.DataFrame(ind_rows)
        if not df_ind.empty:
            loss_ratio = df_ind["loss_2025"].mean() if "loss_2025" in df_ind else 0
            med_yoy = df_ind["yoy_2025"].median() if "yoy_2025" in df_ind else None
            summary = {
                "industry": ind,
                "n_peers": len(df_ind),
                "loss_ratio_2025": round(loss_ratio, 2),
                "med_yoy_2025": round(med_yoy, 1) if pd.notna(med_yoy) else None,
                "industry_depressed": (loss_ratio >= 0.3) or (med_yoy is not None and med_yoy < -10),
            }
            rows.append(summary)
            print(f"\n【{ind}】样本{len(df_ind)}家 | 2025亏损占比 {loss_ratio:.0%} | 净利同比中位 {med_yoy:.1f}% | 低迷={summary['industry_depressed']}")
            for _, r in df_ind.iterrows():
                print(f"  {r['ts_code']}: 2025净利 {r.get('np_2025', 'NA')}亿 | yoy {r.get('yoy_2025', 'NA')}%")

    out = pd.DataFrame(rows)
    out.to_csv(OUT_DIR / "industry_depression.csv", index=False)
    print(f"\n✅ 行业景气判断已保存: {OUT_DIR / 'industry_depression.csv'}")


if __name__ == "__main__":
    main()
