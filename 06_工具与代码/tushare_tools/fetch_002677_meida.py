#!/usr/bin/env python3
"""浙江美大(002677.SZ): 全面财务数据抓取"""
import sys, json
from pathlib import Path
_PROJ = Path("/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools")
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro
import pandas as pd

pro = init_pro()
ts_code = "002677.SZ"
cache_dir = _PROJ / "cache"
cache_dir.mkdir(exist_ok=True)

print("=" * 60)
print("浙江美大 (002677.SZ) 财务数据抓取")
print("=" * 60)

# ---- 1. 基本信息 & 最新估值 ----
print("\n【1】基本信息 & 当前估值")
basic = pro.daily_basic(ts_code=ts_code, trade_date='20260730',
                        fields='ts_code,trade_date,close,total_mv,pb,pe_ttm,dv_ttm,turnover_rate_f')
if basic is None or basic.empty:
    # 取最近交易日
    basic = pro.daily_basic(ts_code=ts_code, start_date='20260720', end_date='20260731',
                            fields='ts_code,trade_date,close,total_mv,pb,pe_ttm,dv_ttm,turnover_rate_f')
if basic is not None and not basic.empty:
    r = basic.sort_values('trade_date').iloc[-1]
    print(f"  最新日期:  {r['trade_date']}")
    print(f"  收盘价:    {r['close']} 元")
    print(f"  总市值:    {r['total_mv']/10000:.2f} 亿元")
    print(f"  PE(TTM):   {r['pe_ttm']}")
    print(f"  PB:        {r['pb']}")
    print(f"  股息率:    {r['dv_ttm']}%")
    basic_dict = r.to_dict()
else:
    print("  无估值数据（可能处于停牌状态）")
    basic_dict = {}

# ---- 2. 年度利润表 (2018-2025) ----
print("\n【2】年度利润表")
income_fields = ('ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,'
                 'total_profit,n_income_attr_p,sell_exp,admin_exp,fin_exp,grossprofit_margin')
df_inc = pro.income(ts_code=ts_code, start_date='20180101', end_date='20260101',
                    period_type='FY', fields=income_fields)
if df_inc is None or df_inc.empty:
    df_inc = pro.income(ts_code=ts_code, start_date='20180101', end_date='20260101',
                        fields=income_fields)
    if df_inc is not None:
        df_inc = df_inc[df_inc['end_date'].str.endswith('1231')]

if df_inc is not None and not df_inc.empty:
    df_inc = df_inc.drop_duplicates('end_date').sort_values('end_date')
    print(f"{'年份':<8}{'营收(亿)':<10}{'毛利率%':<10}{'净利润(亿)':<12}{'净利率%':<10}")
    for _, row in df_inc.iterrows():
        rev = row['revenue'] / 1e8 if pd.notna(row['revenue']) else None
        net = row['n_income_attr_p'] / 1e8 if pd.notna(row['n_income_attr_p']) else None
        gpm = row['grossprofit_margin'] if pd.notna(row.get('grossprofit_margin')) else (
            (row['revenue'] - row['oper_cost']) / row['revenue'] * 100
            if pd.notna(row['revenue']) and pd.notna(row['oper_cost']) and row['revenue'] != 0 else None
        )
        npm = net / rev * 100 if rev and net else None
        print(f"  {row['end_date'][:4]:<6}  "
              f"{rev:.2f}{'':4}" if rev else f"  {row['end_date'][:4]:<6}  N/A{'':7}", end="")
        print(f"{gpm:.1f}%{'':5}" if gpm else f"N/A{'':8}", end="")
        print(f"{net:.3f}{'':8}" if net else f"N/A{'':11}", end="")
        print(f"{npm:.1f}%" if npm else "N/A")
    inc_records = df_inc.to_dict('records')
else:
    print("  无数据")
    inc_records = []

# ---- 3. 年度现金流 ----
print("\n【3】年度现金流量表")
cf_fields = 'ts_code,end_date,n_cashflow_act,free_cashflow,n_cashflow_inv_act,n_cash_flows_fnc_act,c_pay_dist_dpcp_int_exp'
df_cf = pro.cashflow(ts_code=ts_code, start_date='20180101', end_date='20260101',
                     fields=cf_fields)
if df_cf is not None and not df_cf.empty:
    df_cf = df_cf[df_cf['end_date'].str.endswith('1231')].drop_duplicates('end_date').sort_values('end_date')
    print(f"{'年份':<8}{'OCF(亿)':<12}{'FCF(亿)':<12}{'分红(亿)':<10}")
    for _, row in df_cf.iterrows():
        ocf = row['n_cashflow_act'] / 1e8 if pd.notna(row['n_cashflow_act']) else None
        fcf = row['free_cashflow'] / 1e8 if pd.notna(row.get('free_cashflow')) else None
        div = row['c_pay_dist_dpcp_int_exp'] / 1e8 if pd.notna(row.get('c_pay_dist_dpcp_int_exp')) else None
        print(f"  {row['end_date'][:4]:<6}  "
              f"{ocf:+.2f}{'':6}" if ocf is not None else f"  {row['end_date'][:4]:<6}  N/A{'':9}", end="")
        print(f"{fcf:+.2f}{'':6}" if fcf is not None else f"N/A{'':9}", end="")
        print(f"{div:.2f}" if div is not None else "N/A")
    cf_records = df_cf.to_dict('records')
else:
    print("  无数据")
    cf_records = []

# ---- 4. 年度资产负债表 ----
print("\n【4】年度资产负债表")
bs_fields = 'ts_code,end_date,total_assets,total_liab,total_hldr_eqy_exc_min_int,money_cap,notes_receiv,accounts_receiv,inventories,lt_borr,st_borr'
df_bs = pro.balancesheet(ts_code=ts_code, start_date='20180101', end_date='20260101',
                         fields=bs_fields)
