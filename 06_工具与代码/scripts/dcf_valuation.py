#!/usr/bin/env python3
"""
A 股 / 港股 DCF 估值工具 — 配套 Damodaran《Valuation Online》课程

优先级：
  1. 对 A 股（.SH/.SZ）和港股（.HK）自动通过 Tushare Pro API 拉取核心财务数据
  2. 用户可通过 CLI 参数手动覆盖任何字段（优先级最高）
  3. 无法获取 API 数据时降级为纯手动输入模式

用法示例：
  # A 股 — 全自动（只需股价+增长假设）
  python dcf_valuation.py --ticker 600519.SH --price 1800 --g-high 12 --g-stable 4

  # 港股 — 全自动
  python dcf_valuation.py --ticker 00700.HK --price 380 --g-high 15 --g-stable 5

  # 手动全参数（不依赖 API）
  python dcf_valuation.py --no-api --company XX --ticker 000000 \\
    --price 100 --shares 10 --debt 50 --equity-mkt 1000 \\
    --ebit 20 --capex 5 --da 3 --invested-capital 100
"""

import argparse
import io
import sys
import time
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Optional

# ─────────────────────────────────────────────
# 路径设置：让脚本能 import tushare_tools
# ─────────────────────────────────────────────
_SCRIPT_DIR = Path(__file__).parent
_TOOLS_DIR = _SCRIPT_DIR.parent / "tushare_tools"
sys.path.insert(0, str(_TOOLS_DIR))


# ─────────────────────────────────────────────
# API 层：Tushare 数据拉取
# ─────────────────────────────────────────────

def _try_import_tushare():
    """尝试导入 tushare，返回 (pro_api_or_None, error_msg)"""
    try:
        import tushare as ts
        from config import tushare_cfg
        if not tushare_cfg.token:
            return None, "TUSHARE_TOKEN 未配置，请在 06_工具与代码/tushare_tools/.env 中设置"
        pro = ts.pro_api(tushare_cfg.token)
        return pro, None
    except ImportError as e:
        return None, f"tushare 未安装: {e}（pip install tushare）"
    except Exception as e:
        return None, f"Tushare 初始化失败: {e}"


def _safe_call(fn, *args, retries=3, delay=1.0, **kwargs):
    """带重试的 API 调用"""
    for i in range(retries):
        try:
            result = fn(*args, **kwargs)
            return result
        except Exception as e:
            if i < retries - 1:
                time.sleep(delay)
            else:
                print(f"  ⚠ API 调用失败 ({fn.__name__}): {e}")
                return None


def _latest_annual_row(df, year_col="end_date", target_year: int = None):
    """从 DataFrame 中取指定年份（或最新年份）的年报行"""
    if df is None or df.empty:
        return None
    df = df.copy()
    df["_year"] = df[year_col].astype(str).str[:4].astype(int, errors="ignore")
    df["_month"] = df[year_col].astype(str).str[4:6]
    annual = df[df["_month"] == "12"]  # 年报 end_date 为 YYYYMM12
    if annual.empty:
        annual = df
    if target_year:
        annual = annual[annual["_year"] == target_year]
    if annual.empty:
        return None
    # 优先取最新公告
    if "ann_date" in annual.columns:
        annual = annual.sort_values("ann_date", ascending=False)
    return annual.iloc[0].to_dict()


def _find_research_dir(ticker: str, company: str) -> Optional[Path]:
    """
    根据股票代码和名称，在 03_市场调研/ 下查找对应的行业目录。
    查找策略：
      1. 先搜索目录下是否已有该公司的调研文件 → 取其所在目录
      2. 按代码匹配（600519 / 00700）→ 取所在目录
      3. A 股 → 03_市场调研/A股/ 下的子目录
         港股 → 03_市场调研/港股/ 下的子目录
      4. 找不到则返回 None
    """
    base = Path(__file__).parent.parent.parent / "03_市场调研"
    if not base.exists():
        return None

    ticker_upper = ticker.upper()
    is_hk = ticker_upper.endswith(".HK")
    is_a = ticker_upper.endswith(".SH") or ticker_upper.endswith(".SZ")

    # 提取纯数字代码（如 600519 / 0700），同时生成去前导零版本
    code_num = ticker_upper.split(".")[0]
    code_num_no_zero = code_num.lstrip("0") or "0"

    # Step 1: 全局搜索已有该公司文件的目录
    market_dir = base / "港股" if is_hk else base / "A股"
    search_root = base if not market_dir.exists() else market_dir

    if search_root.exists():
        for d in search_root.rglob("*"):
            if not d.is_dir():
                continue
            for f in d.iterdir():
                if not f.is_file():
                    continue
                fname = f.name
                if code_num in fname or code_num_no_zero in fname or company in fname:
                    return d

    # Step 2: 如果有市场目录但没找到具体公司文件，返回市场根目录
    if market_dir.exists():
        return market_dir

    return None


