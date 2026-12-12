#!/usr/bin/env python3
"""
A 股单公司 DCF 坑位实验台（Pitfall Lab）

目的：量化单公司 DCF 在 A 股的各环节失真幅度，而不是给出投资结论。

方法：固定除一项之外的所有假设，逐项修正口径，观察内在价值变化。
      每一项修正 = 一个坑；变化幅度 = 该坑的量级。

两类坑分开量化：
  数据口径坑（C0-C7）：同一 WACC 下，财务科目口径选择带来的估值差异
  假设层坑（H1-H4）：折现率、永续增长、增长率、beta 带来的估值差异

口径开关（默认全关 = 复刻 dayOne 现有 dcf_valuation.py 的做法）：
  C0 fcff_method        : accrual(NOPAT-再投资) vs ocf(OCF-Capex)
  C1 ebit_normalize     : 剔除投资收益/公允价值变动/营业外，还原纯经营 EBIT
  C2 wc_include_contract: 营运资本含合同负债（预收），现有脚本漏此项
  C3 debt_complete      : 有息负债含一年内到期/可转债/租赁/短融，现有只算三项借款
  C4 da_include_lt      : 折旧摊销含长期待摊费用摊销
  C5 rd_capitalize      : 研发费用资本化（Damodaran 5 年摊销法）
  C6 reinvest_consistent: 再投资率由 g/ROIC 自洽推出，而非沿用当期实际再投资率
  C7 base_years         : 基期用 N 年平均，而非单年（平滑周期）

用法：
  python3 dcf_pitfall_lab.py --code 600519.SH
  python3 dcf_pitfall_lab.py --all
  python3 dcf_pitfall_lab.py --all --no-cache
"""
import sys
import json
import math
import argparse
from pathlib import Path

_PROJ = Path(__file__).resolve().parent.parent / "tushare_tools"
sys.path.insert(0, str(_PROJ))

import pandas as pd

CACHE_DIR = Path(__file__).resolve().parent.parent / "cache" / "dcf_pitfall"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- 假设
# 折现率不依赖 CAPM 硬算：A 股个股 beta 极不稳定（见 H1），CAPM 会给出荒谬值。
# 改用网格 + 明确基准档，这是可复现且诚实的选择。
WACC_GRID = [0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13]
WACC_BASE = 0.10

# 仅用于 H1 对照：展示"按教科书写 CAPM 会得到什么"
RF = 0.020          # 当期中国 10 年期国债
RF_NORMAL = 0.035   # 正常化无风险利率（Damodaran 建议，避免低利率把估值推向无穷）
ERP = 0.060
KD_SPREAD = 0.015

G_STABLE = 0.030    # 永续增长，约束 <= 名义 GDP
FORECAST_YEARS = 10
RD_AMORT_YEARS = 5
TAX_FALLBACK = 0.25

COMPANIES = [
    ("600519.SH", "贵州茅台", "现金奶牛 / 无杠杆"),
    ("600900.SH", "长江电力", "重资产 / 高杠杆"),
    ("002027.SZ", "分众传媒", "轻资产 / 周期 / 一次性减值"),
    ("600276.SH", "恒瑞医药", "高研发 / 成长"),
    ("000725.SZ", "京东方A", "重资本 / 负自由现金流"),
]

INCOME_FIELDS = (
    "ts_code,ann_date,end_date,report_type,total_revenue,oper_cost,operate_profit,"
    "total_profit,income_tax,invest_income,fv_value_chg_gain,non_oper_income,"
    "non_oper_exp,assets_impair_loss,rd_exp,fin_exp,int_exp,ebit,n_income_attr_p"
)
BS_FIELDS = (
    "ts_code,ann_date,end_date,report_type,total_assets,total_liab,"
    "total_cur_assets,total_cur_liab,total_hldr_eqy_inc_min_int,minority_int,"
    "money_cap,accounts_receiv,notes_receiv,inventories,contract_liab,adv_receipts,"
    "acct_payable,notes_payable,st_borr,lt_borr,cb_borr,bond_payable,"
    "non_cur_liab_due_1y,lease_liab,st_fin_payable,lt_eqt_invest,trad_asset,"
    "fix_assets,cip"
)
CF_FIELDS = (
    "ts_code,ann_date,end_date,report_type,n_cashflow_act,c_pay_acq_const_fiolta,"
    "depr_fa_coga_dpba,amort_intang_assets,lt_amort_deferred_exp"
)

