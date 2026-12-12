#!/usr/bin/env python3
"""对比用：拉取长江电力(600900.SH)最新估值 + 2020-2025 财务，输出可比指标。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro, get_stock_basic_info, get_financial_data

pro = init_pro()
code = "600900.SH"

# 1) 当前估值（自动回溯最近交易日）
print("="*60)
print("长江电力 600900.SH 当前估值（Tushare daily_basic）")
print("="*60)
basic = get_stock_basic_info(pro, code)
for k in ['ts_code','name','industry','list_date','trade_date','pe_ttm','pb','ps_ttm','dv_ttm','total_mv','circ_mv']:
    if k in basic:
        v = basic[k]
        if k in ('total_mv','circ_mv') and v is not None:
            v = f"{v/1e8:.1f} 亿"
        print(f"  {k}: {v}")

# 2) 多年财务
print("\n" + "="*60)
print("长江电力 2020-2025 年度财务（单位：亿元）")
print("="*60)
print(f"{'年份':<6}{'营收':>10}{'归母净利':>10}{'OCF':>10}{'CapEx':>10}{'FCF':>10}{'总资产':>12}{'总负债':>12}")
for y in range(2020, 2026):
    d = get_financial_data(pro, code, y)
    if d and d['income']:
        inc = d['income']; cf = d['cashflow']; bal = d['balance']
        rev = inc.get('revenue') or inc.get('total_revenue')
        ni = inc.get('n_income_attr_p')
        ocf = cf.get('n_cashflow_act') if cf else None
        capex = cf.get('c_pay_acq_const_fiolta') if cf else None
        ta = bal.get('total_assets') if bal else None
        tl = bal.get('total_liab') if bal else None
        fcf = (ocf - capex) if (ocf is not None and capex is not None) else None
        def b(x): return f"{x/1e8:.1f}" if x is not None else "NA"
        print(f"{y:<6}{b(rev):>10}{b(ni):>10}{b(ocf):>10}{b(capex):>10}{b(fcf):>10}{b(ta):>12}{b(tl):>12}")

# 3) ROE / 负债率 / 股息率（fina_indicator，年度）
print("\n" + "="*60)
print("长江电力 年度 ROE / 资产负债率（fina_indicator）")
print("="*60)
fi = pro.fina_indicator(ts_code=code, start_period='20200101', end_period='20251231',
                        fields='ts_code,end_date,roe,debt_to_assets')
if fi is not None and not fi.empty:
    fi['ed'] = fi['end_date'].astype(str).str[:8]
    ann = fi[fi['ed'].str.endswith('1231')].sort_values('end_date')
    for _, r in ann.iterrows():
        print(f"  {r['ed'][:4]}: ROE={r['roe']:.2f}%  负债率={r['debt_to_assets']:.2f}%")
