#!/usr/bin/env python3
"""调试 daily_basic 批量获取问题"""
import sys, time
from pathlib import Path
_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
import tushare as ts
from config import tushare_cfg
pro = ts.pro_api(tushare_cfg.token)

# 测试不同大小的批量
codes = ["601088.SH", "600188.SH", "601225.SH", "601919.SH", "600256.SH",
         "600546.SH", "601699.SH", "600295.SH", "603565.SH", "601666.SH"]
trade_date = "20260625"

# 单只测试
for code in codes[:5]:
    time.sleep(0.5)
    df = pro.daily_basic(ts_code=code, trade_date=trade_date)
    if df is not None and not df.empty:
        print(f"✅ single {code}: close={df['close'].iloc[0]}, pe={df['pe_ttm'].iloc[0]}")
    else:
        print(f"❌ single {code}: empty")

# 2只批量
time.sleep(0.5)
codes_2 = ','.join(codes[:2])
df = pro.daily_basic(ts_code=codes_2, trade_date=trade_date)
if df is not None and not df.empty:
    print(f"✅ 2只: {len(df)}")
else:
    print(f"❌ 2只: empty")

# 5只批量
time.sleep(0.5)
codes_5 = ','.join(codes[:5])
df = pro.daily_basic(ts_code=codes_5, trade_date=trade_date)
if df is not None and not df.empty:
    print(f"✅ 5只: {len(df)}")
else:
    print(f"❌ 5只: empty")

# 10只批量
time.sleep(0.5)
codes_10 = ','.join(codes[:10])
df = pro.daily_basic(ts_code=codes_10, trade_date=trade_date)
if df is not None and not df.empty:
    print(f"✅ 10只: {len(df)}")
else:
    print(f"❌ 10只: empty")
    # 试试不用 trade_date，用 start_date/end_date
    time.sleep(0.5)
    df2 = pro.daily_basic(ts_code=codes_10, start_date="20250601", end_date="20250630")
    if df2 is not None and not df2.empty:
        print(f"✅ 10只 with range: {len(df2)} rows")
        print(df2[['ts_code', 'trade_date']].head().to_string())
    else:
        print("❌ 10只 with range: empty")
