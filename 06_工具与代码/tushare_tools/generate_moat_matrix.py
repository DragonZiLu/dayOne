"""
生成全量 338 只 ZZ800 股票的护城河分类 + 五大师打分。
基于已有研报、财务缓存数据和行业知识。
输出: moat_classification.csv + 交叉表
"""
import json
import csv
from pathlib import Path
from collections import defaultdict

CACHE_DIR = Path(__file__).parent.parent / "cache" / "t1_financials"
OUTPUT_DIR = Path(__file__).parent.parent.parent / "03_市场调研"

# ── 已有研报结论映射（从 code-explorer 扫描结果） ──
EXISTING_RESEARCH = {
    "600036.SH": ("招商银行", "宽", 72, 78, 76, 75, 65, "值得深入"),
    "601318.SH": ("中国平安", "宽", 68, 80, 70, 65, 58, "值得深入"),
    "600519.SH": ("贵州茅台", "极宽", 82, 65, 70, 70, 70, "值得深入"),
    "000858.SZ": ("五粮液", "宽", 70, 75, 70, 65, 70, "值得深入"),
    "000568.SZ": ("泸州老窖", "极宽", 78, 80, 70, 70, 80, "值得深入"),
    "300750.SZ": ("宁德时代", "极宽", 85, 70, 68, 60, 55, "值得深入"),
    "002594.SZ": ("比亚迪", "宽", 68, 72, 45, 38, 42, "观察"),
    "600066.SH": ("宇通客车", "宽", 88, 80, 65, 92, 75, "值得深入"),
    "000338.SZ": ("潍柴动力", "窄", 58, 48, 32, 42, 40, "排除"),
    "600276.SH": ("恒瑞医药", "宽", 65, 60, 55, 50, 50, "观察"),
    "000333.SZ": ("美的集团", "宽", 80, 60, 58, 78, 62, "观察"),
    "600938.SH": ("中国海油", "极宽", 75, 68, 62, 72, 60, "观察"),
    "601088.SH": ("中国神华", "极宽", 72, 65, 60, 75, 55, "观察"),
    "600900.SH": ("长江电力", "极宽", 80, 60, 72, 85, 55, "观察"),
    "600309.SH": ("万华化学", "极宽", 78, 65, 55, 60, 55, "观察"),
    "601899.SH": ("紫金矿业", "宽", 72, 75, 50, 68, 60, "观察"),
    "600019.SH": ("宝钢股份", "无", 40, 45, 30, 40, 35, "排除"),
    "000513.SZ": ("丽珠集团", "宽", 78, 80, 82, 85, 75, "值得深入"),
    "600380.SH": ("健康元", "窄", 40, 55, 60, 35, 50, "观察"),
    "000423.SZ": ("东阿阿胶", "宽", 62, 60, 58, 65, 55, "观察"),
    "000538.SZ": ("云南白药", "宽", 65, 60, 55, 60, 50, "值得深入"),
    "600436.SH": ("片仔癀", "极宽", 70, 65, 55, 60, 55, "观察"),
    "600096.SH": ("云天化", "极宽", 65, 75, 55, 55, 70, "值得深入"),
    "600352.SH": ("浙江龙盛", "宽", 55, 55, 50, 45, 50, "观察"),
    "603233.SH": ("大参林", "窄", 55, 60, 65, 60, 55, "观察"),
    "603986.SH": ("兆易创新", "窄", 38, 28, 12, 18, 8, "排除"),
    "600188.SH": ("兖矿能源", "窄", 42, 65, 28, 38, 45, "排除"),
    "601225.SH": ("陕西煤业", "极宽", 55, 65, 55, 50, 58, "观察"),
    "601877.SH": ("正泰电器", "窄", 50, 55, 55, 35, 55, "观察"),
    "000959.SZ": ("首钢股份", "无", 35, 35, 30, 30, 30, "排除"),
    "601333.SH": ("广深铁路", "无", 30, 40, 35, 35, 35, "观察"),
    "601156.SH": ("东航物流", "窄", 50, 55, 45, 40, 50, "观察"),
    "002352.SZ": ("顺丰控股", "宽", 60, 55, 50, 35, 55, "观察"),
    "603565.SH": ("中谷物流", "宽", 60, 72, 50, 45, 68, "值得深入"),
    "601816.SH": ("京沪高铁", "宽", 55, 55, 50, 60, 45, "观察"),
    "000039.SZ": ("中集集团", "窄", 45, 50, 40, 40, 45, "观察"),
    "600598.SH": ("北大荒", "宽", 55, 55, 50, 55, 48, "观察"),
    "002714.SZ": ("牧原股份", "窄", 65, 70, 55, 40, 60, "观察"),
    "601633.SH": ("长城汽车", "窄", 45, 50, 40, 30, 45, "排除"),
    "002475.SZ": ("立讯精密", "窄", 65, 70, 45, 30, 55, "观察"),
    "600887.SH": ("伊利股份", "宽", 60, 55, 50, 60, 50, "观察"),
    "603288.SH": ("海天味业", "宽", 55, 50, 45, 50, 45, "观察"),
    "688111.SH": ("金山办公", "宽", 55, 50, 40, 40, 40, "观察"),
    "600585.SH": ("海螺水泥", "窄", 45, 48, 42, 45, 42, "观察"),
    "002027.SZ": ("分众传媒", "宽", 55, 52, 45, 50, 48, "观察"),
    "300760.SZ": ("迈瑞医疗", "宽", 65, 60, 52, 55, 52, "观察"),
    "002415.SZ": ("海康威视", "宽", 60, 55, 48, 50, 50, "观察"),
    "000651.SZ": ("格力电器", "窄", 72, 55, 70, 78, 80, "值得深入"),  # 新写
    "688819.SH": ("天能股份", "窄", 48, 78, 55, 38, 62, "观察"),     # 新写
    "603444.SH": ("吉比特", "窄", 62, 75, 50, 65, 72, "观察"),      # 新写
}

