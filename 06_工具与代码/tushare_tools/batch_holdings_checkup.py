#!/usr/bin/env python3
"""
56 只 A1-v2 持仓批量体检（2026-10-30 持仓清单）
数据源：Tushare Pro（日线 / daily_basic / income / cashflow / fina_indicator）
输出：
  1) output/holdings_checkup_2026-10-30.csv   全量指标
  2) stdout 摘要
所有数字均来自 API 实时拉取，不做任何估算或记忆引用。
"""
import sys, json, time
from pathlib import Path
import pandas as pd
import numpy as np

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro  # noqa: E402

END = "20261113"          # 最新交易日
HIST_START = "20211115"   # 5 年窗口
FIN_START = "20180101"
OUT = _PROJ / "output"

# (代码, 名称, 行业, 连续期数)
HOLDINGS = [
    ("002262.SZ", "恩华药业", "医药生物", 28), ("000848.SZ", "承德露露", "食品饮料", 28),
    ("000895.SZ", "双汇发展", "食品饮料", 28), ("600612.SH", "老凤祥", "纺织服饰", 28),
    ("600519.SH", "贵州茅台", "食品饮料", 28), ("002032.SZ", "苏泊尔", "家用电器", 28),
    ("300015.SZ", "爱尔眼科", "医药生物", 26), ("600563.SH", "法拉电子", "电子", 26),
    ("603288.SH", "海天味业", "食品饮料", 25), ("000333.SZ", "美的集团", "家用电器", 25),
    ("002372.SZ", "伟星新材", "建筑材料", 24), ("002415.SZ", "海康威视", "计算机", 24),
    ("603198.SH", "迎驾贡酒", "食品饮料", 22), ("600900.SH", "长江电力", "公用事业", 22),
    ("600885.SH", "宏发股份", "电力设备", 22), ("300357.SZ", "我武生物", "医药生物", 22),
    ("002867.SZ", "周大生", "纺织服饰", 19), ("603899.SH", "晨光股份", "轻工制造", 18),
    ("002884.SZ", "凌霄泵业", "机械设备", 18), ("002595.SZ", "豪迈科技", "机械设备", 18),
    ("600406.SH", "国电南瑞", "电力设备", 16), ("600598.SH", "北大荒", "农林牧渔", 16),
    ("002014.SZ", "永新股份", "轻工制造", 16), ("603369.SH", "今世缘", "食品饮料", 16),
    ("002833.SZ", "弘亚数控", "机械设备", 14), ("603298.SH", "杭叉集团", "机械设备", 14),
    ("603338.SH", "浙江鼎力", "机械设备", 14), ("000568.SZ", "泸州老窖", "食品饮料", 14),
    ("000902.SZ", "新洋丰", "基础化工", 12), ("600436.SH", "片仔癀", "医药生物", 12),
    ("002056.SZ", "横店东磁", "电力设备", 12), ("600285.SH", "羚锐制药", "医药生物", 12),
    ("603605.SH", "珀莱雅", "美容护理", 12), ("002690.SZ", "美亚光电", "机械设备", 12),
    ("002222.SZ", "福晶科技", "电子", 12), ("300760.SZ", "迈瑞医疗", "医药生物", 12),
    ("002003.SZ", "伟星股份", "纺织服饰", 11), ("600690.SH", "海尔智家", "家用电器", 11),
    ("002050.SZ", "三花智控", "家用电器", 11), ("603816.SH", "顾家家居", "轻工制造", 10),
    ("603713.SH", "密尔克卫", "交通运输", 10), ("603067.SH", "振华股份", "基础化工", 10),
    ("603277.SH", "银都股份", "机械设备", 10), ("301015.SZ", "百洋医药", "医药生物", 10),
    ("603043.SH", "广州酒家", "食品饮料", 10), ("601088.SH", "中国神华", "煤炭", 10),
    ("600809.SH", "山西汾酒", "食品饮料", 10), ("600511.SH", "国药股份", "医药生物", 10),
    ("600461.SH", "洪城环境", "环保", 10), ("300770.SZ", "新媒股份", "传媒", 10),
    ("300628.SZ", "亿联网络", "通信", 10), ("300487.SZ", "蓝晓科技", "基础化工", 10),
    ("300033.SZ", "同花顺", "计算机", 10), ("002128.SZ", "电投能源", "煤炭", 10),
    ("000999.SZ", "华润三九", "医药生物", 10), ("603970.SH", "中农立华", "基础化工", 10),
]

INC_F = "ts_code,ann_date,end_date,report_type,total_revenue,revenue,oper_cost,operate_profit,n_income_attr_p"
CF_F = "ts_code,ann_date,end_date,report_type,n_cashflow_act,c_pay_acq_const_fiolta"
FI_F = ("ts_code,ann_date,end_date,roe,roe_waa,roe_dt,roa,eps,bps,dividend,netprofit_yoy,or_yoy,"
        "netprofit_margin,grossprofit_margin,debt_to_assets,current_ratio,ocf_to_revenue,ocf_to_or")