def fetch_a_hk_data(pro, ticker: str, data_year: int = None) -> Dict[str, Any]:
    """
    通过 Tushare 拉取 A 股或港股的 DCF 关键财务数据。

    支持：
      A 股 — 600519.SH / 000858.SZ
      港股 — 00700.HK（使用 hk_financials 接口）

    返回字典包含 DCF 所需字段（单位：亿元 / 小数比率）。
    缺失字段为 None，由调用方用 CLI 参数覆盖。
    """
    ticker_upper = ticker.upper()
    is_hk = ticker_upper.endswith(".HK")
    is_a = ticker_upper.endswith(".SH") or ticker_upper.endswith(".SZ")

    if not (is_a or is_hk):
        print(f"  ⚠ 代码格式不识别（{ticker}），跳过 API 拉取")
        return {}

    if data_year is None:
        # A 股/港股年报通常在次年 4 月底前披露完毕
        # 当前月份 >= 5 → 上一年年报已出，用 today.year - 1
        # 当前月份 < 5  → 上上年年报才是最新，用 today.year - 2
        today = datetime.now()
        data_year = today.year - 1 if today.month >= 5 else today.year - 2

    print(f"\n{'─'*50}")
    print(f"  📡 API 拉取: {ticker}  数据年份: {data_year}")
    print(f"{'─'*50}")

    result: Dict[str, Any] = {
        "company": None,
        "shares": None,          # 亿股
        "current_price": None,   # 元
        "equity_market": None,   # 亿元
        "debt": None,            # 有息负债 亿元
        "cash": None,            # 现金 亿元
        "lt_invest": None,       # 长期股权投资 亿元
        "minority": None,        # 少数股东权益 亿元
        "norm_ebit": None,       # 规范化 EBIT 亿元
        "da": None,              # 折旧摊销 亿元
        "capex": None,           # 资本支出 亿元
        "delta_wc": None,        # 营运资本变动 亿元
        "invested_capital": None,# 投入资本 亿元
        "company_tax": None,     # 实际税率（小数）
        "interest_coverage": None,  # 利息保障倍数（辅助估 Kd）
    }

    # ── A 股 ──
    if is_a:
        _fetch_a_stock(pro, ticker_upper, data_year, result)

    # ── 港股 ──
    elif is_hk:
        _fetch_hk_stock(pro, ticker_upper, data_year, result)

    # 汇报结果
    filled = {k: v for k, v in result.items() if v is not None}
    print(f"  ✅ API 获取字段: {list(filled.keys())}")
    missing = [k for k, v in result.items() if v is None]
    if missing:
        print(f"  ⚠  未获取字段: {missing}（将使用 CLI 参数或默认值）")

    return result


