#!/usr/bin/env python3
"""调试数据获取"""
import sys, time
from pathlib import Path
from datetime import datetime, timedelta
_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
import tushare as ts
from config import tushare_cfg
pro = ts.pro_api(tushare_cfg.token)

# 测试 daily_basic
test_codes = "601088.SH,600188.SH,601225.SH,601919.SH"

# 尝试最近的交易日
for d_delta in range(0, 10, 2):
    d = (datetime.now() - timedelta(days=d_delta)).strftime("%Y%m%d")
    time.sleep(0.5)
    print(f"\n--- daily_basic trade_date={d} ---")
    try:
        df = pro.daily_basic(ts_code=test_codes, trade_date=d)
        if df is not None and not df.empty:
            print(f"✅ {len(df)} rows")
            print(df[['ts_code', 'trade_date', 'close', 'pe_ttm', 'pb', 'dv_ratio']].to_string())
        else:
            print(f"❌ empty")
    except Exception as e:
        print(f"❌ {e}")

# 测试 dividend
time.sleep(0.5)
print("\n--- dividend 601088.SH ---")
try:
    df = pro.dividend(ts_code="601088.SH", end_date="20260625")
    if df is not None and not df.empty:
        print(f"✅ {len(df)} rows")
        print(df[['ts_code', 'end_date', 'cash_dvd_per_sh_pre_tax', 'div_date']].head(5).to_string())
    else:
        print(f"❌ empty")
except Exception as e:
    print(f"❌ {e}")

# 测试 fina_indicator
time.sleep(0.5)
print("\n--- fina_indicator ---")
try:
    df = pro.fina_indicator(ts_code="601088.SH,600188.SH", period="20251231")
    if df is not None and not df.empty:
        print(f"✅ {len(df)} rows")
        print(df[['ts_code', 'ann_date', 'roe', 'eps', 'netprofit_yoy']].head().to_string())
    else:
        print(f"❌ empty")
except Exception as e:
    print(f"❌ {e}")
