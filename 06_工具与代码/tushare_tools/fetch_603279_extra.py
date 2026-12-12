#!/usr/bin/env python3
"""景津装备 603279.SH 补充数据：历史年末市值/股价、股东、主营构成、同行财务对比。"""
import sys, json, time
from pathlib import Path

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro, rate_limit_wait

CODE = "603279.SH"
OUT = _PROJ / "cache" / "603279.SH_extra.json"
res = {}

pro = init_pro()

# 1. 历史年末市值 / 收盘价
print("1) 历史年末市值...")
mv = {}
for y in range(2019, 2027):
    start, end = f"{y}0101", f"{y}1231"
    try:
        df = pro.daily_basic(ts_code=CODE, start_date=start, end_date=end,
                             fields="trade_date,close,total_share,total_mv,circ_mv,pe_ttm,pb,dv_ttm,turnover_rate")
        rate_limit_wait()
        if df is not None and not df.empty:
            df = df.sort_values("trade_date")
            last = df.iloc[-1]
            first = df.iloc[0]
            mv[str(y)] = {
                "last_trade_date": str(last["trade_date"]),
                "close": float(last["close"]),
                "total_share_wan": float(last["total_share"]),
                "total_mv_wan": float(last["total_mv"]),
                "pe_ttm": None if last["pe_ttm"] != last["pe_ttm"] else float(last["pe_ttm"]),
                "pb": None if last["pb"] != last["pb"] else float(last["pb"]),
                "dv_ttm": None if last["dv_ttm"] != last["dv_ttm"] else float(last["dv_ttm"]),
                "year_high": float(df["close"].max()),
                "year_low": float(df["close"].min()),
            }
            print(f"   {y}: 末日={last['trade_date']} close={last['close']} 总市值(万)={last['total_mv']} 股本(万)={last['total_share']} PE={last['pe_ttm']} PB={last['pb']} dv={last['dv_ttm']}")
    except Exception as e:
        print(f"   ⚠️ {y}: {e}")
res["year_end_mv"] = mv

# 2. 估值分位（近5年 PE/PB/股息率 历史序列分位）
print("2) 近5年 PE/PB 分位...")
try:
    df = pro.daily_basic(ts_code=CODE, start_date="20190729", end_date="20260909",
                         fields="trade_date,close,total_mv,pe_ttm,pb,dv_ttm")
    rate_limit_wait()
    if df is not None and not df.empty:
        df = df.sort_values("trade_date")
        cur = df.iloc[-1]
        for col in ["pe_ttm", "pb", "dv_ttm"]:
            s = df[col].dropna()
            cur_v = float(cur[col]) if cur[col] == cur[col] else None
            if cur_v is not None and len(s) > 0:
                pct = float((s < cur_v).mean() * 100)
                print(f"   {col}: 当前={cur_v:.4f} 历史分位={pct:.1f}% (样本{len(s)}天, 均值{s.mean():.3f} 中位{s.median():.3f})")
                res.setdefault("pctile", {})[col] = {"cur": cur_v, "pctile": pct, "mean": float(s.mean()),
                                                     "median": float(s.median()), "min": float(s.min()), "max": float(s.max()),
                                                     "n": int(len(s))}
        # 近3年分位
        df3 = df[df["trade_date"].astype(str) >= "20230909"]
        for col in ["pe_ttm", "pb", "dv_ttm"]:
            s = df3[col].dropna()
            cur_v = float(cur[col]) if cur[col] == cur[col] else None
            if cur_v is not None and len(s) > 0:
                pct3 = float((s < cur_v).mean() * 100)
                res["pctile"].setdefault(f"{col}_3y", {}).update({"pctile": pct3, "mean": float(s.mean()), "median": float(s.median()), "n": int(len(s))})
                print(f"   {col} 近3年分位={pct3:.1f}% 均值{s.mean():.3f}")
        res["latest_quote"] = {"date": str(cur["trade_date"]), "close": float(cur["close"]),
                               "total_mv_wan": float(cur["total_mv"]),
                               "pe_ttm": float(cur["pe_ttm"]), "pb": float(cur["pb"]), "dv_ttm": float(cur["dv_ttm"])}