def _fetch_a_stock(pro, ts_code: str, data_year: int, result: dict):
    """填充 A 股数据"""

    # ── 公司名称（stock_basic，不含 total_share，权限不足时为空）──
    try:
        basic_df = _safe_call(
            pro.stock_basic, ts_code=ts_code,
            fields="ts_code,name"
        )
        if basic_df is not None and not basic_df.empty:
            result["company"] = basic_df.iloc[0].get("name")
    except Exception as e:
        print(f"  ⚠ stock_basic 异常: {e}")

    # ── 最新行情（回溯 10 个交易日）── 同时从 daily_basic 取 total_share
    try:
        for offset in range(10):
            chk = (datetime.now() - timedelta(days=offset)).strftime("%Y%m%d")
            db_df = _safe_call(
                pro.daily_basic, ts_code=ts_code, trade_date=chk,
                fields="ts_code,trade_date,close,total_mv,circ_mv,pe_ttm,pb,total_share"
            )
            if db_df is not None and not db_df.empty:
                r = db_df.iloc[0]
                result["current_price"] = float(r["close"])
                total_mv = r.get("total_mv")
                if total_mv:
                    result["equity_market"] = float(total_mv) / 1e4  # 万元 → 亿元
                total_share = r.get("total_share")
                if total_share:
                    result["shares"] = float(total_share) / 1e4  # 万股 → 亿股
                break
    except Exception as e:
        print(f"  ⚠ 行情/股本获取异常: {e}")

    # ── 财务数据 ──
    y = data_year
    start = f"{y}0101"
    end = f"{y + 1}0630"  # 延伸到次年 6 月，确保年报已披露

    # 利润表
    try:
        inc_df = _safe_call(
            pro.income, ts_code=ts_code, start_date=start, end_date=end,
            fields="ts_code,ann_date,end_date,total_revenue,revenue,oper_cost,"
                   "operate_profit,total_profit,n_income_attr_p,income_tax,"
                   "int_exp,ebit"
        )
        inc = _latest_annual_row(inc_df, target_year=y)
        if inc:
            # 营业利润作为 EBIT 代理（A 股无直接 EBIT 字段，用 operate_profit 近似）
            ebit_raw = inc.get("operate_profit") or inc.get("total_profit")
            if ebit_raw:
                result["norm_ebit"] = float(ebit_raw) / 1e8   # 元 → 亿元
            # 所得税率
            tax_amt = inc.get("income_tax")
            profit_before = inc.get("total_profit")
            if tax_amt and profit_before and float(profit_before) > 0:
                result["company_tax"] = abs(float(tax_amt)) / float(profit_before)
            # 利息费用（用于利息保障倍数）
            int_exp = inc.get("int_exp")
            if int_exp and result["norm_ebit"]:
                ic = result["norm_ebit"] / (abs(float(int_exp)) / 1e8)
                result["interest_coverage"] = round(ic, 2)
    except Exception as e:
        print(f"  ⚠ 利润表获取异常: {e}")

    # 现金流量表
    try:
        cf_df = _safe_call(
            pro.cashflow, ts_code=ts_code, start_date=start, end_date=end,
            fields="ts_code,ann_date,end_date,n_cashflow_act,c_pay_acq_const_fiolta,"
                   "depr_fa_coga_dpba,amort_intang_assets"
        )
        cf = _latest_annual_row(cf_df, target_year=y)
        if cf:
            capex_raw = cf.get("c_pay_acq_const_fiolta")
            if capex_raw:
                result["capex"] = abs(float(capex_raw)) / 1e8
            depr = cf.get("depr_fa_coga_dpba") or 0
            amort = cf.get("amort_intang_assets") or 0
            da_total = float(depr) + float(amort)
            if da_total > 0:
                result["da"] = da_total / 1e8
    except Exception as e:
        print(f"  ⚠ 现金流量表获取异常: {e}")

    # 资产负债表
    try:
        bs_df = _safe_call(
            pro.balancesheet, ts_code=ts_code, start_date=start, end_date=end,
            fields="ts_code,ann_date,end_date,total_assets,total_liab,"
                   "total_hldr_eqy_inc_min_int,minority_int,"
                   "money_cap,notes_receiv,accounts_receiv,"
                   "notes_payable,acct_payable,inventories,"
                   "lt_eqt_invest,st_borr,lt_borr,bond_payable"
        )
        bs = _latest_annual_row(bs_df, target_year=y)
        if bs:
            # 现金
            cash_raw = bs.get("money_cap")
            if cash_raw:
                result["cash"] = float(cash_raw) / 1e8
            # 长期股权投资
            lt_inv = bs.get("lt_eqt_invest")
            if lt_inv:
                result["lt_invest"] = float(lt_inv) / 1e8
            # 少数股东权益
            min_int = bs.get("minority_int")
            if min_int:
                result["minority"] = abs(float(min_int)) / 1e8
            # 有息负债 = 短期借款 + 长期借款 + 应付债券
            st_borr = float(bs.get("st_borr") or 0)
            lt_borr = float(bs.get("lt_borr") or 0)
            bond_pay = float(bs.get("bond_payable") or 0)
            total_debt = st_borr + lt_borr + bond_pay
            # 有息负债即使为 0 也记录（无负债公司合理）
            result["debt"] = total_debt / 1e8
            result["delta_wc"] = result.get("delta_wc") or 0.0
            # 投入资本 = 股权账面价值(含少数股东) + 有息负债 - 现金 - 长期股权投资(非经营)
            total_equity_bv = float(bs.get("total_hldr_eqy_inc_min_int") or 0)
            if total_equity_bv > 0:
                invested_cap = (total_equity_bv / 1e8
                                + total_debt / 1e8
                                - (result.get("cash") or 0)
                                - (result.get("lt_invest") or 0))
                result["invested_capital"] = max(invested_cap, 0.01)
    except Exception as e:
        print(f"  ⚠ 资产负债表获取异常: {e}")

    # ΔWC：需要两年数据，单独计算
    _calc_delta_wc_a(pro, ts_code, data_year, result)


def _calc_delta_wc_a(pro, ts_code: str, data_year: int, result: dict):
    """计算 A 股营运资本变动（当年 vs 上年）"""

    def _sf(val):
        import math
        if val is None: return 0.0
        try:
            f = float(val)
            return 0.0 if math.isnan(f) else f
        except (TypeError, ValueError):
            return 0.0

    try:
        y0, y1 = data_year - 1, data_year
        rows = {}
        for y in (y0, y1):
            start = f"{y}0101"
            end = f"{y + 1}0630"
            df = _safe_call(
                pro.balancesheet, ts_code=ts_code, start_date=start, end_date=end,
                fields="ts_code,ann_date,end_date,accounts_receiv,notes_receiv,"
                       "inventories,acct_payable,notes_payable"
            )
            r = _latest_annual_row(df, target_year=y)
            if r:
                rows[y] = r

        if y0 in rows and y1 in rows:
            def wc(r):
                ar = _sf(r.get("accounts_receiv")) + _sf(r.get("notes_receiv"))
                inv = _sf(r.get("inventories"))
                ap = _sf(r.get("acct_payable")) + _sf(r.get("notes_payable"))
                return ar + inv - ap

            delta = (wc(rows[y1]) - wc(rows[y0])) / 1e8
            result["delta_wc"] = round(delta, 2)
        else:
            result.setdefault("delta_wc", 0.0)
    except Exception as e:
        print(f"  ⚠ ΔWC 计算异常: {e}")
        result.setdefault("delta_wc", 0.0)