def dedup(df, keep_ann_max=True):
    if df is None or df.empty:
        return pd.DataFrame()
    d = df.copy()
    d["end_date"] = d["end_date"].astype(str)
    d["ann_date"] = d["ann_date"].astype(str)
    d = d.sort_values("ann_date")
    d = d.drop_duplicates(subset=["end_date"], keep="last" if keep_ann_max else "first")
    return d.sort_values("end_date").reset_index(drop=True)


def annual(df):
    a = df[df["end_date"].str.endswith("1231")].copy()
    a["y"] = a["end_date"].str[:4].astype(int)
    return a.drop_duplicates(subset=["y"], keep="last").sort_values("y")


def single_q(cum: pd.Series, end_date: str):
    """由累计值差分得到单季值（同一会计年度内）。"""
    try:
        yr = end_date[:4]
        q = int(end_date[4:6]) // 3
        if q == 1:
            return cum.get(end_date)
        prev = f"{yr}{(q-1)*3:02d}{31 if q-1 in (1,2) else 30}"
        if q - 1 == 1:
            prev = f"{yr}0331"
        elif q - 1 == 2:
            prev = f"{yr}0630"
        elif q - 1 == 3:
            prev = f"{yr}0930"
        if end_date not in cum.index or prev not in cum.index:
            return np.nan
        return cum[end_date] - cum[prev]
    except Exception:
        return np.nan


