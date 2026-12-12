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
                "334.40 周 -5.00%、跌回 52 周低点区（距 333.00 仅 +0.42%）；PE 自算 10.99x 为本轮最低，375 重仓线已在 -10.83% 上方；12-02 混元 Hy4 单日 Token 破 100 万亿是先行指标而非收入；Q3 的 capex 814 亿 / FCF -691 亿 / 净负债 137 亿三项未变 → 不加仓纪律不解除"),
    "3690.HK": ("🟡 观察（买入候选）· 距 ≤62 买线 +3.15%",
                "63.95 周 -5.75%，把 11-27 财报日 +8.21% 的涨幅完整吐回；PB 2.05x（新报告口径）再破历史下限、PS 0.835x；现价已低于三情景加权 66.4（-3.8%）、仅比折现 59.9 贵 6.8% → 赔率重新转正；≤62 首仓 1/3、≤56 加至 2/3"),
    "09992.HK": ("⏸️ 观察 · 不买入",
                 "132.20 周 -6.37% 十二只最弱、缩量 0.79；已回落到新报告合理区间 125–140 中部，2026E PE 17.13x；12-03 回购 37 万股 / 4,907.67 万港元（年内累计 31 次 / 30.75 亿），日回购仅当日成交额 9.2% → 象征>托底；买入区 ≤105 仍在 -20.6% 之外，四条升级条件零满足"),
    "0388.HK": ("🟡 持有",
                "362.20 周 -0.33%（恒指 -1.86%、恒科 -4.64% 下最抗跌之一）；自算 TTM PE 26.28x；本周主板日均成交约 2,290 亿（12-04 单日 2,554.31 亿），上周「ADT 失速」的担心未发生；距加仓线 325 仍有 +11.45%；12-07 恒指季度调仓生效"),
    "2097.HK": ("🟡 观察 · 不追高",
                "162.10 周 -5.37%、量能 1.46 放量下跌 —— 上周「+3.63% / 量能 1.67 放量上涨」被完全反转，说明 171 附近承接的是短线资金；真 TTM PE 9.50x、PB 2.15x；三项核验（净开店/海外/分红）连续第三周零数据"),
    "9961.HK": ("🟢 买入候选（左侧分批）· 1/3 仓不加",
                "309.60 周 -1.78%，12-04 -3.55% / 量能 2.82x 为十二只最放量；Q3 收入 193 亿 +5% 超指引上限、Non-GAAP 净利 57 亿超预期 7%、OPM 31.9% → 崩塌论被证伪；但指引 Q4/Q1 更差、拐点 2027H2 → V 型论也被证伪；TTM Non-GAAP PE 9.31x、PB 0.98 破净、净现金 41.5%；买入区 285–330 / 合理 370–435，等 2027-02 Q4 再谈加仓"),
    "1698.HK": ("🟢 买入区内 · 不追高",
                "39.14 周 +0.62%（十二只唯一上涨），仍站 MA20/MA60；但 12-04 放量 -3.45% 吐掉大半涨幅；GAAP TTM PE 11.68x、经营性 5.3x、现金池 514.9 亿覆盖市值 50%；加仓条件（ARPPU 双位数 / IP 占比>35%）未满足 → 回落 36 下方再加"),
    "300750.SZ": ("🟡 分批建仓 · 观察期（单批暂不提速）",
                  "205.02 周 -5.03%、距 52 周低点 200.16 仅 +2.43%；PE 10.82x / 分位 0.1%、PB 2.45 / 0.1%、股息 4.05%；12 月锂电排产环比 -11.2%~-17.6%、摩通引则言称其自 9 月起下调月度生产安排 → 需求侧首次被量化下修，单批提至 1/3 暂不执行"),
    "600900.SH": ("🔴 接近减仓线 · 禁止加仓",
                  "31.15 周 -0.22%（12-04 +0.48%，科技杀跌、红利回摆）；PE 23.34x 连续第六周 >22x，距 24x 重算线 32.03 元 -2.74%；5 年 PE 分位 77.1%；股息 3.21%，债券替代逻辑不成立"),
    "601088.SH": ("🟡 单触发（价线）· 减仓 1/3、紧迫度降一级",
                  "49.66 周 -2.36%；PE 19.9348x 跌破 20x → 双触发降级为仅价线触发（价 49.66>47，第十周），但 20x 对应 49.82 只差 0.33%；煤价 1,016 元（周 +0.4%）基本原地而股价三周连跌；PE/PB 分位 96.4%/97.9%，价格已回到乐观 TP 49.7 下方"),
    "600519.SH": ("🟡 持有 / 停止追高（警示升级）",
                  "1,513.00 周 +2.76% 十二只最强、放量 1.42；PE 23.02x 越过 23x（22x 门槛价 1,445.93，现价 +4.64%）；驱动是 11-27 中期分红 320.02 亿（每股 25.60）+ 摩根大通上调超配 TP 1,800 + 券商转多，而批价 1,665–1,675 原地未动 → 投票机先动、称重机没动；PB 分位 14.0% 是唯一安全垫，不减持只停买，加回区下移 1,250–1,350"),
    "601857.SH": ("🟡 持有（减仓前哨解除）",
                  "12.46 周 -0.40%、缩量 0.72；三条减仓前置条件继续全部解除（价在 10.70–12.90 内、PB 1.3971x 距 13.82 线 -9.84%、股息 4.09%）；布油 91.63（周 -3.95%）而 A 股几乎不动 → 三周内第三次「油价与股价不同向」；A/H 折价 -34.36%（扩大 0.75pp）、H PB 0.917 破净、税前 6.24% / 税后 4.99% → H 仍优于 A"),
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

