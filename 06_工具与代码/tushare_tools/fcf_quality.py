#!/usr/bin/env python3
"""自由现金流质量分析模块（可复用模板 V2.0）

输入一只股票（当前支持港股，A股预留报错路径），自动拉取三大报表，
计算"自由现金流质量"核心指标，并可对标中证800现金流(932368)全样本分位与入选阈值。
输出标准化 JSON（缓存）+ Markdown 片段（可直接贴入个股调研报告）。

V2.0 相对 V1.0 的关键变更（见 plan/FCF质量模板修复方案）：
  1. EV 主口径改为「市值 + 有息负债 + 少数股东权益 − 现金类」（V1），
     保留「市值 + 总负债 − 现金类」（V0 保守口径）作对照；避免对预收款/加盟模式双重惩罚。
  2. 932368 对标改用全样本（338只/期）同期分位 + top50 阈值缺口(pp)，
     废弃「跨期混合篮子50只分位」（选择性偏差，P2 之类几乎零信息量）。
  3. `market=a` 明确报错而非静默走港股接口。
  4. 净利为负/分母为零时比率返回 None，避免「负FCF/负净利=正」式误判。
  5. benchmark 回退循环加边界保护，修复负索引回绕。
  6. grades 改 dict，消除 to_markdown 对位置索引的脆弱依赖。

用法：
    # 港股：分析古茗（需给总股本亿股 + 股价，或 --price/--shares 自动从行情取）
    python3 fcf_quality.py hk 01364 古茗 --shares 23.668
    python3 fcf_quality.py hk 02097 蜜雪 --shares 3.7929

    # 对标 932368（全样本分位 + 入选阈值缺口）
    python3 fcf_quality.py hk 02097 蜜雪 --shares 3.7929 --basket

    # 仅输出 Markdown 片段到文件
    python3 fcf_quality.py hk 01364 古茗 --shares 23.668 --basket --md-out /tmp/fcf_guming.md

依赖：akshare, pandas（港股）；对标排名依赖 ~/Work/weekly_harness 复现篮子与全样本。
"""
import sys
import json
import argparse
from pathlib import Path

import akshare as ak
import pandas as pd

ROOT = Path(__file__).resolve().parent
CACHE_DIR = ROOT / "cache"
CACHE_DIR.mkdir(exist_ok=True)

DEFAULT_FX = 0.8656
HARNESS_BASKET = Path.home() / "Work/weekly_harness/output/zz800_fcf_fixed_lenient/all_baskets_2015_2026.json"
HARNESS_FULL_UNIVERSE = Path.home() / "Work/weekly_harness/output/zz800_fcf_full_universe/rankings_2015_2026.json"

# ---- 港股三大表字段映射 ----
CF_KEY_ITEMS = {
    "003999": "经营业务现金净额_OCF",
    "005005": "购建固定资产_CAPEX_PP",
    "005007": "购建无形资产及其他资产_CAPEX_INT",
    "007004": "已付股息_融资",   # T3.2: 股东回报
    "007006": "发行股份",        # T3.2: 增发检测
}
BS_KEY_ITEMS = {
    "004002010": "现金及等价物",
    "004002011": "短期存款",
    "004002013": "短期金融资产_公允价值",
    "004002009": "受限制存款及现金",   # 仅披露，不计入现金扣减
    "004001030": "中长期存款",         # 备选口径，主口径不计入
    "004001022": "非流动公允价值金融资产",  # T3.2: 仅披露，不计入现金（权益/债券投资）
    "004002008": "短期投资",           # T4.3: 仅披露（短期理财/投资，不计入主现金）
    "004025999": "总负债",
    "004036999": "总权益",
    "004027999": "少数股东权益",
    "004009999": "总资产",
    "004011010": "短期贷款",
    "004020001": "长期贷款",
    "004011006": "融资租赁负债_流动",
    "004020005": "融资租赁负债_非流动",
}
IC_KEY = {
    "004001001": "营业额",
    "004010999": "经营溢利",
    "004012999": "净利润",
    "004025002": "归母净利润",
}


def _extract(df, key_map):
    df = df.copy()
    df["item_id"] = df["STD_ITEM_CODE"].astype(str).str.strip().str.lstrip("'").str.zfill(6)
    f = df[df["item_id"].isin(key_map)].copy()
    f["item_name"] = f["item_id"].map(key_map)
    f["report_date"] = pd.to_datetime(f["REPORT_DATE"]).dt.strftime("%Y-%m-%d")
    f["value"] = pd.to_numeric(f["AMOUNT"], errors="coerce")
    return f.pivot_table(index="report_date", columns="item_name", values="value", aggfunc="first").sort_index()