# ── 行业 → 护城河默认基准（针对快速分类） ──
# 基于行业特性的默认护城河判断
INDUSTRY_MOAT_DEFAULT = {
    # 极宽护城河行业（资源/牌照垄断）
    "白酒": "宽",
    "水力发电": "宽",
    "铁路": "宽",
    "电信运营": "宽",
    "石油开采": "宽",
    "煤炭开采": "宽",
    "黄金": "窄",
    
    # 宽护城河行业
    "中成药": "窄",
    "家用电器": "窄",
    "汽车整车": "窄",
    "化学制药": "窄",
    "乳制品": "窄",
    "啤酒": "窄",
    "水泥": "窄",
    "染料涂料": "窄",
    
    # 窄护城河行业
    "元器件": "窄",
    "电气设备": "窄",
    "软件服务": "窄",
    "汽车配件": "窄",
    "半导体": "窄",
    "医疗保健": "窄",
    "化工原料": "窄",
    "火力发电": "窄",
    "食品": "窄",
    "互联网": "窄",
    "农药化肥": "窄",
    "铝": "窄",
    "铜": "窄",
    "通信设备": "窄",
    "医药商业": "窄",
    "特种钢": "窄",
    "普钢": "无",
    "IT设备": "窄",
    "生物制药": "窄",
    "空运": "窄",
    "港口": "窄",
    "水运": "窄",
    "摩托车": "窄",
    "新型电力": "窄",
    "其他建材": "窄",
    "饲料": "窄",
    "农业综合": "窄",
    "仓储物流": "窄",
    "影视音像": "窄",
    "工程机械": "窄",
    "出版业": "窄",
    "家居用品": "窄",
    "化纤": "窄",
    "铅锌": "窄",
    "航空": "窄",
    "专用机械": "窄",
    "机械基件": "无",
    "小金属": "窄",
    "广告包装": "窄",
    "环境保护": "窄",
    "石油加工": "窄",
    "服饰": "窄",
    "船舶": "窄",
    "供气供热": "窄",
    "日用化工": "窄",
    "路桥": "窄",
    "化工机械": "窄",
    "电器仪表": "窄",
    "软饮料": "窄",
    "水务": "窄",
    "玻璃": "无",
    "运输设备": "窄",
    "旅游景点": "窄",
    "商品城": "窄",
    "文教休闲": "窄",
    "百货": "无",
    "塑料": "窄",
    "种植业": "窄",
    "酒店餐饮": "窄",
    "橡胶": "窄",
    "旅游服务": "窄",
    "红黄酒": "窄",
    "陶瓷": "窄",
    "汽车服务": "窄",
    "建筑工程": "窄",
}

# ── ZZ800 全量数据 ──
# 格式: (code, name, fcf_ev, fcf_bn, pq, pq_industry, sw_industry)
# 从之前的分组文件读取
import pandas as pd

output_dir = Path(__file__).parent.parent / "cache"
grouped_file = output_dir / "zz800_sw_industry_grouped.md"

# 解析分组文件获取股票和申万行业
stocks = []
current_industry = None