except Exception as e:
    print(f"   ⚠️ {e}")

# 3. 十大股东 & 股东户数
print("3) 股东结构...")
try:
    holders = {}
    for period in ["20251231", "20250630", "20251231", "20260331", "20260630"]:
        try:
            df = pro.top10_holders(ts_code=CODE, period=period)
            rate_limit_wait()
            if df is not None and not df.empty:
                holders[period] = df.to_dict("records")
                print(f"   {period}: {len(df)} 条, 第一股东 {df.iloc[0]['holder_name']} {df.iloc[0]['hold_ratio']}%")
        except Exception as e:
            print(f"   ⚠️ {period}: {e}")
    res["top10_holders"] = holders
except Exception as e:
    print(f"   ⚠️ {e}")

try:
    df = pro.stk_holdernumber(ts_code=CODE, start_date="20240101", end_date="20260909")
    rate_limit_wait()
    if df is not None and not df.empty:
        df = df.sort_values("end_date")
        res["holder_num"] = df.to_dict("records")
        print("   股东户数最新:", df.iloc[-1].to_dict())
        print("   股东户数最早:", df.iloc[0].to_dict())
except Exception as e:
    print(f"   ⚠️ 股东户数: {e}")

# 4. 主营构成
print("4) 主营构成...")
try:
    df = pro.fina_mainbz(ts_code=CODE, period="20251231", type="1")
    rate_limit_wait()
    if df is not None and not df.empty:
        res["mainbz_2025"] = df.to_dict("records")
        print(df.to_string())
except Exception as e:
    print(f"   ⚠️ fina_mainbz: {e}")

# 5. 同行财务对比
print("5) 同行财务对比...")
peers = ["300266.SZ", "300631.SZ", "688101.SH", "600388.SH", "002658.SZ", "300334.SZ"]
peer_out = {}
for p in peers:
    try:
        rec = {}
        b = pro.daily_basic(ts_code=p, trade_date="20260909", fields="ts_code,close,total_mv,pe_ttm,pb,dv_ttm")
        rate_limit_wait()
        if b is not None and not b.empty:
            rec["basic"] = {k: (None if v != v else (float(v) if isinstance(v, (int, float)) else v)) for k, v in b.iloc[0].to_dict().items()}
        fi = pro.fina_indicator(ts_code=p, period="20251231",
                                fields="ts_code,end_date,roe,roe_dt,grossprofit_margin,netprofit_margin,debt_to_assets,eps,bps,netprofit_yoy")
        rate_limit_wait()
        if fi is not None and not fi.empty:
            rec["fina2025"] = {k: (None if v != v else (float(v) if isinstance(v, (int, float)) else v)) for k, v in fi.iloc[0].to_dict().items()}
        inc = pro.income(ts_code=p, period="20251231", fields="ts_code,end_date,total_revenue,n_income_attr_p")
        rate_limit_wait()
        if inc is not None and not inc.empty:
            rec["income2025"] = {k: (None if v != v else (float(v) if isinstance(v, (int, float)) else v)) for k, v in inc.iloc[0].to_dict().items()}
        nm = pro.stock_basic(ts_code=p, fields="ts_code,name,industry")
        rate_limit_wait()
        if nm is not None and not nm.empty:
            rec["name"] = nm.iloc[0]["name"]
            rec["industry"] = nm.iloc[0]["industry"]
        peer_out[p] = rec
        print(f"   {p} {rec.get('name')} {rec.get('industry')}: ROE={rec.get('fina2025',{}).get('roe')} 负债率={rec.get('fina2025',{}).get('debt_to_assets')} PE={rec.get('basic',{}).get('pe_ttm')} PB={rec.get('basic',{}).get('pb')} dv={rec.get('basic',{}).get('dv_ttm')}")
    except Exception as e:
        print(f"   ⚠️ {p}: {e}")