def _fetch_hk_stock(pro, ts_code: str, data_year: int, result: dict):
    """
    填充港股数据。
    Tushare 港股财务接口：hk_financials（部分积分版本才有）
    行情接口：hk_daily / hk_basic
    """
    # ── 基本信息 ──
    try:
        basic_df = _safe_call(
            pro.hk_basic, ts_code=ts_code,
            fields="ts_code,name,total_share"
        )
        if basic_df is not None and not basic_df.empty:
            r = basic_df.iloc[0]
            result["company"] = r.get("name")
            ts_val = r.get("total_share")
            if ts_val:
                result["shares"] = float(ts_val) / 1e8  # 股 → 亿股
    except Exception as e:
        print(f"  ⚠ 港股基本信息异常: {e}")

    # ── 最新行情 ──
    try:
        for offset in range(10):
            chk = (datetime.now() - timedelta(days=offset)).strftime("%Y%m%d")
            ddf = _safe_call(
                pro.hk_daily, ts_code=ts_code, trade_date=chk,
                fields="ts_code,trade_date,close"
            )
            if ddf is not None and not ddf.empty:
                result["current_price"] = float(ddf.iloc[0]["close"])
                if result["shares"] and result["current_price"]:
                    result["equity_market"] = round(
                        result["shares"] * result["current_price"] / 100, 2
                    )  # 港股报价港元，近似处理
                break
    except Exception as e:
        print(f"  ⚠ 港股行情异常: {e}")

    # ── 财务数据（hk_financials）──
    try:
        y = data_year
        fin_df = _safe_call(
            pro.hk_financials,
            ts_code=ts_code,
            start_date=f"{y}0101",
            end_date=f"{y + 1}0630",
        )
        fin = _latest_annual_row(fin_df, year_col="end_date", target_year=y) if fin_df is not None else None
        if fin:
            # 利润相关（字段因 Tushare 版本差异，做容错）
            for ebit_key in ("operate_profit", "ebit", "profit_from_oper"):
                if fin.get(ebit_key):
                    result["norm_ebit"] = abs(float(fin[ebit_key])) / 1e8
                    break
            # 税率
            for tax_key in ("income_tax", "tax_expense"):
                tp_key = "total_profit" if "total_profit" in fin else "profit_before_tax"
                if fin.get(tax_key) and fin.get(tp_key) and float(fin.get(tp_key, 0)) > 0:
                    result["company_tax"] = abs(float(fin[tax_key])) / float(fin[tp_key])
                    break
            # D&A
            da_val = fin.get("depr_amort") or fin.get("depreciation")
            if da_val:
                result["da"] = abs(float(da_val)) / 1e8
            # Capex
            capex_val = fin.get("capex") or fin.get("purchase_fixed_assets")
            if capex_val:
                result["capex"] = abs(float(capex_val)) / 1e8
            # 有息负债
            debt_val = fin.get("total_debt") or fin.get("interest_bearing_liab")
            if debt_val:
                result["debt"] = abs(float(debt_val)) / 1e8
            # 现金
            cash_val = fin.get("cash") or fin.get("money_cap")
            if cash_val:
                result["cash"] = float(cash_val) / 1e8
            # 少数股东权益
            mi_val = fin.get("minority_interest") or fin.get("minority_int")
            if mi_val:
                result["minority"] = abs(float(mi_val)) / 1e8
    except Exception as e:
        print(f"  ⚠ 港股财务数据异常: {e}")


# ─────────────────────────────────────────────
# DCF 计算引擎（纯数学，无 API 依赖）
# ─────────────────────────────────────────────

def unlever_beta(beta_lev, de_ratio, tax_rate):
    return beta_lev / (1 + (1 - tax_rate) * de_ratio)


def relever_beta(beta_unl, de_ratio, tax_rate):
    return beta_unl * (1 + (1 - tax_rate) * de_ratio)


def cost_of_equity(rf, beta, erp):
    return rf + beta * erp


def calc_wacc(ke, kd_after_tax, weight_e, weight_d):
    return ke * weight_e + kd_after_tax * weight_d


def pv_factor(wacc_rate, year):
    return 1 / (1 + wacc_rate) ** year


def terminal_value(fcff_stable, wacc_rate, g_stable):
    if wacc_rate <= g_stable:
        raise ValueError(f"WACC ({wacc_rate:.2%}) 必须大于稳定增长率 ({g_stable:.2%})")
    return fcff_stable / (wacc_rate - g_stable)


def safety_margin(intrinsic_value, current_price):
    if intrinsic_value <= 0:
        return None
    return (intrinsic_value - current_price) / intrinsic_value