YI = 1e8  # 元 -> 亿元


def fnum(v, default=0.0):
    """数值清洗：None / NaN / 非数值 -> default"""
    if v is None:
        return default
    try:
        f = float(v)
        return default if math.isnan(f) or math.isinf(f) else f
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------- 取数
def _pick_annual(df, year):
    """取指定年度年报：合并报表(report_type=1)，同 end_date 取最新 ann_date（重述后）"""
    if df is None or df.empty:
        return None
    d = df.copy()
    d["ed"] = d["end_date"].astype(str).str[:8]
    d = d[d["ed"] == f"{year}1231"]
    if d.empty:
        return None
    if "report_type" in d.columns:
        d2 = d[d["report_type"].astype(str) == "1"]
        if not d2.empty:
            d = d2
    d = d.sort_values("ann_date")
    return d.iloc[-1]


def fetch_raw(pro, code, n_years=8, use_cache=True):
    """拉取近 n_years 年年报三表，返回 {year: {'inc':{}, 'bs':{}, 'cf':{}}}，单位亿元"""
    cache_f = CACHE_DIR / f"{code}_annual.json"
    if use_cache and cache_f.exists():
        return json.loads(cache_f.read_text(encoding="utf-8"))

    from datetime import datetime
    end_year = datetime.now().year
    start = f"{end_year - n_years}0101"
    end = f"{end_year}1231"

    frames = {}
    for name, api, fields in (
        ("inc", pro.income, INCOME_FIELDS),
        ("bs", pro.balancesheet, BS_FIELDS),
        ("cf", pro.cashflow, CF_FIELDS),
    ):
        try:
            frames[name] = api(ts_code=code, start_date=start, end_date=end, fields=fields)
        except Exception as e:
            print(f"  x {name} 取数失败: {e}")
            frames[name] = None

    out = {}
    for year in range(end_year - n_years, end_year + 1):
        rec = {}
        for name in ("inc", "bs", "cf"):
            row = _pick_annual(frames[name], year)
            if row is None:
                continue
            rec[name] = {
                k: (fnum(v) / YI if k not in ("ts_code", "end_date", "ann_date", "report_type")
                    else str(v))
                for k, v in row.items()
            }
        if "inc" in rec and "bs" in rec:
            out[str(year)] = rec

    cache_f.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


# ---------------------------------------------------------------- 假设估计
def estimate_market(pro, code):
    """取最新收盘价、总市值、总股本（万元/万股 -> 亿元/亿股）"""
    try:
        from datetime import datetime, timedelta
        for off in range(10):
            d = (datetime.now() - timedelta(days=off)).strftime("%Y%m%d")
            df = pro.daily_basic(ts_code=code, trade_date=d,
                                 fields="trade_date,close,total_mv,total_share")
            if df is not None and not df.empty:
                r = df.iloc[0]
                return {
                    "date": str(r["trade_date"]),
                    "price": fnum(r["close"]),
                    "mv": fnum(r["total_mv"]) / 1e4,       # 万元 -> 亿元
                    "shares": fnum(r["total_share"]) / 1e4,  # 万股 -> 亿股
                }
    except Exception as e:
        print(f"  x 行情取数失败: {e}")
    return None


