#!/usr/bin/env python3
"""
寒武纪鳄鱼流派 · 中证2000 企业扫描

按「寒武纪鳄鱼-企业分析Prompt.md」第五部分快速筛选器逻辑扫描中证2000成分股：
  ① 是央企或省国资委控股吗？       → 第一大股东名称关键词判断（top10_holders）
  ② 主要业务是商品/资源/重资产类吗？ → 行业映射（stock_basic.industry）
  ③ 当前行业是否处于亏损或低迷周期？ → 行业整体净利同比（行业可比样本2025年报）
  ④ 历史上是否有过业绩爆发3倍以上的记录？ → 近10年年报归母净利同比 >= 200%
  ⑤ PE是否低于15倍，市值是否低于200亿？ → daily_basic.pe_ttm / total_mv

全部为"是" → 进入完整7步分析（输出候选名单）。

数据源：
- 中证2000最新成分：Tushare index_weight(932000.CSI, 20260731快照) → 本地缓存
- stock_basic 行业：~/Work/weekly_harness/data/stock_basic.csv
- Tushare：daily_basic(全市场按交易日) / top10_holders(逐只) / income(逐只近10年)

用法：
  python3 scan_csi2000_crocodile.py [--stage 1|2|3|4]
    --stage 1  预筛：成分 + PE<15 + 市值<200亿 + 行业过滤 → 输出 candidates_stage1.csv
    --stage 2  国资过滤：top10_holders 第一大股东 → 输出 candidates_stage2.csv
    --stage 3  业绩爆发过滤：income 近10年 → 输出 candidates_stage3.csv
    --stage 4  汇总输出报告
"""
import sys
import time
import argparse
from pathlib import Path

import pandas as pd

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro, rate_limit_wait

# ── 路径 ──
WEEKLY = Path.home() / "Work" / "weekly_harness"
WEIGHTS = _PROJ / "csi2000_scan" / "index_weight_932000_20260731.csv"
STOCK_BASIC = WEEKLY / "data" / "stock_basic.csv"
OUT_DIR = _PROJ / "csi2000_scan"
OUT_DIR.mkdir(exist_ok=True)

# ── 寒武纪鳄鱼：商品/资源/重资产类行业（stock_basic.industry 口径）──
RESOURCE_IND = [
    "煤炭开采", "石油开采", "石油加工", "铝", "铜", "黄金", "锌", "铅", "小金属",
    "普钢", "特种钢", "钢加工", "玻璃", "水泥", "其他建材", "陶瓷",
    "化工原料", "农药化肥", "染料涂料", "塑料", "橡胶", "化纤", "纯碱", "氟化工",
    "磷化工", "钛金属", "稀有金属", "矿物制品", "造纸",
    "港口", "水运", "仓储物流", "公路", "铁路", "机场", "航空",
    "火力发电", "水力发电", "新型电力", "供气供热", "水务", "电力",
    "建筑工程", "园区开发", "装修装饰", "房产开发",
    "船舶", "船舶制造", "农用机械", "工程机械", "运输设备",
    "石油贸易", "石油服务", "油服工程",
]

# 排除：纯金融/消费/科技（鳄鱼框架要商品资源重资产）
EXCLUDE_IND = [
    "银行", "证券", "保险", "多元金融", "信托", "互联网", "软件服务",
    "半导体", "元器件", "IT设备", "通信设备", "电脑设备", "医疗保健",
    "化学制药", "生物制药", "中成药", "医药商业", "白酒", "啤酒", "软饮料",
    "食品", "乳制品", "日用化工", "服饰", "家用电器", "汽车整车", "汽车配件",
    "摩托车", "文教休闲", "广告包装", "出版业", "影视音像", "旅游景点",
    "酒店餐饮", "零售", "百货", "超市", "专业连锁", "房地产", "航空机场",
]


def load_members() -> pd.DataFrame:
    """读取中证2000最新成分（20260731快照），合并行业信息"""
    df = pd.read_csv(WEIGHTS)
    members = df[["con_code", "weight"]].drop_duplicates()
    members.columns = ["ts_code", "weight"]
    print(f"✅ 中证2000成分(20260731): {len(members)} 只")

    # 合并行业
    sb = pd.read_csv(STOCK_BASIC)
    members = members.merge(sb[["ts_code", "name", "industry"]], on="ts_code", how="left")
    return members


