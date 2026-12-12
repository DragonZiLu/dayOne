# -*- coding: utf-8 -*-
"""核心持仓（12 只）周度看板生成器。

用法：/usr/bin/python3 gen_weekly_board.py [--date 2026-10-25]
数据源：严格回读 cache/*/metrics.json，只有「本周结论」列来自下方 CALLS 字典（人工复核后写入）。
"""
import json, os, argparse, html as _html

BASE = "/Users/luzilong/Work/dayOne"
CACHE = os.path.join(BASE, "06_工具与代码/tushare_tools/cache")

ap = argparse.ArgumentParser()
ap.add_argument("--date", default="2026-10-25")
ap.add_argument("--out", default=None)
a = ap.parse_args()
D = a.date
out = a.out or os.path.join(BASE, f"05_学习与复盘/核心持仓周度更新_{D.replace('-','')}.html")

hk = json.load(open(os.path.join(CACHE, "hk_weekly/metrics.json"), encoding="utf-8"))
FX = hk["fx"]["rate_hkd_cny"]
FX_DATE = hk["fx"]["rate_date"]


def A(sub):
    return json.load(open(os.path.join(CACHE, sub, "metrics.json"), encoding="utf-8"))


def esc(s):
    return _html.escape(str(s).replace("**", ""), quote=False)

