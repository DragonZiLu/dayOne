#!/usr/bin/env python3
"""东鹏饮料(605499.SH) 财务数据获取 — 深度调研"""
import sys, os, json
from pathlib import Path
from datetime import datetime

_PROJ = Path("/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools")
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro, get_stock_basic_info
import tushare as ts

pro = init_pro()
ts_code = "605499.SH"
cache_dir = _PROJ / "cache"
cache_dir.mkdir(parents=True, exist_ok=True)

out = {}

# 1. 基本信息 + 当前估值
print("=== 基本信息 ===")
basic = get_stock_basic_info(pro, ts_code)
print(json.dumps(basic, ensure_ascii=False, indent=2, default=str))
out["basic"] = basic

# 2. 年度财务数据 (2020-2024) + 最新季报
annual_periods = ['20201231', '20211231', '20221231', '20231231', '20241231']
quarter_periods = ['20250331', '20250630', '20250930', '20251231', '20260331']

def get_period(end_point):
    """拉取指定报告期的利润表/现金流/资产负债表/财务指标"""
    income = pro.income(ts_code=ts_code, period=end_point,
                        fields='ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,net_profit,n_income_attr_p,sell_exp,admin_exp,fin_exp,rd_exp')
    cash = pro.cashflow(ts_code=ts_code, period=end_point,
                        fields='ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta,free_cashflow')
    bal = pro.balancesheet(ts_code=ts_code, period=end_point,
                        fields='ts_code,ann_date,end_date,total_assets,total_liab,total_hldr_eqy_inc_min_int,money_cap,short_liab,long_liab,notes_payable,accounts_receivable,inventories,contract_liab,prepayment')
    ind = pro.fina_indicator(ts_code=ts_code, period=end_point,
                        fields='ts_code,ann_date,end_date,roe,roe_dt,roa,gross_margin,netprofit_yoy,eps,bps,debt_to_assets,current_ratio,quick_ratio,op_yoy,ocfps,cfps,netprofit_margin,grossprofit_margin,inv_turn,ar_turn,assets_turn')
    def first(df):
        if df is not None and not df.empty:
            return df.iloc[0].to_dict()
        return None
    return {
        "income": first(income),
        "cashflow": first(cash),
        "balance": first(bal),
        "indicator": first(ind),
    }

out["periods"] = {}
for p in annual_periods:
    print(f"\n=== 年度 {p} ===")
    d = get_period(p)
    out["periods"][p] = d
    if d.get("indicator"):
        print("  ROE:", d["indicator"].get("roe"),
              " 净利率yoy:", d["indicator"].get("netprofit_yoy"),
              " 毛利率:", d["indicator"].get("grossprofit_margin"),
              " 负债率:", d["indicator"].get("debt_to_assets"))
    if d.get("income"):
        print("  营收:", d["income"].get("revenue"),
              " 归母净利:", d["income"].get("n_income_attr_p"),
              " 营业利润:", d["income"].get("operate_profit"))
    if d.get("cashflow"):
        print("  经营现金流:", d["cashflow"].get("n_cashflow_act"),
              " 资本支出:", d["cashflow"].get("c_pay_acq_const_fiolta"),
              " 自由现金流:", d["cashflow"].get("free_cashflow"))

for p in quarter_periods:
    print(f"\n=== 季报 {p} ===")
    d = get_period(p)
    out["periods"][p] = d
    if d.get("income"):
        print("  营收:", d["income"].get("revenue"),
              " 归母净利:", d["income"].get("n_income_attr_p"))
    if d.get("indicator"):
        print("  ROE(累计):", d["indicator"].get("roe"),
              " 净利率yoy:", d["indicator"].get("netprofit_yoy"))

# 3. 分红数据
print("\n=== 分红 ===")
div = pro.dividend(ts_code=ts_code, start_date='20200101',
                   fields='ts_code,end_date,div_proc,stk_bo_rate,cash_div,cash_div_tax,net_profit,div_paydate')
out["dividend"] = div.to_dict(orient='records') if div is not None and not div.empty else []
if div is not None and not div.empty:
    print(div.to_string())
else:
    print("无分红数据")

