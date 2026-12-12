#!/usr/bin/env python3
"""
蜜雪集团 2097.HK 港股财务接口可用性测试
系统测试所有 Tushare 港股财务接口，找出可用接口和正确调用方式
"""
import sys
import time
from pathlib import Path
_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro

pro = init_pro()

CODE = "02097.HK"
PERIOD = "20251231"

# 候选接口名（基于 Tushare 文档 + 常见命名）
candidates = [
    # 基础信息类
    ("hk_basic", lambda: pro.hk_basic(ts_code=CODE)),
    ("hk_daily", lambda: pro.hk_daily(ts_code=CODE, start_date="20260701", end_date="20260730")),
    
    # 财务指标类（综合）
    ("hk_financials", lambda: pro.hk_financials(ts_code=CODE, period=PERIOD)),
    ("hk_financial_indicators", lambda: pro.hk_financial_indicators(ts_code=CODE, period=PERIOD)),
    ("hk_indice", lambda: pro.hk_indice(ts_code=CODE, period=PERIOD)),
    
    # 利润表类
    ("hk_profit", lambda: pro.hk_profit(ts_code=CODE, period=PERIOD)),
    ("hk_income", lambda: pro.hk_income(ts_code=CODE, period=PERIOD)),
    ("hk_income_statement", lambda: pro.hk_income_statement(ts_code=CODE, period=PERIOD)),
    
    # 现金流量表类
    ("hk_cashflow", lambda: pro.hk_cashflow(ts_code=CODE, period=PERIOD)),
    ("hk_cash_flow", lambda: pro.hk_cash_flow(ts_code=CODE, period=PERIOD)),
    ("hk_cashflow_statement", lambda: pro.hk_cashflow_statement(ts_code=CODE, period=PERIOD)),
    
    # 资产负债表类
    ("hk_balancesheet", lambda: pro.hk_balancesheet(ts_code=CODE, period=PERIOD)),
    ("hk_balance_sheet", lambda: pro.hk_balance_sheet(ts_code=CODE, period=PERIOD)),
    ("hk_balance", lambda: pro.hk_balance(ts_code=CODE, period=PERIOD)),
    
    # 衍生财务类
    ("hk_deriv_financials", lambda: pro.hk_deriv_financials(ts_code=CODE, period=PERIOD)),
    ("hk_foreigner", lambda: pro.hk_foreigner(ts_code=CODE)),
    
    # 持仓/资金类
    ("hk_hold", lambda: pro.hk_hold(ts_code=CODE)),
    ("hk_moneyflow", lambda: pro.hk_moneyflow(ts_code=CODE)),
]

print(f"\n{'='*60}")
print(f"测试 {len(candidates)} 个 Tushare 港股接口候选")
print(f"目标: {CODE} 期间: {PERIOD}")
print(f"{'='*60}\n")

results = {"ok": [], "no_permission": [], "wrong_name": [], "other_error": []}

for name, fn in candidates:
    try:
        df = fn()
        if df is None:
            print(f"  ⚪ {name}: None")
            results["other_error"].append((name, "返回 None"))
        elif hasattr(df, 'empty') and df.empty:
            print(f"  ⚪ {name}: empty DataFrame")
            results["other_error"].append((name, "空 DataFrame"))
        else:
            cols = list(df.columns)[:15]
            print(f"  ✅ {name}: rows={len(df)} cols={cols}")
            if len(df) > 0:
                print(f"     首行: {df.iloc[0].to_dict()}")
            results["ok"].append((name, len(df), cols))
    except Exception as e:
        err = str(e)
        if "没有接口" in err or "访问权限" in err:
            print(f"  🔒 {name}: 无权限 ({err[:60]})")
            results["no_permission"].append((name, err[:80]))
        elif "请指定正确的接口名" in err or "不存在" in err:
            print(f"  ❌ {name}: 接口名错误")
            results["wrong_name"].append((name, err[:80]))
        else:
            print(f"  ⚠️  {name}: {err[:80]}")
            results["other_error"].append((name, err[:80]))
    time.sleep(0.3)  # 避免频率超限

print(f"\n{'='*60}")
print("汇总")
print(f"{'='*60}")
print(f"✅ 可用接口 ({len(results['ok'])}): {[r[0] for r in results['ok']]}")
print(f"🔒 无权限接口 ({len(results['no_permission'])}): {[r[0] for r in results['no_permission']]}")
print(f"❌ 接口名错误 ({len(results['wrong_name'])}): {[r[0] for r in results['wrong_name']]}")
print(f"⚠️  其他错误 ({len(results['other_error'])}): {[r[0] for r in results['other_error']]}")