# ---- 本周结论（唯一人工维护点；行情/估值数字一律由脚本从缓存计算） ----
CALLS = {
    "0700.HK": ("🟡 买入候选 · 不加仓（8a 未裁决）",
                "347.20 周 +3.83%、缩量 0.68（十二只最淡）收复部分失地，仍低于 375 重仓线 -7.41%；MA20 350.54 未收复；PE 自算 11.42x（EPS 26.034）、PB 2.34x；本周无公告无评级，+3.83% 是政策 β 而非业绩；Q3 的 capex 814 亿 / FCF -691 亿 / 净负债 137 亿未变 → 不加仓纪律第四周不解除，不在 347 追缩量反弹"),
    "3690.HK": ("🟡 观察（买入候选）· 距 ≤62 买线 +15.97%",
                "71.90 周 +12.43%（十二只第二强）、12-11 单日 +6.13% 放量 1.50；驱动是中央经济工作会议「扩内需列首要问题」的政策 β，非经营改善；PB 2.52x 离开历史下限，现价由「低于三情景加权 66.4 -3.8%」翻为「高于 +8.3%」→ 赔率方向反转；12-12 Keeta 报告证明海外仅值市值 1.4–2.1%、市场定价没错 → 买入区间不上移（≤62 / ≤56）"),
    "09992.HK": ("⏸️ 观察 · 不买入（赔率由正转负）",
                 "134.50 周 +1.74%、平量 1.11；12-12 新版 V3.2 把 2026 净利下修 9% 至 80 亿 → 概率加权 123.2 低于现价 +9.2%（上周为折价）；PE(TTM) 11.59x 但 2026E PE 18.3→19.18x、FCF/EV 4.65%→3.70% = 连续第二年越跌越贵；新证据：双 11 盲盒品类 +30% 而中国线上 -45~-50% → 问题从 IP 周期迁移到份额流失；买入 ≤100，三条件零满足"),
    "0388.HK": ("🟡 持有",
                "357.00 周 -1.44%（恒指 -0.20%，跑输 1.24pp）——上周「抗跌」本周反转，说明防御溢价是一次性停靠、非估值重估；自算 TTM PE 25.90x；成交未恶化（12-11 主板 2,143 亿、12-10 1,817 亿、12-09 1,561 亿，周内逐日放大）；距加仓线 325 仍 +9.85%、距减仓 490 -27.1%；12-09 立法会通过基金/家办税优属中期慢变量"),
    "2097.HK": ("🟡 观察 · 不追高（买入区内但等核验）",
                "186.60 周 +15.11%（十二只最强）放量 2.68；驱动是 12-07 政治局「扩内需+就业优先」+ 12 月茶饮密集促销（买一送一/派券）+ 雪王冬日周边，属政策与促销而非单店验证，且买一送一对加盟商毛利是负向；真 TTM PE 10.95x；三项核验（净开店/海外门店/分红回购）连续第四周零数据 → 不在 186 追、等回落 165 下方"),
    "9961.HK": ("🟢 买入候选（左侧分批）· 已脱离买入区",
                "341.00 周 +10.14%、缩量 0.79，站上 MA20/MA60；催化：12-01 49 国免签延至 2028-12-31、元旦搜索 +284% MoM / 出境机票 +20x、中经会点名「文旅康养」；但管理层仍指引 Q4/Q1 更差、拐点 2027H2 → L 型未变；Non-GAAP PE 10.26x、PB 由 0.99 回到 1.08（破净结束）；现价高出买入区上沿 330 +3.33% → 1/3 仓不动、不在 341 加，回落 330 下再谈"),
    "1698.HK": ("🟢 买入候选 · 买入区已用到 94.6%",
                "41.76 周 +6.69%、5 连涨，站上 MA20 38.48 / MA60 34.96，距年线 43.00 仅 -2.9%；GAAP TTM PE 12.47x（EPS 2.868）、Non-IFRS 10.99x、现金池 514.9 亿；但 Q3 毛利率 42.8%（-0.7pp）、费用率 17.1%（+1.6pp，喜马拉雅并表）→ 增长靠买不靠内生；加仓条件（ARPPU 双位数 / IP 占比>35%）未满足 → 回落 36 下方再加"),
    "300750.SZ": ("🟡 分批建仓 · 观察期（单批不提速）",
                  "206.34 周 +0.64% 止跌未创新低（52 周低点仍 197.66），12-10 固态电池安全国标启动会为宁德参会方（20Ah 试产、2027 小批量）属主题非盈利催化；PE 10.89x / 分位 0.5%、PB 2.47、股息 4.03%；仍低于买入区 210–255 下沿 -1.74%；12 月排产 -11.2%~-17.6% 与 Q3 单季毛利率 20.69% 两项硬证据仍为负 → 单批 1/4、不提速"),
    "600900.SH": ("🔴 接近减仓线 · 禁止加仓",
                  "30.64 周 -1.64%、放量 1.21 跌破 MA20，是内需主线抽走避险资金的结果；PE 22.96x 连续第七周 >22x，距 24x 重算线 32.03 元 -4.34%（上周 -2.74%）；5 年 PE 分位 70.5%（上周 77.1%）；股息 3.26%，类债券替代价值被股价上涨稀释；YTD +12.69% 是正收益四只之一 → 32.03 触发减 1/3"),
    "601088.SH": ("🔴 双触发恢复 · 减仓 1/3–1/2",
                  "50.44 周 +1.57% 放量 1.65；PE 20.2479x 重回 20x 上方 + 价 50.44>47 → 上周刚降级为「仅价线」，本周双触发恢复（20x 对应 49.82，现价高 +1.24%）；煤价 1,027 元（12-11，较 12-04 +13 元 / +1.3%）与股价同向 → 这次是煤价驱动，对减仓纪律是「更该执行」；PE 分位 97.7%，现价高于乐观 TP 49.7 达 +1.5%"),
    "600519.SH": ("🟡 持有 / 停止追高",
                  "1,542.00 周 +1.92%、距 52 周高点 1,568 仅 -1.66%；PE 23.46x 连续第四周 >22x 且越 23x（22x 门槛价 1,445.94，现价 +6.64%）；驱动由「钱」（分红/评级）换成「政策+动销」：中经会扩内需、12 月动销环比改善、头部名酒库存压至约两个月；批价 26 年原箱 1,665→1,695（周 +30 元，散瓶 1,675 持平）→ 首次「称重机也动了一点」；PB 7.11x 分位低位为唯一缓冲 → 不减持、不加，加回区 1,250–1,350"),
    "601857.SH": ("🟡 持有（前哨解除，但油价重估触发）",
                  "12.06 周 -3.21%（十二只最弱）、放量 1.23 跌破 MA20/MA60；布伦特 84.77 美元（12-11 -6.0%，11 月来累跌超两成）已跌破报告 85 美元重估线 → 按报告自身插值 FCF 由 2,000 亿降至约 1,650 亿、FCF/EV 8.8%→约 7.3%，中性 TP 10.36 需下修；三条减仓条件全解除（价<12.90、PB 1.3522<1.55、股息 4.23%>4%）；A/H 折价 34.94%、H PB 0.880 破净、税前 6.50% / 税后 5.20% → H 仍优于 A"),
}

