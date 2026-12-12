#!/usr/bin/env python3
"""六大建筑央企：年报/季报/估值/分红一次性拉取并汇总。

输出：
  cache/{ts_code}_research_data.json
  cache/construction_soe_202612_summary.json
"""
import json
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))

from tushare_helper import init_pro, rate_limit_wait  # noqa: E402

CODES = [
    ("601668.SH", "中国建筑"),
    ("601390.SH", "中国中铁"),
    ("601186.SH", "中国铁建"),
    ("601800.SH", "中国交建"),
    ("601669.SH", "中国电建"),
    ("601618.SH", "中国中冶"),
]

YEARS = [2020, 2021, 2022, 2023, 2024, 2025]
QUARTERS = ["20260930", "20260630", "20260331", "20250930", "20250630", "20250331"]

INCOME_FIELDS = (
    "ts_code,ann_date,end_date,report_type,total_revenue,revenue,oper_cost,"
    "operate_profit,total_profit,income_tax,n_income,n_income_attr_p,"
    "sell_exp,admin_exp,fin_exp,rd_exp,assets_impair_loss,credit_impa_loss"
)
CASH_FIELDS = (
    "ts_code,ann_date,end_date,report_type,n_cashflow_act,n_cashflow_inv_act,"
    "n_cash_flows_fnc_act,c_pay_acq_const_fiolta,c_paid_for_debts,"
    "c_pay_dist_dpcp_int_exp"
)
BAL_FIELDS = (
    "ts_code,ann_date,end_date,report_type,total_assets,total_liab,"
    "total_hldr_eqy_exc_min_int,total_hldr_eqy_inc_min_int,money_cap,"
    "accounts_receiv,notes_receiv,contract_assets,inventories,prepayment,"
    "st_borr,lt_borr,bond_payable,non_cur_liab_due_1y,contract_liab,adv_receipts"
)
FINA_FIELDS = (
    "ts_code,ann_date,end_date,roe,roe_dt,roe_waa,roa,eps,dt_eps,bps,"
    "grossprofit_margin,netprofit_margin,debt_to_assets,current_ratio,"
    "ocf_to_or,assets_turn,ar_turn,netprofit_yoy,or_yoy,q_gr_yoy,q_netprofit_yoy,"
    "profit_dedt,fcff,interestdebt,eqt_to_interestdebt"
)

OUT = _PROJ / "cache"


def native(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    if isinstance(v, (np.floating,)):
        f = float(v)
        return None if np.isnan(f) else f
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, pd.Timestamp):
        return str(v)
    return v


def row_dict(row):
    return {k: native(v) for k, v in row.items()}


def pick(df, end_date):
    if df is None or df.empty:
        return None
    d = df.copy()
    d["ed"] = d["end_date"].astype(str).str.replace("-", "", regex=False).str[:8]
    rows = d[d["ed"] == end_date]
    if "report_type" in rows.columns:
        cons = rows[rows["report_type"].astype(str) == "1"]
        if not cons.empty:
            rows = cons
    if rows.empty:
        return None
    rows = rows.sort_values("ann_date", ascending=False)
    return row_dict(rows.iloc[0])


def q_one(pro, table, fields, ts_code, period):
    rate_limit_wait()
    try:
        df = pro.query(table, ts_code=ts_code, period=period, fields=fields)
    except Exception as e:
        print(f"  fail {table} {ts_code} {period}: {e}")
        time.sleep(2)
        try:
            df = pro.query(table, ts_code=ts_code, period=period, fields=fields)
        except Exception as e2:
            print(f"  retry fail {table} {ts_code} {period}: {e2}")
            return None
    return pick(df, period)


def yi(v):
    if v is None:
        return None
    return round(float(v) / 1e8, 2)


def pct(a, b):
    if a is None or b is None or b == 0:
        return None
    return round((a - b) / abs(b) * 100, 2)


def single_q(cur, prev):
    if cur is None or prev is None:
        return None
    return round(cur - prev, 2)


