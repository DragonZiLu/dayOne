#!/usr/bin/env python3
"""调试：尝试不同的指数代码和接口获取中证红利成分股"""
import sys
import time
from pathlib import Path

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))

import tushare as ts
from config import tushare_cfg

pro = ts.pro_api(tushare_cfg.token)

# 尝试不同代码
codes_to_try = [
    "000922.SH",
    "000922",
    "399922.SZ",
    "000922.CSI",
    "H00922.CSI",
]

print("=== index_weight ===")
for code in codes_to_try:
    time.sleep(0.5)
    try:
        df = pro.index_weight(index_code=code, trade_date="20250620")
        if df is not None and not df.empty:
            print(f"✅ {code}: {len(df)} 条")
            print(df.head(3))
        else:
            print(f"❌ {code}: 空结果")
    except Exception as e:
        print(f"❌ {code}: {e}")

print("\n=== index_member ===")
for code in codes_to_try:
    time.sleep(0.5)
    try:
        df = pro.index_member(index_code=code)
        if df is not None and not df.empty:
            print(f"✅ {code}: {len(df)} 条")
            print(df.head(3))
        else:
            print(f"❌ {code}: 空结果")
    except Exception as e:
        print(f"❌ {code}: {e}")

# 也查一下中证指数列表
print("\n=== index_basic 搜索 '红利' ===")
time.sleep(0.5)
try:
    df = pro.index_basic(market='SSE')
    if df is not None and not df.empty:
        dividend_idx = df[df['name'].str.contains('红利', na=False)]
        print(dividend_idx[['ts_code', 'name']].to_string())
except Exception as e:
    print(f"❌ {e}")