def estimate_betas(pro, code):
    """
    多窗口 beta：同一只股票的 beta 估计值随窗口/频率剧烈变化，
    这本身就是 DCF 的一级风险来源（H1）。返回 dict。
    """
    res = {}
    specs = [("2y_weekly", 730, "W"), ("3y_weekly", 1095, "W"), ("5y_monthly", 1825, "ME")]
    for label, days, freq in specs:
        try:
            from datetime import datetime, timedelta
            end = datetime.now().strftime("%Y%m%d")
            start = (datetime.now() - timedelta(days=days)).strftime("%Y%m%d")
            px = pro.daily(ts_code=code, start_date=start, end_date=end,
                           fields="trade_date,close")
            ix = pro.index_daily(ts_code="000300.SH", start_date=start, end_date=end,
                                 fields="trade_date,close")
            if px is None or ix is None or px.empty or ix.empty:
                continue
            m = px.merge(ix, on="trade_date", suffixes=("_s", "_m")).sort_values("trade_date")
            m["trade_date"] = pd.to_datetime(m["trade_date"])
            w = m.set_index("trade_date").resample(freq).last().dropna()
            r_s = w["close_s"].pct_change().dropna()
            r_m = w["close_m"].pct_change().dropna()
            idx = r_s.index.intersection(r_m.index)
            if len(idx) < 30:
                continue
            var = r_m.loc[idx].var()
            if var > 0:
                res[label] = float(r_s.loc[idx].cov(r_m.loc[idx]) / var)
        except Exception:
            continue
    return res


def historical_cagr(raw, years=5):
    """近 years 年营收 CAGR（g_high 的候选之一，不做主观拍板）"""
    ys = sorted(int(k) for k in raw.keys())
    if len(ys) < years + 1:
        return None
    a, b = raw.get(str(ys[-1 - years])), raw.get(str(ys[-1]))
    if not a or not b:
        return None
    v0, v1 = fnum(a["inc"].get("total_revenue")), fnum(b["inc"].get("total_revenue"))
    if v0 <= 0 or v1 <= 0:
        return None
    return (v1 / v0) ** (1 / years) - 1