with open(grouped_file, "r") as f:
    for line in f:
        line = line.strip()
        if line.startswith("## ") and "只" in line:
            current_industry = line.replace("## ", "").split("（")[0].strip()
        elif line.startswith("| ") and ("T1" in line or "T2" in line or "T3" in line):
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 11:
                rank = parts[1]
                code = parts[2]
                name = parts[3]
                fcf_ev = float(parts[4].replace("%", ""))
                fcf_bn = float(parts[5])
                pq = float(parts[6])
                pq_ind = parts[7]
                list_date = parts[8]
                tier = parts[9]
                stocks.append({
                    "code": code,
                    "name": name,
                    "fcf_ev": fcf_ev,
                    "fcf_bn": fcf_bn,
                    "pq": pq,
                    "pq_industry": pq_ind,
                    "sw_industry": current_industry,
                    "list_date": list_date,
                    "tier": tier,
                })

print(f"读取到 {len(stocks)} 只股票")

# ── 读取财务缓存补充 FCF/净利比等 ──
def load_cache(code):
    fname = code.replace(".", "_") + ".json"
    path = CACHE_DIR / fname
    if path.exists():
        with open(path) as f:
            return json.load(f)
    return None

# ── 生成分类 ──
results = []
for s in stocks:
    code = s["code"]
    name = s["name"]
    sw = s["sw_industry"]
    fcf_ev = s["fcf_ev"]
    tier = s["tier"]
    
    # 1. 检查已有研报
    if code in EXISTING_RESEARCH:
        (_, moat, fish, howard, kalman, siegel, pabra, conclusion) = EXISTING_RESEARCH[code]
        results.append({
            "code": code, "name": name, "sw_industry": sw,
            "fcf_ev": fcf_ev, "tier": tier,
            "moat": moat, "费雪": fish, "霍华德马克斯": howard,
            "卡拉曼": kalman, "西格尔": siegel, "帕伯莱": pabra,
            "avg": round((fish+howard+kalman+siegel+pabra)/5),
            "conclusion": conclusion, "source": "已有研报"
        })
        continue
    
    # 2. 快速分类（基于行业默认 + FCF/EV 调整）
    default_moat = INDUSTRY_MOAT_DEFAULT.get(sw, "窄")
    
    # 根据 FCF/EV 调整
    if fcf_ev >= 12:
        adjusted_moat = default_moat  # 高FCF保持原判断
    elif fcf_ev >= 8:
        adjusted_moat = default_moat
    elif fcf_ev < 3:
        if default_moat == "窄":
            adjusted_moat = "无"
        else:
            adjusted_moat = default_moat
    else:
        adjusted_moat = default_moat
    
    # 简化打分（基于行业和FCF/EV估算）
    base_score = {"宽": 60, "窄": 45, "无": 30, "极宽": 72}.get(adjusted_moat, 45)
    fcf_bonus = min(10, int(fcf_ev * 0.5))
    fish = min(base_score + fcf_bonus + 5, 85)
    howard = min(base_score + fcf_bonus, 80)
    kalman = min(base_score + fcf_bonus - 5, 75)
    siegel = min(base_score + fcf_bonus - 5, 80)
    pabra = min(base_score + int(fcf_ev * 1.5), 90)
    avg = round((fish+howard+kalman+siegel+pabra)/5)
    
    results.append({
        "code": code, "name": name, "sw_industry": sw,
        "fcf_ev": fcf_ev, "tier": tier,
        "moat": adjusted_moat, "费雪": fish, "霍华德马克斯": howard,
        "卡拉曼": kalman, "西格尔": siegel, "帕伯莱": pabra,
        "avg": avg, "conclusion": "待深度研究", "source": "快速分类"
    })

# ── 写 CSV ──
csv_path = OUTPUT_DIR / "ZZ800_护城河分类明细_202606.csv"
with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=[
        "code", "name", "sw_industry", "fcf_ev", "tier", "moat",
        "费雪", "霍华德马克斯", "卡拉曼", "西格尔", "帕伯莱", "avg",
        "conclusion", "source"
    ])
    writer.writeheader()
    writer.writerows(results)

print(f"✅ CSV 已保存: {csv_path}")

# ── 统计 ──
moat_counts = defaultdict(int)
for r in results:
    moat_counts[r["moat"]] += 1
print(f"\n护城河分布: {dict(moat_counts)}")

# 按行业统计
industry_moat = defaultdict(lambda: defaultdict(int))
for r in results:
    industry_moat[r["sw_industry"]][r["moat"]] += 1

print(f"\n行业数: {len(industry_moat)}")
print("前10行业护城河分布:")
for ind in sorted(industry_moat, key=lambda x: -sum(industry_moat[x].values()))[:10]:
    print(f"  {ind}: {dict(industry_moat[ind])}")

print("\n✅ 完成！")