def fetch_one(pro, ts_code, name):
    print(f"\n===== {name} {ts_code} =====")
    rate_limit_wait()
    basic_df = pro.stock_basic(
        ts_code=ts_code,
        fields="ts_code,symbol,name,area,industry,list_date,market",
    )
    basic = row_dict(basic_df.iloc[0]) if basic_df is not None and not basic_df.empty else {}

    daily = None
    for offset in range(10):
        check = (datetime.now() - timedelta(days=offset)).strftime("%Y%m%d")
        rate_limit_wait()
        db = pro.daily_basic(
            ts_code=ts_code,
            trade_date=check,
            fields="ts_code,trade_date,close,pe,pe_ttm,pb,ps_ttm,dv_ttm,dv_ratio,total_share,float_share,total_mv,circ_mv,turnover_rate",
        )
        if db is not None and not db.empty:
            daily = row_dict(db.iloc[0])
            break
    print("  quote", daily)

    rate_limit_wait()
    hist = pro.daily_basic(
        ts_code=ts_code,
        start_date="20211201",
        end_date="20261203",
        fields="trade_date,close,pe_ttm,pb,dv_ttm,total_mv",
    )
    hist_rows = []
    if hist is not None and not hist.empty:
        hist = hist.sort_values("trade_date")
        hist_rows = [row_dict(r) for _, r in hist.iterrows()]
        print(f"  hist {len(hist_rows)} days, last {hist_rows[-1].get('trade_date')}")

    annual = {}
    for y in YEARS:
        p = f"{y}1231"
        inc = q_one(pro, "income", INCOME_FIELDS, ts_code, p)
        cf = q_one(pro, "cashflow", CASH_FIELDS, ts_code, p)
        bal = q_one(pro, "balancesheet", BAL_FIELDS, ts_code, p)
        rate_limit_wait()
        try:
            fi = pro.fina_indicator(ts_code=ts_code, period=p, fields=FINA_FIELDS)
            fina = pick(fi, p) if fi is not None else None
        except Exception as e:
            print("  fina fail", y, e)
            fina = None
        annual[str(y)] = {"income": inc, "cashflow": cf, "balance": bal, "fina": fina}
        if inc:
            print(f"  {y} rev={yi(inc.get('revenue'))} np={yi(inc.get('n_income_attr_p'))}")

    quarterly = {}
    for p in QUARTERS:
        inc = q_one(pro, "income", INCOME_FIELDS, ts_code, p)
        cf = q_one(pro, "cashflow", CASH_FIELDS, ts_code, p)
        bal = q_one(pro, "balancesheet", BAL_FIELDS, ts_code, p)
        rate_limit_wait()
        try:
            fi = pro.fina_indicator(ts_code=ts_code, period=p, fields=FINA_FIELDS)
            fina = pick(fi, p) if fi is not None else None
        except Exception as e:
            print("  q fina fail", p, e)
            fina = None
        quarterly[p] = {"income": inc, "cashflow": cf, "balance": bal, "fina": fina}
        if inc:
            print(f"  {p} rev={yi(inc.get('revenue'))} np={yi(inc.get('n_income_attr_p'))} ocf={yi((cf or {}).get('n_cashflow_act'))}")

    rate_limit_wait()
    div = pro.dividend(ts_code=ts_code, fields="ts_code,end_date,ann_date,div_proc,stk_div,cash_div,cash_div_tax,base_share,record_date,pay_date")
    div_rows = []
    if div is not None and not div.empty:
        div_rows = [row_dict(r) for _, r in div.iterrows()]

    payload = {
        "ts_code": ts_code,
        "name": name,
        "fetched_at": datetime.now().isoformat(timespec="seconds"),
        "basic": basic,
        "daily": daily,
        "hist_daily_basic": hist_rows,
        "annual": annual,
        "quarterly": quarterly,
        "dividend": div_rows,
    }
    path = OUT / f"{ts_code}_research_data.json"
    # 历史日频单独存，主缓存去掉以免过大；摘要仍用内存计算
    slim = dict(payload)
    slim["hist_n"] = len(hist_rows)
    slim.pop("hist_daily_basic")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(slim, f, ensure_ascii=False, indent=2, default=str)
    hist_path = OUT / f"{ts_code}_hist_daily_basic.json"
    with open(hist_path, "w", encoding="utf-8") as f:
        json.dump(hist_rows, f, ensure_ascii=False)
    print("  saved", path)
    return payload