if df_bs is not None and not df_bs.empty:
    df_bs = df_bs[df_bs['end_date'].str.endswith('1231')].drop_duplicates('end_date').sort_values('end_date')
    print(f"{'年份':<8}{'总资产(亿)':<12}{'净资产(亿)':<12}{'资产负债率%':<14}{'货币现金(亿)':<12}")
    for _, row in df_bs.iterrows():
        ta = row['total_assets'] / 1e8 if pd.notna(row['total_assets']) else None
        eq = row['total_hldr_eqy_exc_min_int'] / 1e8 if pd.notna(row['total_hldr_eqy_exc_min_int']) else None
        tl = row['total_liab'] / 1e8 if pd.notna(row['total_liab']) else None
        cash = row['money_cap'] / 1e8 if pd.notna(row.get('money_cap')) else None
        dr = tl / ta * 100 if ta and tl else None
        print(f"  {row['end_date'][:4]:<6}  "
              f"{ta:.2f}{'':6}" if ta else f"  {row['end_date'][:4]:<6}  N/A{'':9}", end="")
        print(f"{eq:.2f}{'':6}" if eq else f"N/A{'':9}", end="")
        print(f"{dr:.1f}%{'':7}" if dr else f"N/A{'':12}", end="")
        print(f"{cash:.2f}" if cash else "N/A")
    bs_records = df_bs.to_dict('records')
else:
    print("  无数据")
    bs_records = []

# ---- 5. ROE / ROIC 等关键指标 ----
print("\n【5】关键财务指标 (fina_indicator)")
fi_fields = 'ts_code,end_date,roe,roa,debt_to_assets,grossprofit_margin,netprofit_margin,ocf_to_or,current_ratio,quick_ratio,inv_turn,ar_turn,assets_turn'
df_fi = pro.fina_indicator(ts_code=ts_code, start_date='20180101', end_date='20260101',
                           fields=fi_fields)
if df_fi is not None and not df_fi.empty:
    df_fi = df_fi[df_fi['end_date'].str.endswith('1231')].drop_duplicates('end_date').sort_values('end_date')
    print(f"{'年份':<8}{'ROE%':<10}{'ROA%':<10}{'毛利率%':<10}{'净利率%':<10}{'负债率%':<10}")
    for _, row in df_fi.iterrows():
        print(f"  {row['end_date'][:4]:<6}  "
              f"{row.get('roe', 'N/A'):<8}  "
              f"{row.get('roa', 'N/A'):<8}  "
              f"{row.get('grossprofit_margin', 'N/A'):<8}  "
              f"{row.get('netprofit_margin', 'N/A'):<8}  "
              f"{row.get('debt_to_assets', 'N/A')}")
    fi_records = df_fi.to_dict('records')
else:
    print("  无数据")
    fi_records = []

# ---- 6. 最新季报 ----
print("\n【6】最新季度利润 (2024Q3/Q4, 2025全年, 2026Q1/Q2)")
for period in ['20240930','20241231','20250331','20250630','20250930','20251231','20260331']:
    df_q = pro.income(ts_code=ts_code, period=period,
                      fields='ts_code,end_date,revenue,n_income_attr_p,oper_cost')
    if df_q is not None and not df_q.empty:
        r = df_q.iloc[0]
        rev = r['revenue'] / 1e8 if pd.notna(r['revenue']) else None
        net = r['n_income_attr_p'] / 1e8 if pd.notna(r['n_income_attr_p']) else None
        print(f"  {period}: 营收={rev:.3f}亿  归母净利={net:.3f}亿" if rev else f"  {period}: 数据缺失")
    else:
        print(f"  {period}: 暂无数据")

# ---- 7. 分红历史 ----
print("\n【7】历史分红")
df_div = pro.dividend(ts_code=ts_code, fields='ts_code,ann_date,div_proc,cash_div_tax,record_date,pay_date,base_share')
if df_div is not None and not df_div.empty:
    df_div = df_div[df_div['div_proc'] == '实施'].sort_values('record_date', ascending=False)
    print(f"{'除权登记日':<14}{'每股分红(元税前)':<18}{'股本(亿股)':<12}")
    for _, row in df_div.head(10).iterrows():
        shares = row['base_share'] / 1e8 if pd.notna(row.get('base_share')) else None
        print(f"  {row.get('record_date','?'):<12}  {row.get('cash_div_tax','?'):<16}  {shares:.2f}" if shares else
              f"  {row.get('record_date','?'):<12}  {row.get('cash_div_tax','?')}")
    div_records = df_div.to_dict('records')
else:
    print("  无数据")
    div_records = []

# ---- 8. 股东信息 ----
print("\n【8】十大股东（最新）")
df_holder = pro.top10_holders(ts_code=ts_code, start_date='20240101', end_date='20260730')
if df_holder is not None and not df_holder.empty:
    latest = df_holder.sort_values('end_date', ascending=False).head(10)
    latest_period = latest['end_date'].iloc[0]
    print(f"  报告期: {latest_period}")
    top10 = latest[latest['end_date'] == latest_period]
    for _, row in top10.iterrows():
        print(f"  {row.get('holder_name','?'):<30}  {row.get('hold_ratio','?')}%")
else:
    print("  无数据")

# ---- 保存 cache ----
result = {
    "ts_code": ts_code,
    "basic": basic_dict,
    "income_fy": inc_records,
    "cashflow_fy": cf_records,
    "balancesheet_fy": bs_records,
    "fina_indicator": fi_records,
    "dividend": div_records,
}
import json
with open(cache_dir / "002677_data.json", "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2, default=str)
print("\n✅ 数据已保存至 cache/002677_data.json")
