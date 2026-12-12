#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""同行估值对比：港股用 hk_fina_indicator，A 股用 fina_indicator。"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro

pro = init_pro()
OUT = Path(__file__).parent / "cache" / "hk_01066"
OUT.mkdir(parents=True, exist_ok=True)

HK = {"01066.HK": "威高股份", "00853.HK": "微创医疗", "01789.HK": "爱康医疗",
      "01858.HK": "春立医疗", "02607.HK": "上海医药"}
A = {"688161.SH": "威高骨科", "002901.SZ": "大博医疗", "300003.SZ": "乐普医疗",
     "300453.SZ": "三鑫医疗", "603987.SH": "康德莱", "600529.SH": "山东药玻",
     "300529.SZ": "健帆生物", "688236.SH": "春立医疗A"}

rows = []
for code, name in HK.items():
    try:
        d = pro.hk_fina_indicator(ts_code=code, period="20251231")
        if d is None or d.empty:
            print("empty", code); continue
        r = d.iloc[0]
        rows.append(dict(code=code, name=name, mkt="HK",
                         rev=r.get("operate_income"), rev_yoy=r.get("operate_income_yoy"),
                         np=r.get("holder_profit"), np_yoy=r.get("holder_profit_yoy"),
                         gm=r.get("gross_profit_ratio"), npm=r.get("net_profit_ratio"),
                         roe=r.get("roe_avg"), roe_y=r.get("roe_yearly"),
                         debt=r.get("debt_asset_ratio"), eps=r.get("basic_eps"),
                         bps=r.get("bps"), dps=r.get("dps_hkd"), payout=r.get("divi_ratio")))
    except Exception as e:
        print("err", code, e)

for code, name in A.items():
    try:
        d = pro.fina_indicator(ts_code=code, period="20251231",
                               fields="ts_code,end_date,roe,roe_dt,grossprofit_margin,netprofit_margin,debt_to_assets,eps,bps,netprofit_yoy,or_yoy")
        if d is None or d.empty:
            print("empty", code); continue
        r = d.iloc[0]
        inc = pro.income(ts_code=code, period="20251231",
                         fields="ts_code,end_date,revenue,n_income_attr_p")
        rev = inc.iloc[0]["revenue"] if inc is not None and not inc.empty else None
        npa = inc.iloc[0]["n_income_attr_p"] if inc is not None and not inc.empty else None
        rows.append(dict(code=code, name=name, mkt="A", rev=rev, rev_yoy=r.get("or_yoy"),
                         np=npa, np_yoy=r.get("netprofit_yoy"), gm=r.get("grossprofit_margin"),
                         npm=r.get("netprofit_margin"), roe=r.get("roe"), roe_y=r.get("roe"),
                         debt=r.get("debt_to_assets"), eps=r.get("eps"), bps=r.get("bps"),
                         dps=None, payout=None))
    except Exception as e:
        print("err", code, e)

df = pd.DataFrame(rows)
df.to_csv(OUT / "peers_fy2025.csv", index=False)
pd.set_option("display.width", 250)
print(df.to_string(index=False))

# 实时价格与市值
print("\n=== 价格与市值 ===")
for code, name in list(HK.items()) + list(A.items()):
    try:
        if code.endswith("HK"):
            px = pro.hk_daily(ts_code=code, start_date="20261201", end_date="20261211")
            if px is None or px.empty:
                continue
            px = px.sort_values("trade_date").iloc[-1]
            print(f"{code} {name}: {px['trade_date']} {px['close']:.3f} HKD")
        else:
            px = pro.daily(ts_code=code, start_date="20261201", end_date="20261211")
            b = pro.daily_basic(ts_code=code, start_date="20261201", end_date="20261211",
                                fields="ts_code,trade_date,close,pe_ttm,pb,total_mv,circ_mv")
            if px is None or px.empty:
                continue
            print(f"{code} {name}: {b.iloc[0].to_dict()}")
    except Exception as e:
        print("px err", code, e)