rows = []


def cls(x):
    try:
        x = float(x)
    except Exception:
        return "flat"
    return "up" if x > 0 else ("down" if x < 0 else "flat")


HK_ORDER = [("0700.HK", "腾讯控股"), ("3690.HK", "美团-W"),
            ("09992.HK", "泡泡玛特"), ("0388.HK", "香港交易所"),
            ("2097.HK", "蜜雪集团"),                      # 2026-11-18 加入跟踪（第十只）
            ("9961.HK", "携程集团-S"), ("1698.HK", "腾讯音乐-SW")]  # 2026-11-25 加入（第十一、十二只）

# 东财 EPS_TTM 滞后/口径不明时的 PE 覆盖（如 9961/1698 的 report_date 仍停在 FY2025）
_ov_path = os.path.join(CACHE, "hk_weekly/pe_override.json")
PE_OVERRIDE = json.load(open(_ov_path, encoding="utf-8")) if os.path.exists(_ov_path) else {}
for key, name in HK_ORDER:
    s = hk["stocks"][key]
    q, d = s["quote"], s["derived"]
    pe_val = PE_OVERRIDE.get(key, {}).get("pe") or f"{d['pe_ttm_fx_adj']}x"
    rows.append(dict(name=name, code=key, px=q["close"], cur="HKD", wtd=q["wtd_pct"],
                     mtd=q["mtd_pct"], ytd=q["ytd_pct"], pe=pe_val,
                     pct="—", low=q["low_52w"], high=q["high_52w"], **{},
                     action=CALLS[key][0], note=CALLS[key][1]))

A_ORDER = [("catl_weekly", "宁德时代", "300750.SZ"), ("cyp_weekly", "长江电力", "600900.SH"),
           ("shenhua_weekly", "中国神华", "601088.SH"), ("maotai_weekly", "贵州茅台", "600519.SH"),
           ("ptr_weekly", "中国石油", "601857.SH")]
for sub, name, code in A_ORDER:
    j = A(sub)
    q, v, h = j["quote"], j["valuation"], j["valuation_history_5y"]
    rows.append(dict(name=name, code=code, px=q["close"], cur="CNY", wtd=q["wtd_pct"],
                     mtd=q["mtd_pct"], ytd=q["ytd_pct"], pe=f"{v['pe_ttm']}x",
                     pct=f"{h['pe_ttm_percentile_now']}%", low=q["low_52w"], high=q["high_52w"],
                     action=CALLS[code][0], note=CALLS[code][1]))

QD = rows[0]  # 基准日取缓存一致
qdate = A("catl_weekly")["quote"]["trade_date"]

tr = "\n".join(
    f"""<tr>
<td class="nm">{esc(r['name'])}<span class="code">{r['code']}</span></td>
<td class="num">{r['px']}<span class="unit">{r['cur']}</span></td>
<td class="num {cls(r['wtd'])}">{r['wtd']:+.2f}%</td>
<td class="num {cls(r['mtd'])}">{r['mtd']:+.2f}%</td>
<td class="num {cls(r['ytd'])}">{r['ytd']:+.2f}%</td>
<td class="num">{r['pe']}</td>
<td class="num">{r['pct']}</td>
<td class="num dim">{r['low']} – {r['high']}</td>
<td class="act">{esc(r['action'])}</td>
<td class="note">{esc(r['note'])}</td>
</tr>""" for r in rows)