def fetch_hk(stock):
    cf = (_extract(ak.stock_financial_hk_report_em(stock=stock, symbol="现金流量表", indicator="年度"), CF_KEY_ITEMS) / 1e8)
    bs = (_extract(ak.stock_financial_hk_report_em(stock=stock, symbol="资产负债表", indicator="年度"), BS_KEY_ITEMS) / 1e8)
    ic = (_extract(ak.stock_financial_hk_report_em(stock=stock, symbol="利润表", indicator="年度"), IC_KEY) / 1e8)
    # CAPEX 合并：单缺按 0，双缺会在 analyze 中 g() 返回 None 标记不可算
    cf["CAPEX_合计"] = pd.Series(0.0, index=cf.index)
    if "购建固定资产_CAPEX_PP" in cf:
        cf["CAPEX_合计"] = cf["CAPEX_合计"] + cf["购建固定资产_CAPEX_PP"].fillna(0)
    if "购建无形资产及其他资产_CAPEX_INT" in cf:
        cf["CAPEX_合计"] = cf["CAPEX_合计"] + cf["购建无形资产及其他资产_CAPEX_INT"].fillna(0)
    return cf, bs, ic


def fetch_price_hk(stock):
    df = ak.stock_hk_daily(symbol=stock, adjust="")
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date")
    last = df.iloc[-1]
    return float(last["close"]), last["date"].date()


def fetch_shares_hk(stock, retry=2):
    """用 AkShare 实时行情反推港股总股本（亿股）。退路：年报 BS 股本字段。
    返回 (shares_yi, source, price_hkd)
    """
    for attempt in range(retry + 1):
        try:
            df = ak.stock_hk_spot_em()
            row = df[df["代码"] == stock]
            if len(row):
                r = row.iloc[0]
                price = float(r["最新价"])
                mktcap = float(r["总市值"])  # 总市值，单位万元
                shares = mktcap / 10000 / price  # 万元→亿股
                return round(shares, 2), "auto_spot", price
        except Exception as e:
            if attempt < retry:
                continue
    raise SystemExit(f"自动获取 {stock} 股本失败（spot 接口不可用），请手动 --shares 指定")


def _safe_div(num, den):
    """零/None 保护，允许负值（亏损率、负 PQ 有意义）。"""
    if num is None or den is None or den == 0:
        return None
    return num / den


def _pos_den_ratio(num, den):
    """分母≤0 返回 None。用于 FCF/净利、ROE 等：避免负÷负=正的误导。"""
    if num is None or den is None or den <= 0:
        return None
    return num / den


def _pct(x, ndigits=2):
    return round(x * 100, ndigits) if x is not None else None


