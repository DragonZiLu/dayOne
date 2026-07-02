#!/usr/bin/env python3
"""
获取东山精密(002384.SZ)及其同行的最新研究数据
"""
import sys
import json
from pathlib import Path
from datetime import datetime

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))

try:
    import tushare as ts
    from config import tushare_cfg
    from tushare_helper import init_pro, get_stock_basic_info, get_dividend_data
except ImportError as e:
    print(f"❌ 导入失败: {e}")
    sys.exit(1)

def get_quarterly_data(pro, ts_code: str, year: int, quarter: int):
    """获取单季度财务数据"""
    try:
        q_map = {1: '0331', 2: '0630', 3: '0930', 4: '1231'}
        end_date = f"{year}{q_map[quarter]}"
        start_date = f"{year}0101"
        
        # 利润表
        income_df = pro.income(ts_code=ts_code, start_date=start_date, end_date=f"{year+1}0101",
                               fields='ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,total_profit,net_profit,n_income_attr_p')
        income_data = None
        if income_df is not None and not income_df.empty:
            income_df['end_date_str'] = income_df['end_date'].astype(str).str[:8]
            rows = income_df[income_df['end_date_str'] == end_date]
            if not rows.empty:
                rows = rows.sort_values('ann_date', ascending=False)
                income_data = rows.iloc[0].to_dict()
        
        # 现金流量表
        cf_df = pro.cashflow(ts_code=ts_code, start_date=start_date, end_date=f"{year+1}0101",
                             fields='ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta')
        cf_data = None
        if cf_df is not None and not cf_df.empty:
            cf_df['end_date_str'] = cf_df['end_date'].astype(str).str[:8]
            rows = cf_df[cf_df['end_date_str'] == end_date]
            if not rows.empty:
                rows = rows.sort_values('ann_date', ascending=False)
                cf_data = rows.iloc[0].to_dict()
        
        return {'income': income_data, 'cashflow': cf_data}
    except Exception as e:
        print(f"❌ 获取季报数据失败 ({ts_code}, {year}Q{quarter}): {e}")
        return None

def get_fina_indicator(pro, ts_code: str, year: int, quarter: int = None):
    """获取财务指标（ROE等）"""
    try:
        if quarter:
            q_map = {1: '0331', 2: '0630', 3: '0930', 4: '1231'}
            end_date = f"{year}{q_map[quarter]}"
        else:
            end_date = f"{year}1231"
        
        df = pro.fina_indicator(ts_code=ts_code, end_date=end_date,
                                fields='ts_code,end_date,roe,roe_dt,roa,netprofit_margin,grossprofit_margin,debt_to_assets,ocf_to_revenue')
        if df is not None and not df.empty:
            return df.iloc[0].to_dict()
    except Exception as e:
        print(f"❌ 获取财务指标失败: {e}")
    return None