# ---------------------------------------------------------------- 核心：从原始科目推出 FCFF
def derive(snaps, year, flags):
    """
    按 flags 从原始科目推出单期 FCFF 所需全部输入。
    snaps: {year: {'inc':{}, 'bs':{}, 'cf':{}}}，单位为亿元
    返回 dict；若数据不足以计算则返回 None
    """
    cur = snaps.get(str(year))
    prev = snaps.get(str(year - 1))
    if not cur or not prev:
        return None
    inc = cur["inc"]
    bs = cur["bs"]
    cf = cur.get("cf", {})
    bsp = prev["bs"]

    # ---- EBIT ----
    # 现有做法：直接用 operate_profit 作 EBIT 代理（含投资收益/公允价值变动/减值）
    ebit_gross = fnum(inc.get("operate_profit"))
    ebit = ebit_gross
    if flags.get("ebit_normalize"):
        ebit = (ebit_gross
                - fnum(inc.get("invest_income"))
                - fnum(inc.get("fv_value_chg_gain"))
                - fnum(inc.get("non_oper_income"))
                + fnum(inc.get("non_oper_exp")))
    # C1b：单独剔除资产减值损失（该项以负数记在营业利润内，减去负数=加回）
    if flags.get("ebit_ex_impair"):
        ebit = ebit - fnum(inc.get("assets_impair_loss"))

    # ---- 研发资本化（C5）----
    rd_asset = 0.0
    if flags.get("rd_capitalize"):
        hist = []
        for k in range(RD_AMORT_YEARS):
            s = snaps.get(str(year - k))
            hist.append(fnum(s["inc"].get("rd_exp")) if s else 0.0)
        rd_asset = sum(rd * (RD_AMORT_YEARS - k) / RD_AMORT_YEARS for k, rd in enumerate(hist))
        rd_amort = sum(hist) / RD_AMORT_YEARS
        ebit = ebit + hist[0] - rd_amort

    # ---- 税率 ----
    pretax = fnum(inc.get("total_profit"))
    tax = fnum(inc.get("income_tax")) / pretax if pretax > 0 else TAX_FALLBACK
    tax = min(max(tax, 0.0), 0.35) if tax > 0 else TAX_FALLBACK

    # ---- 折旧摊销 ----
    da = fnum(cf.get("depr_fa_coga_dpba")) + fnum(cf.get("amort_intang_assets"))
    if flags.get("da_include_lt"):
        da += fnum(cf.get("lt_amort_deferred_exp"))

    capex = abs(fnum(cf.get("c_pay_acq_const_fiolta")))

    # ---- 营运资本变动 ----
    def wc(b):
        v = (fnum(b.get("accounts_receiv")) + fnum(b.get("notes_receiv"))
             + fnum(b.get("inventories"))
             - fnum(b.get("acct_payable")) - fnum(b.get("notes_payable")))
        if flags.get("wc_include_contract"):
            # 合同负债（预收）是负营运资本，增加时释放现金 -> 减去
            v -= fnum(b.get("contract_liab")) + fnum(b.get("adv_receipts"))
        return v

    dwc = wc(bs) - wc(bsp)

    # ---- 有息负债 ----
    debt = fnum(bs.get("st_borr")) + fnum(bs.get("lt_borr")) + fnum(bs.get("bond_payable"))
    if flags.get("debt_complete"):
        debt += (fnum(bs.get("non_cur_liab_due_1y")) + fnum(bs.get("cb_borr"))
                 + fnum(bs.get("lease_liab")) + fnum(bs.get("st_fin_payable")))

    cash = fnum(bs.get("money_cap"))
    nonop = fnum(bs.get("lt_eqt_invest")) + fnum(bs.get("trad_asset"))
    minority = fnum(bs.get("minority_int"))

    # ---- NOPAT / 再投资 / FCFF ----
    nopat = ebit * (1 - tax)
    net_capex = capex - da
    reinvest = net_capex + dwc
    fcff_accrual = nopat - reinvest
    fcff_ocf = fnum(cf.get("n_cashflow_act")) - capex
    fcff = fcff_ocf if flags.get("fcff_method") == "ocf" else fcff_accrual

    equity_bv = fnum(bs.get("total_hldr_eqy_inc_min_int"))
    if equity_bv <= 0:
        return None
    ic = max(equity_bv + debt - cash - nonop + rd_asset, 0.01)
    roic = nopat / ic
    rr = reinvest / nopat if abs(nopat) > 1e-9 else 0.0

    return {
        "ebit_raw": ebit_gross, "ebit": ebit, "tax": tax, "nopat": nopat,
        "capex": capex, "da": da, "dwc": dwc, "reinvest": reinvest, "rr": rr,
        "fcff": fcff, "fcff_accrual": fcff_accrual, "fcff_ocf": fcff_ocf,
        "debt": debt, "cash": cash, "nonop": nonop, "minority": minority,
        "ic": ic, "roic": roic, "rd_asset": rd_asset,
    }


def dcf_value(base, wacc, g_high, g_stable, roic, years=FORECAST_YEARS,
              consistent=False, flow_mode="nopat"):
    """
    两阶段 DCF。

    flow_mode="nopat"：现金流 = NOPAT × (1 - 再投资率)。再投资率默认沿用基期实际值，
                       consistent=True 时由 g/ROIC 自洽推出（C6）。
    flow_mode="fcff" ：直接以基期 FCFF 为起点按 g 增长（C0，OCF 口径必须走这条路，
                       因为 OCF-Capex 已扣除再投资，再乘 (1-RR) 会二次扣减）。

    返回 (企业价值, 明细)；不可计算时 (None, {'error': ...})
    """
    nopat = base["nopat"]
    if flow_mode == "nopat" and nopat <= 0:
        return None, {"error": f"NOPAT={nopat:.1f}<=0，模型不适用"}
    if flow_mode == "fcff" and base["fcff"] <= 0:
        return None, {"error": f"基期FCFF={base['fcff']:.1f}<=0，模型不适用"}
    if wacc <= g_stable:
        return None, {"error": f"WACC={wacc:.2%} <= g={g_stable:.2%}，戈登模型崩溃"}

    pv_sum = 0.0
    flow_last = 0.0
    for t in range(1, years + 1):
        g_t = g_high + (g_stable - g_high) * (t - 1) / max(years - 1, 1)
        if flow_mode == "fcff":
            flow_t = base["fcff"] * (1 + g_t) ** t
            rr_t = None
        else:
            nopat_t = nopat * (1 + g_t) ** t
            if consistent:
                rr_t = min(max(g_t / roic, 0.0), 1.0) if roic > 0 else 0.0
            else:
                rr_t = min(max(base["rr"], 0.0), 1.0)
            flow_t = nopat_t * (1 - rr_t)
        pv_sum += flow_t / (1 + wacc) ** t
        flow_last = flow_t

    if flow_mode == "fcff":
        fcff_s = flow_last * (1 + g_stable)
    else:
        nopat_n = nopat * (1 + g_high) ** years
        roic_stable = max(roic, wacc * 1.02)      # 终期 ROIC 收敛至 WACC 附近
        rr_s = min(max(g_stable / roic_stable, 0.0), 1.0)
        fcff_s = nopat_n * (1 + g_stable) * (1 - rr_s)

    tv = fcff_s / (wacc - g_stable)
    pv_tv = tv / (1 + wacc) ** years

    return pv_sum + pv_tv, {
        "pv_forecast": pv_sum, "pv_tv": pv_tv,
        "tv_ratio": pv_tv / (pv_sum + pv_tv) if (pv_sum + pv_tv) > 0 else None,
        "fcff_base": base["fcff"], "wacc": wacc, "g_high": g_high,
    }