<h2>本周六项变化</h2>
<div class="cards">
<div class="card"><span class="badge b-grn">🟢 业绩证伪崩塌论、指引证伪 V 型论</span><h3>携程 Q3：收入 193 亿超指引上限、Non-GAAP 净利 57 亿超预期 7%，但拐点被推后到 2027H2</h3>
<p>Q3 净营收 <b>193.0 亿（+5%）</b>，超指引上限 188.5–189.5 亿；毛利率 <b>81.3%</b>、Non-GAAP 经营利润 61 亿、<b>OPM 31.9%</b>（超指引 31–31.5%）、Non-GAAP 归母 <b>57 亿</b>（超花旗 53 亿约 7%）；GAAP 归母 48 亿由亏转正（上季 -25 亿含 51.79 亿罚没）。<b>但电话会首次明确「Q4 2026 与 Q1 2027 监管冲击更明显、国内动能 2027H2 才改善」</b> → 基本面是 <b>L 型不是 V 型</b>。第四版（12-02）因此把「财报后加至 2/3」改为 <b>维持 1/3 不动</b>，等 2027-02 Q4。现价 309.60 在买入区 285–330 内，PB 0.98 破净、净现金覆盖市值 <b>41.5%</b>。</p></div>
<div class="card"><span class="badge b-blu">🔵 双触发降级</span><h3>中国神华：PE 19.93x 跌破 20x，减仓从「双触发」降为「仅价线」</h3>
<p>49.66 周 -2.36%，<b>PE_TTM 从 20.25x 降至 19.9348x，正式跌破 20x</b> → 按「PE&gt;20x 或 价&gt;47」的双条件口径，<b>PE 线解除、价线仍触发</b>（49.66&gt;47，连续第十周）。<b>但 20x 对应股价 49.82 元，现价只低 0.33%</b>——这条线仍在一步之遥。5 年 PE 分位 96.4%、PB 97.9%；煤价 <b>1,016 元（周 +0.4%）基本原地（1,016.25→1,012→1,016），股价三周连跌</b>（52.00→50.86→49.66），背离持续扩大；价格首次回到乐观 TP 49.7 下方。执行：未减者可现价减 1/3，反弹回 49.82 上方则恢复「立即减 1/3–1/2」。</p></div>
<div class="card"><span class="badge b-org">🟠 估值先行</span><h3>贵州茅台：周 +2.76% 最强、PE 越过 23x，但批价「一动没动」</h3>
<p>1,513.00（12-04 +1.89%）收复 1,500 关口，<b>PE 23.02x 越过 23x</b>（22x 门槛价 1,445.93，现价高 4.64%），距 52 周高点仅 -3.51%。三件驱动里两件是「钱」：<b>11-27 中期分红每股 25.60 元 / 合计 320.02 亿</b>（中期分红机制建立以来最高）+ <b>摩根大通上调至超配、TP 1,800</b>；一件是「预期」：券商集体转多。而 <b>26 年飞天批价 1,665–1,675 元周内持平</b>（渠道库存仅 7–10 天）。<b>股价是投票机、批价是称重机——本周投票机先动，称重机没动</b>。PB 分位 14.0% 是唯一安全垫 → 不减持、只停买，加回区下移 1,250–1,350。</p></div>
<div class="card"><span class="badge b-red">🔴 需求侧首次量化下修</span><h3>宁德时代：12 月锂电排产环比 -11.2%~-17.6%，摩通称其自 9 月起下调生产安排</h3>
<p>205.02 周 <b>-5.03%</b>，距 52 周低点 200.16 仅 <b>+2.43%</b>；PE 10.82x / 分位 0.1%、股息 4.05%。本周新增的是「量」而非「价」：<b>鑫椤 12-03 月报 12 月全市场锂电排产环比 -11.2%~-17.6%</b>（行业开工率 66.2%）；<b>摩根大通引则言咨询：宁德自 9 月起下调生产安排，Q4 前六大电池厂合计产量环比 -1%（往年同期 +20% 以上）</b>，两家头部 12 月三元计划产量同比 -29%；11 月新能源乘用车零售 118.9 万辆同比 -10%。「跌破 210 提单批额度」条款仍成立（205.02&lt;210），但理由已从「便宜」变成「便宜 + 需求下修」→ <b>单批暂不提速</b>，等 Q4 毛利率（≥21.5%）与 Q4 出货两个数据点。</p></div>
<div class="card"><span class="badge b-red">🔴 跌回最低区</span><h3>腾讯控股：周 -5.00% 收 334.40，距 52 周低点只剩 0.42%，PE 10.99x 本轮最低</h3>
<p>12-01 起四连跌（-2.56% / -1.43% / -0.93% / -2.17%），12-04 收 <b>334.40</b>、盘中 334.20，<b>52 周低点 333.00 就在脚下（+0.42%）</b>；量能比 <b>0.88 = 缩量阴跌、无人接盘</b>，比放量杀跌更消磨。唯一的公司层面正面证据是 <b>12-02 混元 Hy4 单日 Token 调用破 100 万亿</b>——先行指标而非收入（算力成本同步上升），同日南向净卖出 2.23 亿。PE（含 Q3 自算）<b>10.99x</b>、PB 2.25x，375 重仓线已在 -10.83% 上方 → <b>赔率是 2026 年最厚的一刻，但 8a 机械纪律（利润率连续两季下滑）仍未裁决</b>，纪律优先于价格。</p></div>
<div class="card"><span class="badge b-org">🟠 赔率转正</span><h3>美团：一周吐回 Q3 全部涨幅，PB 2.05x 再破历史下限，距买线只剩 3.15%</h3>
<p>63.95 周 <b>-5.75%</b>（十二只第二弱），把 11-27 财报日 +8.21% 的涨幅完整吐回——市场不认可「Q3 一次转正 = 趋势反转」。<b>PB 2.05x（新报告口径）再破历史下限、PS 0.835x</b>；现价已<b>低于三情景加权 66.4（-3.8%）</b>、仅比折现 59.9 贵 6.8% → 两周内第二次方向变化，钟摆从「合理偏贵」回到「合理偏便宜」。但净现金 21.8%、核心商业 OPM 7.9%→7.3%、份额 4:6 三项未改善，<b>不构成强买入条件</b>。执行：≤62 首仓 1/3、≤56 加至 2/3。</p></div>
</div>
<h2>十二只总览</h2>
<table><thead><tr>
<th>标的</th><th>收盘</th><th>本周</th><th>本月</th><th>YTD</th><th>PE_TTM</th><th>5年PE分位</th><th>52周区间</th><th>本周结论</th><th>要点</th>
</tr></thead><tbody>
{tr}
</tbody></table>