def main():
    print("=" * 70)
    print("📊 东山精密(002384.SZ) 及同行最新数据获取")
    print("=" * 70)
    
    pro = init_pro()
    
    # ===== 东山精密 =====
    target = "002384.SZ"
    print(f"\n{'='*60}")
    print(f"📊 1. {target} 东山精密")
    print(f"{'='*60}")
    
    basic = get_stock_basic_info(pro, target)
    if basic:
        print(f"  名称: {basic.get('name')}")
        print(f"  行业: {basic.get('industry')}")
        print(f"  上市日期: {basic.get('list_date')}")
        print(f"  最新交易日: {basic.get('trade_date')}")
        print(f"  PE(TTM): {basic.get('pe_ttm')}")
        print(f"  PB: {basic.get('pb')}")
        print(f"  PS(TTM): {basic.get('ps_ttm')}")
        print(f"  股息率: {basic.get('dv_ttm')}%")
        print(f"  总市值: {basic.get('total_mv')} 万")
    
    # Q1 2026 数据
    print(f"\n  📅 Q1 2026 季报数据:")
    q1_data = get_quarterly_data(pro, target, 2026, 1)
    if q1_data and q1_data['income']:
        inc = q1_data['income']
        print(f"    营收: {inc.get('total_revenue', 'N/A')} 元")
        print(f"    归母净利: {inc.get('n_income_attr_p', 'N/A')} 元")
        print(f"    营业利润: {inc.get('operate_profit', 'N/A')} 元")
    if q1_data and q1_data['cashflow']:
        cf = q1_data['cashflow']
        print(f"    经营现金流: {cf.get('n_cashflow_act', 'N/A')} 元")
        print(f"    购建固定资产: {cf.get('c_pay_acq_const_fiolta', 'N/A')} 元")
    
    # ROE等指标
    print(f"\n  📊 财务指标:")
    for yr in [2020, 2021, 2022, 2023, 2024, 2025]:
        fina = get_fina_indicator(pro, target, yr)
        if fina:
            print(f"    {yr}: ROE={fina.get('roe', 'N/A')}%, 毛利率={fina.get('grossprofit_margin', 'N/A')}%, 净利率={fina.get('netprofit_margin', 'N/A')}%, 负债率={fina.get('debt_to_assets', 'N/A')}%")
    
    # 分红数据
    print(f"\n  💰 分红数据:")
    div_df = get_dividend_data(pro, target, start_year=2020)
    if div_df is not None and not div_df.empty:
        for _, row in div_df.iterrows():
            print(f"    {row.get('end_date', 'N/A')}: 每股{row.get('stk_bo_rate', 'N/A')}元")
    
    # ===== 同行对比 =====
    peers = [
        ("002938.SZ", "鹏鼎控股"),
        ("002916.SZ", "深南电路"),
        ("300308.SZ", "中际旭创"),
        ("300502.SZ", "新易盛"),
        ("002475.SZ", "立讯精密"),
    ]
    
    print(f"\n{'='*60}")
    print(f"📊 2. 同行估值对比")
    print(f"{'='*60}")
    
    for code, name in peers:
        try:
            basic_p = get_stock_basic_info(pro, code)
            if basic_p:
                pe = basic_p.get('pe_ttm', 'N/A')
                pb = basic_p.get('pb', 'N/A')
                mv = basic_p.get('total_mv', 'N/A')
                if mv and mv != 'N/A':
                    mv_str = f"{float(mv)/1e8:.0f}亿"
                else:
                    mv_str = 'N/A'
                print(f"\n  📌 {name} ({code})")
                print(f"     PE(TTM): {pe} | PB: {pb} | 市值: {mv_str} | 股息率: {basic_p.get('dv_ttm', 'N/A')}%")
                
                # 同行也获取Q1 2026和ROE
                if code in ["002938.SZ", "002916.SZ", "300308.SZ"]:
                    q1p = get_quarterly_data(pro, code, 2026, 1)
                    if q1p and q1p['income']:
                        inc_p = q1p['income']
                        rev = inc_p.get('total_revenue', 0) or 0
                        np_p = inc_p.get('n_income_attr_p', 0) or 0
                        if rev:
                            rev_str = f"{float(rev)/1e8:.1f}亿"
                        else:
                            rev_str = 'N/A'
                        if np_p:
                            np_str = f"{float(np_p)/1e8:.2f}亿"
                        else:
                            np_str = 'N/A'
                        print(f"     Q1 2026 营收: {rev_str} | 归母净利: {np_str}")
                    
                    # 2025年报ROE
                    for yr in [2025]:
                        fina_p = get_fina_indicator(pro, code, yr)
                        if fina_p:
                            print(f"     {yr}: ROE={fina_p.get('roe', 'N/A')}%, 毛利率={fina_p.get('grossprofit_margin', 'N/A')}%, 负债率={fina_p.get('debt_to_assets', 'N/A')}%")
        except Exception as e:
            print(f"  ❌ {name} 获取失败: {e}")
    
    # ===== 2025年年报详细数据 =====
    print(f"\n{'='*60}")
    print(f"📊 3. 东山精密 2020-2025 年报详细数据")
    print(f"{'='*60}")
    
    from tushare_helper import get_financial_data
    for yr in range(2020, 2026):
        print(f"\n  📅 {yr}年:")
        data = get_financial_data(pro, target, yr)
        if data:
            inc = data.get('income', {})
            cf = data.get('cashflow', {})
            bal = data.get('balance', {})
            
            rev = inc.get('total_revenue', 0) or inc.get('revenue', 0) or 0
            np_val = inc.get('n_income_attr_p', 0) or 0
            ocf_val = cf.get('n_cashflow_act', 0) or 0
            capex_val = cf.get('c_pay_acq_const_fiolta', 0) or 0
            ta_val = bal.get('total_assets', 0) or 0
            tl_val = bal.get('total_liab', 0) or 0
            
            rev_b = float(rev) / 1e8 if rev else 0
            np_b = float(np_val) / 1e8 if np_val else 0
            ocf_b = float(ocf_val) / 1e8 if ocf_val else 0
            capex_b = float(capex_val) / 1e8 if capex_val else 0
            fcf_b = ocf_b - capex_b
            ta_b = float(ta_val) / 1e8 if ta_val else 0
            tl_b = float(tl_val) / 1e8 if tl_val else 0
            
            print(f"    营收: {rev_b:.1f}亿 | 归母净利: {np_b:.2f}亿")
            print(f"    OCF: {ocf_b:.1f}亿 | CAPEX: {capex_b:.1f}亿 | FCF: {fcf_b:.1f}亿")
            print(f"    总资产: {ta_b:.1f}亿 | 总负债: {tl_b:.1f}亿 | D/A: {tl_b/ta_b*100 if ta_b else 0:.1f}%")
    
    print(f"\n{'='*60}")
    print("✅ 数据获取完成")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()
