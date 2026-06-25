#!/usr/bin/env python3
"""调试 fund_portfolio 返回的数据结构"""
import sys, time
from pathlib import Path
_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
import tushare as ts
from config import tushare_cfg
pro = ts.pro_api(tushare_cfg.token)

time.sleep(0.5)
df = pro.fund_portfolio(ts_code="515180.SH")
print(f"总记录数: {len(df)}")
print(f"列: {list(df.columns)}")

# 看 end_date 分布
print(f"\nend_date 分布:")
print(df['end_date'].value_counts().sort_index())

# 最新的 end_date
latest = df['end_date'].max()
latest_df = df[df['end_date'] == latest]
print(f"\n最新期 {latest}: {len(latest_df)} 条")

# 看 symbol 列
if 'symbol' in latest_df.columns:
    print(f"\nsymbol 样本 (前10): {latest_df['symbol'].head(10).tolist()}")
elif 'con_code' in latest_df.columns:
    print(f"\ncon_code 样本: {latest_df['con_code'].head(10).tolist()}")

# 看 stk_mkv_ratio 列
if 'stk_mkv_ratio' in latest_df.columns:
    print(f"\nstk_mkv_ratio 分布:")
    ratios = latest_df['stk_mkv_ratio']
    print(f"  min={ratios.min()}, max={ratios.max()}, zeros={(ratios<=0).sum()}, >0={(ratios>0).sum()}")

# 检查是否有更多数据但列名不同
print(f"\n完整列名: {list(df.columns)}")
print(f"\n前5行全列:")
print(df.head().to_string())