def equity_per_share(fv, base, mkt):
    eq = fv + base["cash"] + base["nonop"] - base["debt"] - base["minority"]
    return eq / mkt["shares"] if mkt["shares"] > 0 else 0.0


def solve_implied_g(base, wacc, g_stable, roic, mkt, lo=-0.20, hi=0.40, tol=1e-5):
    """
    反向 DCF：给定当前市价，二分反解显性期增长率 g_high 使 V(g)=Price。
    这是唯一不依赖主观增长假设的输出——问的是"市场当前价格要求公司做到什么"。
    """
    def gap(g):
        fv, _ = dcf_value(base, wacc, g, g_stable, roic)
        if fv is None:
            return None
        return equity_per_share(fv, base, mkt) - mkt["price"]

    glo, ghi = gap(lo), gap(hi)
    if glo is None or ghi is None or glo * ghi > 0:
        return None
    for _ in range(100):
        mid = (lo + hi) / 2
        gm = gap(mid)
        if gm is None:
            return None
        if abs(gm) < tol * max(mkt["price"], 1.0):
            return mid
        if glo * gm <= 0:
            hi = mid
        else:
            lo, glo = mid, gm
    return (lo + hi) / 2


# ---------------------------------------------------------------- 梯子
def _averaged(raw, flags, years):
    """C7：基期取最近 N 年平均"""
    ys = sorted(int(k) for k in raw.keys())
    ds = [derive(raw, y, flags) for y in ys[-years:]]
    ds = [d for d in ds if d]
    if not ds:
        return None
    keys = ("ebit", "ebit_raw", "tax", "nopat", "capex", "da", "dwc", "reinvest",
            "fcff", "debt", "cash", "nonop", "minority", "ic", "roic", "rr")
    out = {k: sum(d[k] for d in ds) / len(ds) for k in keys}
    return out