def fetch_one(pro, code):
    r = {"ts_code": code}
    # ---- 估值 / 行情 ----
    db = pro.daily_basic(ts_code=code, start_date=HIST_START, end_date=END,
                         fields="ts_code,trade_date,close,pe_ttm,pb,dv_ttm,total_mv,circ_mv,turnover_rate,ps_ttm")
    time.sleep(0.15)
    if db is None or db.empty:
        return r
    db = db.sort_values("trade_date")
    last = db.iloc[-1]
    r["price"] = last["close"]
    r["pe_ttm"] = last["pe_ttm"]
    r["pb"] = last["pb"]
    r["dv_ttm"] = last["dv_ttm"]
    r["ps_ttm"] = last["ps_ttm"]
    r["total_mv_yi"] = last["total_mv"] / 1e4  # 万元 -> 亿元
    r["turnover"] = last["turnover_rate"]
    for col, key in [("pe_ttm", "pe_pct"), ("pb", "pb_pct")]:
        s = db.loc[db[col] > 0, col]
        if len(s) > 100 and last[col] and last[col] > 0:
            r[key] = float((s < last[col]).mean() * 100)
        else:
            r[key] = np.nan
    # ---- 价格区间 / 涨幅（3 年窗口，52 周区间按日期切）----
    px = pro.daily(ts_code=code, start_date="20231115", end_date=END,
                   fields="trade_date,close,high,low")
    time.sleep(0.15)
    if px is not None and not px.empty:
        px = px.sort_values("trade_date").reset_index(drop=True)
        lastc = px.iloc[-1]["close"]
        y1 = px[px["trade_date"] >= "20251114"]
        r["hi52"] = y1["high"].max() if len(y1) else np.nan
        r["lo52"] = y1["low"].min() if len(y1) else np.nan
        if len(y1) > 20:
            base = y1.iloc[0]["close"]
            r["ret_52w"] = (lastc / base - 1) * 100
            r["ret_1y"] = r["ret_52w"]
        if len(px) > 20:
            r["ret_3y"] = (lastc / px.iloc[0]["close"] - 1) * 100
            r["px_pos_3y"] = (lastc - px["low"].min()) / (px["high"].max() - px["low"].min()) * 100 \
                if px["high"].max() > px["low"].min() else np.nan
        if r.get("hi52") and r["hi52"] == r["hi52"] and r["hi52"] > 0:
            r["drawdown_52w"] = (lastc / r["hi52"] - 1) * 100
    # ---- 利润表 ----
    inc = pro.income(ts_code=code, start_date=FIN_START, end_date="20261231", fields=INC_F)
    time.sleep(0.15)
    inc = dedup(inc)
    if not inc.empty:
        inc["rev"] = inc["total_revenue"].fillna(inc["revenue"])
        ia = annual(inc)
        r["rev_last_annual"] = ia.iloc[-1]["rev"] / 1e8 if len(ia) else np.nan
        r["np_last_annual"] = ia.iloc[-1]["n_income_attr_p"] / 1e8 if len(ia) else np.nan
        r["rev_annual_year"] = int(ia.iloc[-1]["y"]) if len(ia) else np.nan
        # 5 年 CAGR（用最近 5 个年报）
        if len(ia) >= 6:
            a0, a1 = ia.iloc[-6], ia.iloc[-1]
            n = a1["y"] - a0["y"]
            if a0["rev"] and a0["rev"] > 0:
                r["rev_cagr5"] = ((a1["rev"] / a0["rev"]) ** (1 / n) - 1) * 100
            if a0["n_income_attr_p"] and a0["n_income_attr_p"] > 0 and a1["n_income_attr_p"] and a1["n_income_attr_p"] > 0:
                r["np_cagr5"] = ((a1["n_income_attr_p"] / a0["n_income_attr_p"]) ** (1 / n) - 1) * 100
        # 最新报告期（累计）与单季同比
        latest_ed = inc["end_date"].max()
        r["latest_period"] = latest_ed
        cum_rev = inc.set_index("end_date")["rev"].astype(float)
        cum_np = inc.set_index("end_date")["n_income_attr_p"].astype(float)
        r["rev_latest_cum"] = cum_rev.get(latest_ed, np.nan) / 1e8
        r["np_latest_cum"] = cum_np.get(latest_ed, np.nan) / 1e8
        yoy_ed = f"{int(latest_ed[:4])-1}{latest_ed[4:]}"
        if latest_ed in cum_rev.index and yoy_ed in cum_rev.index and cum_rev[yoy_ed]:
            r["rev_yoy_latest"] = (cum_rev[latest_ed] / cum_rev[yoy_ed] - 1) * 100
        if latest_ed in cum_np.index and yoy_ed in cum_np.index and cum_np[yoy_ed]:
            r["np_yoy_latest"] = (cum_np[latest_ed] / cum_np[yoy_ed] - 1) * 100
        # 单季同比
        sq_now = single_q(cum_rev, latest_ed)
        sq_pre = single_q(cum_rev, yoy_ed)
        if pd.notna(sq_now) and pd.notna(sq_pre) and sq_pre:
            r["rev_yoy_single"] = (sq_now / sq_pre - 1) * 100
        sqn_now = single_q(cum_np, latest_ed)
        sqn_pre = single_q(cum_np, yoy_ed)
        if pd.notna(sqn_now) and pd.notna(sqn_pre) and sqn_pre:
            r["np_yoy_single"] = (sqn_now / sqn_pre - 1) * 100
    # ---- 现金流 ----
    cf = pro.cashflow(ts_code=code, start_date=FIN_START, end_date="20261231", fields=CF_F)
    time.sleep(0.15)
    cf = dedup(cf)
    if not cf.empty:
        ca = annual(cf)
        ca["fcf"] = ca["n_cashflow_act"] - ca["c_pay_acq_const_fiolta"].fillna(0)
        ca5 = ca.tail(5)
        r["ocf_last_annual"] = ca5.iloc[-1]["n_cashflow_act"] / 1e8
        r["fcf_last_annual"] = ca5.iloc[-1]["fcf"] / 1e8
        r["fcf_pos_years5"] = int((ca5["fcf"] > 0).sum())
        r["fcf_sum5"] = ca5["fcf"].sum() / 1e8
        r["ocf_np_ratio5"] = (ca5["n_cashflow_act"].sum() / annual(inc).tail(5)["n_income_attr_p"].sum()
                              if not inc.empty and annual(inc).tail(5)["n_income_attr_p"].sum() else np.nan)
        if last["total_mv"] and r["fcf_last_annual"] == r["fcf_last_annual"]:
            r["fcf_yield"] = r["fcf_last_annual"] / r["total_mv_yi"] * 100
    # ---- 财务指标 ----
    fi = pro.fina_indicator(ts_code=code, start_date=FIN_START, end_date="20261231", fields=FI_F)
    time.sleep(0.15)
    fi = dedup(fi)
    if not fi.empty:
        fia = annual(fi)
        if len(fia) >= 3:
            roe5 = fia.tail(5)["roe"].astype(float)
            r["roe_avg5"] = roe5.mean()
            r["roe_std5"] = roe5.std()
            r["roe_min5"] = roe5.min()
        if len(fia):
            r["roe_last_annual"] = fia.iloc[-1]["roe"]
            r["gpm_last"] = fia.iloc[-1]["grossprofit_margin"]
            r["npm_last"] = fia.iloc[-1]["netprofit_margin"]
        latest_fi = fi.iloc[-1]
        r["roe_latest"] = latest_fi["roe"]
        r["debt_ratio"] = latest_fi["debt_to_assets"]
        r["gpm_latest"] = latest_fi["grossprofit_margin"]
        r["npm_latest"] = latest_fi["netprofit_margin"]
    return r


def main():
    pro = init_pro()
    rows = []
    ok = 0
    for i, (code, name, ind, periods) in enumerate(HOLDINGS, 1):
        try:
            r = fetch_one(pro, code)
            r.update({"name": name, "industry": ind, "periods": periods})
            rows.append(r)
            ok += 1
            print(f"[{i:02d}/56] {code} {name} ok  PE={r.get('pe_ttm')} "
                  f"PB={r.get('pb')} ROE5={r.get('roe_avg5')}", flush=True)
        except Exception as e:
            print(f"[{i:02d}/56] {code} {name} FAIL {e}", flush=True)
            rows.append({"ts_code": code, "name": name, "industry": ind, "periods": periods})
        time.sleep(0.1)
    df = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "holdings_checkup_2026-10-30.csv"
    df.to_csv(p, index=False, encoding="utf-8-sig")
    print(f"\n✅ {ok}/56 成功 -> {p}")


if __name__ == "__main__":
    main()