# 4. 申万行业
print("\n=== 申万行业 ===")
try:
    sw = pro.sw_industry(ts_code=ts_code, fields='ts_code,industry_name,industry_code,l1,l2,l3')
    out["sw_industry"] = sw.to_dict(orient='records') if sw is not None and not sw.empty else []
    print(sw.to_string() if sw is not None and not sw.empty else "无")
except Exception as e:
    print("sw_industry err:", e)
    out["sw_industry"] = []

# 5. 每日行情（获取最新PE/PB）
print("\n=== 最新行情/估值 ===")
try:
    daily_basic = pro.daily_basic(ts_code=ts_code, trade_date='',
                                  fields='ts_code,trade_date,close,pe,pe_ttm,pb,ps,ps_ttm,dv_ratio,dv_ttm,total_mv,circ_mv,turnover_rate')
    if daily_basic is not None and not daily_basic.empty:
        latest = daily_basic.iloc[0].to_dict()
        out["latest_daily"] = latest
        print(f"  最新日期: {latest.get('trade_date')}")
        print(f"  收盘价: {latest.get('close')}")
        print(f"  PE_TTM: {latest.get('pe_ttm')}")
        print(f"  PB: {latest.get('pb')}")
        print(f"  总市值(亿): {round(float(latest.get('total_mv', 0)) / 10000, 2) if latest.get('total_mv') else 'N/A'}")
        print(f"  股息率TTM: {latest.get('dv_ttm')}")
    else:
        out["latest_daily"] = {}
except Exception as e:
    print("daily_basic err:", e)
    out["latest_daily"] = {}

# 6. 历史PE分位（近5年日度数据取均值/分位）
print("\n=== PE/PB 历史分布（5年）===")
try:
    hist = pro.daily_basic(ts_code=ts_code, start_date='20210101', end_date='20260101',
                           fields='ts_code,trade_date,close,pe_ttm,pb,dv_ttm,total_mv')
    if hist is not None and not hist.empty:
        import statistics
        pe_vals = [float(x) for x in hist['pe_ttm'].dropna() if float(x) > 0 and float(x) < 200]
        pb_vals = [float(x) for x in hist['pb'].dropna() if float(x) > 0]
        dv_vals = [float(x) for x in hist['dv_ttm'].dropna() if float(x) > 0]
        if pe_vals:
            pe_curr = out.get("latest_daily", {}).get("pe_ttm")
            pe_curr_f = float(pe_curr) if pe_curr else None
            pe_pct = round(sum(1 for v in pe_vals if v < pe_curr_f) / len(pe_vals) * 100, 1) if pe_curr_f else None
            print(f"  PE_TTM 5年: 均值={round(statistics.mean(pe_vals),1)}, 中位={round(statistics.median(pe_vals),1)}, 最低={round(min(pe_vals),1)}, 最高={round(max(pe_vals),1)}")
            print(f"  当前PE_TTM={pe_curr}, 历史分位={pe_pct}%")
            out["pe_history"] = {"mean": round(statistics.mean(pe_vals),2), "median": round(statistics.median(pe_vals),2),
                                 "min": round(min(pe_vals),2), "max": round(max(pe_vals),2), "current_pct": pe_pct}
        if pb_vals:
            pb_curr = out.get("latest_daily", {}).get("pb")
            pb_curr_f = float(pb_curr) if pb_curr else None
            pb_pct = round(sum(1 for v in pb_vals if v < pb_curr_f) / len(pb_vals) * 100, 1) if pb_curr_f else None
            print(f"  PB 5年: 均值={round(statistics.mean(pb_vals),1)}, 中位={round(statistics.median(pb_vals),1)}")
            print(f"  当前PB={pb_curr}, 历史分位={pb_pct}%")
            out["pb_history"] = {"mean": round(statistics.mean(pb_vals),2), "median": round(statistics.median(pb_vals),2),
                                 "min": round(min(pb_vals),2), "max": round(max(pb_vals),2), "current_pct": pb_pct}
        if dv_vals:
            print(f"  股息率TTM 5年: 均值={round(statistics.mean(dv_vals),2)}%")
except Exception as e:
    print("历史分位计算 err:", e)

# 保存缓存
out_path = cache_dir / "605499_dongpeng_data.json"
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2, default=str)
print(f"\n✅ 已保存至 {out_path}")