def run_dcf(params: dict) -> dict:
    results = {}

    # NaN 防护：将 API 返回的 NaN/None 归零
    import math
    def _sf(v, default=0.0):
        if v is None: return default
        try:
            f = float(v)
            return default if math.isnan(f) else f
        except (TypeError, ValueError):
            return default

    for _key in ('delta_wc', 'capex', 'da', 'cash', 'long_term_invest', 'minority_interest',
                 'norm_ebit', 'invested_capital', 'debt', 'equity_market', 'shares', 'current_price'):
        if _key in params:
            params[_key] = _sf(params.get(_key), 0.0)

    # Beta & WACC
    beta_unl = unlever_beta(params["industry_beta_lev"], params["industry_de"], params["industry_tax"])
    beta_lev = relever_beta(beta_unl, params["company_de"], params["company_tax"])
    results["beta_unlevered"] = beta_unl
    results["beta_relevered"] = beta_lev

    ke = cost_of_equity(params["rf"], beta_lev, params["erp"])
    kd_after = params["kd"] * (1 - params["company_tax"])
    results["ke"] = ke
    results["kd_after_tax"] = kd_after

    total_capital = params["debt"] + params["equity_market"]
    wd = params["debt"] / total_capital
    we = params["equity_market"] / total_capital
    results["weight_debt"] = wd
    results["weight_equity"] = we

    w = calc_wacc(ke, kd_after, we, wd)
    results["wacc"] = w

    # FCFF
    nopat = params["norm_ebit"] * (1 - params["company_tax"])
    net_capex = params["capex"] - params["da"]
    total_reinvest = net_capex + params["delta_wc"]
    reinvest_rate = total_reinvest / nopat if nopat != 0 else 0
    fcff_base = nopat - total_reinvest
    roic = nopat / params["invested_capital"] if params["invested_capital"] != 0 else 0

    results.update({
        "nopat": nopat,
        "net_capex": net_capex,
        "total_reinvest": total_reinvest,
        "reinvest_rate": reinvest_rate,
        "fcff_base": fcff_base,
        "roic": roic,
        "value_creation": roic > w,
    })

    # 预测期
    forecast_years = params.get("forecast_years", 5)
    g_rates = params.get("growth_rates", [params["g_high"]] * forecast_years)
    rr_rates = params.get("reinvest_rates", [reinvest_rate] * forecast_years)

    yearly = []
    pv_sum = 0.0
    nopat_t = nopat

    for t in range(1, forecast_years + 1):
        g_t = g_rates[t - 1] if t <= len(g_rates) else params["g_high"]
        rr_t = rr_rates[t - 1] if t <= len(rr_rates) else reinvest_rate
        nopat_t = nopat_t * (1 + g_t)
        reinvest_t = nopat_t * rr_t
        fcff_t = nopat_t - reinvest_t
        pv_f = pv_factor(w, t)
        pv_fcff = fcff_t * pv_f
        pv_sum += pv_fcff
        yearly.append({
            "year": t, "growth": g_t, "nopat": nopat_t,
            "reinvest_rate": rr_t, "reinvest": reinvest_t,
            "fcff": fcff_t, "pv_factor": pv_f, "pv_fcff": pv_fcff,
        })

    results["forecast_detail"] = yearly
    results["pv_forecast"] = pv_sum

    # Terminal Value
    g_stable = params["g_stable"]
    roic_stable = params.get("roic_stable", w * 1.05)
    rr_stable = g_stable / roic_stable if roic_stable != 0 else 0
    nopat_stable = nopat_t * (1 + g_stable)
    fcff_stable = nopat_stable * (1 - rr_stable)

    tv = terminal_value(fcff_stable, w, g_stable)
    pv_tv = tv * pv_factor(w, forecast_years)

    results.update({
        "rr_stable": rr_stable,
        "nopat_stable": nopat_stable,
        "fcff_stable": fcff_stable,
        "terminal_value": tv,
        "pv_terminal_value": pv_tv,
    })

    # 股权价值
    firm_value = pv_sum + pv_tv
    equity_value = (
        firm_value + params["cash"] + params["long_term_invest"]
        - params["debt"] - params["minority_interest"]
        - params.get("options_value", 0)
    )
    shares = params["shares"]
    intrinsic_per_share = equity_value / shares if shares > 0 else 0
    sm = safety_margin(intrinsic_per_share, params["current_price"])

    results.update({
        "firm_value": firm_value,
        "equity_value": equity_value,
        "intrinsic_per_share": intrinsic_per_share,
        "safety_margin": sm,
    })

    # 敏感性矩阵
    sensitivity = {}
    wacc_deltas = [-0.02, -0.01, 0, 0.01, 0.02]
    g_deltas = [-0.01, 0, 0.01]
    for dg in g_deltas:
        row = {}
        for dw in wacc_deltas:
            w2 = w + dw
            g2 = g_stable + dg
            if w2 <= g2:
                row[dw] = None
                continue
            tv2 = terminal_value(fcff_stable, w2, g2)
            pv_tv2 = tv2 * pv_factor(w2, forecast_years)
            pv_sum2 = sum(r["fcff"] * pv_factor(w2, r["year"]) for r in yearly)
            fv2 = pv_sum2 + pv_tv2
            eq2 = fv2 + params["cash"] + params["long_term_invest"] - params["debt"] - params["minority_interest"]
            row[dw] = eq2 / shares if shares > 0 else 0
        sensitivity[dg] = row

    results["sensitivity"] = sensitivity
    return results


# ─────────────────────────────────────────────
# 报告输出
# ─────────────────────────────────────────────