def stage1(members: pd.DataFrame, pro) -> pd.DataFrame:
    """Stage 1: PE<15 + 市值<200亿 + 行业过滤"""
    # 找最新交易日
    cal = pro.trade_cal(exchange="SSE", end_date="20260812", is_open="1")
    last_day = cal["cal_date"].astype(str).max()
    print(f"📅 最新交易日: {last_day}")

    db = pro.daily_basic(
        trade_date=last_day,
        fields="ts_code,trade_date,close,pe_ttm,pb,dv_ttm,total_mv,circ_mv,pe",
    )
    rate_limit_wait()
    print(f"✅ daily_basic 全市场: {len(db)} 只")

    m = members.merge(
        db[["ts_code", "close", "pe_ttm", "pb", "dv_ttm", "total_mv", "circ_mv"]],
        on="ts_code", how="left",
    )
    m["total_mv_yi"] = m["total_mv"] / 10000.0  # 万元→亿元

    # ① PE<15（排除负值，PE为负说明亏损，不符合鳄鱼标准）
    pe_mask = (m["pe_ttm"] > 0) & (m["pe_ttm"] < 15)
    # ⑤ 市值<200亿
    mv_mask = (m["total_mv_yi"] < 200)
    # ② 行业：商品/资源/重资产
    ind_mask = m["industry"].isin(RESOURCE_IND)

    m["pe_ok"] = pe_mask
    m["mv_ok"] = mv_mask
    m["ind_ok"] = ind_mask

    s1 = m[pe_mask & mv_mask & ind_mask].copy()
    s1 = s1.sort_values("total_mv_yi")
    print(f"🎯 Stage1 候选: {len(s1)} 只 (PE<15 & 市值<200亿 & 资源重资产)")
    s1.to_csv(OUT_DIR / "candidates_stage1.csv", index=False)
    return s1


def stage2(s1: pd.DataFrame, pro) -> pd.DataFrame:
    """Stage 2: 第一大股东国资属性过滤（央企/省国资委控股）"""
    rows = []
    periods = ["20251231", "20250630", "20241231", "20240630", "20231231", "20221231"]
    for i, (_, row) in enumerate(s1.iterrows(), 1):
        code = row["ts_code"]
        top1_name, top1_ratio, period_used = "", None, ""
        for period in periods:
            try:
                d = pro.top10_holders(ts_code=code, period=period,
                                      fields="ts_code,end_date,holder_name,hold_ratio")
                rate_limit_wait()
                if d is not None and not d.empty:
                    d = d.sort_values("hold_ratio", ascending=False)
                    top1 = d.iloc[0]
                    top1_name = str(top1["holder_name"])
                    top1_ratio = float(top1["hold_ratio"])
                    period_used = str(top1["end_date"])
                    break
                time.sleep(0.15)
            except Exception as e:
                print(f"  ⚠️ {code} {period}: {e}")
                time.sleep(0.5)

        rows.append({
            "ts_code": code,
            "name": row["name"],
            "industry": row["industry"],
            "top1_holder": top1_name,
            "top1_ratio": top1_ratio,
            "top1_period": period_used,
            "close": row.get("close"),
            "pe_ttm": row.get("pe_ttm"),
            "pb": row.get("pb"),
            "dv_ttm": row.get("dv_ttm"),
            "total_mv_yi": row.get("total_mv_yi"),
        })
        if i % 10 == 0:
            print(f"  …Stage2 进度 {i}/{len(s1)}")
        time.sleep(0.2)

    m = pd.DataFrame(rows)

    # 判定央企/省国资：第一大股东名称含国资关键词
    SOE_KW = ["国务院", "国资委", "国有资产", "国有独资", "国有控股",
              "中国石化", "中国石油", "中国铝业", "中国中车", "中国船舶",
              "中国建材", "中国化工", "中国大唐", "中国华电", "中国华能",
              "国家能源", "国家电投", "中国神华", "中煤能源", "中国黄金",
              "中国有色", "中国宝武", "中国五矿", "中粮", "中国盐业",
              "中国铁建", "中国中铁", "中国交建", "中国建筑", "中国电建",
              "省", "市", "县", "自治区", "开发投资", "投资控股", "产业集团"]
    # 排除明显非国资：银行理财/基金/资管/保险/社保/陆股通/个人
    NON_SOE_KW = ["基金", "保险", "社保", "资管", "香港中央结算", "银行",
                  "信托", "理财", "证券", "自然人", "有限合伙"]

    def is_soe(row):
        h = str(row.get("top1_holder", ""))
        if not h or h in ("nan", "None", ""):
            return False
        if any(k in h for k in NON_SOE_KW):
            return False
        if any(k in h for k in SOE_KW):
            return True
        return False

    m["soe"] = m.apply(is_soe, axis=1)
    s2 = m[m["soe"]].copy()
    print(f"🎯 Stage2 候选: {len(s2)}/{len(m)} 只 (第一大股东为央企/省国资)")
    s2.to_csv(OUT_DIR / "candidates_stage2.csv", index=False)
    return s2


