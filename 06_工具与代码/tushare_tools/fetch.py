#!/usr/bin/env python3
"""
统一的 Tushare 研究数据获取工具（替代全部 fetch_*.py 副本）

用法：
  python3 fetch.py --code 600276
  python3 fetch.py --code 002027.SZ --years 2018 2025 --quarters 20260331 20250331 --peers 600900.SH 601985.SH
  python3 fetch.py --code 300866.SZ --fina --stk-div --industry "电子"

功能：一次性获取 基本信息 + 年报(多年) + 季报(含同比) + 分红 + 财务指标 + 同行对比，
输出到 cache/{ts_code}_research_data.json。缓存结构向后兼容 update_reports.py(demand: financial_data[year])
与 dcf_002027.py(demand: annual[year])。

设计原则（减法）：把 28 个 fetch_XXXXXX.py 副本收敛为一个参数化脚本。
"""
import sys
import json
import math
import argparse
import time
from pathlib import Path

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))

from tushare_helper import (
    init_pro,
    get_stock_basic_info,
    get_dividend_data,
    rate_limit_wait,
)

# ---- 字段定义（集中管理，避免各脚本字段漂移）----
INCOME_FIELDS = (
    'ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,operate_profit,'
    'total_profit,income_tax,net_profit,n_income_attr_p,sell_exp,admin_exp,rd_exp,'
    'fin_exp,fin_exp_int_exp,fin_exp_int_inc,assets_impair_loss,credit_impair_loss'
)
CASHFLOW_FIELDS = (
    'ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta,'
    'c_fr_sale_sg,c_inf_fr_operate_a,c_paid_to_for_empl,c_paid_for_taxes,'
    'depr_fa_coga_dpba,amort_intang_assets,lt_amort_deferred_exp'
)
BALANCE_FIELDS = (
    'ts_code,ann_date,end_date,total_assets,total_liab,'
    'total_cur_assets,total_cur_liab,'
    'total_hldr_eqy_inc_min_int,total_hldr_eqy_exc_min_int,'
    'money_cap,trad_asset,notes_receiv,accounts_receiv,receiv_financing,'
    'prepayment,oth_receiv,oth_rcv_total,inventories,cip,cip_total,fix_assets,fix_assets_total,intan_assets,r_and_d,goodwill,produce_bio_assets,treasury_share,'
    'st_borr,lt_borr,non_cur_liab_due_1y,bond_payable,lease_liab,'
    'acct_payable,notes_payable,adv_receipts,contract_liab,debt_to_assets'
)
FINA_FIELDS = (
    'ts_code,ann_date,end_date,roe,roe_dt,roa,roic,eps,bps,profit_dedt,dividend,'
    'or_yoy,netprofit_yoy,dt_netprofit_yoy,netprofit_margin,grossprofit_margin,'
    'debt_to_assets,current_ratio,quick_ratio,ebit_interest_cover,ocf_to_revenue,'
    'assets_turn,inv_turn,ar_turn,q_sales_yoy,q_sales_qoq,q_dtprofit,q_profit_yoy,q_profit_qoq'
)


def _to_native(v):
    """numpy / pandas 标量转原生类型，便于 json 序列化。"""
    if hasattr(v, 'item'):
        try:
            v = v.item()
        except Exception:
            pass
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    return v


def _row_to_dict(row):
    return {k: _to_native(v) for k, v in row.items()}


def _pick_period(df, end_date):
    """从报表 df 中选出指定 end_date(YYYYMMDD) 的最新公告行（合并同日多条记录的非空字段）。"""
    if df is None or df.empty:
        return None
    d = df.copy()
    d['ed'] = d['end_date'].astype(str).str.replace('-', '', regex=False).str[:8]
    rows = d[d['ed'] == end_date]
    if rows.empty:
        return None
    rows = rows.sort_values('ann_date', ascending=False)
    merged = rows.bfill().iloc[0]
    return _row_to_dict(merged)


def _fetch_period(pro, ts_code, year, end_date, fields):
    """按 end_date 取单期单张表（income/cashflow/balancesheet 通用）。"""
    try:
        df = pro.query(
            _table_of(fields),
            ts_code=ts_code,
            period=end_date,
            fields=fields,
        )
        return _pick_period(df, end_date)
    except Exception as e:
        print(f"  ⚠️ 取数失败({end_date}): {e}")
        return None