def analyze(stock, name, shares_yi, price=None, fx=DEFAULT_FX, years_ocf=5, report_date=None, rf=None):
    """返回分析字典（V2.0 双 EV 口径 + 多年 FCF + 平均权益 ROE + 增长/股东回报/利率锚）。

    report_date: 指定报告期（YYYY-MM-DD），取 dates 中 <= 该日期的最大值；None 则取最新期。
    rf: 10Y 国债收益率（%），用于计算 FCF 风险溢价；None 则不计算。
    """
    cf, bs, ic = fetch_hk(stock)
    if price is None:
        price, _ = fetch_price_hk(stock)
    mcap_hkd = price * shares_yi
    mcap_cny = mcap_hkd * fx

    dates = sorted(ic.index)
    if report_date:
        # 取 <= report_date 的最大期
        candidates = [d for d in dates if d <= report_date]
        if not candidates:
            raise SystemExit(f"报告期 {report_date} 早于最早可用期 {dates[0]}")
        last = candidates[-1]
    else:
        last = dates[-1]

    def g(table, field, date):
        if field not in table or date not in table.index:
            return None
        v = float(table[field][date])
        return None if pd.isna(v) else v   # NaN-safe：科目存在但无余额时返回 None

    rev = g(ic, "营业额", last)
    np_ = g(ic, "归母净利润", last)
    ocf = g(cf, "经营业务现金净额_OCF", last)
    # T4.2: CAPEX 用 g() NaN-safe 取值；两个都无有效值则 FCF 不可算
    capex_pp = g(cf, "购建固定资产_CAPEX_PP", last)
    capex_int = g(cf, "购建无形资产及其他资产_CAPEX_INT", last)
    if capex_pp is None and capex_int is None:
        capex = None
        fcf = None
        capex_warning = "数据源缺 CAPEX 字段，FCF 不可算"
    else:
        capex = (capex_pp or 0) + (capex_int or 0)
        fcf = ocf - capex if ocf is not None else None
        capex_warning = None
    op = g(ic, "经营溢利", last)
    ta = g(bs, "总资产", last)
    eq = g(bs, "总权益", last)
    tl = g(bs, "总负债", last)
    cash = (g(bs, "现金及等价物", last) or 0) + (g(bs, "短期存款", last) or 0) + (g(bs, "短期金融资产_公允价值", last) or 0)
    # 有息负债 = 短期贷款 + 长期贷款 + 融资租赁(流动+非流动)
    ibd = sum((g(bs, k, last) or 0) for k in
              ["短期贷款", "长期贷款", "融资租赁负债_流动", "融资租赁负债_非流动"])
    mi = g(bs, "少数股东权益", last)
    mi = 0.0 if (mi is None or pd.isna(mi)) else mi
    restricted = g(bs, "受限制存款及现金", last)
    restricted = 0.0 if (restricted is None or pd.isna(restricted)) else restricted   # 仅披露
    lt_dep = g(bs, "中长期存款", last)
    lt_dep = 0.0 if (lt_dep is None or pd.isna(lt_dep)) else lt_dep                   # 备选口径
    # T3.2: 非流动公允价值金融资产（仅披露，不计入现金）
    noncur_fa = g(bs, "非流动公允价值金融资产", last)
    noncur_fa = 0.0 if (noncur_fa is None or pd.isna(noncur_fa)) else noncur_fa

    # T4.3: 短期投资（仅披露，不计入现金）
    short_inv = g(bs, "短期投资", last)
    short_inv = 0.0 if (short_inv is None or pd.isna(short_inv)) else short_inv

    # EV 双口径
    ev_main = mcap_cny + ibd + mi - cash                # 主：有息 + MI
    ev_conserv = mcap_cny + tl - cash                  # 保守：总负债（V1.0 行为）

    # T3.4: 经营性 EV 与经营性 ROE（仅当净现金/市值 ≥ 20% 时输出）
    # 经营性 EV = 市值 − 净现金（不剔非流动公允FA，因其含战略/生态投资属经营性）
    net_cash = cash - ibd                               # 净现金 = 现金类 − 有息负债
    net_cash_to_mcap = _safe_div(net_cash, mcap_cny)
    operating_ev = None
    operating_fcf_yield = None
    operating_roe = None
    if net_cash_to_mcap is not None and net_cash_to_mcap >= 0.20:
        operating_ev = mcap_cny - net_cash
        if operating_ev and operating_ev > 0:
            operating_fcf_yield = _pct(_pos_den_ratio(fcf, operating_ev))
        # 经营性 ROE = 净利 / (权益 − 净现金)，避免冗余现金稀释（金融资产属投资性，不剔）
        operating_eq = (eq or 0) - net_cash
        if operating_eq and operating_eq > 0 and np_ is not None:
            operating_roe = round(_pos_den_ratio(np_, operating_eq) * 100, 1)

    # T2.4: 平均权益 ROE（高分红公司期末权益被压薄致 ROE 虚高）
    prev_eq = g(bs, "总权益", dates[-2]) if len(dates) >= 2 else None
    avg_eq = ((eq or 0) + (prev_eq or 0)) / 2 if (eq is not None and prev_eq is not None) else eq

    # T2.3: 多年 FCF 视角（单年易被一次性 CAPEX/营运资本扭曲）
    fcf_dates = sorted(cf.index)
    fcf_series = [g(cf, "FCF", d) for d in fcf_dates[-5:]]
    fcf_valid = [x for x in fcf_series if x is not None]
    fcf_3y_avg = (sum(fcf_valid[-3:]) / len(fcf_valid[-3:])) if fcf_valid else None
    fcf_5y_avg = (sum(fcf_valid[-5:]) / len(fcf_valid[-5:])) if fcf_valid else None
    fcf_5y_min = min(fcf_valid[-5:]) if fcf_valid else None

    # T3.1: FCF CAGR 3y（需 4 年数据且首末均为正）
    if len(fcf_valid) >= 4 and fcf_valid[-4] > 0 and fcf_valid[-1] > 0:
        fcf_cagr_3y = (fcf_valid[-1] / fcf_valid[-4]) ** (1/3) - 1
    else:
        fcf_cagr_3y = None

    # T3.2: 股东回报（分红/FCF 覆盖度 + 增发检测）
    div_paid = g(cf, "已付股息_融资", last)
    share_issue = g(cf, "发行股份", last)
    payout_from_fcf = _pos_den_ratio(div_paid, fcf)   # 分红/FCF：>100% 说明分红超过自由现金流

    res = {
        "template_version": "V2.0",
        "stock": f"{stock}.HK", "name": name, "currency": "CNY亿",
        "as_of": str(pd.Timestamp.now().date()),
        "price_hkd": round(price, 2), "shares_yi": shares_yi, "fx": fx,
        "report_date": last,
        "mcap_hkd_yi": round(mcap_hkd, 1), "mcap_cny_yi": round(mcap_cny, 1),
        "revenue_yi": round(rev, 1) if rev is not None else None,
        "net_profit_yi": round(np_, 1) if np_ is not None else None,
        "ocf_yi": round(ocf, 1) if ocf is not None else None,
        "capex_yi": round(capex, 1) if capex is not None else None,
        "fcf_yi": round(fcf, 1) if fcf is not None else None,
        "total_assets_yi": round(ta, 1) if ta is not None else None,
        "total_equity_yi": round(eq, 1) if eq is not None else None,
        "total_liab_yi": round(tl, 1) if tl is not None else None,
        "cash_yi": round(cash, 1),
        "intbearing_debt_yi": round(ibd, 1),
        "minority_interest_yi": round(mi, 2),
        "restricted_cash_yi": round(restricted, 1),       # 披露：未扣减
        "lt_deposit_yi": round(lt_dep, 1),                # 备选：未计入主现金
        "noncur_fa_yi": round(noncur_fa, 1),              # T3.2: 非流动公允FA（仅披露）
        "short_inv_yi": round(short_inv, 1),               # T4.3: 短期投资（仅披露）
        "capex_warning": capex_warning,                    # T4.2: CAPEX 双缺告警
        "net_cash_yi": round(net_cash, 1),
        "net_cash_to_mcap_pct": round(net_cash_to_mcap * 100, 1) if net_cash_to_mcap is not None else None,
        # T3.4: 经营性口径（仅净现金/市值≥20%时计算）
        "operating_ev_yi": round(operating_ev, 1) if operating_ev is not None else None,
        "operating_fcf_yield_pct": operating_fcf_yield,
        "operating_roe_pct": operating_roe,
        "ev_main_cny_yi": round(ev_main, 1) if ev_main is not None else None,
        "ev_conserv_cny_yi": round(ev_conserv, 1) if ev_conserv is not None else None,
        "fcf_yield_main_pct": _pct(_pos_den_ratio(fcf, ev_main)),
        "fcf_yield_conserv_pct": _pct(_pos_den_ratio(fcf, ev_conserv)),
        "fcf_to_netprofit_pct": round(_pos_den_ratio(fcf, np_) * 100, 1) if _pos_den_ratio(fcf, np_) is not None else None,
        "ocf_to_netprofit_pct": round(_pos_den_ratio(ocf, np_) * 100, 1) if _pos_den_ratio(ocf, np_) is not None else None,
        "net_margin_pct": round(_safe_div(np_, rev) * 100, 1) if _safe_div(np_, rev) is not None else None,
        "roe_pct": round(_pos_den_ratio(np_, eq) * 100, 1) if _pos_den_ratio(np_, eq) is not None else None,
        "quality_pq_pct": round(_safe_div((ocf or 0) - (op or 0), ta) * 100, 2) if (ta and ta > 0) else None,
        # T2.4: ROE 平均权益（高分红公司期末权益被压薄致 ROE 虚高）
        "roe_avg_pct": round(_pos_den_ratio(np_, avg_eq) * 100, 1) if (_pos_den_ratio(np_, avg_eq) is not None) else None,
        # T2.3: 多年 FCF 视角（单年易被一次性 CAPEX/营运资本扭曲）
        "fcf_3y_avg_yi": round(fcf_3y_avg, 1) if fcf_3y_avg is not None else None,
        "fcf_5y_avg_yi": round(fcf_5y_avg, 1) if fcf_5y_avg is not None else None,
        "fcf_5y_min_yi": round(fcf_5y_min, 1) if fcf_5y_min is not None else None,
        "fcf_yield_3yavg_pct": _pct(_pos_den_ratio(fcf_3y_avg, ev_main)),
        "fcf_series_yi": {d: round(x, 1) for d, x in zip(fcf_dates[-5:], fcf_series) if x is not None},
        # T3.1: 增长维度
        "fcf_cagr_3y_pct": round(fcf_cagr_3y * 100, 1) if fcf_cagr_3y is not None else None,
        # T3.2: 股东回报
        "div_paid_yi": round(div_paid, 1) if div_paid is not None else None,
        "payout_from_fcf_pct": round(payout_from_fcf * 100, 1) if payout_from_fcf is not None else None,
        "share_issue_yi": round(share_issue, 1) if share_issue is not None else None,
        "share_dilution_flag": (share_issue is not None and share_issue > 0),
        # T3.3: 利率锚（FCF 风险溢价 = FCF Yield − 10Y 国债）
        "rf_pct": rf,
        "fcf_risk_premium_pct": round(_pos_den_ratio(fcf, ev_main) * 100 - rf, 2) if (rf is not None and _pos_den_ratio(fcf, ev_main) is not None) else None,
        # T3.3: 净现金畸变警告（FCF Yield≥20% 且 净现金/市值≥30%）
        "net_cash_distortion_flag": (
            _pos_den_ratio(fcf, ev_main) is not None
            and _pos_den_ratio(fcf, ev_main) >= 0.20
            and net_cash_to_mcap is not None
            and net_cash_to_mcap >= 0.30
        ),
    }
    # 连续 N 年 OCF>0
    ocf_series = [g(cf, "经营业务现金净额_OCF", d) for d in dates[-years_ocf:]]
    res[f"ocf_positive_{years_ocf}y"] = all(x is not None and x > 0 for x in ocf_series)
    res["ocf_series_yi"] = {d: round(x, 1) for d, x in zip(dates[-years_ocf:], ocf_series) if x is not None}
    return res