def run_ladder(code, name, tag, use_cache=True):
    """对单只股票跑：假设层敏感性 + 数据口径梯子"""
    import tushare as ts
    from config import tushare_cfg
    pro = ts.pro_api(tushare_cfg.token)

    raw = fetch_raw(pro, code, n_years=8, use_cache=use_cache)
    mkt = estimate_market(pro, code)
    if not mkt:
        return None
    betas = estimate_betas(pro, code)
    ys = sorted(int(k) for k in raw.keys())
    if len(ys) < 4:
        return None
    base_year = ys[-1]

    def base_inputs(flags):
        if flags.get("base_years", 1) > 1:
            return _averaged(raw, flags, flags["base_years"])
        return derive(raw, base_year, flags)

    g_hist = historical_cagr(raw, 5)
    g_high = min(max(g_hist if g_hist is not None else 0.08, -0.05), 0.15)

    out = {
        "code": code, "name": name, "tag": tag,
        "price": mkt["price"], "date": mkt["date"], "mv": round(mkt["mv"], 0),
        "shares": mkt["shares"], "betas": {k: round(v, 2) for k, v in betas.items()},
        "g_hist5": round(g_hist * 100, 1) if g_hist is not None else None,
        "g_high": round(g_high * 100, 1), "base_year": base_year,
    }

    # ===== A. 数据口径梯子（WACC 固定基准档）=====
    LADDER = [
        ("S0 基准（复刻现有脚本）", {}),
        ("C0 FCFF 改 OCF-Capex", {"fcff_method": "ocf"}),
        ("C1 EBIT 剔投资收益/公允价值/营业外", {"ebit_normalize": True}),
        ("C1b 单独剔除资产减值损失", {"ebit_ex_impair": True}),
        ("C1+C1b 同时剔除非经营与减值", {"ebit_normalize": True, "ebit_ex_impair": True}),
        ("C2 营运资本含合同负债", {"wc_include_contract": True}),
        ("C3 有息负债补全（到期/可转债/租赁/短融）", {"debt_complete": True}),
        ("C4 折旧摊销含长期待摊", {"da_include_lt": True}),
        ("C5 研发费用资本化", {"rd_capitalize": True}),
        ("C6 再投资率由 g/ROIC 自洽", {"reinvest_consistent": True}),
        ("C7 基期用三年平均", {"base_years": 3}),
        ("ALL 全修正（C1-C7 同时）", {"ebit_normalize": True, "ebit_ex_impair": True,
                                     "wc_include_contract": True,
                                     "debt_complete": True, "da_include_lt": True,
                                     "rd_capitalize": True, "reinvest_consistent": True,
                                     "base_years": 3}),
    ]
    rows = []
    for label, flags in LADDER:
        b = base_inputs(flags)
        if b is None:
            rows.append({"方案": label, "error": "基期数据不足"})
            continue
        fv, det = dcf_value(b, WACC_BASE, g_high, G_STABLE, b["roic"],
                            consistent=flags.get("reinvest_consistent", False),
                            flow_mode="fcff" if flags.get("fcff_method") == "ocf" else "nopat")
        if fv is None:
            rows.append({"方案": label, "error": det["error"],
                         "EBIT": round(b["ebit"], 1), "基期FCFF": round(b["fcff"], 1)})
            continue
        vps = equity_per_share(fv, b, mkt)
        rows.append({
            "方案": label,
            "EBIT": round(b["ebit"], 1), "NOPAT": round(b["nopat"], 1),
            "再投资": round(b["reinvest"], 1), "基期FCFF": round(b["fcff"], 1),
            "ROIC%": round(b["roic"] * 100, 1),
            "每股价值": round(vps, 1),
            "V/P": round(vps / mkt["price"], 2) if mkt["price"] > 0 else None,
            "终值占比%": round((det["tv_ratio"] or 0) * 100, 1),
        })
    out["ladder"] = rows

    # 以 S0、ALL 为基准算差异
    s0 = next((r for r in rows if "V/P" in r), None)
    out["v_p_base"] = s0["V/P"] if s0 else None

    # ===== B. 假设层坑 =====
    b0 = base_inputs({})
    hyp = []

    # H1 WACC 网格
    for w in WACC_GRID:
        fv, det = dcf_value(b0, w, g_high, G_STABLE, b0["roic"])
        if fv is None:
            hyp.append({"项": f"WACC={w:.0%}", "V/P": None, "注": det["error"]})
            continue
        vps = equity_per_share(fv, b0, mkt)
        hyp.append({"项": f"WACC={w:.0%}", "V/P": round(vps / mkt["price"], 2),
                    "每股价值": round(vps, 1), "终值占比%": round((det["tv_ratio"] or 0) * 100, 1)})
    out["wacc_grid"] = hyp

    # H2 beta/Rf 的 CAPM 折现率（展示教科书路径会给出什么）
    capm = {}
    for k, bv in betas.items():
        for rf_lab, rf in (("当期2.0%", RF), ("正常化3.5%", RF_NORMAL)):
            ke = rf + bv * ERP
            capm[f"{k}_{rf_lab}"] = round(ke * 100, 2)
    out["capm_ke"] = capm

    # H3 永续增长 g_stable
    g_grid = []
    for g in (0.02, 0.025, 0.03, 0.035, 0.04):
        fv, det = dcf_value(b0, WACC_BASE, g_high, g, b0["roic"])
        vps = equity_per_share(fv, b0, mkt) if fv else None
        g_grid.append({"g": g, "V/P": round(vps / mkt["price"], 2) if vps else None})
    out["g_stable_grid"] = g_grid

    # H4 显性期增长率
    gh_grid = []
    for gh in (0.0, 0.05, 0.10, 0.15, 0.20):
        fv, det = dcf_value(b0, WACC_BASE, gh, G_STABLE, b0["roic"])
        vps = equity_per_share(fv, b0, mkt) if fv else None
        gh_grid.append({"g_high": gh, "V/P": round(vps / mkt["price"], 2) if vps else None})
    out["g_high_grid"] = gh_grid

    # H5 显性期长度（常被忽略的假设）
    fy_grid = []
    for fy in (5, 10, 15, 20):
        fv, det = dcf_value(b0, WACC_BASE, g_high, G_STABLE, b0["roic"], years=fy)
        vps = equity_per_share(fv, b0, mkt) if fv else None
        fy_grid.append({"years": fy,
                        "V/P": round(vps / mkt["price"], 2) if vps else None,
                        "终值占比%": round((det.get("tv_ratio") or 0) * 100, 1) if fv else None})
    out["years_grid"] = fy_grid

    # H6 反向 DCF：市场当前价格隐含的显性期增速
    imp = []
    for w in (0.08, 0.10, 0.12):
        g_imp = solve_implied_g(b0, w, G_STABLE, b0["roic"], mkt)
        imp.append({"WACC": f"{w:.0%}",
                    "隐含g_high%": round(g_imp * 100, 1) if g_imp is not None else None})
    out["implied_g"] = imp

    return out