def _table_of(fields):
    """根据字段推断表名。"""
    if 'n_cashflow_act' in fields:
        return 'cashflow'
    if 'total_assets' in fields:
        return 'balancesheet'
    return 'income'


def fetch_basic(pro, ts_code):
    basic = get_stock_basic_info(pro, ts_code)
    if basic:
        basic = {k: _to_native(v) for k, v in basic.items()}
    return basic or {}


def fetch_years(pro, ts_code, years):
    """取多年年报数据。返回 {str(year): {income, cashflow, balance}}。"""
    result = {}
    for year in years:
        rate_limit_wait()
        inc = _fetch_period(pro, ts_code, year, f"{year}1231", INCOME_FIELDS)
        cf = _fetch_period(pro, ts_code, year, f"{year}1231", CASHFLOW_FIELDS)
        bal = _fetch_period(pro, ts_code, year, f"{year}1231", BALANCE_FIELDS)
        result[str(year)] = {'income': inc, 'cashflow': cf, 'balance': bal}
        if inc:
            print(f"    {year}年报: 营收={_yi(inc.get('revenue'))} 归母净利={_yi(inc.get('n_income_attr_p'))}")
        else:
            print(f"    {year}年报: 无数据")
    return result


def fetch_quarters(pro, ts_code, quarters):
    """取季报(含去年同季用于同比 + 季报期 fina_indicator)。返回 {'YYYYQn': {...}}。"""
    result = {}
    for q_end in quarters:
        year = int(q_end[:4])
        rate_limit_wait()
        inc = _fetch_period(pro, ts_code, year, q_end, INCOME_FIELDS)
        cf = _fetch_period(pro, ts_code, year, q_end, CASHFLOW_FIELDS)
        bal = _fetch_period(pro, ts_code, year, q_end, BALANCE_FIELDS)
        fina = None
        try:
            df_fi = pro.fina_indicator(ts_code=ts_code, period=q_end, fields=FINA_FIELDS)
            fina = _pick_period(df_fi, q_end)
        except Exception:
            fina = None
        label = _q_label(q_end)
        result[label] = {'income': inc, 'cashflow': cf, 'balance': bal, 'fina': fina}
        if inc:
            print(f"    {label}: 营收={_yi(inc.get('revenue'))} 归母净利={_yi(inc.get('n_income_attr_p'))}")
    return result


def fetch_fina_indicator(pro, ts_code, years):
    """取年度财务指标(ROE/EPS/毛利率/负债率等)。"""
    result = {}
    for year in years:
        rate_limit_wait()
        try:
            end_date = f"{year}1231"
            df = pro.fina_indicator(ts_code=ts_code, period=end_date, fields=FINA_FIELDS)
            picked = _pick_period(df, end_date)
            if picked:
                result[str(year)] = picked
                print(f"    {year} 指标: ROE={picked.get('roe')} ROIC={picked.get('roic')} 负债率={picked.get('debt_to_assets')}")
        except Exception as e:
            print(f"  ⚠️ fina_indicator {year}: {e}")
    return result


def fetch_peers(pro, peer_codes):
    """取同行基本信息(估值/市值)。"""
    peers = {}
    for code in peer_codes:
        rate_limit_wait()
        b = get_stock_basic_info(pro, code)
        if b:
            b = {k: _to_native(v) for k, v in b.items()}
            peers[code] = b
            print(f"    同行 {code}: PE={b.get('pe_ttm')} PB={b.get('pb')} 股息率={b.get('dv_ttm')}% 市值={_mv_yi(b.get('total_mv'))}")
    return peers


def fetch_stk_div(pro, ts_code):
    """每股分红(现金分红 cash_div / 送转 stk_div)，合并进缓存。
    注意：Tushare 无 pro.stk_div 独立接口，正确接口为 pro.dividend；
    且 dividend 接口同时传 start_date+end_date 区间会返回空，故不传区间取全部。
    """
    try:
        df = pro.dividend(ts_code=ts_code,
                          fields='ts_code,end_date,stk_div,cash_div,cash_div_tax,div_paydate')
        if df is not None and not df.empty:
            return df.to_dict('records')
    except Exception as e:
        print(f"  ⚠️ stk_div: {e}")
    return None


def _yi(v):
    try:
        return round(float(v) / 1e8, 2)
    except (TypeError, ValueError):
        return 'N/A'


