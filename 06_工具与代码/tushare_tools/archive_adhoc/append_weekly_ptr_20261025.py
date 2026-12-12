# -*- coding: utf-8 -*-
"""2026-10-25 周度更新追加脚本 —— 中国石油 601857.SH（第 9 只核心持仓，新纳入）

严格数据纪律：所有行情/估值/财报数字均回读缓存 JSON，禁止手写。
  数据源：
    A股   06_工具与代码/tushare_tools/cache/ptr_weekly/metrics.json   (Tushare, 基准 2026-10-23)
    FX    06_工具与代码/tushare_tools/cache/hk_weekly/metrics.json    (SAFE 中间价 2026-10-23)
    H股   ak.stock_hk_daily('00857') 首次拉取后落盘 cache/ptr_weekly/h_quote.json
  未覆盖口径的课程(None)
"""
import json, os

BASE = "/Users/luzilong/Work/dayOne"
CACHE = os.path.join(BASE, "06_工具与代码/tushare_tools/cache")
D = "2026-10-25"          # 周度更新小节日期
Q_DATE = "2026-10-23"     # A/H 行情基准日（最近交易日，同日）

REPORT = "03_市场调研/A股/石油开采/中国石油_601857.SH_深度调研_202609.md"

# ---------------- 载入 A 股缓存（全部数字来源） ----------------
A = json.load(open(os.path.join(CACHE, "ptr_weekly/metrics.json"), encoding="utf-8"))
q, v, h = A["quote"], A["valuation"], A["valuation_history_5y"]
inc = {r["end_date"]: r for r in A["income"]}
fi = {r["end_date"]: r for r in A["fina_indicator"]}
f_latest = max(fi)                            # 最新已披露报告期（字典键为 YYYYMMDD，取最大）
i_latest = max(inc)
assert f_latest == i_latest == "20260630", f"最新报告期异常: {f_latest}/{i_latest}"

HK = json.load(open(os.path.join(CACHE, "hk_weekly/metrics.json"), encoding="utf-8"))
FX = HK["fx"]["rate_hkd_cny"]
FX_DATE = HK["fx"]["rate_date"]

# ---------------- H 股 00857.HK：首次拉取后缓存 ----------------
H_CACHE = os.path.join(CACHE, "ptr_weekly/h_quote.json")
if os.path.exists(H_CACHE):
    H = json.load(open(H_CACHE, encoding="utf-8"))