res["peers_detail"] = peer_out

# 6. 景津历年 fina_indicator 全字段
print("6) 景津 fina_indicator 历年...")
try:
    df = pro.fina_indicator(ts_code=CODE, start_date="20190101", end_date="20260909")
    rate_limit_wait()
    if df is not None and not df.empty:
        df = df.sort_values("end_date")
        keep = df.drop_duplicates("end_date", keep="last")
        res["fina_all"] = keep.to_dict("records")
        print(keep[["end_date", "roe", "roe_dt", "grossprofit_margin", "netprofit_margin", "debt_to_assets", "eps", "bps", "ocf_to_revenue", "netprofit_yoy", "or_yoy"]].to_string())
except Exception as e:
    print(f"   ⚠️ {e}")

# 7. 有息负债（资产负债表关键项）
print("7) 有息负债明细...")
try:
    for y in ["20231231", "20241231", "20251231", "20260630"]:
        df = pro.balancesheet(ts_code=CODE, period=y,
                              fields="ts_code,end_date,total_assets,total_liab,total_hldr_eqy_exc_min_int,money_cap,st_borr,lt_borr,bond_payable,st_bonds_payable,lt_payable,ncl_curr_liab,accounts_receiv,inventories,contract_liab,notes_payable,acct_payable,goodwill,trad_asset")
        rate_limit_wait()
        if df is not None and not df.empty:
            r = df.iloc[0].to_dict()
            res.setdefault("balance_detail", {})[y] = {k: (None if v != v else v) for k, v in r.items()}
            print(f"   {y}: 总资产{ r.get('total_assets',0)/1e8:.2f}亿 负债{r.get('total_liab',0)/1e8:.2f}亿 货币{r.get('money_cap',0)/1e8:.2f}亿 短借{r.get('st_borr')} 长借{r.get('lt_borr')} 应付债{r.get('bond_payable')} 一年内非流动{r.get('ncl_curr_liab')} 应收{r.get('accounts_receiv',0)/1e8:.2f}亿 存货{r.get('inventories',0)/1e8:.2f}亿 合同负债{r.get('contract_liab',0)/1e8:.2f}亿")
except Exception as e:
    print(f"   ⚠️ {e}")

# 8. 现金流补充（含投资/筹资）
print("8) 现金流补充...")
try:
    for y in ["20201231", "20211231", "20221231", "20231231", "20241231", "20251231"]:
        df = pro.cashflow(ts_code=CODE, period=y,
                          fields="ts_code,end_date,n_cashflow_act,n_cashflow_inv_act,n_cash_flows_fnc_act,c_pay_acq_const_fiolta,c_pay_invest,c_recp_return_invest,free_cashflow")
        rate_limit_wait()
        if df is not None and not df.empty:
            r = df.iloc[0].to_dict()
            res.setdefault("cashflow_detail", {})[y] = {k: (None if v != v else v) for k, v in r.items()}
            print(f"   {y}: OCF={r.get('n_cashflow_act',0)/1e8:.2f}亿 CAPEX={r.get('c_pay_acq_const_fiolta',0)/1e8:.2f}亿 投资={r.get('n_cashflow_inv_act',0)/1e8:.2f}亿 筹资={r.get('n_cash_flows_fnc_act',0)/1e8:.2f}亿 FCF={r.get('free_cashflow')}")
except Exception as e:
    print(f"   ⚠️ {e}")

# 9. 回购 / 增减持
print("9) 回购与增减持...")
try:
    df = pro.repurchase(ts_code=CODE, start_date="20200101", end_date="20260909")
    rate_limit_wait()
    if df is not None and not df.empty:
        res["repurchase"] = df.to_dict("records")
        print(f"   回购记录 {len(df)} 条")
    else:
        print("   无回购记录")
except Exception as e:
    print(f"   ⚠️ 回购: {e}")

OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str))
print(f"\n💾 已保存 {OUT}")