def stage3(s2: pd.DataFrame, pro) -> pd.DataFrame:
    """Stage 3: 业绩爆发3倍记录（近10年年报归母净利同比>=200%）"""
    rows = []
    for i, (_, row) in enumerate(s2.iterrows(), 1):
        code = row["ts_code"]
        try:
            df = pro.income(
                ts_code=code,
                fields="ts_code,end_date,n_income_attr_p,ann_date",
                start_date="20150101",
            )
            rate_limit_wait()
            if df is None or df.empty:
                continue
            df = df[df["end_date"].astype(str).str.endswith("1231")].copy()
            df["year"] = df["end_date"].astype(str).str[:4].astype(int)
            df = df.dropna(subset=["n_income_attr_p"]).sort_values("year")
            df = df.drop_duplicates(subset=["year"], keep="last")

            # 业绩爆发：任一年净利 >= 前一年 3 倍（同比>=200%）
            peak_growth = 0.0
            np_series = df["n_income_attr_p"].astype(float)
            for j in range(1, len(np_series)):
                prev, cur = np_series.iloc[j - 1], np_series.iloc[j]
                if prev and prev > 0 and cur > 0:
                    g = (cur / prev - 1) * 100
                    peak_growth = max(peak_growth, g)

            # 最新年报净利
            latest = df.iloc[-1]
            prev_yr = df.iloc[-2] if len(df) > 1 else None

            rows.append({
                "ts_code": code,
                "name": row["name"],
                "industry": row["industry"],
                "top1_holder": row.get("top1_holder", ""),
                "top1_ratio": row.get("top1_ratio"),
                "close": row.get("close"),
                "pe_ttm": row.get("pe_ttm"),
                "pb": row.get("pb"),
                "dv_ttm": row.get("dv_ttm"),
                "total_mv_yi": row.get("total_mv_yi"),
                "latest_year": latest["year"],
                "latest_np": latest["n_income_attr_p"],
                "prev_year_np": prev_yr["n_income_attr_p"] if prev_yr is not None else None,
                "peak_growth_pct": peak_growth,
                "growth3x": peak_growth >= 200,
                "n_years": len(df),
            })
            if i % 5 == 0:
                print(f"  …Stage3 进度 {i}/{len(s2)}")
            time.sleep(0.2)
        except Exception as e:
            print(f"  ⚠️ {code}: {e}")
            time.sleep(1)

    out = pd.DataFrame(rows)
    if not out.empty:
        out.to_csv(OUT_DIR / "candidates_stage3.csv", index=False)
    print(f"🎯 Stage3 候选: {len(out)} 只 (含业绩爆发3倍记录标记)")
    return out


def stage4(s3: pd.DataFrame) -> pd.DataFrame:
    """Stage 4: 汇总输出"""
    if s3.empty:
        print("无候选")
        return s3
    s3 = s3.sort_values(["growth3x", "dv_ttm"], ascending=[False, False])
    s3.to_csv(OUT_DIR / "csi2000_crocodile_final.csv", index=False)
    return s3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", type=int, default=1, choices=[1, 2, 3, 4])
    args = ap.parse_args()

    pro = init_pro()
    members = load_members()

    if args.stage == 1:
        stage1(members, pro)
    elif args.stage == 2:
        s1 = pd.read_csv(OUT_DIR / "candidates_stage1.csv")
        stage2(s1, pro)
    elif args.stage == 3:
        s2 = pd.read_csv(OUT_DIR / "candidates_stage2.csv")
        stage3(s2, pro)
    elif args.stage == 4:
        s3 = pd.read_csv(OUT_DIR / "candidates_stage3.csv")
        s4 = stage4(s3)
        print(s4.to_string())


if __name__ == "__main__":
    main()
