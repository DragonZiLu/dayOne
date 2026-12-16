#!/usr/bin/env python3
"""dayOne 个股定量透视镜 (Stock X-Ray) — 零副作用、单向只读桥接工具

设计原则（安全红线）：
  1. 对 ~/Work/a-quant 采取 100% 物理只读（Zero-Side-Effect Read-Only）：
     - 严禁 import a-quant 下的任何 Python 模块（防止触发回测重跑或覆盖报告）
     - 严禁向 a-quant 目录写入任何文件
     - 仅以标准库只读模式 ("r") 扫描 a-quant/output/paper/*/signals/*.csv 静态快照
  2. 结合 dayOne 本地 cache/{ts_code}_research_data.json 与 weekly_harness 932368 全样本排名，
     在 1 秒内生成可直接粘贴至《通用个股深度分析模板（V3.3）》的定量体检卡。

用法：
  python3 06_工具与代码/tushare_tools/stock_xray.py 000333.SZ
  python3 06_工具与代码/tushare_tools/stock_xray.py 600585.SH 000895.SZ
  python3 06_工具与代码/tushare_tools/stock_xray.py 00700.HK
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
CACHE_DIR = TOOLS_DIR / "cache"
AQUANT_PAPER_DIR = Path.home() / "Work" / "a-quant" / "output" / "paper"
HARNESS_FCF_UNIVERSE = (
    Path.home()
    / "Work"
    / "weekly_harness"
    / "output"
    / "zz800_fcf_full_universe"
    / "rankings_2015_2026.json"
)

# a-quant 核心在役产线静态信号目录映射（纯只读扫描）
AQUANT_LINES: List[Tuple[str, str, str]] = [
    ("L1-权威", "a1v2_planb_ind20_revok", "质量&成长（ROE∩ROCE_STAB5 + 贴3年高点）"),
    ("L1-卫星", "a1v2_planb_ind20_revok_g1gd1_ncap_signat_indcash", "质量&成长 + G1盈余惊喜"),
    ("L2-费雪P8", "leg_p8g32_eqpk60", "肯尼斯·费雪超级强势股（PSR/市研率/利润率）"),
    ("L2-费雪V2E", "leg_v2e_nm05dual", "费雪价值成长双门槛"),
    ("L3-YQ1权威", "a1v2_yield_q1_revok_ind15_blcf3adv_signat", "深度价值（质量池+扣非E/P+股息+红线剔除）"),
    ("L3-YQ1实盘", "a1v2_yield_q1_revok_ind15_blcf3adv_topn20_signat", "深度价值 TopN20 实盘档"),
    ("L4-A股FCF", "zz800_fcf_b_paper", "中证800自由现金流 Top50（FCF/EV）"),
    ("L4-港股FCF", "hk_fcf_800_b_top30", "港股通自由现金流 Top30（FCF/EV）"),
    ("L5-红利基准", "hs300_x10", "沪深300高股息基准 Top30（dy3）"),
]


def normalize_code(raw: str) -> str:
    code = raw.strip().upper()
    if "." in code:
        prefix, suffix = code.split(".", 1)
        if suffix == "HK" and len(prefix) < 5:
            prefix = prefix.zfill(5)
        return f"{prefix}.{suffix}"
    if len(code) == 5 and code.isdigit():
        return f"{code}.HK"
    if len(code) == 6 and code.isdigit():
        if code.startswith(("6", "9")):
            return f"{code}.SH"
        if code.startswith(("0", "2", "3")):
            return f"{code}.SZ"
        if code.startswith(("4", "8")):
            return f"{code}.BJ"
    return code


def _read_csv_match(csv_path: Path, target_codes: set) -> Optional[Dict[str, str]]:
    try:
        with csv_path.open("r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                c = (row.get("ts_code") or row.get("code") or "").strip().upper()
                if c in target_codes:
                    return row
    except Exception:
        return None
    return None


def scan_aquant_signals_readonly(ts_code: str) -> List[Dict[str, Any]]:
    """纯只读扫描 a-quant/output/paper/<line>/signals/ 下的 CSV 快照。"""
    prefix = ts_code.split(".")[0]
    suffix = ts_code.split(".")[-1]
    target_codes = {ts_code}
    if suffix == "HK":
        target_codes.add(f"{prefix.zfill(5)}.HK")
        target_codes.add(f"{prefix.lstrip('0') or '0'}.HK")

    results = []
    if not AQUANT_PAPER_DIR.exists():
        return results

    for line_tag, folder, desc in AQUANT_LINES:
        sig_dir = AQUANT_PAPER_DIR / folder / "signals"
        if not sig_dir.is_dir():
            continue

        # 优先扫描标准日期信号 YYYY-MM-DD.csv；若无则扫描 *_basket.csv
        std_csvs = sorted(
            p for p in sig_dir.glob("*.csv") if not p.name.endswith("_basket.csv")
        )
        basket_csvs = sorted(sig_dir.glob("*_basket.csv"))
        scan_list = std_csvs if std_csvs else basket_csvs
        if not scan_list:
            continue

        total_periods = len(scan_list)
        hit_dates: List[str] = []
        latest_date = scan_list[-1].stem.replace("_basket", "")
        latest_hit: Optional[Dict[str, str]] = None

        for p in scan_list:
            dt = p.stem.replace("_basket", "")
            matched = _read_csv_match(p, target_codes)
            if matched is not None:
                hit_dates.append(dt)
                if dt == latest_date:
                    latest_hit = matched

        # 若最新一期有对应 _basket.csv，补充读取详细字段（rank, fcf_yield, dy3, pq 等）
        basket_detail = None
        latest_basket = sig_dir / f"{latest_date}_basket.csv"
        if latest_basket.is_file():
            basket_detail = _read_csv_match(latest_basket, target_codes)
            if latest_hit is None and basket_detail is not None:
                latest_hit = basket_detail

        detail_row = basket_detail or latest_hit or {}
        extra_notes = []
        if "rank" in detail_row and detail_row["rank"]:
            extra_notes.append(f"rank=#{detail_row['rank']}")
        if "weight" in detail_row and detail_row["weight"]:
            try:
                extra_notes.append(f"权重={float(detail_row['weight'])*100:.2f}%")
            except ValueError:
                pass
        if "fcf_yield" in detail_row and detail_row["fcf_yield"]:
            try:
                extra_notes.append(f"FCF/EV={float(detail_row['fcf_yield'])*100:.2f}%")
            except ValueError:
                pass
        if "dy3" in detail_row and detail_row["dy3"]:
            try:
                extra_notes.append(f"3年均股息率={float(detail_row['dy3'])*100:.2f}%")
            except ValueError:
                pass
        if "pq" in detail_row and detail_row["pq"]:
            try:
                extra_notes.append(f"PQ={float(detail_row['pq']):.3f}")
            except ValueError:
                pass

        results.append(
            {
                "line": line_tag,
                "folder": folder,
                "desc": desc,
                "latest_date": latest_date,
                "in_latest": latest_hit is not None,
                "hit_count": len(hit_dates),
                "total_periods": total_periods,
                "last_hit_date": hit_dates[-1] if hit_dates else "从未入选",
                "detail": "｜".join(extra_notes) if extra_notes else "—",
            }
        )
    return results


def lookup_932368_universe(ts_code: str) -> Optional[Dict[str, Any]]:
    """只读查询 weekly_harness 中证800 FCF 全样本最新一期分位。"""
    if not HARNESS_FCF_UNIVERSE.is_file():
        return None
    try:
        data = json.loads(HARNESS_FCF_UNIVERSE.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not data:
            return None
        latest_key = sorted(data.keys())[-1]
        rows = data[latest_key]
        if not isinstance(rows, list) or not rows:
            return None
        total = len(rows)
        top50_threshold = (
            rows[min(49, total - 1)].get("fcf_yield") if total >= 1 else None
        )
        for idx, r in enumerate(rows, start=1):
            if str(r.get("ts_code", "")).upper() == ts_code:
                fy = r.get("fcf_yield")
                pct = round((1.0 - (idx - 1) / total) * 100, 1)
                gap_pp = (
                    round((fy - top50_threshold) * 100, 2)
                    if (fy is not None and top50_threshold is not None)
                    else None
                )
                return {
                    "period": latest_key,
                    "rank": idx,
                    "total": total,
                    "percentile_top": pct,
                    "fcf_yield_pct": round(fy * 100, 2) if fy is not None else None,
                    "top50_threshold_pct": (
                        round(top50_threshold * 100, 2)
                        if top50_threshold is not None
                        else None
                    ),
                    "gap_vs_top50_pp": gap_pp,
                }
    except Exception:
        return None
    return None


def analyze_local_cache(ts_code: str) -> Optional[Dict[str, Any]]:
    """读取 dayOne 本地 cache/{ts_code}_research_data.json，计算风控闸门与 FCF 指标。"""
    cache_file = CACHE_DIR / f"{ts_code}_research_data.json"
    if not cache_file.is_file():
        return None
    try:
        d = json.loads(cache_file.read_text(encoding="utf-8"))
    except Exception:
        return None

    basic = d.get("basic_info") or {}
    annual = d.get("annual") or {}
    fina = d.get("fina_indicator") or {}
    quarterly = d.get("quarterly") or {}

    years = sorted(annual.keys())
    roes: List[float] = []
    annual_rows = []
    for y in years[-5:]:
        inc = (annual.get(y) or {}).get("income") or {}
        cf = (annual.get(y) or {}).get("cashflow") or {}
        bs = (annual.get(y) or {}).get("balance") or {}
        fi = fina.get(y) or {}

        rev = inc.get("total_revenue") or inc.get("revenue")
        np_attr = inc.get("n_income_attr_p") or inc.get("net_profit")
        dedt = fi.get("profit_dedt")
        ocf = cf.get("n_cashflow_act")
        capex = cf.get("c_pay_acq_const_fiolta")
        fcf = (ocf - capex) if (ocf is not None and capex is not None) else None
        assets = bs.get("total_assets")
        liab = bs.get("total_liab")
        cash = bs.get("money_cap")
        roe = fi.get("roe_dt") or fi.get("roe")
        roic = fi.get("roic")
        if roe is not None:
            roes.append(float(roe))

        # 应计项 Accrual = (归母净利 - OCF) / 总资产（a-quant 核心排雷因子，越低越健康，>0.05 需警惕）
        accrual = (
            (np_attr - ocf) / assets
            if (np_attr is not None and ocf is not None and assets)
            else None
        )
        ocf_np = (ocf / np_attr) if (ocf is not None and np_attr and np_attr > 0) else None
        debt_ratio = (
            fi.get("debt_to_assets")
            if fi.get("debt_to_assets") is not None
            else ((liab / assets * 100) if (liab is not None and assets) else None)
        )

        annual_rows.append(
            {
                "year": y,
                "rev_yi": round(rev / 1e8, 2) if rev is not None else None,
                "np_yi": round(np_attr / 1e8, 2) if np_attr is not None else None,
                "dedt_yi": round(dedt / 1e8, 2) if dedt is not None else None,
                "ocf_yi": round(ocf / 1e8, 2) if ocf is not None else None,
                "capex_yi": round(capex / 1e8, 2) if capex is not None else None,
                "fcf_yi": round(fcf / 1e8, 2) if fcf is not None else None,
                "cash_yi": round(cash / 1e8, 2) if cash is not None else None,
                "roe_pct": round(float(roe), 2) if roe is not None else None,
                "roic_pct": round(float(roic), 2) if roic is not None else None,
                "debt_pct": round(float(debt_ratio), 2) if debt_ratio is not None else None,
                "ocf_np": round(ocf_np, 2) if ocf_np is not None else None,
                "accrual_pct": round(accrual * 100, 2) if accrual is not None else None,
            }
        )

    roe_mean = round(sum(roes) / len(roes), 2) if roes else None
    roe_std = (
        round(
            math.sqrt(sum((x - sum(roes) / len(roes)) ** 2 for x in roes) / len(roes)),
            2,
        )
        if len(roes) >= 2
        else None
    )
    roe_stab = (
        round(roe_mean / roe_std, 2)
        if (roe_mean is not None and roe_std and roe_std > 0)
        else None
    )

    forensics = _compute_forensics(annual, fina, quarterly)

    return {
        "basic": basic,
        "annual_rows": annual_rows,
        "roe_mean_5y": roe_mean,
        "roe_std_5y": roe_std,
        "roe_stab5_proxy": roe_stab,
        "quarters": sorted(quarterly.keys()),
        "forensics": forensics,
    }


def _num(d: Optional[Dict[str, Any]], key: str) -> float:
    if not d:
        return 0.0
    v = d.get(key)
    if v is None:
        return 0.0
    try:
        f = float(v)
        return 0.0 if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return 0.0


def _compute_forensics(
    annual: Dict[str, Any],
    fina: Dict[str, Any],
    quarterly: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """计算 Penman 重构资产负债表 + 奥格尔/施利特/唐朝六维排雷体检 + 最新季报单季反解。"""
    years = sorted(annual.keys())
    if not years:
        return None
    latest_y = years[-1]
    prev_y = years[-2] if len(years) >= 2 else None

    inc_y = (annual.get(latest_y) or {}).get("income") or {}
    bs_y = (annual.get(latest_y) or {}).get("balance") or {}
    cf_y = (annual.get(latest_y) or {}).get("cashflow") or {}
    fi_y = (fina.get(latest_y) or {}) if fina else {}

    inc_py = ((annual.get(prev_y) or {}).get("income") or {}) if prev_y else {}
    bs_py = ((annual.get(prev_y) or {}).get("balance") or {}) if prev_y else {}

    # 优先检查是否有最新季报资产负债表，若无则用最新年报
    q_keys = sorted(quarterly.keys())
    latest_q = q_keys[-1] if q_keys else None
    bs_q = ((quarterly.get(latest_q) or {}).get("balance") or {}) if latest_q else {}
    bs_ref = bs_q if bs_q.get("total_assets") else bs_y
    ref_period = latest_q if bs_q.get("total_assets") else f"{latest_y}年报"

    # 1. Penman 资产负债表重构（基于最新资产负债表 bs_ref）
    total_assets = _num(bs_ref, "total_assets")
    cse = _num(bs_ref, "total_hldr_eqy_exc_min_int") or _num(bs_ref, "total_hldr_eqy_inc_min_int")
    money_cap = _num(bs_ref, "money_cap")
    trad_asset = _num(bs_ref, "trad_asset")
    recv_fin = _num(bs_ref, "receiv_financing")
    fa = money_cap + trad_asset + recv_fin  # 广义准现金与金融资产

    st_borr = _num(bs_ref, "st_borr")
    lt_borr = _num(bs_ref, "lt_borr")
    due_1y = _num(bs_ref, "non_cur_liab_due_1y")
    bond = _num(bs_ref, "bond_payable")
    lease = _num(bs_ref, "lease_liab")
    fo = st_borr + lt_borr + due_1y + bond + lease  # 有息负债合计

    net_cash_broad = fa - fo  # 广义净现金（含理财与银票）
    net_cash_strict = (money_cap + trad_asset) - fo  # 狭义净现金（不含银票）
    nfo = fo - fa  # Penman 净金融负债
    noa = cse + nfo  # Penman 净经营资产 (NOA = CSE + NFO)
    interest_debt_ratio = (fo / total_assets * 100) if total_assets > 0 else 0.0
    cash_asset_ratio = (money_cap / total_assets * 100) if total_assets > 0 else 0.0

    # 上下游无息占款净额 = (应付账款+应付票据+合同负债+预收款) - (应收账款+应收票据+预付款)
    upstream_float = (
        _num(bs_ref, "acct_payable")
        + _num(bs_ref, "notes_payable")
        + _num(bs_ref, "contract_liab")
        + _num(bs_ref, "adv_receipts")
    )
    downstream_tied = (
        _num(bs_ref, "accounts_receiv")
        + _num(bs_ref, "notes_receiv")
        + _num(bs_ref, "prepayment")
    )
    net_op_float = upstream_float - downstream_tied

    # 2. 六维排雷指标计算
    # (1) 唐朝：存贷双高、现金利息率与 ★★E1b 高息假现金锁（净财务费用 / 货币资金）
    int_inc_y = _num(inc_y, "fin_exp_int_inc")
    fin_exp_y = _num(inc_y, "fin_exp")
    cash_y = _num(bs_y, "money_cap")
    cash_yield_pct = (int_inc_y / cash_y * 100) if (int_inc_y > 0 and cash_y > 0) else None
    fin_exp_cash_pct = (fin_exp_y / cash_y * 100) if cash_y > 0 else None
    ocf_y = _num(cf_y, "n_cashflow_act")
    np_y_raw = _num(inc_y, "n_income_attr_p") or _num(inc_y, "net_profit")
    dual_high = (cash_asset_ratio > 20.0) and (interest_debt_ratio > 20.0)
    e1b_flag = bool(
        dual_high
        and (fin_exp_cash_pct is not None and fin_exp_cash_pct >= 3.0)
        and (ocf_y < np_y_raw)
    )

    # (2) 奥格尔：应收-营收剪刀差 & 存货-营收剪刀差（优先用最新年报同比，若有同季去年同期则兼算季报同比）
    rev_y = _num(inc_y, "total_revenue") or _num(inc_y, "revenue")
    rev_py = _num(inc_py, "total_revenue") or _num(inc_py, "revenue")
    rev_yoy = ((rev_y / rev_py - 1.0) * 100) if (rev_y > 0 and rev_py > 0) else _num(fi_y, "or_yoy")

    ar_y = _num(bs_y, "accounts_receiv")
    ar_py = _num(bs_py, "accounts_receiv")
    ar_yoy = ((ar_y / ar_py - 1.0) * 100) if (ar_y > 0 and ar_py > 0) else None
    ar_rev_gap = (ar_yoy - rev_yoy) if (ar_yoy is not None and rev_yoy is not None) else None

    inv_y = _num(bs_y, "inventories")
    inv_py = _num(bs_py, "inventories")
    inv_yoy = ((inv_y / inv_py - 1.0) * 100) if (inv_y > 0 and inv_py > 0) else None
    inv_rev_gap = (inv_yoy - rev_yoy) if (inv_yoy is not None and rev_yoy is not None) else None

    # 若最新季报有去年同季（如 2026Q3 与 2025Q3），计算最新季报剪刀差覆盖
    q_compare_label = f"{latest_y}年报"
    if latest_q and len(latest_q) == 6:
        y_num = int(latest_q[:4])
        q_tag = latest_q[4:]
        yoy_q = f"{y_num - 1}{q_tag}"
        if yoy_q in quarterly:
            inc_qc = (quarterly[latest_q].get("income") or {})
            inc_qp = (quarterly[yoy_q].get("income") or {})
            bs_qc = (quarterly[latest_q].get("balance") or {})
            bs_qp = (quarterly[yoy_q].get("balance") or {})
            rq_c = _num(inc_qc, "total_revenue") or _num(inc_qc, "revenue")
            rq_p = _num(inc_qp, "total_revenue") or _num(inc_qp, "revenue")
            if rq_c > 0 and rq_p > 0:
                rev_yoy = (rq_c / rq_p - 1.0) * 100
                q_compare_label = f"{latest_q}同比"
                if _num(bs_qc, "accounts_receiv") > 0 and _num(bs_qp, "accounts_receiv") > 0:
                    ar_yoy = (_num(bs_qc, "accounts_receiv") / _num(bs_qp, "accounts_receiv") - 1.0) * 100
                    ar_rev_gap = ar_yoy - rev_yoy
                if _num(bs_qc, "inventories") > 0 and _num(bs_qp, "inventories") > 0:
                    inv_yoy = (_num(bs_qc, "inventories") / _num(bs_qp, "inventories") - 1.0) * 100
                    inv_rev_gap = inv_yoy - rev_yoy

    # (3) 施利特：扣非净利占比与研发资本化
    np_y = _num(inc_y, "n_income_attr_p") or _num(inc_y, "net_profit")
    dedt_y = _num(fi_y, "profit_dedt")
    dedt_ratio = (dedt_y / np_y * 100) if (dedt_y > 0 and np_y > 0) else None
    rd_exp_y = _num(inc_y, "rd_exp")
    rd_cap_b = _num(bs_ref, "r_and_d")
    rd_ratio_rev = (rd_exp_y / rev_y * 100) if (rd_exp_y > 0 and rev_y > 0) else None

    # (4) 唐朝：在建工程占总资产、商誉占净资产、(预付+其他应收)占总资产
    cip_val = _num(bs_ref, "cip") or _num(bs_ref, "cip_total")
    cip_ratio = (cip_val / total_assets * 100) if total_assets > 0 else 0.0
    gw_val = _num(bs_ref, "goodwill")
    gw_ratio = (gw_val / cse * 100) if cse > 0 else 0.0
    oth_rcv_val = _num(bs_ref, "oth_receiv") or _num(bs_ref, "oth_rcv_total")
    tunnel_val = _num(bs_ref, "prepayment") + oth_rcv_val
    tunnel_ratio = (tunnel_val / total_assets * 100) if total_assets > 0 else 0.0

    # (5) 资本配置与迂回生产指标：EQ_PEAK_RATIO / BLCF3ADV / 研发资本化率 / 盈利周期×CapEx
    eq_hist = []
    np_hist = []
    ocf_hist = []
    for yy in years:
        b_i = (annual.get(yy) or {}).get("balance") or {}
        i_i = (annual.get(yy) or {}).get("income") or {}
        c_i = (annual.get(yy) or {}).get("cashflow") or {}
        eq_i = _num(b_i, "total_hldr_eqy_exc_min_int") or _num(b_i, "total_hldr_eqy_inc_min_int")
        if eq_i > 0:
            eq_hist.append(eq_i)
        np_i = _num(i_i, "n_income_attr_p") or _num(i_i, "net_profit")
        np_hist.append(np_i)
        if (annual.get(yy) or {}).get("cashflow"):
            ocf_hist.append(_num(c_i, "n_cashflow_act"))

    eq_peak = max(eq_hist) if eq_hist else 0.0
    eq_peak_ratio = (cse / eq_peak * 100) if (cse > 0 and eq_peak > 0) else None
    cfo_neg_3y = sum(1 for x in ocf_hist[-3:] if x < 0) if ocf_hist else 0
    rd_total = rd_exp_y + rd_cap_b
    rd_cap_ratio = (rd_cap_b / rd_total * 100) if rd_total > 0 else 0.0

    capex_y = _num(cf_y, "c_pay_acq_const_fiolta")
    da_y = (
        _num(cf_y, "depr_fa_coga_dpba")
        + _num(cf_y, "amort_intang_assets")
        + _num(cf_y, "lt_amort_deferred_exp")
    )
    capex_da = (capex_y / da_y) if (capex_y > 0 and da_y > 0) else None
    capex_ocf = (capex_y / ocf_y * 100) if (capex_y > 0 and ocf_y > 0) else None
    np_5y = np_hist[-5:] if len(np_hist) >= 2 else np_hist
    np_pct_5y = (
        sum(1 for x in np_5y if x <= np_y_raw) / len(np_5y) * 100
        if np_5y
        else None
    )
    np_prev = (_num(inc_py, "n_income_attr_p") or _num(inc_py, "net_profit")) if inc_py else 0.0
    np_yoy = ((np_y_raw / np_prev - 1.0) * 100) if (np_prev > 0 and np_y_raw != 0) else _num(fi_y, "netprofit_yoy")
    top_drop_phase = bool(
        (np_pct_5y is not None and np_pct_5y >= 67.0) and (np_yoy is not None and np_yoy <= 0.0)
    )

    # 3. 最新季报单季反解（若存在同年上一季，如 2026Q3 与 2026Q2）
    single_q = None
    if latest_q and len(latest_q) == 6:
        y_str = latest_q[:4]
        q_tag = latest_q[4:]
        prev_q_map = {"Q2": f"{y_str}Q1", "Q3": f"{y_str}Q2", "Q4": f"{y_str}Q3"}
        prev_q = prev_q_map.get(q_tag)
        inc_cur = (quarterly[latest_q].get("income") or {})
        cf_cur = (quarterly[latest_q].get("cashflow") or {})
        fi_cur = (quarterly[latest_q].get("fina") or {})
        if q_tag == "Q1":
            rev_sq = _num(inc_cur, "total_revenue") or _num(inc_cur, "revenue")
            np_sq = _num(inc_cur, "n_income_attr_p") or _num(inc_cur, "net_profit")
            dedt_sq = _num(fi_cur, "profit_dedt") or _num(fi_cur, "q_dtprofit")
            ocf_sq = _num(cf_cur, "n_cashflow_act")
            capex_sq = _num(cf_cur, "c_pay_acq_const_fiolta")
            single_q = {
                "label": f"{latest_q}单季",
                "cum_label": latest_q,
                "rev_cum_yi": round(rev_sq / 1e8, 2),
                "np_cum_yi": round(np_sq / 1e8, 2),
                "dedt_cum_yi": round(dedt_sq / 1e8, 2) if dedt_sq else None,
                "ocf_cum_yi": round(ocf_sq / 1e8, 2),
                "rev_sq_yi": round(rev_sq / 1e8, 2),
                "np_sq_yi": round(np_sq / 1e8, 2),
                "dedt_sq_yi": round(dedt_sq / 1e8, 2) if dedt_sq else None,
                "ocf_sq_yi": round(ocf_sq / 1e8, 2),
                "capex_sq_yi": round(capex_sq / 1e8, 2),
                "fcf_sq_yi": round((ocf_sq - capex_sq) / 1e8, 2),
                "q_sales_yoy": fi_cur.get("q_sales_yoy"),
                "q_sales_qoq": fi_cur.get("q_sales_qoq"),
                "q_profit_yoy": fi_cur.get("q_profit_yoy"),
                "q_profit_qoq": fi_cur.get("q_profit_qoq"),
            }
        elif prev_q and prev_q in quarterly:
            inc_prv = (quarterly[prev_q].get("income") or {})
            cf_prv = (quarterly[prev_q].get("cashflow") or {})
            fi_prv = (quarterly[prev_q].get("fina") or {})
            rev_c = _num(inc_cur, "total_revenue") or _num(inc_cur, "revenue")
            rev_p = _num(inc_prv, "total_revenue") or _num(inc_prv, "revenue")
            np_c = _num(inc_cur, "n_income_attr_p") or _num(inc_cur, "net_profit")
            np_p = _num(inc_prv, "n_income_attr_p") or _num(inc_prv, "net_profit")
            dedt_c = _num(fi_cur, "profit_dedt")
            dedt_p = _num(fi_prv, "profit_dedt")
            ocf_c = _num(cf_cur, "n_cashflow_act")
            ocf_p = _num(cf_prv, "n_cashflow_act")
            capex_c = _num(cf_cur, "c_pay_acq_const_fiolta")
            capex_p = _num(cf_prv, "c_pay_acq_const_fiolta")
            dedt_sq_val = (
                _num(fi_cur, "q_dtprofit")
                if _num(fi_cur, "q_dtprofit") != 0
                else ((dedt_c - dedt_p) if (dedt_c and dedt_p) else None)
            )
            single_q = {
                "label": f"{latest_q}单季 (= {latest_q} - {prev_q})",
                "cum_label": latest_q,
                "rev_cum_yi": round(rev_c / 1e8, 2),
                "np_cum_yi": round(np_c / 1e8, 2),
                "dedt_cum_yi": round(dedt_c / 1e8, 2) if dedt_c else None,
                "ocf_cum_yi": round(ocf_c / 1e8, 2),
                "rev_sq_yi": round((rev_c - rev_p) / 1e8, 2),
                "np_sq_yi": round((np_c - np_p) / 1e8, 2),
                "dedt_sq_yi": round(dedt_sq_val / 1e8, 2) if dedt_sq_val else None,
                "ocf_sq_yi": round((ocf_c - ocf_p) / 1e8, 2),
                "capex_sq_yi": round((capex_c - capex_p) / 1e8, 2),
                "fcf_sq_yi": round(((ocf_c - ocf_p) - (capex_c - capex_p)) / 1e8, 2),
                "q_sales_yoy": fi_cur.get("q_sales_yoy"),
                "q_sales_qoq": fi_cur.get("q_sales_qoq"),
                "q_profit_yoy": fi_cur.get("q_profit_yoy"),
                "q_profit_qoq": fi_cur.get("q_profit_qoq"),
            }

    return {
        "ref_period": ref_period,
        "latest_year": latest_y,
        "total_assets_yi": round(total_assets / 1e8, 2),
        "cse_yi": round(cse / 1e8, 2),
        "fa_yi": round(fa / 1e8, 2),
        "money_cap_yi": round(money_cap / 1e8, 2),
        "trad_asset_yi": round(trad_asset / 1e8, 2),
        "recv_fin_yi": round(recv_fin / 1e8, 2),
        "fo_yi": round(fo / 1e8, 2),
        "net_cash_strict_yi": round(net_cash_strict / 1e8, 2),
        "net_cash_broad_yi": round(net_cash_broad / 1e8, 2),
        "noa_yi": round(noa / 1e8, 2),
        "interest_debt_ratio": round(interest_debt_ratio, 2),
        "cash_asset_ratio": round(cash_asset_ratio, 2),
        "upstream_float_yi": round(upstream_float / 1e8, 2),
        "downstream_tied_yi": round(downstream_tied / 1e8, 2),
        "net_op_float_yi": round(net_op_float / 1e8, 2),
        "roe_y": round(_num(fi_y, "roe"), 2) if fi_y.get("roe") is not None else None,
        "roe_dt_y": round(_num(fi_y, "roe_dt"), 2) if fi_y.get("roe_dt") is not None else None,
        "roic_y": round(_num(fi_y, "roic"), 2) if fi_y.get("roic") is not None else None,
        "cash_yield_pct": round(cash_yield_pct, 2) if cash_yield_pct is not None else None,
        "fin_exp_cash_pct": round(fin_exp_cash_pct, 2) if fin_exp_cash_pct is not None else None,
        "dual_high": dual_high,
        "e1b_flag": e1b_flag,
        "q_compare_label": q_compare_label,
        "rev_yoy": round(rev_yoy, 2) if rev_yoy is not None else None,
        "ar_yoy": round(ar_yoy, 2) if ar_yoy is not None else None,
        "ar_rev_gap": round(ar_rev_gap, 2) if ar_rev_gap is not None else None,
        "inv_yoy": round(inv_yoy, 2) if inv_yoy is not None else None,
        "inv_rev_gap": round(inv_rev_gap, 2) if inv_rev_gap is not None else None,
        "dedt_ratio": round(dedt_ratio, 2) if dedt_ratio is not None else None,
        "rd_exp_yi": round(rd_exp_y / 1e8, 2),
        "rd_cap_yi": round(rd_cap_b / 1e8, 2),
        "rd_cap_ratio": round(rd_cap_ratio, 2),
        "rd_ratio_rev": round(rd_ratio_rev, 2) if rd_ratio_rev is not None else None,
        "cip_yi": round(cip_val / 1e8, 2),
        "cip_ratio": round(cip_ratio, 2),
        "gw_yi": round(gw_val / 1e8, 2),
        "gw_ratio": round(gw_ratio, 2),
        "tunnel_yi": round(tunnel_val / 1e8, 2),
        "tunnel_ratio": round(tunnel_ratio, 2),
        "eq_peak_ratio": round(eq_peak_ratio, 2) if eq_peak_ratio is not None else None,
        "cfo_neg_3y": cfo_neg_3y,
        "capex_da": round(capex_da, 2) if capex_da is not None else None,
        "capex_ocf": round(capex_ocf, 1) if capex_ocf is not None else None,
        "np_pct_5y": round(np_pct_5y, 1) if np_pct_5y is not None else None,
        "np_yoy": round(np_yoy, 2) if np_yoy is not None else None,
        "top_drop_phase": top_drop_phase,
        "single_q": single_q,
    }


def render_markdown(ts_code: str) -> str:
    signals = scan_aquant_signals_readonly(ts_code)
    u932368 = lookup_932368_universe(ts_code)
    local = analyze_local_cache(ts_code)

    name = (local["basic"].get("name") if local else None) or ts_code
    ind = (local["basic"].get("industry") if local else None) or "—"
    lines = [
        f"## 🔬 Stock X-Ray 定量透视卡：{name}（{ts_code}｜行业：{ind}）",
        "",
        "> 数据源：`a-quant/output/paper/` 静态信号快照（100% 物理只读）+ `dayOne` 本地财务缓存",
        "",
        "### 1. `a-quant` 在役五大产线信号扫描（只读快照）",
        "",
        "| 产线 | 策略说明 | 最新信号期 | 当前在池 | 历史命中/总期数 | 最近入选期 | 落盘指标明细 |",
        "|:---|:---|:---:|:---:|:---:|:---:|:---|",
    ]
    for s in signals:
        status = "✅ **在池**" if s["in_latest"] else "—"
        lines.append(
            f"| **{s['line']}** | {s['desc']} | `{s['latest_date']}` | {status} | "
            f"{s['hit_count']}/{s['total_periods']} | `{s['last_hit_date']}` | {s['detail']} |"
        )

    if u932368:
        lines += [
            "",
            f"- **中证800 自由现金流指数（932368）全样本定位（`{u932368['period']}`）**："
            f"第 **{u932368['rank']} / {u932368['total']}** 名（前 **{100 - u932368['percentile_top']:.1f}%**），"
            f"`FCF/EV = {u932368['fcf_yield_pct']}%`（Top50 入选线 `{u932368['top50_threshold_pct']}%`，"
            f"差值 `{u932368['gap_vs_top50_pp']:+.2f}pp`）。",
        ]

    if local and local["annual_rows"]:
        lines += [
            "",
            "### 2. 近 5 年核心现金流、质量稳定性与 `a-quant` 风控闸门自检",
            "",
            f"- **5 年 ROE 均值 / 波动 / 稳定性（`ROE_STAB5` 代理）**："
            f"均值 **{local['roe_mean_5y']}%**｜标准差 **{local['roe_std_5y']}%**｜均值/标准差 = **{local['roe_stab5_proxy']}** "
            f"（`a-quant` 铁律：护城河是二元准入门槛，均值>15% 且稳定性高即通过质量关）",
            f"- **本地已缓存季报期**：`{', '.join(local['quarters']) if local['quarters'] else '无'}` "
            f"（⚠️ 定稿前请核对是否已覆盖最新披露季报）",
            "",
            "| 年份 | 营收(亿) | 归母净利(亿) | OCF(亿) | CAPEX(亿) | 名义FCF(亿) | 净现比(OCF/净利) | ROE(%) | 资产负债率(%) | 应计项 Accrual(%) |",
            "|:---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for r in local["annual_rows"]:
            acc_str = f"{r['accrual_pct']}%" if r["accrual_pct"] is not None else "—"
            if r["accrual_pct"] is not None and r["accrual_pct"] > 5.0:
                acc_str += " ⚠️偏高"
            lines.append(
                f"| {r['year']} | {r['rev_yi']} | {r['np_yi']} | {r['ocf_yi']} | "
                f"{r['capex_yi']} | **{r['fcf_yi']}** | {r['ocf_np']} | "
                f"{r['roe_pct']}% | {r['debt_pct']}% | {acc_str} |"
            )

        f = local.get("forensics")
        if f:
            lines += [
                "",
                f"### 3. 财报重构与排雷深度体检（Penman + O'glove + Schilit + 唐朝｜基准期：`{f['ref_period']}`）",
                "",
                "#### (1) Penman 资产负债表重构与产业链占款地位",
                f"- **资金与真实杠杆**：货币资金 `{f['money_cap_yi']}亿` + 交易性金融资产 `{f['trad_asset_yi']}亿` + 银票(应收款项融资) `{f['recv_fin_yi']}亿` = **广义准现金(FA) `{f['fa_yi']}亿`**｜"
                f"**有息负债合计(FO) `{f['fo_yi']}亿`**（真实有息负债率 **{f['interest_debt_ratio']}%**）→ "
                f"**狭义净现金 `{f['net_cash_strict_yi']:+.2f}亿`** / **广义净现金 `{f['net_cash_broad_yi']:+.2f}亿`**。",
                f"- **Penman 净经营资产 (NOA)**：归母净资产(CSE) `{f['cse_yi']}亿` + 净金融负债(NFO) `{-f['net_cash_broad_yi']:+.2f}亿` = **真正投入生意的净本金 `{f['noa_yi']}亿`**。",
                f"- **上下游无息占款净额**：上游应付及预收 `{f['upstream_float_yi']}亿` − 下游应收及预付 `{f['downstream_tied_yi']}亿` = "
                f"**`{f['net_op_float_yi']:+.2f}亿`**（{'🟢 强势白嫖上下游无息资金' if f['net_op_float_yi'] > 0 else '🟡 为上下游垫资运营'}）。",
                f"- **ROIC vs ROE 穿透（{f['latest_year']}年报）**：`ROE = {f['roe_y']}%`（扣非 `{f['roe_dt_y']}%`） vs `ROIC = {f['roic_y']}%` "
                f"（{'净现金充沛，高ROE由真实经营能力+无息占款驱动' if f['net_cash_strict_yi'] > 0 else '净负债经营，需关注有息债务成本对ROE的放大效应'}）。",
                "",
                "#### (2) 六维法务会计排雷红绿灯（唐朝 + 奥格尔 + 施利特）",
                "",
                "| 排雷维度 | 核心观测指标与最新读数 | 阈值护栏 | 诊断信号 | 理论来源 |",
                "|:---|:---|:---:|:---:|:---|",
            ]
            # 1. 存贷双高
            cy_str = f"{f['cash_yield_pct']}%" if f["cash_yield_pct"] is not None else "—"
            fe_str = f"{f['fin_exp_cash_pct']:+.2f}%" if f.get("fin_exp_cash_pct") is not None else "—"
            if f.get("e1b_flag") or (f["dual_high"] and (f["cash_yield_pct"] is not None and f["cash_yield_pct"] < 1.0)):
                sig1 = "🔴 高危(★★E1b高息假现金/低息双高)"
            elif f["dual_high"] and (f.get("fin_exp_cash_pct") is not None and f["fin_exp_cash_pct"] <= 1.0):
                sig1 = "🟢 真现金套利白马(双高但净财务费用≤1%)"
            elif f["dual_high"]:
                sig1 = f"🟡 关注(双高但利息率{cy_str})"
            else:
                sig1 = "🟢 正常"
            lines.append(
                f"| **① 存贷双高与现金验真** | 现金占TA `{f['cash_asset_ratio']}%`｜有息债占TA `{f['interest_debt_ratio']}%`｜净财务费用/现金 `{fe_str}`｜利息率 `{cy_str}` | ★★E1b: 双高且净财费≥3%∩OCF<NI | {sig1} | 唐朝 E1b |"
            )
            # 2. 应收剪刀差
            if f["ar_rev_gap"] is not None:
                sig2 = "🔴 高危(塞渠道/放宽信用)" if f["ar_rev_gap"] > 15 else ("🟡 关注" if f["ar_rev_gap"] > 5 else "🟢 正常")
                ar_desc = f"`{f['q_compare_label']}`：应收增速 `{f['ar_yoy']:+.2f}%` − 营收增速 `{f['rev_yoy']:+.2f}%` = **`{f['ar_rev_gap']:+.2f}pp`**"
            else:
                sig2 = "—"
                ar_desc = "无应收账款或无可比基期"
            lines.append(f"| **② 应收-营收剪刀差** | {ar_desc} | 剪刀差 < +15pp | {sig2} | 奥格尔《盈利质量》 |")
            # 3. 存货剪刀差
            if f["inv_rev_gap"] is not None:
                sig3 = "🔴 核查(备货vs滞销积压)" if f["inv_rev_gap"] > 15 else ("🟡 关注" if f["inv_rev_gap"] > 5 else "🟢 正常")
                inv_desc = f"`{f['q_compare_label']}`：存货增速 `{f['inv_yoy']:+.2f}%` − 营收增速 `{f['rev_yoy']:+.2f}%` = **`{f['inv_rev_gap']:+.2f}pp`**"
            else:
                sig3 = "—"
                inv_desc = "无存货或无可比基期"
            lines.append(f"| **③ 存货-营收剪刀差** | {inv_desc} | 剪刀差 < +15pp | {sig3} | 奥格尔 / 彼得·林奇 |")
            # 4. 扣非真实度
            if f["dedt_ratio"] is not None:
                sig4 = "🔴 偏低(依赖非经常损益)" if f["dedt_ratio"] < 70 else ("🟡 关注" if f["dedt_ratio"] < 85 else "🟢 正常")
                dedt_desc = f"`{f['latest_year']}年报` 扣非/归母 = **`{f['dedt_ratio']}%`**｜研发费用 `{f['rd_exp_yi']}亿`（占营收 `{f['rd_ratio_rev']}%`）"
            else:
                sig4 = "—"
                dedt_desc = f"研发费用 `{f['rd_exp_yi']}亿`"
            lines.append(f"| **④ 扣非含金量与研发** | {dedt_desc} | 扣非占比 > 80% | {sig4} | 施利特《财务诡计》 |")
            # 5. 在建工程与研发资本化
            sig5 = "🔴 警惕" if (f["cip_ratio"] > 15 or f.get("rd_cap_ratio", 0) > 30) else ("🟡 关注" if (f["cip_ratio"] > 10 or f.get("rd_cap_ratio", 0) > 20) else "🟢 正常")
            lines.append(
                f"| **⑤ 在建工程与资本化** | 在建工程 `{f['cip_yi']}亿`（占总资产 **`{f['cip_ratio']}%`**）｜开发支出挂账 `{f['rd_cap_yi']}亿`（资本化率 **`{f.get('rd_cap_ratio', 0)}%`**） | 在建<15%且资本化≤30% | {sig5} | 唐朝 E4/E5 |"
            )
            # 6. 商誉与资金占用
            eq_pk = f.get("eq_peak_ratio")
            eq_pk_str = f"{eq_pk}%" if eq_pk is not None else "—"
            sig6 = "🔴 高危" if (f["gw_ratio"] > 30 or f["tunnel_ratio"] > 10 or (eq_pk is not None and eq_pk < 60)) else ("🟡 关注" if (f["gw_ratio"] > 15 or f["tunnel_ratio"] > 6 or (eq_pk is not None and eq_pk < 80)) else "🟢 正常")
            lines.append(
                f"| **⑥ 商誉、掏空与净资产底线** | 商誉占净资产 **`{f['gw_ratio']}%`**｜(预付+其他应收)/TA **`{f['tunnel_ratio']}%`**｜当前/历史峰值净资产 **`{eq_pk_str}`** | 商誉<30%｜占用<10%｜净资产≥60% | {sig6} | 唐朝 T8 / EXP-0414 |"
            )

            sq = f.get("single_q")
            if sq:
                lines += [
                    "",
                    f"#### (3) 最新季报单季自动反解（`{sq['label']}`）",
                    f"- **累计（`{sq['cum_label']}`）**：营收 `{sq['rev_cum_yi']}亿`｜归母净利 `{sq['np_cum_yi']}亿`｜扣非净利 `{sq['dedt_cum_yi']}亿`｜OCF `{sq['ocf_cum_yi']}亿`",
                    f"- **单季反解**：单季营收 **`{sq['rev_sq_yi']}亿`**（同比 `{sq['q_sales_yoy']}%` / 环比 `{sq['q_sales_qoq']}%`）｜"
                    f"单季归母 **`{sq['np_sq_yi']}亿`**（同比 `{sq['q_profit_yoy']}%` / 环比 `{sq['q_profit_qoq']}%`）｜"
                    f"单季扣非 **`{sq['dedt_sq_yi']}亿`**｜单季 OCF **`{sq['ocf_sq_yi']}亿`**｜单季 FCF **`{sq['fcf_sq_yi']}亿`**",
                ]

            # (4) 资本配置与迂回生产有效性速诊
            cda_str = f"`{f['capex_da']}x`" if f.get("capex_da") is not None else (f"CapEx/OCF `{f['capex_ocf']}%`" if f.get("capex_ocf") is not None else "—")
            phase_str = "⚠️ 盈利高位回落期" if f.get("top_drop_phase") else "🟢 常态/上行期"
            if f.get("top_drop_phase") and ((f.get("capex_da") and f["capex_da"] > 1.2) or (f.get("capex_ocf") and f["capex_ocf"] > 80)):
                capex_verdict = "🚨 **顶部回落期盲目扩产预警（A8 雷区，历史超额 −11.59pp）**"
            elif f.get("cfo_neg_3y", 0) == 0 and (f.get("capex_ocf") and f["capex_ocf"] > 100):
                capex_verdict = "🟢 **主业造血成长期扩产（连续3年OCF>0，T3 历史超额 +4.59pp）**"
            else:
                capex_verdict = "🟢 **温和维持或内生自平衡**"
            lines += [
                "",
                "#### (4) 资本配置与迂回生产有效性速诊（`a-quant` 四步诊断卡底座）",
                f"- **生死硬闸自检**：近3年OCF为负年数 = **`{f.get('cfo_neg_3y', 0)}年`**（{'🚨 触发BLCF3ADV' if f.get('cfo_neg_3y', 0) >= 2 else '🟢 通过'}）｜"
                f"净资产防融化 `EQ_PEAK_RATIO` = **`{eq_pk_str}`**（{'🚨 <60%融化冰块' if (eq_pk is not None and eq_pk < 60) else '🟢 通过'}）｜"
                f"研发资本化率 = **`{f.get('rd_cap_ratio', 0)}%`**（{'🚨 >30%粉饰利润' if f.get('rd_cap_ratio', 0) > 30 else '🟢 ≤30%真费用化'}）。",
                f"- **扩产周期阶段诊断（A8 / T3）**：5年净利分位 `{f.get('np_pct_5y')}%`、同比 `{f.get('np_yoy')}%`（{phase_str}）｜扩产强度 {cda_str} → {capex_verdict}。",
            ]
    else:
        lines += [
            "",
            f"> 💡 提示：本地尚未发现 `cache/{ts_code}_research_data.json`。请先运行：",
            f"> `python3 06_工具与代码/tushare_tools/fetch.py --code {ts_code} --years 2020 2021 2022 2023 2024 2025 --quarters 20260930 20260630 20260331 --fina --stk-div`",
        ]

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="dayOne 个股定量透视镜（只读桥接 a-quant 静态信号）")
    parser.add_argument("codes", nargs="+", help="股票代码，如 000333.SZ 600585.SH 00700.HK")
    parser.add_argument("--md-out", type=str, default=None, help="可选：将 Markdown 结果保存至指定文件")
    args = parser.parse_args()

    blocks = [render_markdown(normalize_code(c)) for c in args.codes]
    output = "\n\n---\n\n".join(blocks) + "\n"
    print(output)
    if args.md_out:
        Path(args.md_out).write_text(output, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
