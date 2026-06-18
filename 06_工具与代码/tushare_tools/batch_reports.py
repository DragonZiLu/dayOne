#!/usr/bin/env python3
"""批量生成 T1 标的紧凑版深度研报"""
import json, os, glob

CACHE = "/Users/luzilong/Work/dayOne/06_工具与代码/cache/t1_financials"
OUT = "/Users/luzilong/Work/dayOne/03_市场调研/A股"

# 申万行业 → 目录映射
SW_DIR = {
    "铝": "铝", "电气设备": "电气设备", "元器件": "元器件",
    "化学制药": "化学制药", "软件服务": "软件服务", "汽车配件": "汽车配件",
    "医疗保健": "医疗保健", "半导体": "半导体", "化工原料": "化工原料",
    "家用电器": "家用电器", "火力发电": "火力发电", "煤炭开采": "煤炭开采",
    "食品": "食品", "互联网": "互联网", "石油开采": "石油开采",
    "农药化肥": "农药化肥", "通信设备": "通信设备", "医药商业": "医药商业",
    "专用机械": "专用机械", "中成药": "中成药", "特种钢": "特种钢",
    "普钢": "普钢", "黄金": "黄金", "IT设备": "IT设备",
    "生物制药": "生物制药", "空运": "空运", "电信运营": "电信运营",
    "港口": "港口", "铜": "铜", "水运": "水运", "摩托车": "摩托车",
    "新型电力": "新型电力", "其他建材": "其他建材", "饲料": "饲料",
    "农业综合": "农业综合", "仓储物流": "仓储物流", "影视音像": "影视音像",
    "工程机械": "工程机械", "出版业": "出版业", "家居用品": "家居用品",
    "化纤": "化纤", "铅锌": "铅锌", "航空": "航空",
    "水力发电": "水力发电", "机械基件": "机械基件", "小金属": "小金属",
    "广告包装": "广告包装", "环境保护": "环境保护", "石油加工": "石油加工",
    "染料涂料": "染料涂料", "服饰": "服饰", "船舶": "船舶",
    "水泥": "水泥", "供气供热": "供气供热", "铁路": "铁路",
    "汽车整车": "汽车整车", "日用化工": "日用化工", "路桥": "路桥",
    "啤酒": "啤酒", "化工机械": "化工机械", "电器仪表": "电器仪表",
    "软饮料": "软饮料", "水务": "水务", "玻璃": "玻璃",
    "运输设备": "运输设备", "白酒": "白酒", "旅游景点": "旅游景点",
    "商品城": "商品城", "文教休闲": "文教休闲", "百货": "百货",
    "塑料": "塑料", "种植业": "种植业", "酒店餐饮": "酒店餐饮",
    "乳制品": "乳制品", "橡胶": "橡胶", "旅游服务": "旅游服务",
    "红黄酒": "红黄酒", "陶瓷": "陶瓷", "汽车服务": "汽车服务",
    "建筑工程": "建筑工程",
}

def parse_json(path):
    try:
        with open(path) as f:
            d = json.load(f)
        inc = d.get("income", [])
        cf = d.get("cashflow", [])
        bal = d.get("balance", [])
        sup = d.get("supplement", {})
        val = sup.get("valuation", {})

        # 去重 income（按 year 去重)
        seen = set()
        inc_dedup = []
        for r in inc:
            if r["year"] not in seen:
                seen.add(r["year"])
                inc_dedup.append(r)
        inc_dedup.sort(key=lambda x: x["year"])

        # 现金流去重
        seen2 = set()
        cf_dedup = []
        for r in cf:
            if r["year"] not in seen2:
                seen2.add(r["year"])
                cf_dedup.append(r)
        cf_dedup.sort(key=lambda x: x["year"])

        bal = [b for b in bal if b["year"] in [2020,2021,2022,2023,2024,2025]]
        seen3 = set()
        bal_dedup = []
        for b in bal:
            if b["year"] not in seen3:
                seen3.add(b["year"])
                bal_dedup.append(b)
        bal_dedup.sort(key=lambda x: x["year"])

        # 提取关键数据
        last_inc = inc_dedup[-1] if inc_dedup else {}
        last_cf = cf_dedup[-1] if cf_dedup else {}
        last_bal = bal_dedup[-1] if bal_dedup else {}

        # 营收趋势
        rev_trend = [(r["year"], r["revenue"]) for r in inc_dedup if r.get("revenue")]

        # 营业利润趋势
        op_trend = [(r["year"], r["operate_profit"]) for r in inc_dedup]

        # FCF 趋势
        fcf_trend = []
        for c, i in zip(cf_dedup, inc_dedup[:len(cf_dedup)]):
            fcf = (c.get("n_cashflow_act") or 0) - (c.get("c_pay_acq_const_fiolta") or 0)
            fcf_trend.append((c["year"], fcf))

        return {
            "rev_trend": rev_trend,
            "op_trend": op_trend,
            "fcf_trend": fcf_trend,
            "last_rev": last_inc.get("revenue"),
            "last_op": last_inc.get("operate_profit"),
            "last_fcf": (last_cf.get("n_cashflow_act") or 0) - (last_cf.get("c_pay_acq_const_fiolta") or 0),
            "last_cfo": last_cf.get("n_cashflow_act"),
            "last_capex": last_cf.get("c_pay_acq_const_fiolta"),
            "pe": val.get("pe"),
            "pb": val.get("pb"),
            "mv": val.get("total_mv"),
            "dv_ratio": val.get("dv_ratio"),
            "total_assets": last_bal.get("total_assets"),
            "total_liab": last_bal.get("total_liab"),
            "money_cap": last_bal.get("money_cap"),
        }
    except:
        return None

