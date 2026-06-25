#!/usr/bin/env python3
"""调试2：找中证红利指数正确代码"""
import sys, time
from pathlib import Path
_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
import tushare as ts
from config import tushare_cfg
pro = ts.pro_api(tushare_cfg.token)

# 尝试不同市场
print("=== index_basic(market='CSI') 搜索 ===")
for market in ['CSI', 'SSE', 'SZSE', 'MSCI']:
    time.sleep(0.5)
    try:
        df = pro.index_basic(market=market)
        if df is not None and not df.empty:
            # 找包含"中证"和"红利"的
            mask = df['name'].str.contains('中证.*红利|红利.*中证', na=False)
            matched = df[mask]
            if not matched.empty:
                print(f"  [{market}]: {len(matched)} 条")
                print(matched[['ts_code', 'name', 'publisher']].to_string())
    except Exception as e:
        print(f"  [{market}]: {e}")

# 直接试 000922 的 index_dailybasic
print("\n=== index_dailybasic 000922 ===")
for code in ["000922.SH", "000922.CSI", "H00922.CSI", "922000.CSI"]:
    time.sleep(0.5)
    try:
        df = pro.index_dailybasic(ts_code=code, trade_date="20250620")
        if df is not None and not df.empty:
            print(f"✅ {code}: {df.to_dict('records')}")
        else:
            print(f"❌ {code}: empty")
    except Exception as e:
        print(f"❌ {code}: {e}")

# 试试通过 515180 ETF 的 portfolio 获取完整持仓
print("\n=== fund_portfolio 515180 ===")
time.sleep(0.5)
try:
    df = pro.fund_portfolio(ts_code="515180.SH")
    if df is not None and not df.empty:
        print(f"✅ {len(df)} 条持仓记录")
        print(df.head(3))
    else:
        print("❌ 空")
except Exception as e:
    print(f"❌ {e}")