def pctile(values, x):
    arr = [v for v in values if v is not None and v > 0]
    if not arr or x is None:
        return None
    return round(sum(1 for v in arr if v <= x) / len(arr) * 100, 1)


def summarize(payload):
    d = payload["daily"] or {}
    price = d.get("close")
    pe = d.get("pe_ttm")
    pb = d.get("pb")
    dv = d.get("dv_ttm")
    mv = d.get("total_mv")  # 万元
    shares = d.get("total_share")  # 万股
    mv_yi = round(float(mv) / 10000, 2) if mv else None
    shares_yi = round(float(shares) / 10000, 4) if shares else None

    hist = payload["hist_daily_basic"]
    pe_hist = [h.get("pe_ttm") for h in hist if h.get("pe_ttm") and h.get("pe_ttm") > 0]
    pb_hist = [h.get("pb") for h in hist if h.get("pb") and h.get("pb") > 0]
    dv_hist = [h.get("dv_ttm") for h in hist if h.get("dv_ttm") is not None]

    def series(year_key, getter):
        out = {}
        for y in YEARS:
            block = payload["annual"][str(y)]
            out[y] = getter(block)
        return out

    def g_inc(b, k):
        inc = b.get("income") or {}
        return yi(inc.get(k))

    def g_cf(b, k):
        cf = b.get("cashflow") or {}
        return yi(cf.get(k))

    def g_bal(b, k):
        bal = b.get("balance") or {}
        return yi(bal.get(k))

    def g_fina(b, k):
        fi = b.get("fina") or {}
        v = fi.get(k)
        return None if v is None else round(float(v), 4)

    rev = series("a", lambda b: g_inc(b, "revenue"))
    np_ = series("a", lambda b: g_inc(b, "n_income_attr_p"))
    op = series("a", lambda b: g_inc(b, "operate_profit"))
    fin_exp = series("a", lambda b: g_inc(b, "fin_exp"))
    credit = series("a", lambda b: g_inc(b, "credit_impa_loss"))
    impair = series("a", lambda b: g_inc(b, "assets_impair_loss"))
    ocf = series("a", lambda b: g_cf(b, "n_cashflow_act"))
    capex = series("a", lambda b: g_cf(b, "c_pay_acq_const_fiolta"))
    div_paid = series("a", lambda b: g_cf(b, "c_pay_dist_dpcp_int_exp"))
    fcf = {y: (None if ocf[y] is None or capex[y] is None else round(ocf[y] - capex[y], 2)) for y in YEARS}
    assets = series("a", lambda b: g_bal(b, "total_assets"))
    liab = series("a", lambda b: g_bal(b, "total_liab"))
    equity = series("a", lambda b: g_bal(b, "total_hldr_eqy_exc_min_int"))
    cash = series("a", lambda b: g_bal(b, "money_cap"))
    ar = series("a", lambda b: g_bal(b, "accounts_receiv"))
    nr = series("a", lambda b: g_bal(b, "notes_receiv"))
    ca = series("a", lambda b: g_bal(b, "contract_assets"))
    inv = series("a", lambda b: g_bal(b, "inventories"))
    st = series("a", lambda b: g_bal(b, "st_borr"))
    lt = series("a", lambda b: g_bal(b, "lt_borr"))
    bond = series("a", lambda b: g_bal(b, "bond_payable"))
    due1 = series("a", lambda b: g_bal(b, "non_cur_liab_due_1y"))
    cliab = series("a", lambda b: g_bal(b, "contract_liab"))
    roe = series("a", lambda b: g_fina(b, "roe"))
    roe_dt = series("a", lambda b: g_fina(b, "roe_dt"))
    roe_waa = series("a", lambda b: g_fina(b, "roe_waa"))
    gm = series("a", lambda b: g_fina(b, "grossprofit_margin"))
    nm = series("a", lambda b: g_fina(b, "netprofit_margin"))
    dta = series("a", lambda b: g_fina(b, "debt_to_assets"))
    eps = series("a", lambda b: g_fina(b, "eps"))
    bps = series("a", lambda b: g_fina(b, "bps"))
    dedt = series("a", lambda b: g_fina(b, "profit_dedt"))
    dedt_yi = {y: (None if dedt[y] is None else round(dedt[y] / 1e8, 2)) for y in YEARS}
    ib_debt = series("a", lambda b: g_fina(b, "interestdebt"))
    ib_yi = {y: (None if ib_debt[y] is None else round(ib_debt[y] / 1e8, 2)) for y in YEARS}

    def qget(period, kind, key, scale=True):
        block = payload["quarterly"].get(period) or {}
        src = block.get(kind) or {}
        v = src.get(key)
        if v is None:
            return None
        return yi(v) if scale else round(float(v), 4)

    def qblock(period):
        rev_ytd = qget(period, "income", "revenue")
        np_ytd = qget(period, "income", "n_income_attr_p")
        ocf_ytd = qget(period, "cashflow", "n_cashflow_act")
        capex_ytd = qget(period, "cashflow", "c_pay_acq_const_fiolta")
        return {
            "revenue_ytd": rev_ytd,
            "np_ytd": np_ytd,
            "ocf_ytd": ocf_ytd,
            "capex_ytd": capex_ytd,
            "fcf_ytd": None if ocf_ytd is None or capex_ytd is None else round(ocf_ytd - capex_ytd, 2),
            "roe": qget(period, "fina", "roe", scale=False),
            "eps": qget(period, "fina", "eps", scale=False),
            "bps": qget(period, "fina", "bps", scale=False),
            "gm": qget(period, "fina", "grossprofit_margin", scale=False),
            "nm": qget(period, "fina", "netprofit_margin", scale=False),
            "debt": qget(period, "fina", "debt_to_assets", scale=False),
            "dedt_yi": None if qget(period, "fina", "profit_dedt", scale=False) is None else round(qget(period, "fina", "profit_dedt", scale=False) / 1e8, 2),
            "assets": qget(period, "balance", "total_assets"),
            "ar": qget(period, "balance", "accounts_receiv"),
            "ca": qget(period, "balance", "contract_assets"),
            "cash": qget(period, "balance", "money_cap"),
            "contract_liab": qget(period, "balance", "contract_liab"),
        }

    q3 = qblock("20260930")
    q3_ly = qblock("20250930")
    h1 = qblock("20260630")
    h1_ly = qblock("20250630")
    q1 = qblock("20260331")
    q1_ly = qblock("20250331")

    def sq(a, b, key):
        return single_q(a.get(key), b.get(key))

    q3_single = {
        "revenue": sq(q3, h1, "revenue_ytd"),
        "np": sq(q3, h1, "np_ytd"),
        "ocf": sq(q3, h1, "ocf_ytd"),
    }
    q3_single_ly = {
        "revenue": sq(q3_ly, h1_ly, "revenue_ytd"),
        "np": sq(q3_ly, h1_ly, "np_ytd"),
        "ocf": sq(q3_ly, h1_ly, "ocf_ytd"),
    }

    # 最近已实施/预案现金分红（按 end_date 降序，取 cash_div>0）
    divs = []
    for r in payload["dividend"]:
        if r.get("cash_div") and float(r["cash_div"]) > 0:
            divs.append({
                "end_date": str(r.get("end_date"))[:10],
                "ann_date": str(r.get("ann_date"))[:10] if r.get("ann_date") else None,
                "proc": r.get("div_proc"),
                "cash_div": round(float(r["cash_div"]), 4),
                "pay_date": str(r.get("pay_date"))[:10] if r.get("pay_date") else None,
            })
    divs = sorted(divs, key=lambda x: x["end_date"], reverse=True)[:8]

    latest_eps = eps.get(2025)
    latest_bps = bps.get(2025)
    # 若 2026Q3 累计 EPS 存在，TTM 近似 = 2025全年EPS - 2025Q3累计EPS + 2026Q3累计EPS
    eps_25q3 = q3_ly.get("eps")
    eps_26q3 = q3.get("eps")
    eps_ttm = None
    if latest_eps and eps_25q3 is not None and eps_26q3 is not None:
        eps_ttm = round(latest_eps - eps_25q3 + eps_26q3, 4)

    fcf_2025 = fcf.get(2025)
    fcf_ps = None
    if fcf_2025 is not None and shares_yi:
        # fcf 亿元 / 股本亿股 = 元/股
        fcf_ps = round(fcf_2025 / shares_yi, 4)

    # 有息负债粗算
    def sum_opt(*vals):
        xs = [v for v in vals if v is not None]
        return round(sum(xs), 2) if xs else None

    net_debt = {}
    for y in YEARS:
        ib = ib_yi.get(y)
        if ib is None:
            ib = sum_opt(st.get(y), lt.get(y), bond.get(y), due1.get(y))
        if ib is not None and cash.get(y) is not None:
            net_debt[y] = round(ib - cash[y], 2)
        else:
            net_debt[y] = None

    # EV = 市值 + 最新有息负债净额（用 2025 或 2026Q3 现金近似，有息负债用 2025）
    ev = None
    nd = net_debt.get(2025)
    if mv_yi is not None and nd is not None:
        ev = round(mv_yi + nd, 2)
    fcf_ev = None
    if ev and fcf_2025 is not None and ev != 0:
        fcf_ev = round(fcf_2025 / ev * 100, 2)

    # 5年 FCF/EV 用当年年末市值近似：hist 中每年最后一个交易日 total_mv
    fcf_ev_hist = {}
    by_year_mv = {}
    for h in hist:
        td = str(h.get("trade_date"))
        if len(td) >= 4:
            by_year_mv[td[:4]] = h.get("total_mv")  # 升序覆盖，得到年末附近
    # hist 是升序，最后一次出现的同年份就是该年最后交易日。上面循环正确。
    for y in YEARS:
        mv_y = by_year_mv.get(str(y))
        mv_y_yi = round(float(mv_y) / 10000, 2) if mv_y else None
        nd_y = net_debt.get(y)
        if mv_y_yi is not None and nd_y is not None and fcf.get(y) is not None:
            ev_y = mv_y_yi + nd_y
            fcf_ev_hist[y] = {
                "mv": mv_y_yi,
                "net_debt": nd_y,
                "ev": round(ev_y, 2),
                "fcf": fcf[y],
                "fcf_ev_pct": round(fcf[y] / ev_y * 100, 2) if ev_y else None,
            }

    np_cagr = None
    if np_.get(2020) and np_.get(2025) and np_[2020] > 0 and np_[2025] > 0:
        np_cagr = round((np_[2025] / np_[2020]) ** (1 / 5) - 1, 4)
    elif np_.get(2020) and np_.get(2025) and np_[2020] > 0 and np_[2025] <= 0:
        np_cagr = None

    return {
        "name": payload["name"],
        "ts_code": payload["ts_code"],
        "trade_date": d.get("trade_date"),
        "price": price,
        "pe_ttm": pe,
        "pe_static": d.get("pe"),
        "pb": pb,
        "ps_ttm": d.get("ps_ttm"),
        "dv_ttm": dv,
        "mv_yi": mv_yi,
        "shares_wan": shares,
        "shares_yi": shares_yi,
        "pe_pct": pctile(pe_hist, pe),
        "pb_pct": pctile(pb_hist, pb),
        "dv_pct": pctile([v for v in dv_hist if v and v > 0], dv),
        "pe_min": round(min(pe_hist), 2) if pe_hist else None,
        "pe_max": round(max(pe_hist), 2) if pe_hist else None,
        "pe_avg": round(sum(pe_hist) / len(pe_hist), 2) if pe_hist else None,
        "pb_min": round(min(pb_hist), 3) if pb_hist else None,
        "pb_max": round(max(pb_hist), 3) if pb_hist else None,
        "pb_avg": round(sum(pb_hist) / len(pb_hist), 3) if pb_hist else None,
        "dv_avg": round(sum(v for v in dv_hist if v is not None) / max(1, len([v for v in dv_hist if v is not None])), 2),
        "hist_n": len(hist),
        "revenue": rev,
        "np": np_,
        "op": op,
        "fin_exp": fin_exp,
        "credit": credit,
        "impair": impair,
        "ocf": ocf,
        "capex": capex,
        "fcf": fcf,
        "div_paid_cf": div_paid,
        "assets": assets,
        "liab": liab,
        "equity_parent": equity,
        "cash": cash,
        "ar": ar,
        "notes": nr,
        "contract_assets": ca,
        "inventory": inv,
        "ib_debt": ib_yi,
        "net_debt": net_debt,
        "contract_liab": cliab,
        "roe": roe,
        "roe_dt": roe_dt,
        "roe_waa": roe_waa,
        "gm": gm,
        "nm": nm,
        "debt_to_assets": dta,
        "eps": eps,
        "bps": bps,
        "dedt": dedt_yi,
        "np_cagr_5y": np_cagr,
        "q3_2026_ytd": q3,
        "q3_2025_ytd": q3_ly,
        "h1_2026": h1,
        "q1_2026": q1,
        "q1_2025": q1_ly,
        "q3_single_2026": q3_single,
        "q3_single_2025": q3_single_ly,
        "yoy_9m_rev": pct(q3.get("revenue_ytd"), q3_ly.get("revenue_ytd")),
        "yoy_9m_np": pct(q3.get("np_ytd"), q3_ly.get("np_ytd")),
        "yoy_9m_ocf": pct(q3.get("ocf_ytd"), q3_ly.get("ocf_ytd")),
        "yoy_q3_rev": pct(q3_single["revenue"], q3_single_ly["revenue"]),
        "yoy_q3_np": pct(q3_single["np"], q3_single_ly["np"]),
        "yoy_q3_ocf": pct(q3_single["ocf"], q3_single_ly["ocf"]),
        "yoy_q1_rev": pct(q1.get("revenue_ytd"), q1_ly.get("revenue_ytd")),
        "yoy_q1_np": pct(q1.get("np_ytd"), q1_ly.get("np_ytd")),
        "eps_2025": latest_eps,
        "bps_2025": latest_bps,
        "eps_ttm_approx": eps_ttm,
        "fcf_ps_2025": fcf_ps,
        "ev_yi": ev,
        "fcf_ev_2025_pct": fcf_ev,
        "fcf_ev_hist": {str(k): v for k, v in fcf_ev_hist.items()},
        "dividends": divs,
        "fcf_sum_6y": round(sum(v for v in fcf.values() if v is not None), 2),
        "np_sum_6y": round(sum(v for v in np_.values() if v is not None), 2),
        "ocf_sum_6y": round(sum(v for v in ocf.values() if v is not None), 2),
    }


def main():
    pro = init_pro()
    OUT.mkdir(parents=True, exist_ok=True)
    summaries = []
    for code, name in CODES:
        payload = fetch_one(pro, code, name)
        s = summarize(payload)
        summaries.append(s)
        print(json.dumps({
            "name": s["name"], "price": s["price"], "pe": s["pe_ttm"], "pb": s["pb"],
            "dv": s["dv_ttm"], "mv": s["mv_yi"],
            "np25": s["np"].get(2025), "fcf25": s["fcf"].get(2025),
            "9m_np_yoy": s["yoy_9m_np"], "q3_np": s["q3_single_2026"],
        }, ensure_ascii=False))

    out = OUT / "construction_soe_202612_summary.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(summaries, f, ensure_ascii=False, indent=2)
    print("\nSUMMARY", out)


if __name__ == "__main__":
    main()