<div class="foot">
本周市场环境（网页查实，2026-11-30 ~ 12-04）：<b>「港股四连跌、A 股高低切换」</b>。港股恒指周 <b>-1.86% 收 22,272.52</b>（周内四连跌、12-04 单日 -1.17%）、恒生科技周 <b>-4.64% 收 3,469.14</b>、国企指数 -2.42% 收 7,459.12；12-04 主板成交 <b>2,554.31 亿港元</b>（本周日均约 2,290 亿）。成因：11 月底政策利好边际消化 + 科网业绩期后观望 + <b>恒生系列指数季度检讨 12-04 收市后实施、12-07 生效</b>（恒科扩容纳入 AI 与先进制造，被动换仓放大波动）；盘面高低切换——PCB/光通信/加密/黄金回调（长飞 -12.34%、建滔积层板 -11.09%），啤酒/银行/水务防御走强，MINIMAX（周 +41.14%，2.74 万亿参数 M4）与康方生物（+51.31%）逆势。A 股沪指周 <b>+0.34% 收 3,618.69</b>、深成指 -1.04%、创业板指 <b>-3.68% 收 2,354.09</b>；12-04 单日沪指 -1.24%、创业板 -4.48%，沪深北成交 <b>2.04 万亿（放量约 4,000 亿）</b>、涨跌家数 460:5,096，诱因为「输入性风险」：<b>OpenAI 2026Q4 营收较内部目标低近 20%</b> 传闻、日韩科技股重挫、非农前降仓；资金抱团银行/白酒/家电，<b>茅台收复 1,500 元</b>（中金：白酒调整已近尾声）。分母端：<b>12-08/09 议息、CME 加息 25bp 定价 96.9%</b>；美 <b>11 月非农 -0.6 万（预期 +9 万）</b>、失业率 4.0%，9/10 月合计下修 7.8 万；美元指数 104.899。商品：<b>布伦特 91.63 美元（12-04 -1.41%，周 -3.95%）</b>、WTI 83.15（美伊磋商积极信号 + EIA 库存四连累 + IEA 预计 Q4 过剩 170 万桶/日）；<b>秦皇岛 Q5500 1,016 元（12-03，周 +0.4%）</b>；<b>碳酸锂 LC2701 85,340 元（12-04 -3.98%，周 +1.33%）</b>、氢氧化锂 73,760 元创上市新低。<br>
下周关键日程：<b>12-08/09 FOMC</b>（加息 96.9% 定价，分母端最大压制）；<b>12-07 恒指季度调仓生效</b>（被动换仓，成分股波动放大）；A 股进入年报预告前空窗，12 月下旬业绩预告窗口是风险点。逐日盯三条线：<b>长电 32.03（24x）、中石油 13.82（PB 1.55）、神华 49.82（PE 重回 20x）</b>；腾讯 333（52 周低点）与美团 62（买入线）是本周最近的两个触发位。<br>
<br>数据纪律：全部行情/估值数字由本脚本回读缓存 JSON 计算（<code>cache/{{hk,catl,cyp,shenhua,maotai,ptr}}_weekly/metrics.json</code> + <code>ptr_weekly/h_quote.json</code>）；「本周结论」与「要点」为人工复核后写入。口径说明（12-05 实测）：①A 股五只 daily_basic 的 PE_TTM 均已含 Q3（宁德 10.8177x、长电 23.3414x、神华 19.9348x、茅台 23.0204x、中石油 12.3096x），无滞后重算；神华约 6% 差异为资产注入重述口径差，沿用 daily_basic 并注明；②港股人民币计价者 PE/PB 经 fx_adj 校正（<b>HKD/CNY 0.85596 @12-04</b>），港交所（HKD 列报）免校汇；③<b>看板 PE 列优先读 <code>pe_override.json</code></b>：腾讯 10.99x、港交所 26.28x、蜜雪 9.50x、携程 9.31x（Non-GAAP）、腾讯音乐 11.68x —— 接口 EPS 分别滞后 Q3 / 中报 / FY2025；④美团 PB 2.05x 为 11-27 新版报告口径（市值 3,948.9 亿 HKD），缓存 fx_adj 2.24x 用 FY2025 BPS，两者差 0.19x 属分母口径差；⑤泡泡玛特 2026E PE 17.13x = 138.75 ÷ (88 亿 ÷ 13.3178 亿股)；⑥中石油 H 股股息率两口径：DPS 0.5100 元 ÷ H 股折人民币 8.1787 元 = 税前 6.24%，×0.8 = 港股通税后 4.99%；⑦携程锚已对齐 <b>第四版 202612</b>（12-02，Q3 落地），买入区 285–330 / 合理 370–435 / 减仓 &gt;435。<br>
生成脚本：<code>06_工具与代码/tushare_tools/gen_weekly_board.py</code>（追加脚本 <code>append_weekly_20261205.py</code>）
</div>
</div></body></html>"""


open(out, "w", encoding="utf-8").write(html)
print("WROTE", out, len(html), "bytes; rows =", len(rows))
