#!/usr/bin/env python3
"""快速调试：找最近交易日和数据格式"""
import sys, time
from pathlib import Path
from datetime import datetime, timedelta
_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
import tushare as ts
from config import tushare_cfg
pro = ts.pro_api(tushare_cfg.token)

# 1. 找最近的交易日
today = datetime.now()
print(f"今天: {today}")
time.sleep(0.5)
# 回溯找最近有数据的交易日
for d_delta in range(0, 15):
    d = (today - timedelta(days=d_delta)).strftime("%Y%m%d")
    try:
        df = pro.daily_basic(ts_code="000001.SZ", trade_date=d)
        if df is not None and not df.empty:
            print(f"✅ 最近交易日: {d}")
            break
    except:
        pass

# 2. 测试批量获取 103 只股票
test_codes_str = "601088.SH,600188.SH,601225.SH,601919.SH,600256.SH,600546.SH,601699.SH,600295.SH,603565.SH,601666.SH,600971.SH,600123.SH,600997.SH"
time.sleep(0.5)
df = pro.daily_basic(ts_code=test_codes_str, trade_date=d)
if df is not None and not df.empty:
    print(f"✅ 批量 daily_basic: {len(df)} rows on {d}")
    print(df[['ts_code', 'close', 'pe_ttm', 'pb', 'dv_ratio']].head().to_string())
else:
    print("❌ 批量 daily_basic empty")

# 3. 检查 dividend 接口
time.sleep(0.5)
# 试试不同的参数组合
df = pro.dividend(ts_code="601088.SH")
if df is not None and not df.empty:
    print(f"✅ dividend (no end_date): {len(df)} rows")
    print(f"  列: {list(df.columns)}")
    print(df.head(3).to_string())
else:
    print("❌ dividend empty with no end_date")
    # 试试 ann_date
    df2 = pro.dividend(ts_code="601088.SH", ann_date="20250101")
    if df2 is not None and not df2.empty:
        print(f"✅ dividend with ann_date: {len(df2)} rows")