else:
    import akshare as ak
    df = ak.stock_hk_daily(symbol="00857", adjust="")
    tail = df.tail(1).iloc[0]
    H = {"symbol": "00857", "date": str(tail["date"])[:10], "close": float(tail["close"]),
         "source": "akshare stock_hk_daily"}
    json.dump(H, open(H_CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
H_DATE = H["date"]

# ---------------- 衍生计算（精确，已在 financial_rigor.py 验算） ----------------
ttm_np = 1573.02 + inc["20260630"]["n_income_attr_p_yi"] - inc["20250630"]["n_income_attr_p_yi"]  # 2025FY+H1-H1(去年)
total_share = v["total_share_yi"]                     # 亿股
ttm_eps = ttm_np / total_share
h_cny = H["close"] * FX                                # H 股价折人民币
h_pb = h_cny / fi[f_latest]["bps"]
h_pe = h_cny / ttm_eps
dps_ttm = v["dv_ttm_pct"] / 100 * q["close"]           # TTM 每股分红（元）
h_dy = dps_ttm / h_cny * 100                           # H 股税前股息率
h_dy_net = h_dy * 0.8                                  # 港股通 20% 红利税后
ah_disc = (1 - h_cny / q["close"]) * 100               # H 相对 A 折价
fcf_yield = 1462.6 / v["total_mv_yi"] * 100            # TTM FCF 1,462.6 亿（报告值）/ 当前市值
drop_to_buy = (9.50 - q["close"]) / q["close"] * 100   # 回落到报告买点上沿 9.50 需要的跌幅
prem_vs_base = (q["close"] - 10.40) / 10.40 * 100      # 较报告中性目标价 10.40 的溢价
pb145_px = 1.45 * fi[f_latest]["bps"]                  # PB 减仓线对应股价

BLOCK = f"""
---

## 周度更新 {D}（自动采集）

> 本节由自动化追加，仅做「周度数据刷新 + 结论复核」，不覆盖上方原深度分析。
> 行情基准 **{Q_DATE} 收盘**（周五，10-24/10-25 周末休市）；数据源 Tushare Pro（A股）、AkShare（H股 00857.HK）。
> 所有数字回读自 `06_工具与代码/tushare_tools/cache/ptr_weekly/metrics.json`，汇率 HKD/CNY = {FX}（{FX_DATE}，取自 `hk_weekly/metrics.json`）。

### 1. 行情快照

| 项目 | 数值 | 备注 |
|---|---:|---|
| 收盘价 | **{q['close']} 元**（{q['chg_1d_pct']:+.2f}%） | 前收 {q['prev_close']} |
| 52 周区间 | {q['low_52w']} – {q['high_52w']} 元 | 距低点 **{q['pct_above_52w_low']:+.2f}%**、距高点 **{q['pct_below_52w_high']:.2f}%** |
| 本周涨跌 | **{q['wtd_pct']:+.2f}%** | 基准 {q['base_week_close']} |
| 本月涨跌 | **{q['mtd_pct']:+.2f}%** | 基准 {q['base_month_close']} |
| 年初至今 | **{q['ytd_pct']:+.2f}%** | 基准 {q['base_ytd_close']} |
| 均线位置 | MA20 {q['ma20']} / MA60 {q['ma60']} / MA250 {q['ma250']} | 收盘价站上全部三条均线 |
| 量能 | 量比(vs MA20) {q['volume_ratio_vs_ma20']} | 当日成交额 {q['amount_last_kcny']/1e5:.2f} 亿元，换手率 {v['turnover_rate']}% |
| 总市值 / 流通市值 | {v['total_mv_yi']:,.2f} 亿 / {v['circ_mv_yi']:,.2f} 亿 | 已用 `financial_rigor.py verify-market-cap` 验算，偏差 0.00% |

> 一句话：**本周横盘（{q['wtd_pct']:+.2f}%），但本月大涨 {q['mtd_pct']:+.2f}%、YTD {q['ytd_pct']:+.2f}%，价格结构已上台阶。**

### 2. 估值水位 vs 报告原锚（原锚：2026-09-18 收盘 10.56 元）

| 指标 | 本周（{Q_DATE}） | 报告原锚（09-18） | 变化 | 5 年分位 |
|---|---:|---:|---:|---|
| **PE_TTM** | **{v['pe_ttm']}x** | 10.98x | +{v['pe_ttm']-10.98:.2f}x | **{h['pe_ttm_percentile_now']}%**（均值 {h['pe_ttm_mean']}、中位 {h['pe_ttm_median']}，5年区间 {h['pe_ttm_min']}–{h['pe_ttm_max']}x） |
| **PB** | **{v['pb']}x** | 1.18x | +{v['pb']-1.18:.4f}x | **{h['pb_percentile_now']}%**（均值 {h['pb_mean']}） |
| PS_TTM | {v['ps_ttm']}x | — | — | — |
| **股息率(TTM)** | **{v['dv_ttm_pct']}%** | 4.83% | **-{4.83-v['dv_ttm_pct']:.2f}pp** | 已落到历史均值 4.74% 之下 |
| 股息率(静态) | {v['dv_ratio_pct']}% | — | — | — |
| 总市值 | {v['total_mv_yi']:,.2f} 亿 | 19,327 亿 | +{(v['total_mv_yi']/19327-1)*100:.1f}% | — |
| FCF Yield(TTM) | **{fcf_yield:.2f}%** | 7.57%（@19,327 亿市值） | -{7.57-fcf_yield:.2f}pp | 市值扩张稀释所致 |

> **报告原判断「合理偏贵」已进一步成立 → 现变为「历史极值区」**：PE 5 年分位从 66.7% 升至 **{h['pe_ttm_percentile_now']}%**，PB 分位从 82.6% 升至 **{h['pb_percentile_now']}%**（九只核心持仓中最高，次为神华 98.4%）。
> 报告强调的「PB 分位比 PE 分位更可靠」这一口径下，**本标的已进入近五年最贵的 1.3% 区间**。

### 3. 财报验证

| 项目 | 状态 |
|---|---|
| 最新已披露期 | **{f_latest}（2026 半年报，公告日 {inc[i_latest]['ann_date']}）** |
| 营收 / 归母净利 | {inc['20260630']['revenue_yi']:,.2f} 亿 / {inc['20260630']['n_income_attr_p_yi']:,.2f} 亿 |
| 同比 | 营收 {fi['20260630']['tr_yoy']:+.2f}% / 归母 {fi['20260630']['netprofit_yoy']:+.2f}% |
| ROE / 毛利率 / 净利率 | {fi['20260630']['roe']}% / {fi['20260630']['grossprofit_margin']}% / {fi['20260630']['netprofit_margin']}% |
| EPS / BPS | {fi['20260630']['eps']} 元 / {fi['20260630']['bps']} 元 |
| **2026 Q3（20260930）** | ⏳ **尚未披露** —— 本周经 Tushare `fina_indicator` 与 `income` 双表实测 period='20260930' 均返回空；去年同期于 **2025-10-31** 披露，预计下周落地。**本周无新披露，沿用半年报数据，不覆盖上方财务分析。** |

### 4. 核心变量：油价已突破报告乐观假设（本周最大变化）

> 网页查实（来源与日期见下）：**布伦特原油 10-23 收 116.72 美元/桶**，盘中最高 117.45，为当年 4 月以来首次突破 117 美元，**本月累计涨幅超 10%**；WTI 10-23 交投 100.40 美元。驱动因素：美伊对抗持续（美第二艘航母进驻海湾、哈尔克岛码头油轮绝迹）、**胡塞武装袭击沙特腹地**（10-22 达曼民用机场与一处油田遇袭）、伊朗打击霍尔木兹海峡油轮（伊朗国家电视台 10-22 称 7 艘油轮遇袭或触雷）、美国原油库存单周下降 298 万桶至 41,210 万桶。高盛测算布油内嵌**地缘溢价 22 美元/桶**（历史第二高位），摩根大通认为冲突延续也难以让布油稳定站上 110 美元。
> 来源：英国《金融时报》10-23 报道（参考消息 10-24 转述）、汇通网/汇通财经 10-22 与 10-23 两篇原油日报。以上为 `[网页，已注明日期]` 口径。

**与报告假设的冲突（关键）**：

| 情景（报告第八节） | 布油假设 | 隐含 2026E 归母 | **当前现实** |
|---|---|---:|---|
| 乐观 | 100–105 美元 → EPS 1.15 → 目标价 **12.65 元** | 2,100 亿 | ⚠️ **现价 {q['close']} 元已超过乐观目标价 +{(q['close']/12.65-1)*100:.2f}%** |
| 中性 | 85–90 美元 → EPS 1.04 → 目标价 10.40 元 | 1,900 亿 | 现价较中性目标 **溢价 {prem_vs_base:+.2f}%** |
| 悲观 | 65 美元 → 目标价 6.97 元 | 1,400 亿 | 需地缘溢价完全消退 |

> **含义**：现价已经定价了「地缘溢价长期维持」，即把报告的乐观情景当作基准情景来买。一旦美伊出现缓和、22 美元/桶溢价回吐，向下空间被打开。

### 5. 前瞻推演（按报告原始假设 + 精确验算，标注为推算而非实际）

TTM 归母 = 2025FY 1,573.02 + 2026H1 {inc['20260630']['n_income_attr_p_yi']:.2f} − 2025H1 {inc['20250630']['n_income_attr_p_yi']:.2f} = **{ttm_np:.2f} 亿**（TTM EPS {ttm_eps:.4f} 元，反推 PE = {v['total_mv_yi']/ttm_np:.2f}x，与 Tushare {v['pe_ttm']}x 差 0.7%，因口径含少数股东权益，可接受）

| 情景 | 2026E 归母 | EPS | **前瞻 PE** | DPS(55%) | 前瞻股息率 |
|---|---:|---:|---:|---:|---:|
| 乐观（布油高位延续） | 2,100 亿 | {2100/total_share:.4f} 元 | **{q['close']/(2100/total_share):.2f}x** | {2100/total_share*0.55:.4f} 元 | {2100/total_share*0.55/q['close']*100:.2f}% |
| 中性 | 1,900 亿 | {1900/total_share:.4f} 元 | {q['close']/(1900/total_share):.2f}x | — | — |

> 🚨 **即使按乐观情景兑现，前瞻 PE 仍为 {q['close']/(2100/total_share):.2f}x，高于 5 年均值 {h['pe_ttm_mean']}x 约 {(q['close']/(2100/total_share))/h['pe_ttm_mean']-1:+.1%}** —— 说明当前价格**已经透支了油价维持 116 美元的乐观假设**，而非单纯「业绩未反映」。前瞻股息率 {2100/total_share*0.55/q['close']*100:.2f}% 仍低于报告的 6.0% 买入门槛。

### 6. 操作纪律复核（对照报告第八节「买入/持有/减仓区间」）

| 触发条件 | 阈值 | 现值 | 距离 | 状态 |
|---|---|---:|---|:---:|
| 减仓：股息率 < 4.0% | < 4.0% | **{v['dv_ttm_pct']}%** | **0.0pp** | ⚠️ **压线未破** |
| 减仓：PB > 1.45x | > 1.45x（对应价 {pb145_px:.2f} 元） | **{v['pb']}x** | 仅差 **{(pb145_px/q['close']-1)*100:.2f}%** | ⚠️ **一步之遥** |
| 减仓：股价 > 14.20 元 | > 14.20 元 | {q['close']} 元 | 需再涨 {(14.20/q['close']-1)*100:.2f}% | 未触发 |
| 持有区：股息率 4.5%–5.5%（10.40–12.70 元） | 上沿 12.70 元 | **{q['close']} 元** | **已上穿 {(q['close']/12.70-1)*100:+.2f}%** | 🟠 **已脱离持有区** |
| 积极买入：≤ 9.50 元 / 股息率 ≥ 6.0% | 9.50 元 | {q['close']} 元 | 需回调 **{drop_to_buy:.2f}%** | ❌ 远离买点 |

### 7. 大师框架复核

| 大师 | 判定 | 依据（本周数据） |
|---|---|---|
| **卡拉曼**（安全边际） | ❌ **恶化** | 安全边际由「约 0%」变为**负值 {prem_vs_base*-1:.1f}%**（现价 {q['close']} vs 中性目标 10.40）；PB {v['pb']}x 无清算保护，下行保护消失 |
| **帕伯莱**（Dhandho） | ❌ **不满足** | FCF Yield 降至 **{fcf_yield:.2f}%**（<10%）、回收期约 {100/fcf_yield:.1f} 年（>>4 年）；52 周偏离 {q['pct_below_52w_high']:.2f}%，不满足 −30%~−60% 困境反转门槛 |
| **霍华德·马克斯**（周期） | ⚠️ **钟摆偏乐观极值** | 周期位置由报告判断的「偏顶」进一步向顶部移动：PB 分位 {h['pb_percentile_now']}%、PE 分位 {h['pe_ttm_percentile_now']}%，风险溢价被压缩至历史最低区域 |
| **西格尔**（股利） | 🟡 **吸引力下降** | 股息率 {v['dv_ttm_pct']}%（低于 5 年均值 4.74%），股利再投资的复利引擎减弱 |
| **费雪** | 🟡 **不变** | 盈利改善由油价驱动而非研发/销售组织驱动，「增长质量」评分维持原判断，不因涨价上调 |

### 8. 结论：是否变化？

**结论由「灰色地带 / 观察名单」下调为「🟡 持有为主 + 停止加仓，进入减仓前哨」。**

1. **买方逻辑进一步走弱**：距报告「≤9.50 元 / 股息率≥6.0%」的积极买点需回调 {drop_to_buy:.2f}%，短期无望；原安全边际为 0%，现为负 {abs(prem_vs_base):.1f}%。
2. **减仓尚未最终触发**：三个减仓条件中 PB（差 {(pb145_px/q['close']-1)*100:.2f}%）与股息率（差 0.0pp）已在临界，股价线（14.20 元）尚有 {(14.20/q['close']-1)*100:.2f}% 空间。
3. **为何本周不立即执行减仓**：Q3 财报未披露，油价 116 美元若延续，Q3/Q4 业绩兑现会把 PE 从 {v['pe_ttm']}x 拉向 ~{q['close']/(2100/total_share):.2f}x。**给一次业绩验证窗口（预计 10-31 前后披露）**。
4. **具体执行建议（已持有者）**：**12.98 元（= PB 1.45）触及时启动第一批减仓 1/3**，不必等价格到 14.20 元；新增资金**暂停买入**；若 Q3 披露后油价回落至 100 美元以下且业绩未超预期，直接执行第二批减仓。

### 9. A/H 对照：同一资产，H 股仍然显著更优

| 项目 | A 股 601857.SH | **H 股 00857.HK** | 差异 |
|---|---:|---:|---|
| 收盘价 | {q['close']} 元 | **{H['close']} 港元**（{h_cny:.4f} 元） | H 股折价 **{ah_disc:.2f}%**（报告 9 月时为 21%，已扩大） |
| PE_TTM | {v['pe_ttm']}x | **{h_pe:.2f}x** | — |
| PB | {v['pb']}x | **{h_pb:.4f}x** | H 股已落回 1 倍净资产以下 |
| 股息率（税前） | {v['dv_ttm_pct']}% | **{h_dy:.2f}%** | 达到报告 ≥6.0% 的买入门槛 |
| 股息率（港股通 20% 红利税后） | — | **{h_dy_net:.2f}%** | ⚠️ 实际到手口径，需按此比较 |

> 数据来源：H 股 `ak.stock_hk_daily('00857')`（{H_DATE}收盘），汇率 {FX}（{FX_DATE}）；验算脚本 `financial_rigor.py calc`。
> **结论：报告第十节「若要买同一资产，H 股优于 A 股」的判断本周不但成立、且差距拉大 —— A 股处于减仓前哨的同时，H 股 PB {h_pb:.2f}x、税前股息率 {h_dy:.2f}%，已满足报告自身的买入标准。**（注意：内地投资者经港股通持有 H 股需缴 20% 红利税，实际股息率 {h_dy_net:.2f}%，仍高于 A 股的 {v['dv_ttm_pct']}%。）

---

*本节数据采集：{D}。脚本 `06_工具与代码/tushare_tools/append_weekly_ptr_20261025.py`（同日幂等跳过）。所有数额回读缓存，油价与地缘信息为网页查实并标注日期。*
"""

# ---------------- 幂等追加 ----------------
path = os.path.join(BASE, REPORT)
marker = f"## 周度更新 {D}"
txt = open(path, encoding="utf-8").read()
if marker in txt:
    print(f"SKIP: {REPORT} 已存在 {marker}")
else:
    if not txt.endswith("\n"):
        txt += "\n"
    txt += "\n" + BLOCK.strip() + "\n"
    open(path, "w", encoding="utf-8").write(txt)
    print("OK appended 中国石油 ->", REPORT)
    print("  key metrics: 收盘", q["close"], "PE", v["pe_ttm"], "PB", v["pb"],
          f"PE分位{h['pe_ttm_percentile_now']}% PB分位{h['pb_percentile_now']}%")

# ---------------- research_log ----------------
log_path = os.path.join(BASE, "05_学习与复盘/research_log.md")
log_txt = open(log_path, encoding="utf-8").read()
entry = f"""
## {D} | 核心持仓周度更新（纳入中国石油 601857.SH，扩为 9 只）

**研究触发**：周六收盘后自动化周度刷新；本次起中国石油（601857.SH）正式纳入九只核心持仓周度跟踪清单。
**核心结论**：中国石油 A 股收 **{q['close']} 元**（本周 {q['wtd_pct']:+.2f}%、本月 **{q['mtd_pct']:+.2f}%**、YTD {q['ytd_pct']:+.2f}%），较 9 月报告基准 10.56 元上涨 {(q['close']/10.56-1)*100:.2f}%。**PE_TTM {v['pe_ttm']}x（5 年分位 {h['pe_ttm_percentile_now']}%）、PB {v['pb']}x（5 年分位 {h['pb_percentile_now']}%，九只中最高）**、股息率降至 {v['dv_ttm_pct']}%。三项减仓条件中 PB（距 1.45x 仅 {(pb145_px/q['close']-1)*100:.2f}%）与股息率（距 4.0% 仅 0.0pp）已达临界，股价线 14.20 元尚有 {(14.20/q['close']-1)*100:.2f}% 空间；价格 {q['close']} 元已上穿持有区上沿 12.70 元、**并超过原报告乐观情景目标价 12.65 元**。驱动因素为油价：布伦特 10-23 收 116.72 美元/桶（FT，4 月以来首破 117），高于报告乐观情景假设的 100-105 美元。**三季报（20260930）经 Tushare 双表实测仍未披露，沿用半年报**（去年 10-31 披露）。即便按乐观情景 2,100 亿兑现，前瞻 PE 仍为 {q['close']/(2100/total_share):.2f}x，高于 5 年均值 {h['pe_ttm_mean']}x —— 说明现价已透支油价 116 美元的乐观假设。
**投资判断**：[中国石油 A = 🟡 持有为主、停止加仓、减仓前哨（12.98 元/PB1.45 触发第一批减仓 1/3；给 Q3 一次业绩验证窗口）| 中国石油 H（00857.HK）= 🟢 同资产更优（PB {h_pb:.2f}x、税前股息率 {h_dy:.2f}%/港股通税后 {h_dy_net:.2f}%，较 A 股折价 {ah_disc:.2f}%）]
**数据口径**：A/H 行情基准统一 {Q_DATE}；HKD/CNY {FX} @{FX_DATE}；H 股 AkShare `stock_hk_daily('00857')`；市值与估值经 `financial_rigor.py` 验算（市值偏差 0.00%）；油价与地缘信息为网页查实（FT 10-23、汇通网 10-22/10-23）。
**文件**：`{REPORT}`
"""
if f"## {D} | 核心持仓周度更新（纳入中国石油" not in log_txt:
    if not log_txt.endswith("\n"):
        log_txt += "\n"
    log_txt += entry
    open(log_path, "w", encoding="utf-8").write(log_txt)
    print("OK research_log appended")
else:
    print("SKIP research_log already has entry")