def print_report(company: str, ticker: str, params: dict, results: dict,
                 api_fields: dict = None):
    sep = "=" * 62
    print(f"\n{sep}")
    print(f"  A 股 / 港股 DCF 估值报告")
    print(f"  公司：{company}（{ticker}）")
    print(f"  日期：{datetime.now().strftime('%Y-%m-%d %H:%M')}")
    if api_fields:
        auto = [k for k, v in api_fields.items() if v is not None]
        print(f"  数据来源：API 自动填充 {len(auto)} 个字段 + 手动参数覆盖")
    print(sep)

    print("\n【折现率体系（WACC）】")
    print(f"  去杠杆 Beta (行业)  : {results['beta_unlevered']:.3f}")
    print(f"  再杠杆 Beta (目标)  : {results['beta_relevered']:.3f}")
    print(f"  Rf={params['rf']:.2%}  ERP={params['erp']:.2%}")
    print(f"  股权成本 Ke         : {results['ke']:.2%}")
    print(f"  税前债务成本 Kd     : {params['kd']:.2%}")
    print(f"  税后债务成本        : {results['kd_after_tax']:.2%}")
    print(f"  股权权重            : {results['weight_equity']:.2%}")
    print(f"  债务权重            : {results['weight_debt']:.2%}")
    print(f"  ★ WACC              : {results['wacc']:.2%}")

    print("\n【规范化 FCFF（基准年）】")
    print(f"  规范化 EBIT         : {params['norm_ebit']:.2f} 亿元")
    print(f"  实际税率            : {params['company_tax']:.2%}")
    print(f"  NOPAT               : {results['nopat']:.2f} 亿元")
    print(f"  资本支出 Capex      : {params['capex']:.2f} 亿元")
    print(f"  折旧摊销 D&A        : {params['da']:.2f} 亿元")
    print(f"  净资本支出          : {results['net_capex']:.2f} 亿元")
    print(f"  营运资本变动 ΔWC    : {params['delta_wc']:.2f} 亿元")
    print(f"  总再投资            : {results['total_reinvest']:.2f} 亿元")
    print(f"  再投资率            : {results['reinvest_rate']:.2%}")
    print(f"  FCFF (基准)         : {results['fcff_base']:.2f} 亿元")
    print(f"  ROIC                : {results['roic']:.2%}")
    vc = "✅ 价值创造 (ROIC > WACC)" if results["value_creation"] else "❌ 价值毁灭 (ROIC < WACC)"
    print(f"  判断                : {vc}")

    print("\n【预测期现金流】")
    header = f"  {'年份':>4}  {'增长率':>6}  {'NOPAT':>8}  {'再投资率':>6}  {'FCFF':>8}  {'PV(FCFF)':>9}"
    print(header)
    print("  " + "─" * 56)
    for row in results["forecast_detail"]:
        print(
            f"  {row['year']:>4}  {row['growth']:>6.1%}  {row['nopat']:>8.2f}"
            f"  {row['reinvest_rate']:>6.1%}  {row['fcff']:>8.2f}  {row['pv_fcff']:>9.2f}"
        )
    print(f"  {'合计':>4}  {'':6}  {'':8}  {'':6}  {'':8}  {results['pv_forecast']:>9.2f}")

    print("\n【终值（Terminal Value）】")
    print(f"  稳定增长率 g        : {params['g_stable']:.2%}")
    print(f"  稳定期 ROIC         : {params.get('roic_stable', 0):.2%}")
    print(f"  稳定期再投资率      : {results['rr_stable']:.2%}")
    print(f"  稳定期 FCFF         : {results['fcff_stable']:.2f} 亿元")
    print(f"  Terminal Value      : {results['terminal_value']:.2f} 亿元")
    print(f"  PV(TV)              : {results['pv_terminal_value']:.2f} 亿元")
    tv_pct = results["pv_terminal_value"] / (results["pv_forecast"] + results["pv_terminal_value"]) * 100
    print(f"  TV 占企业价值       : {tv_pct:.1f}%")

    print("\n【企业价值 → 每股价值】")
    print(f"  PV(预测期 FCFF)     : {results['pv_forecast']:.2f} 亿元")
    print(f"  + PV(TV)            : {results['pv_terminal_value']:.2f} 亿元")
    print(f"  = 企业价值          : {results['firm_value']:.2f} 亿元")
    print(f"  + 现金              : {params['cash']:.2f} 亿元")
    print(f"  + 长期股权投资      : {params['long_term_invest']:.2f} 亿元")
    print(f"  - 有息负债          : {params['debt']:.2f} 亿元")
    print(f"  - 少数股东权益      : {params['minority_interest']:.2f} 亿元")
    print(f"  = 股权价值          : {results['equity_value']:.2f} 亿元")
    print(f"  ÷ 总股本            : {params['shares']:.2f} 亿股")
    print(f"  ★ 每股内在价值      : {results['intrinsic_per_share']:.2f} 元")
    print(f"  当前股价            : {params['current_price']:.2f} 元")
    if results["safety_margin"] is not None:
        sm = results["safety_margin"]
        flag = "✅ 低估" if sm > 0.15 else ("⚠️  合理" if sm > -0.15 else "❌ 高估")
        print(f"  安全边际            : {sm:.2%}  {flag}")

    # 敏感性
    w = results["wacc"]
    g = params["g_stable"]
    wacc_deltas = [-0.02, -0.01, 0, 0.01, 0.02]
    g_deltas = [-0.01, 0, 0.01]
    print("\n【敏感性分析：每股价值（元）】")
    header_row = "  g\\WACC   " + "   ".join(f"{w + dw:.1%}" for dw in wacc_deltas)
    print(header_row)
    print("  " + "─" * 58)
    for dg in g_deltas:
        label = f"g={g + dg:.1%}"
        vals = [results["sensitivity"][dg].get(dw) for dw in wacc_deltas]
        cells = [f"{v:>7.1f}" if v is not None else "   N/A " for v in vals]
        mark = "  ◀基准" if dg == 0 else ""
        print(f"  {label:8}  " + "  ".join(cells) + mark)

    all_vals = [v for row in results["sensitivity"].values() for v in row.values() if v is not None]
    if all_vals:
        print(f"\n  悲观情景 : {min(all_vals):.2f} 元")
        print(f"  基准情景 : {results['intrinsic_per_share']:.2f} 元")
        print(f"  乐观情景 : {max(all_vals):.2f} 元")

    print(f"\n{sep}")
    print("  ⚠  本估值仅供学习参考，不构成投资建议。")
    print(sep + "\n")


