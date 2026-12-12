#!/usr/bin/env python3
"""北京人力: 资产负债明细(识别客户代付资金) + 业务分部构成"""
import sys, json
from pathlib import Path
_PROJ = Path("/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools")
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro
pro = init_pro()
ts_code = "600861.SH"
cache_dir = _PROJ / "cache"

# 1. 资产负债表负债侧明细 (2025年报)
print("=== 2025 资产负债明细 ===")
bal_f = ('ts_code,ann_date,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,'
         'money_cap,trad_asset,notes_receivable,accounts_receivable,prepayment,'
         'accounts_payable,adv_receipts,contract_liab,oth_payable, payroll_payable,'
         'taxes_payable, agent_business_liab, other_liab, defer_income')
df = pro.balancesheet(ts_code=ts_code, period='20251231', fields=bal_f)
if df is not None and not df.empty:
    r = df.iloc[0]
    for k in ['total_assets','total_liab','total_hldr_eqy_inc_min_int','money_cap','trad_asset',
              'notes_receivable','accounts_receivable','prepayment','accounts_payable',
              'adv_receipts','contract_liab','oth_payable','payroll_payable','taxes_payable',
              'agent_business_liab','other_liab','defer_income']:
        print(f"  {k}: {r.get(k)}")

# 2. 业务分部构成 2024 & 2025
print("\n=== 主营业务分部 (按产品) ===")
for y in ['20241231','20251231']:
    df = pro.fina_mainbz(ts_code=ts_code, period=y, fields='ts_code,end_date,name,income,ratio')
    if df is not None and not df.empty:
        print(f"\n--- {y} ---")
        for _, r in df.iterrows():
            print(f"  {r['name']}: 收入={r['income']} 占比={r['ratio']}")
    else:
        print(f"{y} 无分部数据")

# 3. 控股股东 / 股本结构
print("\n=== 前十大股东(最新) ===")
df = pro.top10_holders(ts_code=ts_code, period='20260331')
if df is not None and not df.empty:
    for _, r in df.head(10).iterrows():
        print(f"  {r.get('holder_name')}: 持股={r.get('hold_ratio')}% 性质={r.get('holder_type')}")
else:
    print("无")