def _mv_yi(v):
    try:
        return f"{float(v)/1e4:.0f}亿"
    except (TypeError, ValueError):
        return 'N/A'


def _q_label(end_date):
    m = end_date[4:6]
    qmap = {'03': 'Q1', '06': 'Q2', '09': 'Q3', '12': 'Q4'}
    return f"{end_date[:4]}{qmap.get(m, end_date[4:])}"


def parse_args():
    p = argparse.ArgumentParser(description="Tushare 研究数据统一获取工具")
    p.add_argument('--code', required=True, help='股票代码，如 600276 或 600276.SH')
    p.add_argument('--years', nargs='+', type=int, default=list(range(2020, 2026)),
                   help='年报年份列表，默认 2020..2025')
    p.add_argument('--quarters', nargs='+', default=None,
                   help='季报 end_date 列表(YYYYMMDD)。默认仅 2026Q1；与 --no-default-q 互斥')
    p.add_argument('--no-default-q', action='store_true', help='不自动取 2026Q1')
    p.add_argument('--peers', nargs='+', default=None, help='同行对比代码列表')
    p.add_argument('--fina', action='store_true', help='附加取 fina_indicator(ROE/EPS等)')
    p.add_argument('--stk-div', action='store_true', help='附加取每股分红 stk_div')
    p.add_argument('--out', default=None, help='输出目录，默认 cache/')
    return p.parse_args()


def main():
    args = parse_args()
    code = args.code.strip().upper()
    if '.' in code:
        ts_code = code
    else:
        # 无交易所后缀时自动判断：6/9 开头 -> 上交所(.SH)，其余 -> 深交所(.SZ)
        ts_code = f"{code}.SH" if code[0] in ('6', '9') else f"{code}.SZ"

    if args.quarters:
        quarters = list(args.quarters)
    elif args.no_default_q:
        quarters = []
    else:
        quarters = ['20260331']

    pro = init_pro()
    print(f"\n{'='*60}\n📊 获取 {ts_code} 研究数据\n{'='*60}")

    data = {
        'ts_code': ts_code,
        'basic_info': {},
        'financial_data': {},  # 扁平年度格式（update_reports.py 兼容）
        'annual': {},          # 同结构别名（dcf_002027.py 兼容）
        'quarterly': {},
        'dividend_data': None,
        'fina_indicator': None,
        'stk_div': None,
        'peers': None,
    }

    # 1. 基本信息
    print("\n1️⃣ 基本信息...")
    basic = fetch_basic(pro, ts_code)
    data['basic_info'] = basic
    if basic:
        print(f"   名称:{basic.get('name')} 行业:{basic.get('industry')} PE:{basic.get('pe_ttm')} PB:{basic.get('pb')} 股息率:{basic.get('dv_ttm')}% 市值:{_mv_yi(basic.get('total_mv'))}")

    # 2. 年报
    print(f"\n2️⃣ 年报 ({args.years[0]}-{args.years[-1]})...")
    annual = fetch_years(pro, ts_code, args.years)
    data['annual'] = annual
    data['financial_data'] = annual  # 兼容引用

    # 3. 季报
    if quarters:
        print("\n3️⃣ 季报...")
        data['quarterly'] = fetch_quarters(pro, ts_code, quarters)

    # 4. 分红
    print("\n4️⃣ 分红...")
    div = get_dividend_data(pro, ts_code, start_year=min(args.years))
    if div is not None and not div.empty:
        data['dividend_data'] = div.to_dict('records')
        print(f"    {len(data['dividend_data'])} 条分红记录")

    # 5. 财务指标
    if args.fina:
        print("\n5️⃣ 财务指标(fina_indicator)...")
        data['fina_indicator'] = fetch_fina_indicator(pro, ts_code, args.years)

    # 6. 同行对比
    if args.peers:
        print("\n6️⃣ 同行对比...")
        data['peers'] = fetch_peers(pro, args.peers)

    # 7. 每股分红
    if args.stk_div:
        print("\n7️⃣ 每股分红(stk_div)...")
        data['stk_div'] = fetch_stk_div(pro, ts_code)

    # 保存
    out_dir = Path(args.out) if args.out else (_PROJ / 'cache')
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_file = out_dir / f"{ts_code}_research_data.json"
    with open(cache_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)
    print(f"\n💾 已保存: {cache_file}")
    print(f"{'='*60}\n✅ 完成\n{'='*60}")


if __name__ == "__main__":
    main()