def _latest_nonempty(d):
    """返回最新非空期；全空返回 None。"""
    for k in sorted(d.keys(), reverse=True):
        if d[k]:
            return k
    return None


def benchmark_932368(fcf_yield_pct):
    """对标中证800现金流(932368)：
      - 同期全样本分位（rankings_2015_2026.json, 338只/期）
      - 入选判定（篮子 top50 最低阈值 + 缺口 pp）
    废弃跨期混合分位（不可比）。
    """
    out = {"available": False, "reason": "数据文件不存在"}
    if fcf_yield_pct is None:
        return {"available": False, "reason": "FCF Yield 为 None（负 FCF 或 EV 异常），无法对标"}
    # 1) 全样本同期分位
    if HARNESS_FULL_UNIVERSE.exists():
        full = json.loads(HARNESS_FULL_UNIVERSE.read_text())
        period = _latest_nonempty(full)
        if period:
            cur = [it["fcf_yield"] for it in full[period]
                   if isinstance(it.get("fcf_yield"), (int, float))]
            if cur:
                cur_sorted = sorted(cur, reverse=True)
                my = fcf_yield_pct / 100.0
                rank = sum(1 for y in cur if y > my) + 1
                out = {
                    "available": True,
                    "full_universe_version": "zz800_fcf_full_universe",
                    "period": period,
                    "sample_n": len(cur),
                    "percentile": round(sum(1 for y in cur if y < my) / len(cur) * 100, 0),
                    "rank": rank,
                    "median_pct": round(cur_sorted[len(cur_sorted) // 2] * 100, 2),
                    "max_pct": round(cur_sorted[0] * 100, 2),
                    "min_pct": round(cur_sorted[-1] * 100, 2),
                }
    # 2) 入选判定（篮子阈值）
    if HARNESS_BASKET.exists():
        baskets = json.loads(HARNESS_BASKET.read_text())
        bperiod = _latest_nonempty(baskets)
        if bperiod:
            bcur = [it["fcf_yield"] for it in baskets[bperiod]
                    if isinstance(it.get("fcf_yield"), (int, float))]
            if bcur:
                threshold = min(bcur)   # top50 最低 = 入选阈值
                my = fcf_yield_pct / 100.0
                out["basket_period"] = bperiod
                out["basket_n"] = len(bcur)
                out["basket_threshold_pct"] = round(threshold * 100, 2)
                out["basket_gap_pp"] = round((my - threshold) * 100, 2)   # 正=超阈值, 负=不足
                out["basket_eligible"] = my >= threshold
    return out


def grade(res, bench):
    """给出 FCF 质量等级判定（dict 结构，消除位置索引依赖）。"""
    grades = {}
    fy = res["fcf_yield_main_pct"]
    grades["fcf_yield"] = {
        "label": "FCF Yield(FCF/EV 主口径)",
        "value": fy,
        "grade": ("优秀≥10%" if fy and fy >= 10 else
                  "合格6-10%" if fy and fy >= 6 else
                  "偏弱<6%" if fy else "不适用(EV≤0)"),
    }
    ftp = res["fcf_to_netprofit_pct"]
    grades["fcf_to_np"] = {
        "label": "FCF/净利(现金含量)",
        "value": ftp,
        "grade": ("优秀≥90%" if ftp and ftp >= 90 else
                  "良好70-90%" if ftp and ftp >= 70 else
                  "偏弱<70%" if ftp else "不适用(净利≤0)"),
    }
    pq = res.get("quality_pq_pct")
    grades["pq"] = {
        "label": "盈利质量 PQ",
        "value": pq,
        "grade": ("优>0" if pq is not None and pq > 0 else
                  "接近0(良)" if pq is not None and pq > -3 else
                  "负(需解释模式)" if pq is not None else "不适用"),
    }
    if bench.get("available"):
        eligible = bench.get("basket_eligible")
        gap = bench.get("basket_gap_pp")
        if eligible is None:
            grade_str = "无阈值数据"
        elif eligible:
            grade_str = f"可入选(超阈值{gap:+.2f}pp)"
        else:
            grade_str = f"难入选(差{-gap:.2f}pp)"
        grades["basket"] = {
            "label": "932368入选判定",
            "value": f"P{bench['percentile']:.0f}",
            "grade": grade_str,
        }
    return grades


def to_markdown(res, bench, grades):
    L = []
    L.append(f"### 自由现金流质量分析（{res['name']} {res['stock']}，{res['report_date']}）")
    L.append("")
    L.append("> 口径：FCF = 经营现金流净额 − 资本开支；"
             "EV(主) = 市值 + 有息负债 + 少数股东权益 − 现金类；"
             "EV(保守) = 市值 + 总负债 − 现金类；"
             "FCF Yield = FCF/EV(主)；单位 CNY 亿")
    L.append("")
    L.append("| 指标 | 数值 | 判定 |")
    L.append("|:---|:---|:---|")
    L.append(f"| 市值(CNY) | {res['mcap_cny_yi']} 亿 | — |")
    L.append(f"| EV(主口径) | {res['ev_main_cny_yi']} 亿 | — |")
    L.append(f"| EV(保守口径) | {res['ev_conserv_cny_yi']} 亿 | 对照 |")
    L.append(f"| 有息负债 | {res['intbearing_debt_yi']} 亿 | — |")
    L.append(f"| 少数股东权益 | {res['minority_interest_yi']} 亿 | — |")
    L.append(f"| 受限现金(披露) | {res['restricted_cash_yi']} 亿 | 未扣减 |")
    if res.get("noncur_fa_yi") and res["noncur_fa_yi"] > 0:
        L.append(f"| 非流动公允FA(披露) | {res['noncur_fa_yi']} 亿 | 未扣减（权益/债券投资）|")
    if res.get("net_cash_yi") is not None:
        L.append(f"| 净现金 | {res['net_cash_yi']} 亿 | 现金类−有息负债 |")
    if res.get("net_cash_to_mcap_pct") is not None:
        nc_grade = "高净现金≥30%" if res["net_cash_to_mcap_pct"] >= 30 else "中净现金20-30%" if res["net_cash_to_mcap_pct"] >= 20 else "低<20%"
        L.append(f"| 净现金/市值 | {res['net_cash_to_mcap_pct']}% | {nc_grade} |")
    L.append(f"| FCF | {res['fcf_yi']} 亿 | — |")
    L.append(f"| **FCF Yield (主)** | **{res['fcf_yield_main_pct']}%** | {grades['fcf_yield']['grade']} |")
    L.append(f"| FCF Yield (保守) | {res['fcf_yield_conserv_pct']}% | 对照 |")
    L.append(f"| FCF/净利 | {res['fcf_to_netprofit_pct']}% | {grades['fcf_to_np']['grade']} |")
    L.append(f"| OCF/净利 | {res['ocf_to_netprofit_pct']}% | — |")
    L.append(f"| 净利率 | {res['net_margin_pct']}% | — |")
    L.append(f"| ROE(期末权益) | {res['roe_pct']}% | 对照 |")
    L.append(f"| ROE(平均权益) | {res['roe_avg_pct']}% | 主口径（高分红公司更准） |")
    # T3.4: 经营性口径（仅净现金/市值≥20%时输出）
    if res.get("operating_ev_yi") is not None:
        L.append(f"| **经营性EV** | **{res['operating_ev_yi']} 亿** | 市值−净现金（不剔公允FA）|")
    if res.get("operating_fcf_yield_pct") is not None:
        L.append(f"| **经营性FCF Yield** | **{res['operating_fcf_yield_pct']}%** | 剔除冗余现金后的真实回报 |")
    if res.get("operating_roe_pct") is not None:
        L.append(f"| 经营性ROE | {res['operating_roe_pct']}% | 权益剔除冗余现金 |")
    if res.get("quality_pq_pct") is not None:
        L.append(f"| 盈利质量 PQ | {res['quality_pq_pct']}% | {grades['pq']['grade']} |")
    L.append(f"| 连续5年OCF>0 | {'✅' if res['ocf_positive_5y'] else '❌'} | 硬门槛 |")
    # T2.3: 多年 FCF 视角
    if res.get("fcf_3y_avg_yi") is not None:
        L.append(f"| FCF 3年均值 | {res['fcf_3y_avg_yi']} 亿 | 平滑一次性扰动 |")
    if res.get("fcf_5y_avg_yi") is not None:
        L.append(f"| FCF 5年均值 | {res['fcf_5y_avg_yi']} 亿 | — |")
    if res.get("fcf_5y_min_yi") is not None:
        L.append(f"| FCF 5年最差 | {res['fcf_5y_min_yi']} 亿 | 压力测试 |")
    if res.get("fcf_yield_3yavg_pct") is not None:
        L.append(f"| FCF Yield(3年均FCF/EV主) | {res['fcf_yield_3yavg_pct']}% | 平滑视角 |")
    # T3.1: 增长维度
    if res.get("fcf_cagr_3y_pct") is not None:
        growth_grade = "高增≥20%" if res["fcf_cagr_3y_pct"] >= 20 else "中增10-20%" if res["fcf_cagr_3y_pct"] >= 10 else "低增<10%" if res["fcf_cagr_3y_pct"] >= 0 else "负增<0"
        L.append(f"| FCF CAGR(3年) | {res['fcf_cagr_3y_pct']}% | {growth_grade} |")
    # T3.2: 股东回报
    if res.get("div_paid_yi") is not None:
        L.append(f"| 已付股息 | {res['div_paid_yi']} 亿 | — |")
    if res.get("payout_from_fcf_pct") is not None:
        payout_grade = "分红>FCF⚠️" if res["payout_from_fcf_pct"] > 100 else "高分红50-100%" if res["payout_from_fcf_pct"] >= 50 else "低分红<50%" if res["payout_from_fcf_pct"] >= 0 else "—"
        L.append(f"| 分红/FCF | {res['payout_from_fcf_pct']}% | {payout_grade} |")
    if res.get("share_dilution_flag"):
        L.append(f"| 增发检测 | {res.get('share_issue_yi')} 亿 | ⚠️有增发（股本稀释）|")
    # T3.3: 利率锚
    if res.get("fcf_risk_premium_pct") is not None:
        rp_grade = "厚溢价≥6pp" if res["fcf_risk_premium_pct"] >= 6 else "合理3-6pp" if res["fcf_risk_premium_pct"] >= 3 else "薄<3pp"
        L.append(f"| FCF风险溢价(−10Y国债{res['rf_pct']}%) | {res['fcf_risk_premium_pct']}pp | {rp_grade} |")
    if bench.get("available"):
        L.append(f"| 932368全样本分位 | P{bench['percentile']:.0f}（{bench['sample_n']}只，中位{bench['median_pct']}%）| 排名{bench['rank']}/{bench['sample_n']} |")
        if bench.get("basket_threshold_pct") is not None:
            eligible = "✅可入选" if bench["basket_eligible"] else "❌难入选"
            gap = bench["basket_gap_pp"]
            gap_str = f"超阈值{gap:+.2f}pp" if gap >= 0 else f"差{-gap:.2f}pp"
            L.append(f"| 932368入选判定 | 阈值{bench['basket_threshold_pct']}% | {eligible}（{gap_str}）|")
    L.append("")
    # T4.4: EV 为负时给提示
    if res.get("ev_main_cny_yi") is not None and res["ev_main_cny_yi"] < 0:
        L.append("> ⚠️ **EV 主口径为负**：净现金 > 市值 + 有息负债 + 少数股东权益，FCF 框架失效，须改用 **P/FCF** 或 **分部估值**。")
    # T4.5: FCF/净利 > 120% 警告
    if res.get("fcf_to_netprofit_pct") is not None and res["fcf_to_netprofit_pct"] > 120:
        L.append("> ⚠️ **FCF 远超净利**（>120%）：须查是否为净利基数低/营运资本释放/折旧摊销大，非可持续。")
    # T3.3: 净现金畸变警告
    if res.get("net_cash_distortion_flag"):
        L.append("> ⚠️ **净现金畸变警告**：FCF Yield ≥ 20% 且 净现金/市值 ≥ 30%，分位 P90+ 是「净现金压低 EV」产物而非「便宜」信号。"
                 "须改用 P/FCF 或 经营性 EV/EBIT 交叉验证；高 Yield 主要来自净现金而非低估值。")
        L.append("")
    L.append("**结论**：" + _conclusion(res, bench, grades))
    return "\n".join(L)


def _conclusion(res, bench, grades):
    fy = res["fcf_yield_main_pct"]
    ftp = res["fcf_to_netprofit_pct"]
    parts = []
    if fy is not None and fy >= 8 and ftp is not None and ftp >= 70 and res["ocf_positive_5y"]:
        parts.append("自由现金流质量**优秀**：FCF Yield(主口径)达标、现金转化高、连续5年OCF为正")
    elif fy is not None and fy >= 6 and ftp is not None and ftp >= 70:
        parts.append("自由现金流质量**良好**：达标边际，现金含量尚可")
    else:
        parts.append("自由现金流质量**偏弱**：或 FCF Yield 不足、或现金转化低")
    if bench.get("available"):
        eligible = bench.get("basket_eligible")
        gap = bench.get("basket_gap_pp")
        if eligible:
            parts.append(f"对标932368(中证800现金流)可入选（全样本P{bench['percentile']:.0f}，超阈值{gap:+.2f}pp）")
        elif gap is not None:
            parts.append(f"对标932368难入选（全样本P{bench['percentile']:.0f}，差{-gap:.2f}pp）")
    return "；".join(parts) + "。"


def main():
    ap = argparse.ArgumentParser(description="自由现金流质量分析（可复用模板 V2.0）")
    ap.add_argument("market", choices=["hk", "a"], help="市场")
    ap.add_argument("stock", help="6位代码")
    ap.add_argument("name", help="股票名称")
    ap.add_argument("--shares", type=float, default=None, help="总股本（亿股）；缺省自动从实时行情反推")
    ap.add_argument("--price", type=float, default=None, help="当前股价（HK$）；缺省自动取行情")
    ap.add_argument("--fx", type=float, default=DEFAULT_FX, help="HKD/CNY 汇率（硬编码默认值，建议定期更新）")
    ap.add_argument("--report-date", default=None, help="指定报告期 YYYY-MM-DD（取 <= 该日期的最大期；缺省取最新期）")
    ap.add_argument("--rf", type=float, default=None, help="10Y国债收益率(%%)，用于计算 FCF 风险溢价（如中国当前约2.5）")
    ap.add_argument("--basket", action="store_true", help="对标932368 全样本分位 + 入选阈值")
    ap.add_argument("--md-out", default=None, help="Markdown 输出文件路径")
    args = ap.parse_args()

    if args.market == "a":
        raise SystemExit("A股路径未实现，请使用现有A股工具（如 fetch_*.py / zz800系列）。本工具当前仅支持港股。")

    # T4.1: 股本——自动获取优先
    if args.shares is not None:
        shares_yi = args.shares
        shares_source = "user_input"
        price_for_spot = None
    else:
        shares_yi, shares_source, price_for_spot = fetch_shares_hk(args.stock)
    # 股价：auto_spot 返回的价格优先，其次 --price，最后 fetch_price_hk
    if price_for_spot is not None:
        price_override = price_for_spot
    elif args.price is not None:
        price_override = args.price
    else:
        price_override = None

    res = analyze(args.stock, args.name, shares_yi, price=price_override, fx=args.fx,
                  report_date=args.report_date, rf=args.rf)
    res["shares_source"] = shares_source
    fy_main = res["fcf_yield_main_pct"]
    bench = benchmark_932368(fy_main) if args.basket else {}
    grades = grade(res, bench)
    md = to_markdown(res, bench, grades)

    out_json = CACHE_DIR / f"fcf_quality_{args.name}_{args.stock}.json"
    out_json.write_text(json.dumps({"result": res, "benchmark": bench, "grades": grades},
                                   ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(md)
    print(f"\n✅ JSON 已保存: {out_json}")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
        print(f"✅ Markdown 已保存: {args.md_out}")


if __name__ == "__main__":
    main()
