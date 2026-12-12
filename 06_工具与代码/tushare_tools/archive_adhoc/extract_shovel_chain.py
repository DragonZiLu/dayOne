#!/usr/bin/env python3
"""提取"卖铲子"国产替代链 13 只标的的关键指标，输出一份对比总表(CSV+MD)。
数据来源：fetch.py 生成的 cache/{ts_code}_research_data.json (Tushare API)
仅读取缓存，不二次调用 API。
"""
import json, glob, os

CACHE = os.path.join(os.path.dirname(__file__), "cache")

# 标的池：(code, 名称, 细分, 类型)
POOL = [
    ("002371.SZ", "北方华创", "平台型设备(刻蚀/沉积/清洗/炉管)", "设备"),
    ("688012.SH", "中微公司", "刻蚀(CCP/ICP)/MOCVD", "设备"),
    ("688072.SH", "拓荆科技", "薄膜沉积 PECVD/SACVD", "设备"),
    ("688120.SH", "华海清科", "CMP 化学机械抛光", "设备"),
    ("688082.SH", "盛美上海", "清洗/电镀/立式炉管", "设备"),
    ("688037.SH", "芯源微", "涂胶显影 Track", "设备"),
    ("688361.SH", "中科飞测", "量测检测", "设备"),
    ("688126.SH", "沪硅产业", "硅片(300mm)", "材料"),
    ("688019.SH", "安集科技", "CMP 抛光液", "材料"),
    ("300054.SZ", "鼎龙股份", "CMP 抛光垫/半导体材料", "材料"),
    ("002409.SZ", "雅克科技", "前驱体/电子特气", "材料"),
    ("300666.SZ", "江丰电子", "溅射靶材", "材料"),
    ("300346.SZ", "南大光电", "光刻胶/MO源", "材料"),
]

def yi(v):
    try:
        return round(float(v)/1e8, 2)
    except (TypeError, ValueError):
        return None

def pct(v):
    try:
        return round(float(v), 2)
    except (TypeError, ValueError):
        return None

def load(code):
    p = os.path.join(CACHE, f"{code}_research_data.json")
    if not os.path.exists(p):
        return None
    with open(p) as f:
        return json.load(f)

rows = []
for code, name, seg, typ in POOL:
    d = load(code)
    if not d:
        print(f"⚠️ 缺失缓存: {code} {name}")
        continue
    bi = d.get("basic_info", {})
    fa = d.get("fina_indicator") or {}
    fin = d.get("financial_data") or {}
    q = d.get("quarterly") or {}
    # 最新年报 2025
    y2025 = fin.get("2025", {})
    inc25 = y2025.get("income") or {}
    y2024 = fin.get("2024", {})
    inc24 = y2024.get("income") or {}
    rev25 = yi(inc25.get("revenue"))
    np25 = yi(inc25.get("n_income_attr_p"))
    rev24 = yi(inc24.get("revenue"))
    np24 = yi(inc24.get("n_income_attr_p"))
    rev_yoy = round((rev25/rev24-1)*100, 1) if rev25 and rev24 else None
    np_yoy = round((np25/np24-1)*100, 1) if np25 and np24 else None
    # 最新季报 2026Q1
    q26 = (q.get("2026Q1") or {}).get("income") or {}
    q25 = (q.get("2025Q1") or {}).get("income") or {}
    rev_q = yi(q26.get("revenue"))
    np_q = yi(q26.get("n_income_attr_p"))
    rev_qyoy = round((rev_q/(yi(q25.get("revenue")) or 1)-1)*100,1) if rev_q and yi(q25.get("revenue")) else None
    # 财务指标
    f25 = fa.get("2025") or {}
    roe25 = pct(f25.get("roe"))
    gm25 = pct(f25.get("grossprofit_margin"))
    debt25 = pct(f25.get("debt_to_assets"))
    # 估值
    pe = pct(bi.get("pe_ttm"))
    pb = pct(bi.get("pb"))
    ps = pct(bi.get("ps_ttm"))
    dv = pct(bi.get("dv_ttm"))
    mv = yi(bi.get("total_mv")*1e4)  # total_mv 单位:万元 -> 亿
    rows.append({
        "code": code, "name": name, "seg": seg, "type": typ,
        "rev25": rev25, "rev_yoy": rev_yoy, "np25": np25, "np_yoy": np_yoy,
        "rev_q": rev_q, "np_q": np_q, "rev_qyoy": rev_qyoy,
        "roe25": roe25, "gm25": gm25, "debt25": debt25,
        "pe": pe, "pb": pb, "ps": ps, "dv": dv, "mv": mv,
    })

# 输出 CSV
import csv
cols = ["code","name","seg","type","rev25","rev_yoy","np25","np_yoy","rev_q","np_q","rev_qyoy","roe25","gm25","debt25","pe","pb","ps","dv","mv"]
with open("/tmp/shovel_chain_summary.csv","w",newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    for r in rows:
        w.writerow(r)

# 输出 MD 表
def md_num(v):
    return "-" if v is None else f"{v}"
print("\n## 卖铲子国产链 关键指标总表 (Tushare, 截至 2026-08-10 行情)")
print("| 名称 | 细分 | 类型 | 2025营收(亿) | 营收YoY | 2025归母(亿) | 归母YoY | 2026Q1营收(亿) | Q1营收YoY | ROE25 | 毛利率25 | 负债率25 | PE(TTM) | PB | PS | 股息率 | 市值(亿) |")
print("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for r in rows:
    print(f"| {r['name']} | {r['seg']} | {r['type']} | {md_num(r['rev25'])} | {md_num(r['rev_yoy'])}% | {md_num(r['np25'])} | {md_num(r['np_yoy'])}% | {md_num(r['rev_q'])} | {md_num(r['rev_qyoy'])}% | {md_num(r['roe25'])} | {md_num(r['gm25'])} | {md_num(r['debt25'])} | {md_num(r['pe'])} | {md_num(r['pb'])} | {md_num(r['ps'])} | {md_num(r['dv'])} | {md_num(r['mv'])} |")

# 5年营收/净利增长(2020->2025)
print("\n## 2020->2025 营收/净利 复合增长")
print("| 名称 | 2020营收 | 2025营收 | 营收CAGR | 2020净利 | 2025净利 | 净利CAGR |")
print("|---|---:|---:|---:|---:|---:|---:|")
for code, name, seg, typ in POOL:
    d = load(code)
    if not d: continue
    fin = d.get("financial_data") or {}
    i20 = (fin.get("2020",{}).get("income") or {})
    i25 = (fin.get("2025",{}).get("income") or {})
    r20 = yi(i20.get("revenue")); r25 = yi(i25.get("revenue"))
    n20 = yi(i20.get("n_income_attr_p")); n25 = yi(i25.get("n_income_attr_p"))
    rc = round(((r25/r20)**0.2-1)*100,1) if r20 and r25 and r20>0 else None
    if n20 and n25 and n20>0 and n25>0:
        nc = round(((n25/n20)**0.2-1)*100,1)
    elif n25 is not None and n25 <= 0:
        nc = "亏损"
    else:
        nc = None
    print(f"| {name} | {md_num(r20)} | {md_num(r25)} | {md_num(rc)}% | {md_num(n20)} | {md_num(n25)} | {md_num(nc) if nc is None else nc}% |")
print(f"\n共解析 {len(rows)} 只标的")