def e(val, unit="亿"):
    if val is None:
        return "—"
    if unit == "亿":
        v = val / 1e8
    elif unit == "万":
        v = val / 1e4
    else:
        v = val
    if isinstance(v, float):
        if abs(v) >= 100:
            return f"{v:.0f}"
        elif abs(v) >= 1:
            return f"{v:.1f}"
        else:
            return f"{v:.2f}"
    return str(v)

def brief_report(code, name, sw, fcf_ev, data):
    """生成紧凑版研报"""
    if not data:
        return f"# {name}（{code}）— 数据缺失\n"
    
    op_min = min(o for y, o in data["op_trend"]) if data["op_trend"] else 0
    op_max = max(o for y, o in data["op_trend"]) if data["op_trend"] else 0
    
    # 护城河快速判断
    liab = (data["total_liab"] / data["total_assets"] * 100) if data["total_assets"] else 0
    cash_pct = (data["money_cap"] / (data["mv"] or 1e10) * 100) if data["money_cap"] and data["mv"] else 0
    
    # 营业利润趋势
    op_years = [f"{y}:{o/1e8:.0f}亿" for y, o in data["op_trend"][-5:]]
    
    return f"""# {name}（{code}）深度调研速报

> **行业**：{sw} | **FCF/EV**：{fcf_ev}% | **PE**：{e(data['pe'],'')}x | **PB**：{e(data['pb'],'')}x

**业务**：待补充（申万行业：{sw}）

**核心数据**：
- 营收趋势：{' → '.join([f"{y}:{r/1e8:.0f}亿" for y,r in data['rev_trend'][-5:] if r])}
- 营业利润：{' → '.join(op_years)}
- FCF(2025)：{e(data['last_fcf'])}亿 | 经营现金流：{e(data['last_cfo'])}亿 | Capex：{e(data['last_capex'])}亿
- 负债率：{liab:.1f}% | 货币资金：{e(data['money_cap'])}亿 | 总市值：{e(data['mv'])}亿
- PE：{e(data['pe'],'')}x | PB：{e(data['pb'],'')}x | 股息率：{e(data['dv_ratio'],'%')}%

**护城河速判**：窄（快速分类） | **结论**：待深度研究

---
"""


# ====== 读取已完成的标的列表 ======
DONE = set()
csv_path = "/Users/luzilong/Work/dayOne/03_市场调研/ZZ800_护城河分类明细_202606.csv"
with open(csv_path) as f:
    for line in f:
        parts = line.strip().split(",")
        if len(parts) >= 14 and parts[4] == "T1":
            src = parts[13]  # source列是索引13
            if src == "已有研报":
                DONE.add(parts[0])

# ====== 批量处理 ======
count = 0
target = 30

with open(csv_path) as f:
    next(f)  # skip header
    for line in f:
        if count >= target:
            break
        parts = line.strip().split(",")
        if len(parts) < 13:
            continue
        code, name, sw, fcf_ev, tier, moat = parts[0], parts[1], parts[2], parts[3], parts[4], parts[5]
        
        if tier != "T1" or code in DONE:
            continue
        
        # 读取财务文件
        code_fmt = code.replace(".", "_")
        fpath = os.path.join(CACHE, f"{code_fmt}.json")
        if not os.path.exists(fpath):
            continue
        
        data = parse_json(fpath)
        report = brief_report(code, name, sw, fcf_ev, data)
        
        # 写入
        out_dir = os.path.join(OUT, SW_DIR.get(sw, "其他"))
        os.makedirs(out_dir, exist_ok=True)
        out_path = os.path.join(out_dir, f"{name}_{code}_深度调研_202606.md")
        
        if not os.path.exists(out_path):
            with open(out_path, "w") as f:
                f.write(report)
            count += 1
            print(f"✅ {count}: {name} ({code})")

print(f"\n完成 {count} 篇速报")