# ---------------------------------------------------------------- 输出
def to_markdown(results):
    L = []
    L.append("## A. 数据口径坑（WACC 固定 10%，g_stable=3%）\n")
    L.append("| 公司 | 方案 | EBIT | NOPAT | 再投资 | 基期FCFF | ROIC% | 每股价值 | V/P | 终值占比% |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in results:
        if not r:
            continue
        for i, row in enumerate(r["ladder"]):
            nm = f"**{r['name']}**" if i == 0 else ""
            if "V/P" not in row:
                L.append(f"| {nm} | {row['方案']} | {row.get('EBIT','–')} | – | – | "
                         f"{row.get('基期FCFF','–')} | – | – | – | {row.get('error','')} |")
                continue
            L.append(f"| {nm} | {row['方案']} | {row['EBIT']} | {row['NOPAT']} | {row['再投资']} | "
                     f"{row['基期FCFF']} | {row['ROIC%']} | {row['每股价值']} | {row['V/P']} | {row['终值占比%']} |")

    L.append("\n## B. 假设层坑\n")
    L.append("| 公司 | 5年营收CAGR | g_high采用 | beta(2y周/3y周/5y月) | V/P@WACC7% | 8% | 9% | 10% | 11% | 12% | 13% |")
    L.append("|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|")
    for r in results:
        if not r:
            continue
        grid = {round(float(h["项"].split("=")[1].rstrip("%"))): h["V/P"] for h in r["wacc_grid"]}
        bt = "/".join(str(v) for v in r["betas"].values()) if r["betas"] else "n/a"
        cells = " | ".join(str(grid.get(round(w * 100), "–")) for w in WACC_GRID)
        L.append(f"| **{r['name']}** | {r['g_hist5']}% | {r['g_high']}% | {bt} | {cells} |")

    L.append("\n### g_stable 敏感性（V/P）\n")
    L.append("| 公司 | g=2.0% | 2.5% | 3.0% | 3.5% | 4.0% |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for r in results:
        if not r:
            continue
        cells = " | ".join(str(x["V/P"]) for x in r["g_stable_grid"])
        L.append(f"| **{r['name']}** | {cells} |")

    L.append("\n### g_high 敏感性（V/P）\n")
    L.append("| 公司 | 0% | 5% | 10% | 15% | 20% |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for r in results:
        if not r:
            continue
        cells = " | ".join(str(x["V/P"]) for x in r["g_high_grid"])
        L.append(f"| **{r['name']}** | {cells} |")

    L.append("\n### CAPM 折算的 Ke（对照：教科书路径）\n")
    L.append("| 公司 | " + " | ".join(list(results[0]["capm_ke"].keys()) if results and results[0] else []) + " |")
    L.append("|---|" + "---:|" * (len(results[0]["capm_ke"]) if results and results[0] else 0))
    for r in results:
        if not r:
            continue
        L.append(f"| **{r['name']}** | " + " | ".join(f"{v}%" for v in r["capm_ke"].values()) + " |")

    L.append("\n### 显性期长度敏感性（V/P | 终值占比%）\n")
    L.append("| 公司 | 5年 | 10年 | 15年 | 20年 |")
    L.append("|---|---:|---:|---:|---:|")
    for r in results:
        if not r:
            continue
        cells = " | ".join(f"{x['V/P']} \\| {x['终值占比%']}%" for x in r["years_grid"])
        L.append(f"| **{r['name']}** | {cells} |")

    L.append("\n### 反向 DCF：当前价格隐含的显性期增速\n")
    L.append("| 公司 | WACC=8% | WACC=10% | WACC=12% | 5年历史CAGR（参考） |")
    L.append("|---|---:|---:|---:|---:|")
    for r in results:
        if not r:
            continue
        cells = " | ".join(
            f"{x['隐含g_high%']}%" if x["隐含g_high%"] is not None else "无解"
            for x in r["implied_g"])
        L.append(f"| **{r['name']}** | {cells} | {r['g_hist5']}% |")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", help="ts_code，如 600519.SH")
    ap.add_argument("--all", action="store_true", help="跑全部 5 家")
    ap.add_argument("--no-cache", action="store_true", help="强制重新取数")
    args = ap.parse_args()

    if args.all:
        targets = COMPANIES
    elif args.code:
        key = args.code.split(".")[0]
        targets = [(c, n, t) for c, n, t in COMPANIES if c.startswith(key)]
    else:
        print("用法: python3 dcf_pitfall_lab.py --code 600519.SH | --all")
        return

    results = []
    for code, name, tag in targets:
        print(f"\n{'='*78}\n{code} {name}  ({tag})\n{'='*78}")
        try:
            r = run_ladder(code, name, tag, use_cache=not args.no_cache)
        except Exception as e:
            print(f"  x 失败: {e}")
            continue
        if not r:
            print("  x 数据不足")
            continue
        bt = "/".join(f"{v}" for v in r["betas"].values()) if r["betas"] else "n/a"
        print(f"  股价 {r['price']} ({r['date']}) | 市值 {r['mv']} 亿 | beta {bt} | "
              f"5年CAGR {r['g_hist5']}%")
        for row in r["ladder"]:
            if "V/P" in row:
                print(f"  {row['方案']:40s} V/P={row['V/P']:>6}  终值{row['终值占比%']:>5}%  "
                      f"FCFF={row['基期FCFF']:>8}  ROIC={row['ROIC%']:>5}%")
            else:
                print(f"  {row['方案']:40s} {row.get('error','')}")
        print(f"  WACC 网格: " + "  ".join(f"{h['项']}={h['V/P']}" for h in r["wacc_grid"]))
        results.append(r)

    out_md = CACHE_DIR / "pitfall_ladder.md"
    out_json = CACHE_DIR / "pitfall_ladder.json"
    out_md.write_text(to_markdown(results), encoding="utf-8")
    out_json.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n已写出: {out_md}\n        {out_json}")


if __name__ == "__main__":
    main()