# ─────────────────────────────────────────────
# 参数合并：API 数据 + CLI 覆盖
# ─────────────────────────────────────────────

def merge_params(args, api_data: dict) -> dict:
    """
    优先级：CLI 显式传入 > API 数据 > argparse 默认值
    对于 CLI 使用默认值但 API 有数据的字段，用 API 数据填充。
    """

    def pick(cli_val, cli_default, api_val):
        """如果 CLI 明确传了值（不等于默认值），用 CLI；否则优先 API；再用 CLI 默认"""
        if cli_val != cli_default and cli_val is not None:
            return cli_val
        if api_val is not None:
            return api_val
        return cli_val  # 最后用默认值

    # 公司名称
    company = args.company
    if company == "XX公司" and api_data.get("company"):
        company = api_data["company"]

    return {
        "current_price": pick(args.price, None, api_data.get("current_price")),
        "shares": pick(args.shares, None, api_data.get("shares")),
        "rf": args.rf / 100,
        "erp": args.erp / 100,
        "industry_beta_lev": args.industry_beta,
        "industry_de": args.industry_de,
        "industry_tax": args.industry_tax / 100,
        "company_de": args.company_de,
        "company_tax": pick(args.company_tax / 100, 0.25, api_data.get("company_tax")),
        "kd": args.kd / 100,
        "debt": pick(args.debt, None, api_data.get("debt")),
        "equity_market": pick(args.equity_mkt, None, api_data.get("equity_market")),
        "norm_ebit": pick(args.ebit, None, api_data.get("norm_ebit")),
        "capex": pick(args.capex, None, api_data.get("capex")),
        "da": pick(args.da, None, api_data.get("da")),
        "delta_wc": pick(args.delta_wc, 0.0, api_data.get("delta_wc")),
        "invested_capital": pick(args.invested_capital, None, api_data.get("invested_capital")),
        "cash": pick(args.cash, 0.0, api_data.get("cash")),
        "long_term_invest": pick(args.lt_invest, 0.0, api_data.get("lt_invest")),
        "minority_interest": pick(args.minority, 0.0, api_data.get("minority")),
        "g_high": args.g_high / 100,
        "g_stable": args.g_stable / 100,
        "roic_stable": args.roic_stable / 100,
        "forecast_years": args.years,
        "_company_name": company,
    }


def validate_params(params: dict) -> list:
    """检查必填字段，返回缺失项列表"""
    required = {
        "current_price": "当前股价 (--price)",
        "shares": "总股本 (--shares)",
        "debt": "有息负债 (--debt)",
        "equity_market": "股权市值 (--equity-mkt)",
        "norm_ebit": "规范化EBIT (--ebit)",
        "capex": "资本支出 (--capex)",
        "da": "折旧摊销 (--da)",
        "invested_capital": "投入资本 (--invested-capital)",
    }
    return [label for key, label in required.items() if params.get(key) is None]


# ─────────────────────────────────────────────
# CLI 定义
# ─────────────────────────────────────────────