html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>核心持仓周度更新 {D}</title>
<style>
:root{{--bg:#faf7f1;--card:#ffffff;--ink:#22201c;--dim:#7a7368;--line:#e7e0d3;--up:#c0392b;--down:#1e8449;--accent:#8a6d3b}}
*{{box-sizing:border-box}}
body{{margin:0;padding:28px;background:var(--bg);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif;line-height:1.6}}
.wrap{{max-width:1360px;margin:0 auto}}
h1{{font-size:26px;margin:0 0 6px}}
.sub{{color:var(--dim);font-size:13px;margin-bottom:22px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px;margin-bottom:26px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px}}
.card h3{{margin:0 0 8px;font-size:15px;color:var(--accent)}}
.card p{{margin:0;font-size:13.5px;color:#3c3830}}
.badge{{display:inline-block;font-size:11px;padding:2px 8px;border-radius:20px;margin-bottom:6px}}
.b-red{{background:#fdeceb;color:#c0392b}} .b-org{{background:#fdf3e3;color:#a06a12}}
.b-grn{{background:#eaf6ee;color:#1e8449}} .b-blu{{background:#e8f0fb;color:#2a5c9a}}
table{{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden;font-size:13px}}
th{{background:#f3ede1;text-align:left;padding:10px 12px;font-weight:600;border-bottom:1px solid var(--line);white-space:nowrap}}
td{{padding:10px 12px;border-bottom:1px solid #f1ece2;vertical-align:top}}
tr:last-child td{{border-bottom:none}}
tr.hl td{{background:#fffbf2}}
.nm{{font-weight:600;white-space:nowrap}} .code{{display:block;font-weight:400;color:var(--dim);font-size:11px}}
.num{{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}}
.up{{color:var(--up)}} .down{{color:var(--down)}} .flat{{color:var(--dim)}} .dim{{color:var(--dim)}}
.unit{{font-size:10px;color:var(--dim);margin-left:3px}}
.act{{white-space:nowrap;font-size:12.5px}} .note{{font-size:12.5px;color:#5a5449;min-width:300px}}
.foot{{margin-top:20px;font-size:12px;color:var(--dim)}}
h2{{font-size:17px;margin:26px 0 12px}}
</style></head><body><div class="wrap">
<h1>核心持仓周度更新 · {D}（12 只）</h1>
<div class="sub">行情基准 <b>{qdate} 收盘</b>（A/H 同日）｜ HKD/CNY = {FX}（{FX_DATE} SAFE 中间价）｜
数据源：Tushare Pro（A股 5 只）+ AkShare/东财（港股 7 只，人民币计价者 PE/PB 经汇率校正）</div>

<h2>本周七项变化</h2>
<div class="cards">
<div class="card"><span class="badge b-red">🔴 双触发恢复</span><h3>中国神华：PE 20.2479x 重回 20x 上方 + 价 50.44&gt;47，减仓从「仅价线」升回「双触发」</h3>
<p>50.44 周 <b>+1.57%</b>、放量 1.65。上周刚因 PE 19.9348x &lt; 20x 降级为「仅价线」，<b>本周 PE 回到 20.2479x，双触发一周内正式恢复</b>——上周写的「20x 对应 49.82，只差 0.33%，一有反弹即恢复」被兑现。<b>关键是这次驱动不同</b>：秦皇岛 Q5500 <b>1,027 元（较 12-04 +13 元 / +1.3%）</b>，环渤海库存 2,519.6 万吨（同比 -12.22%）、调出量环比 -27.42%，<b>煤价与股价同向</b>，不再是 11-21 那次「煤价跌而股价涨」的纯资金推动 → 对减仓纪律是「更该执行」。PE 5 年分位 <b>97.7%</b>、现价高于乐观 TP 49.7 达 <b>+1.5%</b>。执行：未减者本周减 1/3–1/2。</p></div>
<div class="card"><span class="badge b-red">🔴 油价跌破重估线</span><h3>中国石油：布伦特 84.77 美元跌破报告 85 美元阈值，FCF/EV 由 8.8% 降至约 7.3%</h3>
<p>12.06 周 <b>-3.21%</b>（十二只最弱）、放量 1.23 跌破 MA20/MA60。<b>布伦特 12-11 单日 -6.0% 至 84.77 美元、WTI 77.20（-5.75%），11 月以来累跌超两成</b>（新华社）。报告原文：「若跌破 85 美元需按新油价重估中性 TP 10.36 元」——<b>本周已触发</b>（84.77，差 -0.27%）。按报告自身锚点（90–95 美元→FCF 2,000 亿+ / FCF/EV 8.8%；70 美元→1,000 亿 / 4.4%）线性插值：<b>FCF ≈ 1,650 亿、FCF/EV ≈ 7.3%</b>（估算非指引）。三条减仓条件仍全解除（价&lt;12.90、PB 1.3522&lt;1.55、股息 4.23%&gt;4%）。<b>A/H 折价 34.94%、H PB 0.880 破净、税后股息 5.20% → H 仍优于 A</b>。风险「油价跌破 80」已从远端移到近端（-5.6%）。</p></div>
<div class="card"><span class="badge b-org">🟠 换锚 · 赔率反转</span><h3>泡泡玛特：12-12 新报告把概率加权下调到 123.2，现价反成溢价 +9.2%</h3>
<p>134.50 周 +1.74%（平量 1.11）。同目录 <b>`泡泡玛特_09992_深度调研_202612.md`（12-12 全量重写）</b>把 2026 净利预测下调 <b>9% 至 80 亿</b>、买入线下移至 <b>≤100</b>、三情景 TP <b>184.1 / 119.6 / 69.4</b>、<b>概率加权 123.2</b>。→ 上周「加权 141 高于现价、赔率略偏正」的结论<b>随新锚作废</b>：现价高于加权 <b>+9.2%</b>。PE(TTM) 11.59x 看似便宜，但 <b>2026E PE 18.3→19.18x、FCF/EV 4.65%→3.70%</b> = <b>连续第二年「越跌越贵」</b>。新证据：双 11 盲盒品类 <b>+30%</b> 而公司中国线上 <b>-45%~-50%</b> → 问题从「IP 周期」迁移到「份额流失」。三个买入条件零满足。</p></div>
<div class="card"><span class="badge b-grn">🟢 政策 + 免签</span><h3>携程：周 +10.14% 突破买入区上沿 330，PB 由 0.99 回到 1.08、破净消失</h3>
<p>341.00 周 <b>+10.14%</b>、缩量 0.79，站上 MA20/MA60。三条催化均可查证：<b>12-01 外交部宣布 49 国单方免签延长至 2028-12-31</b>；元旦/跨年搜索热度<b>月环比 +284%</b>、元旦出境机票预订<b>环比近 20 倍</b>；<b>中央经济工作会议点名「文旅康养」</b>并扩内需列首要问题；12-10 单日 +4.61% 领涨恒指成份股。<b>但管理层指引未变</b>（Q4/Q1 更差、拐点 2027H2）→ L 型不是 V 型，政策对冲 ≠ 拐点提前。Non-GAAP PE 10.26x、PB 1.08x（<b>破净结束，最硬的安全垫消失</b>）。现价高出买入区上沿 <b>+3.33%</b> → 1/3 仓不动、不在 341 加。</p></div>
<div class="card"><span class="badge b-org">🟠 称重机动了一点</span><h3>贵州茅台：PE 越 23x、距 52 周高点仅 -1.66%，但批价原箱一周 +30 元</h3>
<p>1,542.00 周 <b>+1.92%</b>、距 52 周高点 1,568 仅 <b>-1.66%</b>。<b>PE 23.46x 连续第四周 &gt;22x 且越过 23x</b>（22x 门槛价 1,445.94，现价 +6.64%）。驱动与上周不同：上周是「钱」（分红 320 亿、大摩 TP 1,800），<b>本周是「政策 + 动销」</b>——中经会扩内需、12 月白酒动销环比改善、<b>头部名酒库存压缩至约两个月</b>。<b>批价：26 年飞天原箱 1,665→1,695（周 +30 元 / +1.8%），散瓶 1,675 持平</b> → 四周来第一次「称重机也动了」，但仅「不再恶化」而非「超预期」。PB 7.11x（分位低位）为唯一缓冲 → 不减持、不加仓，加回区 1,250–1,350。</p></div>
<div class="card"><span class="badge b-org">🟠 政策 + 促销</span><h3>蜜雪集团：周 +15.11% 放量 2.68 领涨十二只，但三项核验仍零数据</h3>
<p>186.60 周 <b>+15.11%</b>（十二只最强）、<b>量能 2.68（最高）</b>，一举收复 MA20/MA60。<b>12-07 单日 +7.83%</b>：政治局会议提「扩内需 + 就业优先」，叠加 12 月茶饮密集大促（沪上阿姨/茶百道买一送一、蜜雪抽奖派券、霸王茶姬 419 万张券、古茗全国买一送一）+ 雪王冬日限定周边。真 TTM PE 10.95x。<b>但这是政策 + 促销，不是单店模型验证</b>：买一送一本质是降价换量，对加盟商毛利负向；三项核验（加盟商净开店 / 海外门店 / 分红回购）<b>连续第四周零数据</b>。现价 186.60 仍在买入区 &lt;200 内（-6.7%）但已从低点 +20.78% → <b>不在放量上涨里建仓</b>。</p></div>
<div class="card"><span class="badge b-blu">🔵 买点被时间成本吃掉</span><h3>美团：一周 +12.43% 把「距买线 3.15%」拉回 15.97%，赔率由正转负</h3>
<p>71.90 周 <b>+12.43%</b>（十二只第二强）、12-11 单日 <b>+6.13%</b> 放量 1.50。驱动是纯政策 β：<b>中央经济工作会议把「培育和激发内需潜力」列为 2027 年首要问题</b>，美团作为内需代表标的获资金集中关注（大华继显）。<b>现价由「低于三情景加权 66.4 达 -3.8%」翻为「高于 +8.3%」，赔率方向一周内反转</b>；PB 2.52x 离开历史下限 2.22x。<b>12-12 Keeta 专项报告</b>量化巴西天花板（月单量 1.2 亿 = 中国 4%、iFood 已占 80%），结论「<b>海外 = 市值 1.4%–2.1%，市场定价没有错</b>」，并指出原文两处 10 倍单位笔误、漏算 10 亿美元资本回收 → 买入区间<b>不上移</b>（≤62 / ≤56）。</p></div>
</div>
<h2>十二只总览</h2>
<table><thead><tr>
<th>标的</th><th>收盘</th><th>本周</th><th>本月</th><th>YTD</th><th>PE_TTM</th><th>5年PE分位</th><th>52周区间</th><th>本周结论</th><th>要点</th>
</tr></thead><tbody>
{tr}
</tbody></table>

<div class="foot">
本周市场环境（网页查实，2026-12-07 ~ 12-11）：<b>「政策定调周」</b>。最大变量是 <b>12-07 政治局会议 + 12-09~10 中央经济工作会议</b>——会议把「实施扩大内需战略和就业优先战略摆在突出位置」，并把「<b>培育和激发内需潜力</b>」列为 2027 年要把握的<b>重大问题之首</b>；财政「更加积极<b>有效</b>」（新增"有效"二字）、货币「<b>适度宽松</b>，综合运用降准降息」；消费端点名「优化消费品以旧换新、<b>零售业创新提升工程</b>、<b>文旅康养</b>、银发经济、体验消费」。<br>
<b>港股</b>：恒指周 <b>-0.20% 收 22,227.41</b>（12-11 单日 -0.88%，<b>盘中下探 21,892.99 创年内新低</b>，尾盘收窄）、恒生科技周 <b>+2.63% 收 3,560.25</b>、国企指数 <b>+1.0% 收 7,533.42</b>——「先扬后抑、结构分化」，资金从 AI 硬件/黄金有色切向<b>内需消费</b>。12-11 单日：美团 <b>+6.13%</b>、海尔智家 +4.36%、三大航 +4%~+6%，而 AI 硬件链集体重挫（罗博特科 -10.51%、华虹 -4.93%、兆易 -4.67%），诱因为 Nscale 暂停西弗吉尼亚数据中心、Rowan 暂停得州项目、Blue Owl 搁置 Stack 亚太出售 → AI 基建融资可持续性受质疑。12-09 立法会通过基金/家办/附带权益税优（2025/26 课税年度起）。<br>
<b>A 股</b>：沪指周 <b>+0.29% 收 3,629.10</b>、深成指 +0.4%、创业板指 <b>-1.58% 收 2,316.96</b>；12-11 沪指 -0.65%、创业板 -0.96%、成交 <b>1.71 万亿</b>，31 个申万一级行业 20 个上涨——<b>酒店餐饮 +2.27%、小家电 +4.87%、轻工制造 +1.31%、社会服务 +1.30%、煤炭 +0.76%</b>，半导体/通信服务承压；两融余额三连增。<br>
<b>分母端（本周最重要的一条宏观）</b>：美联储 <b>12-09 加息 25bp 至 4.00–4.25%</b>（12 票全票通过、9 月以来第二次），<b>点阵图显著超预期鹰派</b>——18 名官员中 <b>17 人预计 2027 年还要加息</b>（9 人两次、8 人三次），2027 年底利率中值 4.1%→<b>4.6%</b>、2028 年底 3.9%→4.1%，<b>降息预期后移至 2028 年</b>；美股当日先跳水后基本收平。→ <b>折现率抬升 + 降息后移 = 长久期成长股的分母端压力被重新定价</b>，这正是「内需/高股息」相对「AI 硬件/远期成长」占优的宏观背景，也是本周美团/蜜雪/携程暴涨、长电/中石油下跌的同一枚硬币。<br>
<b>商品</b>：<b>布伦特 12-11 单日 -6.0% 至 84.77 美元（WTI 77.20，-5.75%），11 月以来累跌超两成</b>——已跌破中石油报告 85 美元重估线；<b>秦皇岛 Q5500 1,027 元/吨（12-11，较 12-04 +13 元 / +1.3%）</b>，环渤海库存 2,519.6 万吨（同比 -12.22%）、调出量环比 -27.42%；茅台 26 年飞天原箱 <b>1,695 元</b>（12-12，周 +30 元）、散瓶 1,675（持平）。<br>
<br>
下周关键日程：<b>无重要财报</b>（A 股年报预告窗口在 1 月，港股 12 月下旬进入圣诞/元旦低成交期）；<b>12-18 前后为中央经济工作会议落地细则与“十五五”109 项重大工程的项目清单观察窗</b>；美联储 2027 年 1 月再加息概率已被 ING 列为“越来越高”，<b>1 月议息是下一个分母端闸门</b>。逐日盯四条线：<b>长电 32.03（24x）、中石油 13.82（PB 1.55）、神华 47（价线）/49.82（PE 20x，已越线）、腾讯 333（52 周低点）</b>；<b>美团 62 / 携程 330 / 泡泡玛特 100 / 蜜雪 165</b> 是四个近端观察位。<br>
<br>
数据纪律：全部行情/估值数字由本脚本回读缓存 JSON 计算（<code>cache/{{hk,catl,cyp,shenhua,maotai,ptr}}_weekly/metrics.json</code> + <code>ptr_weekly/h_quote.json</code>）；「本周结论」与「要点」为人工复核后写入。口径说明（12-12 实测）：①A 股五只 daily_basic 的 PE_TTM 均已含 Q3（宁德 10.8873x、长电 22.9593x、神华 20.2479x、茅台 23.4616x、中石油 11.9144x），与上周 PE 之比恰等于价格之比 → <b>分母未变、无滞后重算</b>；神华约 6% 差异为 2026 资产注入重述口径差，沿用 daily_basic 并注明；②港股人民币计价者 PE/PB 经 fx_adj 校正（<b>HKD/CNY 0.85653 @12-11</b>），港交所（HKD 列报）免校汇；③<b>看板 PE 列优先读 <code>pe_override.json</code></b>：腾讯 11.42x、港交所 25.90x、泡泡玛特 11.59x（新锚 TTM）、蜜雪 10.95x、携程 10.26x（Non-GAAP）、腾讯音乐 12.47x —— 接口 EPS 分别滞后 Q3 / 中报 / FY2025；④美团 PE 为负（TTM 亏损），看 PB 2.52x 与 PS 0.94x；⑤泡泡玛特「PE 11.59x」是 TTM（至 2026H1）而「2026E PE 19.18x」才是决策口径，两者不可混用；⑥中石油 H 股两口径：DPS 0.5100 元 ÷ H 股折人民币 7.846 元 = 税前 <b>6.50%</b>，×0.8 = 港股通税后 <b>5.20%</b>；⑦携程锚已对齐<b>第四版 202612</b>（12-02），买入 285–330 / 合理 370–435 / 减仓 &gt;435；⑧泡泡玛特锚已对齐 <b>12-12 全量重写版 202612</b>（买入 ≤100、概率加权 123.2），上一版 202611 的 ≤105 / 合理 125–140 <b>作废</b>。<br>
生成脚本：<code>06_工具与代码/tushare_tools/gen_weekly_board.py</code>（追加脚本 <code>append_weekly_20261212.py</code>））
</div>
</div></body></html>"""


open(out, "w", encoding="utf-8").write(html)
print("WROTE", out, len(html), "bytes; rows =", len(rows))