def parse_args():
    p = argparse.ArgumentParser(
        description="A 股 / 港股 DCF 估值工具（Damodaran 体系，优先 API 自动拉数据）",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog="""
示例：
  # A 股全自动（只需股价 + 增长假设，其余从 Tushare API 获取）
  python dcf_valuation.py --ticker 600519.SH --price 1800 --g-high 12 --g-stable 4

  # 港股全自动
  python dcf_valuation.py --ticker 00700.HK --price 380 --g-high 15 --g-stable 5

  # 手动全参数（--no-api 跳过 API）
  python dcf_valuation.py --no-api --company 贵州茅台 --ticker 600519 \\
    --price 1800 --shares 125.6 \\
    --rf 2.1 --erp 6.0 \\
    --industry-beta 0.85 --industry-de 0.15 --industry-tax 25 \\
    --company-de 0.05 --company-tax 15 --kd 3.5 \\
    --debt 120 --equity-mkt 22600 \\
    --ebit 800 --capex 90 --da 60 --delta-wc 30 \\
    --invested-capital 2000 \\
    --cash 300 --lt-invest 50 --minority 10 \\
    --g-high 12 --g-stable 4 --roic-stable 18 --years 5
""",
    )

    # 模式
    p.add_argument("--no-api", action="store_true", help="跳过 API，纯手动输入模式")
    p.add_argument("--data-year", type=int, default=None,
                   help="指定财务数据年份（默认自动判断上一年报）")

    # 公司基本
    p.add_argument("--company", default="XX公司", help="公司名称")
    p.add_argument("--ticker", default="000000", help="股票代码（600519.SH / 00700.HK）")
    p.add_argument("--price", type=float, default=None, help="当前股价（元）")
    p.add_argument("--shares", type=float, default=None, help="总股本（亿股）")

    # WACC
    p.add_argument("--rf", type=float, default=2.1, help="无风险利率（%%，默认2.1）")
    p.add_argument("--erp", type=float, default=6.0, help="A股/港股 ERP（%%，默认6.0）")
    p.add_argument("--industry-beta", type=float, default=1.0, dest="industry_beta")
    p.add_argument("--industry-de", type=float, default=0.3, dest="industry_de")
    p.add_argument("--industry-tax", type=float, default=25.0, dest="industry_tax")
    p.add_argument("--company-de", type=float, default=0.2, dest="company_de")
    p.add_argument("--company-tax", type=float, default=25.0, dest="company_tax",
                   help="企业税率（%%，API 可自动获取）")
    p.add_argument("--kd", type=float, default=4.0, help="税前债务成本（%%）")

    # 资本结构（可由 API 填充）
    p.add_argument("--debt", type=float, default=None, help="有息负债（亿元）")
    p.add_argument("--equity-mkt", type=float, default=None, dest="equity_mkt",
                   help="股权市值（亿元，API 可自动获取）")

    # 财务（可由 API 填充）
    p.add_argument("--ebit", type=float, default=None, help="规范化EBIT（亿元）")
    p.add_argument("--capex", type=float, default=None, help="资本支出（亿元）")
    p.add_argument("--da", type=float, default=None, help="折旧摊销D&A（亿元）")
    p.add_argument("--delta-wc", type=float, default=0.0, dest="delta_wc",
                   help="营运资本变动ΔWC（亿元）")
    p.add_argument("--invested-capital", type=float, default=None, dest="invested_capital")

    # 非经营性（可由 API 填充）
    p.add_argument("--cash", type=float, default=0.0)
    p.add_argument("--lt-invest", type=float, default=0.0, dest="lt_invest")
    p.add_argument("--minority", type=float, default=0.0)

    # 增长假设（必须手动指定）
    p.add_argument("--g-high", type=float, default=10.0, dest="g_high",
                   help="预测期增长率（%%）")
    p.add_argument("--g-stable", type=float, default=4.0, dest="g_stable",
                   help="永续增长率（%%）")
    p.add_argument("--roic-stable", type=float, default=12.0, dest="roic_stable",
                   help="稳定期ROIC（%%）")
    p.add_argument("--years", type=int, default=5, help="预测期年数")

    return p.parse_args()


# ─────────────────────────────────────────────
# 主流程
# ─────────────────────────────────────────────

def main():
    args = parse_args()
    api_data = {}

    # ── Step 1: 尝试 API 拉数据 ──
    if not args.no_api:
        pro, err = _try_import_tushare()
        if pro:
            api_data = fetch_a_hk_data(pro, args.ticker, args.data_year)
        else:
            print(f"\n⚠  API 不可用（{err}），降级为纯手动模式")

    # ── Step 2: 合并参数 ──
    params = merge_params(args, api_data)
    company = params.pop("_company_name", args.company)
    ticker = args.ticker

    # ── Step 3: 校验必填 ──
    missing = validate_params(params)
    if missing:
        print("\n❌ 以下必填参数缺失（API 未获取，请通过 CLI 补充）：")
        for m in missing:
            print(f"   • {m}")
        print("\n运行 --help 查看所有参数说明")
        sys.exit(1)

    # ── Step 4: DCF 计算 ──
    try:
        results = run_dcf(params)
    except ValueError as e:
        print(f"\n❌ 估值计算失败：{e}")
        sys.exit(1)

    # ── Step 5: 打印报告 ──
    print_report(company, ticker, params, results, api_fields=api_data or None)

    # ── Step 6: 保存报告 ──
    report_dir = Path(__file__).parent.parent / "cache" / "dcf_reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    ts_str = datetime.now().strftime("%Y%m%d")
    safe_name = ticker.replace(".", "_")
    report_path = report_dir / f"{safe_name}_{company}_{ts_str}.txt"
    buf = io.StringIO()
    with redirect_stdout(buf):
        print_report(company, ticker, params, results, api_fields=api_data or None)
    report_content = buf.getvalue()
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_content)
    print(f"📄 报告已保存至: {report_path}")

    # ── Step 7: 同步到 03_市场调研 对应目录 ──
    research_dir = _find_research_dir(ticker, company)
    if research_dir:
        md_name = f"{company}_{safe_name}_DCF估值_{ts_str}.md"
        md_path = research_dir / md_name
        # 加 Markdown 头部，让报告在 IDE 中更美观
        md_content = f"# {company}（{ticker}）DCF 估值报告\n\n> 生成日期：{datetime.now().strftime('%Y-%m-%d %H:%M')}\n> 数据来源：Tushare API + 手动参数\n> 预测期增速：{params['g_high']:.0%}  |  稳定增长率：{params['g_stable']:.2%}  |  WACC：{results['wacc']:.2%}\n\n---\n\n```\n{report_content}```\n"
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(md_content)
        print(f"📁 市场调研同步: {md_path}")
    else:
        print(f"⚠️  未找到对应市场调研目录，报告仅保存在 cache/ 中")


if __name__ == "__main__":
    main()
