# 101 Formulaic Alphas 研究笔记

> **论文**：Kakushadze, Z. *101 Formulaic Alphas*. Wilmott Magazine, 2016(84), 72–81.（预印本 arXiv:1601.00991，dated 2015-12-09）  
> **作者机构**：Quantigic Solutions LLC / Free University of Tbilisi；公式版权归 WorldQuant LLC（论文声明获其授权公开）  
> **笔记日期**：2026-09-29 ｜ **归档**：`05_学习与复盘/` ｜ **类型**：论文研读笔记（非投资建议）  
> **配套原始数据**：`06_工具与代码/tushare_tools/`（若后续做实盘/回测验证）

---

## 0. 一句话结论

**这是一份"因子思想库 + 算子字典"，不是一套可以照搬的赚钱机器。**

- **最值钱的部分**：101 条**真实生产级** alpha 的显式公式（论文原话：*"these formulas are also computer code"*），以及一整套可复用的算子体系（`rank / delay / delta / correlation / covariance / decay_linear / ts_rank / scale / signedpower / indneutralize / adv{d}` 等）。这是**第一次**有如此大规模的实战 alpha 公式进入公开文献。
- **最需要警惕的部分**：论文报告的全部业绩（Sharpe 最高 4.16、平均年化日收益 6.0%）**均为毛收益（exclusive of any trading or transaction costs, price impact）**，数据私有、universe 未披露、样本期仅 2010–2013 四年，**无法独立复现**。论文发表即意味着这些 alpha 已进入公开视野，任何可被公开复制的部分都会被套利掉（发表即衰减）。
- **对 dayOne 的定位**：与库内**价值投资（高 FCF / 高 ROE / 宽护城河 / 长期持有）体系完全正交**。它是**市场中性、日频、截面相对价值、高换手**的统计套利因子。建议用途是**当作"价格量因子库"去喂 `weekly_harness` 做定量对照与正交性检验**，而不是买入依据。

---

## 1. 论文档案与定位

| 项目   | 内容                                                                                                          |
| ---- | ----------------------------------------------------------------------------------------------------------- |
| 标题   | 101 Formulaic Alphas                                                                                        |
| 作者   | Zura Kakushadze（Quantigic Solutions 联合创始人；第比利斯自由大学教授）                                                       |
| 发表   | Wilmott Magazine, 2016(84), 72–81                                                                           |
| 预印本  | arXiv:1601.00991（2015-12-09 定稿，2016-01 上传）                                                                  |
| 结构   | §1 引言 → §2 公式化 alpha 的一般特征 → §3 实证性质 → §4 结论 → Appendix A（101 条公式 + 算子定义 + 输入数据） → Appendix B（法律声明）         |
| 数据期  | 2010-01-04 – 2013-12-31，10 个日频时间序列观测 1,006 个                                                                |
| 样本   | WorldQuant LLC 专有数据集，**universe 未披露**（论文提到美元中性组合的例子里是"2,000 只流动性最好的美股"，**这不等于论文所用样本**）                      |
| 关键声明 | "**80 of these alphas are in production as of this writing**"（写作时有 80/101 仍在生产环境）                           |
| 前作   | Kakushadze & Tulchinsky (2015), *Performance v. Turnover: A Story by 4,000 Alphas*（4,000 个 alpha 的换手率与业绩关系） |

**为什么这篇论文在文献里被反复引用**：它是"公式化因子挖掘（Formulaic Alpha Factor Mining, FAFM）"这一研究方向的**事实基准**。2020 年以后几乎所有 alpha 自动挖掘论文（AutoAlpha、AlphaGen、AlphaEval、AlphaBench 等）都把它当作人工设计因子的 baseline 之一。想理解"LLM/遗传规划挖因子"在做什么，必须先读懂这篇。

---

## 2. 论文要回答的问题与核心结论

### 2.1 论文的问题（引言部分）

现代量化交易存在两个方向相反的趋势：

1. 参与者越来越多地用复杂量化技术挖 alpha → **alpha 越来越弱、越来越短命（faint & ephemeral）**；
2. 技术进步使 alpha 挖掘被大规模自动化 → **alpha 数量爆炸**（论文预期"在可预见的未来会到十亿级"）。

这两者合起来产生一个实务做法：不去单独交易某个 alpha，而是把海量弱 alpha 组合成一个 **"mega-alpha"** 统一交易，从而获得：**内部自动对冲（automatic internal crossing，省交易成本）+ alpha 组合分散化**。难点是"变量太多、样本太少"——alpha 样本协方差矩阵严重奇异。

由此引出一串外界最好奇的问题，也是论文的回答对象：**这些 alpha 长什么样？彼此是不是高度相关？主要靠动量还是反转？收益依赖波动率还是换手率？**

### 2.2 核心实证数字（论文 Table 1–5，原文数值）

**Table 1：101 个 alpha 的横截面汇总（performance figures exclusive of any trading or transaction costs）**

| 指标                    | Min    | Q1     | 中位数    | 均值         | Q3     | Max   |
| --------------------- | ------ | ------ | ------ | ---------- | ------ | ----- |
| 年化 Sharpe             | 1.238  | 1.929  | 2.224  | **2.265**  | 2.498  | 4.162 |
| 日换手率 τ                | 0.1571 | 0.3429 | 0.4752 | **0.5456** | 0.6474 | 1.604 |
| 平均持有期 1/τ（日）          | 0.6235 | 1.545  | 2.104  | **2.391**  | 2.916  | 6.365 |
| cents-per-share（美分/股） | 0.1324 | 0.3125 | 0.3969 | 0.4814     | 0.5073 | 2.031 |
| 日收益波动率（×10）           | 0.9318 | 1.194  | 1.395  | 1.747      | 2.019  | 10.44 |
| 年化日均收益（%）             | 3.285  | 4.4    | 5.441  | **6.015**  | 6.296  | 28.72 |
| 两两相关系数（%）             | −15.09 | 7.457  | 14.31  | **15.86**  | 22.91  | 87.33 |

**Table 2 / 3：收益 vs 波动率 vs 换手率（截面回归）**

- `ln(R) = −3.509 + 0.761 · ln(σ)`，R² = 0.737 → **收益与波动率强正相关，标度律 R ~ σ^0.76**（论文写作 γ ≈ 0.76）。
- 加入 `ln(τ)` 后：系数 **−0.023（标准误 0.040，t = −0.57，不显著）** → **收益对换手率没有显著依赖**，直接证实了前作基于间接数据得到的结论。

**Table 4：换手率能否解释 alpha 之间的相关性？**

- 把相关系数矩阵下三角拉直成向量，回归到常数项、`ln(τ)` 的一次项与双线性项：截距 0.1587（t = 95.18，即平均相关），而两项斜率虽统计显著（2.907 / 7.537）但**整体 R² 仅 0.0127** → **换手率本身对两两相关性的解释力极弱**（论文强调这不等于换手率在因子模型里没用）。
- 附带发现（Table 5）：`ln(σ)` 对 `ln(τ)` 回归斜率 0.368，R² = 0.228 → 波动与换手弱相关但非无关。

### 2.3 三条最有价值的结论

1. **弱相关是 mega-alpha 成立的前提**：平均两两相关仅 **15.9%**（中位数 14.3%），即 101 个 alpha 大体是"独立信号"，组合后信息增益远大于单个 alpha 的强度。
2. **收益由波动率决定，不由换手率决定**：R ~ σ^0.76，换手率对收益无显著解释力。这条对实盘的含义是：**高换手不等于高收益，但必然带来高成本**——这也是这批 alpha 毛收益好看、净收益存疑的根本原因。
3. **这些 alpha 的平均持有期只有 0.6–6.4 天**：这是**中高频统计套利**，不是任何形式的长期投资。

---

## 3. 方法论解剖

### 3.1 输入数据（论文 Appendix A.2，共 9 项）

| 输入                          | 论文定义                                                                          | 实现注意                                                                   |
| --------------------------- | ----------------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| `returns`                   | **日频收盘对收盘收益**（daily close-to-close returns）                                   | 不是多日累计；建议用复权价计算，否则除权日会污染                                               |
| `open / close / high / low` | 标准日频价量定义                                                                      | 需前复权（除权除息日必须调整，否则 `delay()` 跨除权日会出错）                                   |
| `volume`                    | 成交量                                                                           | **论文未明确是股数还是金额**；从 `adv{d}`（金额口径）与 `volume/adv20` 的用法推断为**股数**（推断，未验证） |
| `vwap`                      | 日成交量加权均价                                                                      | 多数数据源（如 Tushare）无原生日 vwap，需用分钟数据自算或近似                                  |
| `cap`                       | 市值                                                                            | **仅 Alpha#56 使用**；必须用**滞后市值**（配对当日可用信息），否则构成前视偏差                       |
| `adv{d}`                    | 过去 d 日的**平均日成交额**（average daily dollar volume）                                | 出现过的 d：5/10/15/20/30/40/50/60/81/120/150/180                           |
| `IndClass`                  | 通用占位符，代表 GICS/BICS/NAICS/SIC 等**二元行业分类**，级别可为 sector / industry / subindustry | 论文明确说"同一 alpha 内多个 IndClass 不必来自同一套分类"——**这是复现时最大的不确定性来源**             |

> **warm-up 需求**：窗口最长用到 **250 个交易日**（`sum(returns, 250)`、Alpha#48 的 250 日相关），即每个截面至少需要**约 1 年历史数据**才能产生第一个有效值。

### 3.2 算子字典（论文 Appendix A.1 原文语义）

| 算子                            | 论文定义                                              | 实现陷阱                                                                                                                                                       |
| ----------------------------- | ------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `rank(x)`                     | **横截面**排名（cross-sectional rank）                   | 是"当日全市场排名"，不是时间序列排名；是否归一化到 [0,1] 论文未定义，**社区通行做法是归一化**（推断）                                                                                                  |
| `delay(x, d)`                 | x 在 d 日前的值                                        | d 为交易日；需处理停牌（用前一有效值还是留空？论文未定义）                                                                                                                             |
| `correlation(x, y, d)`        | 过去 d 日 x、y 的**时序相关系数**                            | 需要 d+1 个点；分母为零（常数序列）时的行为未定义                                                                                                                                |
| `covariance(x, y, d)`         | 过去 d 日时序协方差                                       | 同上                                                                                                                                                         |
| `scale(x, a)`                 | 重新缩放使 `sum(abs(x)) = a`（默认 a = 1）                 | **auto-scaling 到 [0,1] 附近**；这是组合权重归一化算子，会引入横截面依赖                                                                                                           |
| `delta(x, d)`                 | `x(今天) − x(d 天前)`                                 | 与 `x - delay(x, d)` 完全等价（Alpha#19 里两种写法同时出现）                                                                                                               |
| `signedpower(x, a)`           | `x^a`                                             | 保留符号的幂；负数底数需注意                                                                                                                                             |
| `decay_linear(x, d)`          | 过去 d 日的线性衰减加权平均，权重 d, d−1, ..., 1（归一化到和为 1）       | 权重是**最近的权重最大**（d 对应 t，1 对应 t−d+1）——方向别写反                                                                                                                   |
| `indneutralize(x, g)`         | x 在分组 g 内**横截面去均值**（neutralized against groups g） | 需要行业分类表；缺失分类的股票如何处理未定义                                                                                                                                     |
| `ts_O(x, d)`                  | 在时序上对过去 d 日施加算子 O；**非整数 d 会取 floor(d)**           | ⭐ 见 §5.4——**这一条直接让 #58–#100 里所有小数窗口变成障眼法**                                                                                                                 |
| `ts_min / ts_max(x, d)`       | 过去 d 日时序最小/最大值                                    | —                                                                                                                                                          |
| `ts_argmax / ts_argmin(x, d)` | 最大值/最小值出现在**第几天**                                 | 返回值口径（0 起点还是 1 起点、是"几天前"还是"窗口内第几天"）论文未定义                                                                                                                   |
| `ts_rank(x, d)`               | x 在过去 d 日的**时序**排名                                | **与 `rank` 完全不同（一个时序、一个截面），极易混淆**                                                                                                                          |
| `min / max(x, d)`             | **等价于 `ts_min / ts_max(x, d)`**                   | ⚠️ 不是逐元素最小值！Alpha#71/#73/#76/#77/#82/#87/#88/#92/#96（共 9 条）顶层的 `min/max(a, b)` 实际是"对 a 在 d 日内取时序最小值"——但第二个参数传的是**另一个表达式**，此处语义存在**论文与实现不一致的争议点**（见 §7 坑 2） |
| `sum(x, d)`                   | 过去 d 日时序和                                         | —                                                                                                                                                          |
| `product(x, d)`               | 过去 d 日时序乘积                                        | 长窗口易数值下溢/上溢，必须取对数实现                                                                                                                                        |
| `stddev(x, d)`                | 过去 d 日移动标准差                                       | 样本标准差还是总体标准差论文未定义                                                                                                                                          |
| `abs / log / sign`            | 标准定义；`+ - * / > < == \|\|` 与 `x ? y : z` 同常规      | `x ? y : z` 是三元条件表达式                                                                                                                                       |

**算子使用频次（本人程序化统计，见 §5.1）**：`rank` 167 次、`correlation` 70、`ts_rank` 62、`delta` 53、`sum` 48、`decay_linear` 40、`delay` 38，其余均 ≤ 14 次。→ **这 101 个 alpha 的本质是"截面排名 + 时序相关 + 线性衰减"三件套的排列组合。**

### 3.3 delay-0 / delay-1 与交易时点（决定能不能实盘）

- **delay-1**：alpha 所用最新数据是**前一日**的，今日可交易（多数 alpha 属此类）。
- **delay-0**：alpha 用到**当日**数据（如今日开盘价、今日收盘价），必须**在数据产生的同一时刻或尽量接近的时刻成交**。
- 论文明确点出：**Alpha#42、#48、#53、#54 这 4 个是 delay-0**，假设"在其计算当日的收盘价或尽可能接近收盘价成交"。
- **论文自己承认，Figure 1 中 Sharpe / 波动率 / 收益的"极端离群点正是来自这几个 delay-0 alpha"**——即最亮眼的业绩里含有**执行假设过于理想**的部分。

> 实务含义：delay-0 alpha 的业绩对滑点和执行延迟极度敏感；在 **A 股 T+1 制度下，#42/#48/#53/#54 直接不可实现**（当日买入不能当日卖出）。

### 3.4 均值回归 vs 动量

论文给出两个最低阶的例子，作为理解全部 101 条的钥匙：

| 类型                | 论文公式               | 直觉                                     |
| ----------------- | ------------------ | -------------------------------------- |
| **均值回归（delay-0）** | `−ln(今日开盘 / 昨日收盘)` | 高开则做空（回吐涨幅）、低开则做多（收复跌幅）；昨日收盘需按今日除权除息调整 |
| **动量（delay-1）**   | `ln(昨日收盘 / 昨日开盘)`  | 昨日阳线则今日做多、阴线则做空；无需复权                   |

论文的判读：**单个 alpha 内部常常同时混合动量和反转成分**，只有在"更小的构件"层面才能区分。论文给的两个锚点是：

- **Alpha#101 是 delay-1 动量**：`(close − open) / ((high − low) + .001)` —— 日内实体占振幅比，涨则次日做多；**这是全篇最干净、最可解释的一条**。
- **Alpha#42 是 delay-0 反转**：`rank(vwap − close) / rank(vwap + close)` —— 后半日上涨（close > vwap）则排名更低，分母压制高价股，临近收盘反向建仓。

---

## 4. 101 条公式全表


### 4.1 公式原文（逐字转录，可直接作为代码骨架）

```text
Alpha#1:   (rank(Ts_ArgMax(SignedPower(((returns < 0) ? stddev(returns, 20) : close), 2.), 5)) - 0.5)
Alpha#2:   (-1 * correlation(rank(delta(log(volume), 2)), rank(((close - open) / open)), 6))
Alpha#3:   (-1 * correlation(rank(open), rank(volume), 10))
Alpha#4:   (-1 * Ts_Rank(rank(low), 9))
Alpha#5:   (rank((open - (sum(vwap, 10) / 10))) * (-1 * abs(rank((close - vwap)))))
Alpha#6:   (-1 * correlation(open, volume, 10))
Alpha#7:   ((adv20 < volume) ? ((-1 * ts_rank(abs(delta(close, 7)), 60)) * sign(delta(close, 7))) : (-1 * 1))
Alpha#8:   (-1 * rank(((sum(open, 5) * sum(returns, 5)) - delay((sum(open, 5) * sum(returns, 5)), 10))))
Alpha#9:   ((0 < ts_min(delta(close, 1), 5)) ? delta(close, 1) : ((ts_max(delta(close, 1), 5) < 0) ? delta(close, 1) : (-1 * delta(close, 1))))
Alpha#10:  rank(((0 < ts_min(delta(close, 1), 4)) ? delta(close, 1) : ((ts_max(delta(close, 1), 4) < 0) ? delta(close, 1) : (-1 * delta(close, 1)))))
Alpha#11:  ((rank(ts_max((vwap - close), 3)) + rank(ts_min((vwap - close), 3))) * rank(delta(volume, 3)))
Alpha#12:  (sign(delta(volume, 1)) * (-1 * delta(close, 1)))
Alpha#13:  (-1 * rank(covariance(rank(close), rank(volume), 5)))
Alpha#14:  ((-1 * rank(delta(returns, 3))) * correlation(open, volume, 10))
Alpha#15:  (-1 * sum(rank(correlation(rank(high), rank(volume), 3)), 3))
Alpha#16:  (-1 * rank(covariance(rank(high), rank(volume), 5)))
Alpha#17:  (((-1 * rank(ts_rank(close, 10))) * rank(delta(delta(close, 1), 1))) * rank(ts_rank((volume / adv20), 5)))
Alpha#18:  (-1 * rank(((stddev(abs((close - open)), 5) + (close - open)) + correlation(close, open, 10))))
Alpha#19:  ((-1 * sign(((close - delay(close, 7)) + delta(close, 7)))) * (1 + rank((1 + sum(returns, 250)))))
Alpha#20:  (((-1 * rank((open - delay(high, 1)))) * rank((open - delay(close, 1)))) * rank((open - delay(low, 1))))
Alpha#21:  ((((sum(close, 8) / 8) + stddev(close, 8)) < (sum(close, 2) / 2)) ? (-1 * 1) : (((sum(close, 2) / 2) < ((sum(close, 8) / 8) - stddev(close, 8))) ? 1 : (((1 < (volume / adv20)) || ((volume / adv20) == 1)) ? 1 : (-1 * 1))))
Alpha#22:  (-1 * (delta(correlation(high, volume, 5), 5) * rank(stddev(close, 20))))
Alpha#23:  (((sum(high, 20) / 20) < high) ? (-1 * delta(high, 2)) : 0)
Alpha#24:  ((((delta((sum(close, 100) / 100), 100) / delay(close, 100)) < 0.05) || ((delta((sum(close, 100) / 100), 100) / delay(close, 100)) == 0.05)) ? (-1 * (close - ts_min(close, 100))) : (-1 * delta(close, 3)))
Alpha#25:  rank(((((-1 * returns) * adv20) * vwap) * (high - close)))
Alpha#26:  (-1 * ts_max(correlation(ts_rank(volume, 5), ts_rank(high, 5), 5), 3))
Alpha#27:  ((0.5 < rank((sum(correlation(rank(volume), rank(vwap), 6), 2) / 2.0))) ? (-1 * 1) : 1)
Alpha#28:  scale(((correlation(adv20, low, 5) + ((high + low) / 2)) - close))
Alpha#29:  (min(product(rank(rank(scale(log(sum(ts_min(rank(rank((-1 * rank(delta((close - 1), 5))))), 2), 1))))), 1), 5) + ts_rank(delay((-1 * returns), 6), 5))
Alpha#30:  (((1.0 - rank(((sign((close - delay(close, 1))) + sign((delay(close, 1) - delay(close, 2)))) + sign((delay(close, 2) - delay(close, 3)))))) * sum(volume, 5)) / sum(volume, 20))
Alpha#31:  ((rank(rank(rank(decay_linear((-1 * rank(rank(delta(close, 10)))), 10)))) + rank((-1 * delta(close, 3)))) + sign(scale(correlation(adv20, low, 12))))
Alpha#32:  (scale(((sum(close, 7) / 7) - close)) + (20 * scale(correlation(vwap, delay(close, 5), 230))))
Alpha#33:  rank((-1 * ((1 - (open / close))^1)))
Alpha#34:  rank(((1 - rank((stddev(returns, 2) / stddev(returns, 5)))) + (1 - rank(delta(close, 1)))))
Alpha#35:  ((Ts_Rank(volume, 32) * (1 - Ts_Rank(((close + high) - low), 16))) * (1 - Ts_Rank(returns, 32)))
Alpha#36:  (((((2.21 * rank(correlation((close - open), delay(volume, 1), 15))) + (0.7 * rank((open - close)))) + (0.73 * rank(Ts_Rank(delay((-1 * returns), 6), 5)))) + rank(abs(correlation(vwap, adv20, 6)))) + (0.6 * rank((((sum(close, 200) / 200) - open) * (close - open)))))
Alpha#37:  (rank(correlation(delay((open - close), 1), close, 200)) + rank((open - close)))
Alpha#38:  ((-1 * rank(Ts_Rank(close, 10))) * rank((close / open)))
Alpha#39:  ((-1 * rank((delta(close, 7) * (1 - rank(decay_linear((volume / adv20), 9)))))) * (1 + rank(sum(returns, 250))))
Alpha#40:  ((-1 * rank(stddev(high, 10))) * correlation(high, volume, 10))
Alpha#41:  (((high * low)^0.5) - vwap)
Alpha#42:  (rank((vwap - close)) / rank((vwap + close)))
Alpha#43:  (ts_rank((volume / adv20), 20) * ts_rank((-1 * delta(close, 7)), 8))
Alpha#44:  (-1 * correlation(high, rank(volume), 5))
Alpha#45:  (-1 * ((rank((sum(delay(close, 5), 20) / 20)) * correlation(close, volume, 2)) * rank(correlation(sum(close, 5), sum(close, 20), 2))))
Alpha#46:  ((0.25 < (((delay(close, 20) - delay(close, 10)) / 10) - ((delay(close, 10) - close) / 10))) ? (-1 * 1) : (((((delay(close, 20) - delay(close, 10)) / 10) - ((delay(close, 10) - close) / 10)) < 0) ? 1 : ((-1 * 1) * (close - delay(close, 1)))))
Alpha#47:  ((((rank((1 / close)) * volume) / adv20) * ((high * rank((high - close))) / (sum(high, 5) / 5))) - rank((vwap - delay(vwap, 5))))
Alpha#48:  (indneutralize(((correlation(delta(close, 1), delta(delay(close, 1), 1), 250) * delta(close, 1)) / close), IndClass.subindustry) / sum(((delta(close, 1) / delay(close, 1))^2), 250))
Alpha#49:  (((((delay(close, 20) - delay(close, 10)) / 10) - ((delay(close, 10) - close) / 10)) < (-1 * 0.1)) ? 1 : ((-1 * 1) * (close - delay(close, 1))))
Alpha#50:  (-1 * ts_max(rank(correlation(rank(volume), rank(vwap), 5)), 5))
Alpha#51:  (((((delay(close, 20) - delay(close, 10)) / 10) - ((delay(close, 10) - close) / 10)) < (-1 * 0.05)) ? 1 : ((-1 * 1) * (close - delay(close, 1))))
Alpha#52:  ((((-1 * ts_min(low, 5)) + delay(ts_min(low, 5), 5)) * rank(((sum(returns, 240) - sum(returns, 20)) / 220))) * ts_rank(volume, 5))
Alpha#53:  (-1 * delta((((close - low) - (high - close)) / (close - low)), 9))
Alpha#54:  ((-1 * ((low - close) * (open^5))) / ((low - high) * (close^5)))
Alpha#55:  (-1 * correlation(rank(((close - ts_min(low, 12)) / (ts_max(high, 12) - ts_min(low, 12)))), rank(volume), 6))
Alpha#56:  (0 - (1 * (rank((sum(returns, 10) / sum(sum(returns, 2), 3))) * rank((returns * cap)))))
Alpha#57:  (0 - (1 * ((close - vwap) / decay_linear(rank(ts_argmax(close, 30)), 2))))
Alpha#58:  (-1 * Ts_Rank(decay_linear(correlation(IndNeutralize(vwap, IndClass.sector), volume, 3.92795), 7.89291), 5.50322))
Alpha#59:  (-1 * Ts_Rank(decay_linear(correlation(IndNeutralize(((vwap * 0.728317) + (vwap * (1 - 0.728317))), IndClass.industry), volume, 4.25197), 16.2289), 8.19648))
Alpha#60:  (0 - (1 * ((2 * scale(rank(((((close - low) - (high - close)) / (high - low)) * volume)))) - scale(rank(ts_argmax(close, 10))))))
Alpha#61:  (rank((vwap - ts_min(vwap, 16.1219))) < rank(correlation(vwap, adv180, 17.9282)))
Alpha#62:  ((rank(correlation(vwap, sum(adv20, 22.4101), 9.91009)) < rank(((rank(open) + rank(open)) < (rank(((high + low) / 2)) + rank(high))))) * -1)
Alpha#63:  ((rank(decay_linear(delta(IndNeutralize(close, IndClass.industry), 2.25164), 8.22237)) - rank(decay_linear(correlation(((vwap * 0.318108) + (open * (1 - 0.318108))), sum(adv180, 37.2467), 13.557), 12.2883))) * -1)
Alpha#64:  ((rank(correlation(sum(((open * 0.178404) + (low * (1 - 0.178404))), 12.7054), sum(adv120, 12.7054), 16.6208)) < rank(delta(((((high + low) / 2) * 0.178404) + (vwap * (1 - 0.178404))), 3.69741))) * -1)
Alpha#65:  ((rank(correlation(((open * 0.00817205) + (vwap * (1 - 0.00817205))), sum(adv60, 8.6911), 6.40374)) < rank((open - ts_min(open, 13.635)))) * -1)
Alpha#66:  ((rank(decay_linear(delta(vwap, 3.51013), 7.23052)) + Ts_Rank(decay_linear(((((low * 0.96633) + (low * (1 - 0.96633))) - vwap) / (open - ((high + low) / 2))), 11.4157), 6.72611)) * -1)
Alpha#67:  ((rank((high - ts_min(high, 2.14593)))^rank(correlation(IndNeutralize(vwap, IndClass.sector), IndNeutralize(adv20, IndClass.subindustry), 6.02936))) * -1)
Alpha#68:  ((Ts_Rank(correlation(rank(high), rank(adv15), 8.91644), 13.9333) < rank(delta(((close * 0.518371) + (low * (1 - 0.518371))), 1.06157))) * -1)
Alpha#69:  ((rank(ts_max(delta(IndNeutralize(vwap, IndClass.industry), 2.72412), 4.79344))^Ts_Rank(correlation(((close * 0.490655) + (vwap * (1 - 0.490655))), adv20, 4.92416), 9.0615)) * -1)
Alpha#70:  ((rank(delta(vwap, 1.29456))^Ts_Rank(correlation(IndNeutralize(close, IndClass.industry), adv50, 17.8256), 17.9171)) * -1)
Alpha#71:  max(Ts_Rank(decay_linear(correlation(Ts_Rank(close, 3.43976), Ts_Rank(adv180, 12.0647), 18.0175), 4.20501), 15.6948), Ts_Rank(decay_linear((rank(((low + open) - (vwap + vwap)))^2), 16.4662), 4.4388))
Alpha#72:  (rank(decay_linear(correlation(((high + low) / 2), adv40, 8.93345), 10.1519)) / rank(decay_linear(correlation(Ts_Rank(vwap, 3.72469), Ts_Rank(volume, 18.5188), 6.86671), 2.95011)))
Alpha#73:  (max(rank(decay_linear(delta(vwap, 4.72775), 2.91864)), Ts_Rank(decay_linear(((delta(((open * 0.147155) + (low * (1 - 0.147155))), 2.03608) / ((open * 0.147155) + (low * (1 - 0.147155)))) * -1), 3.33829), 16.7411)) * -1)
Alpha#74:  ((rank(correlation(close, sum(adv30, 37.4843), 15.1365)) < rank(correlation(rank(((high * 0.0261661) + (vwap * (1 - 0.0261661)))), rank(volume), 11.4791))) * -1)
Alpha#75:  (rank(correlation(vwap, volume, 4.24304)) < rank(correlation(rank(low), rank(adv50), 12.4413)))
Alpha#76:  (max(rank(decay_linear(delta(vwap, 1.24383), 11.8259)), Ts_Rank(decay_linear(Ts_Rank(correlation(IndNeutralize(low, IndClass.sector), adv81, 8.14941), 19.569), 17.1543), 19.383)) * -1)
Alpha#77:  min(rank(decay_linear(((((high + low) / 2) + high) - (vwap + high)), 20.0451)), rank(decay_linear(correlation(((high + low) / 2), adv40, 3.1614), 5.64125)))
Alpha#78:  (rank(correlation(sum(((low * 0.352233) + (vwap * (1 - 0.352233))), 19.7428), sum(adv40, 19.7428), 6.83313))^rank(correlation(rank(vwap), rank(volume), 5.77492)))
Alpha#79:  (rank(delta(IndNeutralize(((close * 0.60733) + (open * (1 - 0.60733))), IndClass.sector), 1.23438)) < rank(correlation(Ts_Rank(vwap, 3.60973), Ts_Rank(adv150, 9.18637), 14.6644)))
Alpha#80:  ((rank(Sign(delta(IndNeutralize(((open * 0.868128) + (high * (1 - 0.868128))), IndClass.industry), 4.04545)))^Ts_Rank(correlation(high, adv10, 5.11456), 5.53756)) * -1)
Alpha#81:  ((rank(Log(product(rank((rank(correlation(vwap, sum(adv10, 49.6054), 8.47743))^4)), 14.9655))) < rank(correlation(rank(vwap), rank(volume), 5.07914))) * -1)
Alpha#82:  (min(rank(decay_linear(delta(open, 1.46063), 14.8717)), Ts_Rank(decay_linear(correlation(IndNeutralize(volume, IndClass.sector), ((open * 0.634196) + (open * (1 - 0.634196))), 17.4842), 6.92131), 13.4283)) * -1)
Alpha#83:  ((rank(delay(((high - low) / (sum(close, 5) / 5)), 2)) * rank(rank(volume))) / (((high - low) / (sum(close, 5) / 5)) / (vwap - close)))
Alpha#84:  SignedPower(Ts_Rank((vwap - ts_max(vwap, 15.3217)), 20.7127), delta(close, 4.96796))
Alpha#85:  (rank(correlation(((high * 0.876703) + (close * (1 - 0.876703))), adv30, 9.61331))^rank(correlation(Ts_Rank(((high + low) / 2), 3.70596), Ts_Rank(volume, 10.1595), 7.11408)))
Alpha#86:  ((Ts_Rank(correlation(close, sum(adv20, 14.7444), 6.00049), 20.4195) < rank(((open + close) - (vwap + open)))) * -1)
Alpha#87:  (max(rank(decay_linear(delta(((close * 0.369701) + (vwap * (1 - 0.369701))), 1.91233), 2.65461)), Ts_Rank(decay_linear(abs(correlation(IndNeutralize(adv81, IndClass.industry), close, 13.4132)), 4.89768), 14.4535)) * -1)
Alpha#88:  min(rank(decay_linear(((rank(open) + rank(low)) - (rank(high) + rank(close))), 8.06882)), Ts_Rank(decay_linear(correlation(Ts_Rank(close, 8.44728), Ts_Rank(adv60, 20.6966), 8.01266), 6.65053), 2.61957))
Alpha#89:  (Ts_Rank(decay_linear(correlation(((low * 0.967285) + (low * (1 - 0.967285))), adv10, 6.94279), 5.51607), 3.79744) - Ts_Rank(decay_linear(delta(IndNeutralize(vwap, IndClass.industry), 3.48158), 10.1466), 15.3012))
Alpha#90:  ((rank((close - ts_max(close, 4.66719)))^Ts_Rank(correlation(IndNeutralize(adv40, IndClass.subindustry), low, 5.38375), 3.21856)) * -1)
Alpha#91:  ((Ts_Rank(decay_linear(decay_linear(correlation(IndNeutralize(close, IndClass.industry), volume, 9.74928), 16.398), 3.83219), 4.8667) - rank(decay_linear(correlation(vwap, adv30, 4.01303), 2.6809))) * -1)
Alpha#92:  min(Ts_Rank(decay_linear(((((high + low) / 2) + close) < (low + open)), 14.7221), 18.8683), Ts_Rank(decay_linear(correlation(rank(low), rank(adv30), 7.58555), 6.94024), 6.80584))
Alpha#93:  (Ts_Rank(decay_linear(correlation(IndNeutralize(vwap, IndClass.industry), adv81, 17.4193), 19.848), 7.54455) / rank(decay_linear(delta(((close * 0.524434) + (vwap * (1 - 0.524434))), 2.77377), 16.2664)))
Alpha#94:  ((rank((vwap - ts_min(vwap, 11.5783)))^Ts_Rank(correlation(Ts_Rank(vwap, 19.6462), Ts_Rank(adv60, 4.02992), 18.0926), 2.70756)) * -1)
Alpha#95:  (rank((open - ts_min(open, 12.4105))) < Ts_Rank((rank(correlation(sum(((high + low) / 2), 19.1351), sum(adv40, 19.1351), 12.8742))^5), 11.7584))
Alpha#96:  (max(Ts_Rank(decay_linear(correlation(rank(vwap), rank(volume), 3.83878), 4.16783), 8.38151), Ts_Rank(decay_linear(Ts_ArgMax(correlation(Ts_Rank(close, 7.45404), Ts_Rank(adv60, 4.13242), 3.65459), 12.6556), 14.0365), 13.4143)) * -1)
Alpha#97:  ((rank(decay_linear(delta(IndNeutralize(((low * 0.721001) + (vwap * (1 - 0.721001))), IndClass.industry), 3.3705), 20.4523)) - Ts_Rank(decay_linear(Ts_Rank(correlation(Ts_Rank(low, 7.87871), Ts_Rank(adv60, 17.255), 4.97547), 18.5925), 15.7152), 6.71659)) * -1)
Alpha#98:  (rank(decay_linear(correlation(vwap, sum(adv5, 26.4719), 4.58418), 7.18088)) - rank(decay_linear(Ts_Rank(Ts_ArgMin(correlation(rank(open), rank(adv15), 20.8187), 8.62571), 6.95668), 8.07206)))
Alpha#99:  ((rank(correlation(sum(((high + low) / 2), 19.8975), sum(adv60, 19.8975), 8.8136)) < rank(correlation(low, volume, 6.28259))) * -1)
Alpha#100: (0 - (1 * (((1.5 * scale(indneutralize(indneutralize(rank(((((close - low) - (high - close)) / (high - low)) * volume)), IndClass.subindustry), IndClass.subindustry))) - scale(indneutralize((correlation(close, rank(adv20), 5) - rank(ts_argmin(close, 30))), IndClass.subindustry))) * (volume / adv20))))
Alpha#101: ((close - open) / ((high - low) + .001))
```


### 4.2 结构标签与一句话解读

**标签图例**：`IND` 需行业分类 ｜ `CAP` 需市值 ｜ `ADV` 用 adv{d} ｜ `VWAP`/`VOL` 用 vwap/volume ｜ `DECAY` 用 decay_linear ｜ `TSRANK` 用 ts_rank ｜ `IF` 含条件分支 ｜ `BIN` 输出为布尔 ｜ `D0` delay-0 ｜ `RED` 含真·恒等冗余 ｜ `IDEM` rank 幂等嵌套

| #   | 标签                            | 一句话解读                                                                                                                              |
| --- | ----------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| 1   | IF                            | 条件替换（跌日用 20 日波动率代替价格）后取 5 日极值位置，再截面排名并减 0.5 → **多空对称的"极端定位"因子**                                                                    |
| 2   | VOL                           | 成交量 2 日对数变化与日内涨幅的 6 日秩相关取负 → **量价背离反转**                                                                                            |
| 3   | VOL                           | 开盘价与成交量的 10 日秩相关取负（高开高量→看空）                                                                                                        |
| 4   | TSRANK                        | 最低价截面秩在过去 9 日的时间秩取负（低位反转），注意 `Ts_Rank(rank(...))` 非幂等                                                                              |
| 5   | VWAP                          | 开盘相对 10 日均 vwap 的偏离（正）× 收盘相对 vwap 偏离的截面秩（取负的绝对值）→ 双符号混合信号                                                                          |
| 6   | VOL                           | 开盘价与成交量的 10 日相关取负（#3 的连续值版）                                                                                                        |
| 7   | ADV,VOL,TSRANK,IF             | 放量日取 7 日涨跌方向的位移秩，缩量日恒为 −1 → **放量趋势跟随 + 缩量固定空头偏置**                                                                                  |
| 8   | —                             | 开盘×收益 5 日累计的 10 日变化取负 → 动量反转                                                                                                       |
| 9   | IF                            | 1 日涨跌连续 5 日同向则跟随、否则反向 → **短周期趋势确认/反转（分段常数输出）**                                                                                     |
| 10  | IF                            | #9 的 4 日窗口版并加截面排名                                                                                                                  |
| 11  | VWAP,VOL                      | vwap−close 的 3 日极值双向定位 × 量能变化 → 日内偏离与量相互作用                                                                                         |
| 12  | VOL                           | 量增则反向、量减则同向的 1 日量价反转                                                                                                               |
| 13  | VOL                           | 收盘价与成交量的 5 日协方差截面秩取负（量价同向→看空）                                                                                                      |
| 14  | VOL                           | 3 日收益反转 × 开盘量价相关                                                                                                                   |
| 15  | VOL                           | 高价与量的 3 日秩相关，3 日求和后取负 → **量价相关的不稳定性**                                                                                              |
| 16  | VOL                           | #13 的高价版                                                                                                                           |
| 17  | ADV,VOL,TSRANK                | 价格位置（负）× 二阶差分（加速度）× 相对量能位置 → 三重乘积                                                                                                  |
| 18  | —                             | 日内实体波动 stddev・当日实体・开收盘相关，三者和取负                                                                                                     |
| 19  | RED                           | 7 日价格变化方向取负 × 长周期（250 日）累计收益排名 → ⚠️ `(close−delay(close,7)) + delta(close,7)` ≡ `2×(close−delay(close,7))`，**乘 2 在 sign() 内是无效冗余** |
| 20  | —                             | 开盘相对昨高/昨收/昨低的偏离，三个截面秩相乘取负 → 跳空反转                                                                                                   |
| 21  | ADV,VOL,IF                    | 与 8 日均值±1 倍波动比较 + 相对量能 → **输出仅为 {−1, 0, 1} 的分段常数**                                                                                 |
| 22  | VOL                           | 高价与量的 5 日相关变化 × 20 日波动率排名的负值                                                                                                       |
| 23  | IF                            | 仅当价格高于 20 日均高价时才做空 2 日变化，否则为 0                                                                                                     |
| 24  | IF                            | 100 日均价的 100 日变化率 ≤ 5% 时取"距 100 日最低点距离"，否则取 3 日反转                                                                                  |
| 25  | ADV,VWAP                      | `−rank(returns × adv20 × vwap × (high−close))` → 收益×成交额×高价差的复合                                                                     |
| 26  | VOL,TSRANK                    | 量与高价 5 日秩相关的 5 日序列，取 3 日最大值后取负                                                                                                     |
| 27  | VWAP,VOL,IF                   | 量与 vwap 秩相关 2 日和的截面排名是否 > 0.5 → 输出仅 {−1, 1}                                                                                        |
| 28  | ADV                           | `scale(corr(adv20, low, 5) + (high+low)/2 − close)` → 成交额-低价相关与日内位置的组合                                                             |
| 29  | IDEM,TSRANK                   | 极度嵌套（双重 rank、双重 log/scale/product）的双分量和 → ⚠️ `rank(rank(·))` 幂等，**嵌套无信息增益**；经济含义不清晰                                                |
| 30  | VOL                           | 连续 3 日涨跌方向一致性（1 − 排名）× 5 日量/20 日量 → **量能加速**                                                                                       |
| 31  | ADV,DECAY,IDEM                | 三重 rank + 10 日线性衰减 + 12 日 adv20-低价相关符号 → ⚠️ 含幂等嵌套                                                                                  |
| 32  | VWAP                          | 7 日均价偏离 + 20×（vwap 与 5 日前收盘的 230 日相关）→ **长周期趋势强度**                                                                                 |
| 33  | —                             | `rank(open/close − 1)` → ⚠️ 原文 `^1` 是无效幂次；等价于开盘/收盘比的截面排名（日内反转）                                                                     |
| 34  | —                             | 短/中波动率比 + 1 日变化，均取排名后组合 → 波动率结构                                                                                                    |
| 35  | VOL,TSRANK                    | 量、价格区间、收益三项各自 32/16 日时序秩的乘积 → 三重时序位置                                                                                               |
| 36  | ADV,VWAP,VOL,TSRANK           | **5 个加权分量相加**（权重 2.21/0.7/0.73/1/0.6）→ 手工调权的复合因子，是 101 条里最"工程化"的一条之一                                                               |
| 37  | —                             | 昨日内实体与今日收盘的 200 日相关 + 今日实体 → 长周期反转                                                                                                 |
| 38  | TSRANK                        | 收盘价 10 日时序秩（负）× 开盘/收盘比 → 位置 × 日内反转                                                                                                 |
| 39  | ADV,VOL,DECAY                 | 7 日变化 ×（1 − 相对量的 9 日衰减排名）× 250 日累计收益排名                                                                                             |
| 40  | VOL                           | 高价 10 日波动率排名的负值 × 高价-量相关 → 高波动警惕                                                                                                   |
| 41  | VWAP                          | `sqrt(high × low) − vwap` → **几何均价相对 vwap 的偏离（日内容积中心）**                                                                            |
| 42  | VWAP,D0                       | `rank(vwap−close) / rank(vwap+close)` → **后半日反转，delay-0（临近收盘交易）**                                                                  |
| 43  | ADV,VOL,TSRANK                | 相对量能的 20 日时序秩 × 7 日反转的 8 日时序秩                                                                                                      |
| 44  | VOL                           | 高价与量的秩相关取负（#3 的高价版）                                                                                                                |
| 45  | VOL                           | 5 日前收盘 20 日均值的排名 × 2 日价量相关 × 5 日 vs 20 日均价相关 → 长周期与短周期相关对比                                                                         |
| 46  | IF                            | 10/20 日均线动量差 > 0.25 → −1；< 0 → +1；否则取 1 日反转 → **均线偏离分段决策**                                                                         |
| 47  | ADV,VWAP,VOL                  | 1/收盘 × 量/adv20 × 高价×高价偏离 + vwap 5 日变化排名 → 复杂量价复合                                                                                   |
| 48  | IND,D0                        | 250 日自相关 × 1 日变化 ÷ 收盘，行业中性化后 ÷ 250 日方差 → **delay-0 + 必须行业分类**                                                                      |
| 49  | IF                            | 同 #46 的核心，阈值改为 −0.1                                                                                                                |
| 50  | VWAP,VOL                      | 量与 vwap 秩相关的 5 日排名，取 5 日最大后取负                                                                                                      |
| 51  | IF                            | 同 #46 的核心，阈值改为 −0.05（#46/#49/#51 共用同一核心表达式）                                                                                        |
| 52  | VOL,TSRANK                    | 5 日最低点的抬升 × 220 日动量差排名 × 量能时序秩                                                                                                     |
| 53  | D0                            | `−delta(((close−low)−(high−close))/(close−low), 9)` → **日内位置指标的 9 日变化，delay-0**                                                    |
| 54  | D0                            | `−((low−close)·open^5) / ((low−high)·close^5)` → 极端的收盘位置比值，**delay-0；分母 (low−high) 为 0 时数值爆炸**                                     |
| 55  | VOL                           | 12 日价格位置（随机指标风格）与量的 6 日秩相关取负                                                                                                       |
| 56  | CAP                           | `−rank(10 日收益/6 日收益) × rank(收益 × 市值)` → **唯一使用市值的 alpha**（小市值+收益 → 反转）                                                             |
| 57  | VWAP,DECAY                    | `−(close−vwap) / 2 日线性衰减的 rank(ts_argmax(close,30))`                                                                               |
| 58  | IND,VWAP,VOL,DECAY,TSRANK     | 行业中性 vwap 与量的相关（窗口 3.92795→**3**）→ 7 日衰减 → 5 日时序秩                                                                                  |
| 59  | IND,VWAP,VOL,DECAY,TSRANK,RED | ⚠️ `0.728317·vwap + 0.271683·vwap ≡ vwap`，**加权部分是障眼法**；真实信号 = 行业中性 vwap 与量的 4 日相关（decay 16 / ts_rank 8）                            |
| 60  | VOL                           | 2×量加权日内位置排名 − 30 日最高点位置排名 → 位置对比                                                                                                   |
| 61  | ADV,VWAP,BIN                  | vwap 相对 16 日最低点的位置排名 < vwap 与 adv180 的 17 日相关排名 → **输出布尔值**                                                                        |
| 62  | ADV,VWAP,BIN                  | 相对"价格结构"比较 → ⚠️ 含 `rank(open)+rank(open)`（＝2×rank(open)，系数影响比较结果，**不可简单删除**）                                                       |
| 63  | IND,ADV,VWAP,DECAY            | 行业中性收盘 2 日变化的 8 日衰减排名 − 加权价与 adv180 的和的相关排名                                                                                        |
| 64  | ADV,VWAP,BIN                  | 开低加权价的 12 日累计与 adv120 的和的相关排名 vs 中间价与 vwap 加权价的 3 日变化                                                                              |
| 65  | ADV,VWAP,BIN                  | 开价×0.0082 + vwap×0.9918（≈vwap）与 adv60 累计的相关排名 vs 开盘 13 日新高距离                                                                       |
| 66  | VWAP,DECAY,TSRANK,RED         | ⚠️ `0.96633·low + 0.03367·low ≡ low`；真实信号 = (low − vwap)/(open − 中间价)                                                              |
| 67  | IND,ADV,VWAP                  | 高价距 2 日最低点的排名 ^（行业中性 vwap 与行业中性 adv20 的 6 日相关排名）                                                                                   |
| 68  | ADV,TSRANK,BIN                | 高价/adv15 秩相关的 8 日时序秩 < 收价×0.518+低×0.482 的 1 日变化排名                                                                                  |
| 69  | IND,ADV,VWAP,TSRANK           | 行业中性 vwap 2 日变化的 4 日最大排名 ^ 加权价与 adv20 的 4 日相关时序秩                                                                                   |
| 70  | IND,ADV,VWAP,TSRANK           | vwap 1 日变化排名 ^ 行业中性收盘与 adv50 的 17 日相关时序秩                                                                                           |
| 71  | ADV,VWAP,DECAY,TSRANK         | 两条衰减项取时序最大；含 `(vwap + vwap)`（＝2·vwap）                                                                                              |
| 72  | ADV,VWAP,VOL,DECAY,TSRANK     | 中间价与 adv40 相关 ÷ vwap/量的时序秩相关 → **两个"相关"的比值**                                                                                       |
| 73  | VWAP,DECAY,TSRANK             | vwap 4 日变化的 2 日衰减排名 vs 开低加权价变化率的反向衰减                                                                                               |
| 74  | ADV,VWAP,VOL,BIN              | 收盘与 adv30 累计的相关排名 < 高×0.026+vwap×0.974 与量的相关排名                                                                                     |
| 75  | ADV,VWAP,VOL,BIN              | vwap 与量的相关排名 < 低价与 adv50 秩相关排名                                                                                                     |
| 76  | IND,ADV,VWAP,DECAY,TSRANK     | vwap 变化衰减 vs 行业中性低价与 adv81 相关的时序秩                                                                                                  |
| 77  | ADV,VWAP,DECAY                | ⚠️ `((high+low)/2 + high) − (vwap + high)` 中 **high 完全抵消** → 真实为 `(high+low)/2 − vwap`，两条衰减取 min                                   |
| 78  | ADV,VWAP,VOL                  | 低×0.352+vwap×0.648 与 adv40 累计的相关 ^ vwap/量秩相关 → **幂次组合**                                                                            |
| 79  | IND,ADV,VWAP,TSRANK,BIN       | 行业中性收×0.607+开×0.393 的 1 日变化排名 < vwap/adv150 时序秩相关                                                                                  |
| 80  | IND,ADV,TSRANK                | 行业中性开×0.868+高×0.132 的 4 日变化取符号排名 ^ 高价与 adv10 相关时序秩                                                                                 |
| 81  | ADV,VWAP,VOL,BIN              | vwap 与 adv10 累计相关的 4 次幂 rank 的 14 日乘积对数排名 < vwap/量秩相关                                                                              |
| 82  | IND,VOL,DECAY,TSRANK,RED      | ⚠️ `0.634196·open + 0.365804·open ≡ open`；真实信号 = 行业中性量与该开价的相关                                                                      |
| 83  | VWAP,VOL,IDEM                 | 振幅/均价 × `rank(rank(volume))`（幂等）÷ (振幅/均价 ÷ (vwap−close)) → 代数化简后接近"裸振幅比"                                                           |
| 84  | VWAP,TSRANK                   | vwap 距 15 日最高的时序秩，取收盘 4 日变化为幂次 → **幂次动态调整**                                                                                        |
| 85  | ADV,VOL,TSRANK                | 高×0.877+收×0.123 与 adv30 相关排名 ^ 中间价与量时序秩的相关                                                                                         |
| 86  | ADV,VWAP,TSRANK,BIN           | ⚠️ `(open+close) − (vwap+open)` 中 **open 抵消** → 真实为 `close − vwap`                                                                 |
| 87  | IND,ADV,VWAP,DECAY,TSRANK     | 收×0.37+vwap×0.63 的 1 日变化衰减 vs 行业中性 adv81 与收盘相关的衰减                                                                                  |
| 88  | ADV,DECAY,TSRANK              | 开高低收**四个秩的线性组合**（rank(open)+rank(low) − rank(high) − rank(close)）→ 清晰的日内结构因子                                                       |
| 89  | IND,ADV,VWAP,DECAY,TSRANK,RED | ⚠️ `0.967285·low + 0.032715·low ≡ low`；真实信号 = low 与 adv10 相关 − 行业中性 vwap 变化                                                        |
| 90  | IND,ADV,TSRANK                | 收盘距 4 日最高距离排名 ^ 行业中性 adv40 与低价相关时序秩                                                                                                |
| 91  | IND,ADV,VWAP,VOL,DECAY,TSRANK | 行业中性收盘与量相关（双重 decay 嵌套）− vwap/adv30 相关衰减 → **双衰减嵌套**                                                                               |
| 92  | ADV,DECAY,TSRANK              | 中间价结构布尔值衰减 vs 低价/adv30 秩相关衰减 → min                                                                                                 |
| 93  | IND,ADV,VWAP,DECAY,TSRANK     | 行业中性 vwap/adv81 相关衰减时序秩 ÷ 收×0.524+vwap×0.476 变化衰减排名                                                                                |
| 94  | ADV,VWAP,TSRANK               | vwap 距 11 日最低排名 ^ vwap/adv60 时序秩相关 → 产物                                                                                            |
| 95  | ADV,TSRANK                    | 开价距 12 日最低排名 < 中间价/adv40 相关 5 次幂的时序秩                                                                                               |
| 96  | ADV,VWAP,VOL,DECAY,TSRANK     | vwap/量秩相关衰减 vs 收盘/adv60 时序秩相关的 argmax 衰减 → 两条时序项取 max                                                                              |
| 97  | IND,ADV,VWAP,DECAY,TSRANK     | 行业中性（低×0.721+vwap×0.279）3 日变化衰减 − low/adv60 时序秩相关衰减                                                                                |
| 98  | ADV,VWAP,DECAY,TSRANK         | vwap/adv5 累计相关衰减 − 开价/adv15 秩相关 argmin 的时序秩                                                                                        |
| 99  | ADV,VOL,BIN                   | 中间价累计/adv60 相关排名 < 低价与量的 6 日相关排名                                                                                                   |
| 100 | IND,ADV,VOL                   | 行业中性（双重 indneutralize）的量加权日内位置 ×1.5 − 行业中性（收盘/adv20 相关 − 30 日最低点位置）→ 再乘相对量能 → **最复杂的几条之一**                                         |
| 101 | —                             | `(close − open) / ((high − low) + .001)` → **日内实体占振幅比（K 线实体比例），delay-1 动量；全篇最简洁可解释的一条**                                            |

---

## 5. 结构化统计与"藏起来的"事实

> 以下全部来自本人对公式文本的**程序化核对**（脚本与原始输出见附录 B），不是目测估计。

### 5.1 算子使用频次（总出现次数）

| 算子                  | 次数      | 算子       | 次数 | 算子                                 | 次数     |
| ------------------- | ------- | -------- | -- | ---------------------------------- | ------ |
| `rank`              | **167** | `delay`  | 38 | `min`（=ts_min）                     | 5      |
| `correlation`       | **70**  | `ts_min` | 14 | `max`（=ts_max）                     | 5      |
| `ts_rank`/`Ts_Rank` | **62**  | `ts_max` | 9  | `abs`                              | 5      |
| `delta`             | **53**  | `scale`  | 9  | `ts_argmax`                        | 4      |
| `sum`               | 48      | `stddev` | 8  | `log`                              | 3      |
| `decay_linear`      | 40      | `sign`   | 8  | `signedpower`                      | 2      |
|                     |         |          |    | `covariance`/`product`/`ts_argmin` | 2 each |

**读法**：`rank`（截面）× `correlation`（时序）× `decay_linear`（衰减）就是这 101 条的全部"骨架"，`covariance` 只用 2 次（#13/#16），`product` 只用 2 次（#29/#81）。

- 使用 `decay_linear` 的 alpha：**22 条**（集中在 #57–#98）
- 使用 `ts_rank`/`Ts_Rank` 的 alpha：**38 条**
- 使用 `adv{d}` 的 alpha：**45 条**（d ∈ {5,10,15,20,30,40,50,60,81,120,150,180}）
- 使用 `vwap` 的 alpha：**43 条**；使用 `volume` 的 alpha：**42 条**；使用 `delay` 的 alpha：**17 条**
- 使用 `returns` 的 alpha：**12 条**（#1/8/14/19/25/29/34/35/36/39/52/56）→ **88% 的 alpha 完全不看收益序列，只吃价量**
- 使用 `sign()` 的：6 条（#7/12/19/30/31/80）；使用 `stddev()` 的：6 条（#1/18/21/22/34/40）
- 使用 `ts_argmin/ts_argmax` 的：6 条（#1/57/60/96/98/100）

### 5.2 真·恒等冗余：7 条（可删，语义完全不变）

| #  | 冗余片段                                          | 化简结果                           | 说明                        |
| -- | --------------------------------------------- | ------------------------------ | ------------------------- |
| 19 | `(close − delay(close,7)) + delta(close,7)`   | `2 × (close − delay(close,7))` | 外层套 `sign()`，**系数 2 无影响** |
| 59 | `(vwap * 0.728317) + (vwap * (1 − 0.728317))` | `vwap`                         | 同一字段两次加权，权重和为 1           |
| 66 | `(low * 0.96633) + (low * (1 − 0.96633))`     | `low`                          | 同上                        |
| 77 | `((high+low)/2 + high) − (vwap + high)`       | `(high+low)/2 − vwap`          | `high` 完全抵消               |
| 82 | `(open * 0.634196) + (open * (1 − 0.634196))` | `open`                         | 同上                        |
| 86 | `(open + close) − (vwap + open)`              | `close − vwap`                 | `open` 完全抵消               |
| 89 | `(low * 0.967285) + (low * (1 − 0.967285))`   | `low`                          | 同上                        |

**结论**：论文是**故意注入这类"稀释/混淆项"**&#x7684;（论文明确说这些是 WorldQuant 的**专有 alpha**，"we provide as many details as we possibly can within the constraints imposed by the proprietary nature"）。因此**照抄公式去实现，会把噪声当成信号**——这是复现时最容易被忽略的一条。

> **反面对照（不可删）**：#62 的 `rank(open) + rank(open)`（＝2×rank(open)）与 #71 的 `(vwap + vwap)`（＝2×vwap）**看似同类冗余，但系数落在比较/乘积里，删掉会改变信号**，只是写法难看。**必须逐条代数化简后再判断。**

另有**纯书写冗余**：`(-1 * 1)` 出现于 #7/21/27/46/49/51（就是 −1）；`(0 - (1 * (...)))` 出现于 #56/57/60/100（就是取负）；#33 的 `^1` 是无效幂次。

### 5.3 幂等冗余：`rank(rank(·))` 出现在 #29、#31、#83

`rank` 是横截面单调变换，**叠加不产生任何新信息**：

- #29 有两处 `rank(rank(·))`（其中一处还是 `rank(rank(scale(log(sum(...)))))`）
- #31 有 `rank(rank(rank(decay_linear(...))))`（三重）
- #83 有 `rank(rank(volume))`

> 注意：#4 的 `Ts_Rank(rank(low), 9)` **不是**幂等嵌套——外层是**时序**秩，内层是**截面**秩，两者的组合是有意义的（我最初的误判已通过脚本纠正）。

### 5.4 小数窗口是障眼法（对实现影响最大的一条）

论文算子定义原文：**"`ts_O(x, d)` = operator O applied across the time-series for the past d days; non-integer number of days d is converted to floor(d)"**。

因此 #58–#100 里所有 `3.92795`、`16.1219`、`20.8187`、`49.6054` 这类"精修过的"小数窗口，**真实窗口就是 floor 后的整数**：

| #   | 原文写法                                                            | 实际等价                    |
| --- | --------------------------------------------------------------- | ----------------------- |
| 58  | `(…, 3.92795), 7.89291), 5.50322)`                              | `3, 7, 5`               |
| 61  | `ts_min(vwap, 16.1219)` / `correlation(vwap, adv180, 17.9282)`  | `16 / 17`               |
| 72  | `8.93345, 10.1519, 3.72469, 18.5188, 6.86671, 2.95011`          | `8, 10, 3, 18, 6, 2`    |
| 93  | `17.4193, 19.848, 7.54455, 2.77377, 16.2664`                    | `17, 19, 7, 2, 16`      |
| 98  | `26.4719, 4.58418, 7.18088, 20.8187, 8.62571, 6.95668, 8.07206` | `26, 4, 7, 20, 8, 6, 8` |
| 100 | `5` / `30`（本条本来就是整数）                                            | —                       |

统计：**101 条中有 40 条使用了 ≥4 位小数常量**——其中大部分是`d` 参数的装饰性小数。**实现时第一步就该把所有窗口取 floor，把公式"洗干净"。**

### 5.5 输出为离散值的 alpha：22 条

- **含条件分支（输出分段常数）11 条**：#1、7、9、10、21、23、24、27、46、49、51
- **顶层为 `<` 比较（输出仅 0/1 或 0/−1）11 条**：#61、62、64、65、68、74、75、79、81、86、99

> 实务含义：这 22 条本质是**二元择时开关**，而非连续打分。它们对阈值极度敏感（如 #46/49/51 只差 −0.05/−0.1/0.25），**在样本外极易失效**，且不能用"信号强度加权"的方式组合。

### 5.6 依赖外部数据的 alpha

| 依赖                        | 条数     | 编号                                                      |
| ------------------------- | ------ | ------------------------------------------------------- |
| **行业分类**（`IndNeutralize`） | **18** | #48、58、59、63、67、69、70、76、79、80、82、87、89、90、91、93、97、100 |
| **市值**（`cap`）             | 1      | #56                                                     |
| 成交额 `adv{d}`              | 45     | 见 §5.1                                                  |
| vwap                      | 43     | —                                                       |

- 18 条需要行业分类 → **没有可靠行业映射就无法复现论文里 18% 的 alpha**，且论文明确"同一 alpha 内多个 IndClass 不必来自同一套分类"，**人为排除了精确复现的可能**。
- #100 甚至出现 `indneutralize(indneutralize(x, subindustry), subindustry)` **同一级别中性化两次**（第二次是恒等操作）——又一处冗余。
- **只有 1 条用市值**（#56），说明这批 alpha 是**极致的价量因子**，不是基本面因子。

### 5.7 结构性重复：不是 101 个独立想法

| 组               | 编号                                                        | 关系                                                                                                                 |                                |
| --------------- | --------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ | ------------------------------ |
| 条件版双胞胎          | #9 / #10                                                  | 同一逻辑，窗口 5 日 vs 4 日，后者加 rank                                                                                        |                                |
| **共用同一核心**      | #46 / #49 / #51                                           | 核心表达式 `((delay(close,20)−delay(close,10))/10) − ((delay(close,10)−close)/10)` **逐字相同**，只有阈值不同（0.25 / −0.1 / −0.05） |                                |
| 同类变体            | #24 vs #46/49/51                                          | 同族（100 日均线变化率阈值 5%），窗口不同                                                                                           |                                |
| 日内位置对           | #53 / #54                                                 | 都基于 `(close−low) − (high−close)` 的归一化，且都是 delay-0                                                                  |                                |
| 低价/收盘量价对        | #13 / #16                                                 | \`covariance(rank(close                                                                                            | high), rank(volume))\` 的结构完全相同 |
| vwap/volume 相关族 | #72 / #75 / #78 / #96                                     | 都在算 vwap/量/adv 之间的相关或秩相关                                                                                           |                                |
| 行业中性衰减族         | #58 / #59 / #63 / #69 / #70 / #76 / #87 / #91 / #93 / #97 | 结构模板高度雷同（行业中性量价 → decay_linear → Ts_Rank）                                                                          |                                |

**含义**：论文的"平均两两相关 15.9%"是在**存在上述重复**的前提下得到的；而**去掉冗余与同族重复后的"有效独立想法"数量，明显少于 101**（粗估 60–75 个量级，此为我的定性判断，非论文结论）。

---

## 6. 实现指南（工程坑清单）

### 6.1 数据口径

1. **复权**：`returns` 定义是"收盘对收盘收益"，`delay` 会跨除权除息日 → **必须用前复权/后复权价**，或对 `delay` 做除权调整（论文对均值回归例子特别注明"yesterday's close is adjusted for any splits and dividends if the ex-date is today"）。
2. **`vwap`**：A 股多数数据源（含 Tushare 日线）没有原生日频 vwap（**这是 43 条 alpha 的硬依赖**）。可用的替代方案按优先级：
   - ① **`amount / vol`**（成交额 ÷ 成交量）——数学上**就是**当日成交量加权均价，是最忠实的替代（注意 Tushare 中 `amount` 单位是千元、`vol` 单位是手，需统一量纲）；
   - ② 用分钟/逐笔数据自行加权（最准确，但成本最高）；
   - ③ `(high + low + close) / 3` ——**不要用**，与真 vwap 的定义差异大，会毁掉 43 条 alpha。
3. **`cap`（市值）**：#56 唯一需要。必须用**当日**市值（收盘价 × 总股本），且要注意 `returns * cap` 里的 cap 是否该滞后一日（论文未说明，**存在前视偏差风险**）。
4. **`adv{d}`**：定义为 **average daily dollar volume**，是**成交额（金额）**，不是成交量（股数）。误用 vol 会让 45 条 alpha 全部失真。
5. **`returns`**：日频**收盘对收盘**收益，且论文明确要求"若今日除权除息，昨日收盘需调整"→ 用复权价或自行做除权调整。
6. **行业分类**：18 条需要。A 股可用申万一级/二级/三级近似映射到 `sector / industry / subindustry`，但**级别映射带主观性**（论文本身就留了后门，见 §7 坑 3）。
7. **停牌 / 涨跌停 / 新股**：论文**完全没有讨论**，但 A 股必须处理：
   - 停牌 → 影响 `rank` 的截面分母、`delay` 的取值；
   - 涨跌停 → 当日不可成交，直接影响 delay-0 alpha 与所有高换手因子的可实现性；
   - 新股 → 无 250 日历史，会使 #19/#24/#32/#37/#48/#52/#56 这类长窗口因子在初期为 NaN。

### 6.2 算子实现要点（按踩坑概率排序）

1. **`rank` 的归一化口径必须先定死**：社区通行做法是映射到 `[0,1]`（如 `(rank-1)/(n-1)`）。这直接决定 #1 的 `−0.5`、#27 的 `>0.5`、#61 的 `<` 比较是否有意义。用 `pandas.rank(pct=True)` 得到的是 `(0,1]`，**口径不同、结果不同**，务必全库统一。
2. **`ts_rank(x, d)` 返回时序百分位**（WorldQuant 口径），不是"第几大"。与 `rank`（截面）是最容易混淆的一对算子。
3. **`scale(x)` 默认 a = 1**：即 `x → x / sum(|x|)`，且必须在**截面**上做（当日全市场），不能逐股票做。
4. **`decay_linear(x, d)` 的权重方向别写反**：权重是 `d, d−1, …, 1` 归一化，**最近一期权重最大**；共 d 个权重（不是 d+1）。向量化实现用卷积核 `[d, d-1, ..., 1] / (d(d+1)/2)`。
5. **`product(x, d)` 必须取对数实现**：`exp(sum(log(x), d))`，否则长窗口乘积会数值溢出/下溢。
6. **`correlation/covariance(x, y, d)`**：d 日滚动窗口 Pearson 相关/协方差；常数序列（分母 0）时的行为**论文未定义**。
7. **除零与 NaN 必须显式处理**：`close^5`、`(low − high)`、`rank(vwap + close)`、`stddev`、`correlation` 分母都可能为 0（#54 分母含 `(low−high)`，一字跌停时 = 0）。论文未定义，实现时必须加保护（inf/NaN → 置 0 或剔除该股票）。
8. **`signedpower(x, a)` 保留符号**：#1 中 `SignedPower(returns < 0 ? stddev(returns,20) : close, 2.)` 得到的是**平方（带符号）**，不是绝对值。
9. **必须全向量化**：101 条 × ~4,000 只股票 × ~2,500 交易日 ≈ 10⁹ 量级浮点运算；最长回看窗口 **250 个交易日**（#19/#48/#52/#32 的 220–230 窗口、#37 的 200、#24/#48 的 250）→ **至少留 1 年预热期**，逐日 pandas 循环不可行。
10. **`indneutralize` 是等权去均值**（论文措辞 "cross-sectionally demeaned within each group g"）；若改用市值加权，结果不同。

### 6.3 复现前必做的 5 件事（checklist）

- [ ] 把全部小数窗口 **floor 成整数**（§5.4）——这是"洗干净公式"的第一步
- [ ] 逐条做**代数化简**，剔除 7 条恒等冗余 + 3 条幂等冗余（§5.2 / §5.3）
- [ ] 明确并固定 `rank` 的归一化口径（§6.2 第 1 条）
- [ ] 用 `amount / vol` 构造真 vwap，**不要用 (H+L+C)/3**
- [ ] 回测必须**扣双边交易成本 + 冲击成本**，并做**涨跌停/停牌可成交性过滤**——否则结果没有意义

---

## 7. 批判性评估：这篇论文的 7 个坑

按"能否照搬"的杀伤力排序。

**坑 1｜业绩全部是毛收益，且样本期特殊。** 论文原文明确："The performance figures are exclusive of any trading or transaction costs, price impact, etc."。平均日换手率 0.5456、中位持有期 2.1 天 —— **这类高换手策略对成本极度敏感**。样本期 2010-01-04 – 2013-12-31 是美股零利率 + 高流动性 + HFT 大发展的特殊窗口。

**坑 2｜`min/max` 的语义在论文里自相矛盾（对实现杀伤力最大）。** 算子定义写的是 `min(x, d) = ts_min(x, d)`，即第二个参数应是**天数**；但 #71、73、76、77、82、87、88、92、96 共 **9 条**都写成 `max(表达式A, 表达式B)`，第二个参数是**另一个表达式**，按字面定义无法求值。社区通行做法是"逐元素取大/小"，但**论文从未这么说** —— 每一条涉及 min/max 的 alpha 都建立在这个未言明的假设上。

**坑 3｜18 条依赖行业分类，且论文自留后门。** 论文原文："Multiple IndClass in the same alpha need not correspond to the same industry classification." —— 同一公式里的多个 `IndClass` **可以来自不同分类体系**，等于主动切断了精确复现路径。

**坑 4｜公式里注入了混淆项。** §5.2 的 7 条恒等冗余 + §5.3 的 3 条幂等嵌套 + 40 条装饰性小数窗口（§5.4），说明论文在"可读性"与"保密"之间做了刻意权衡（论文自陈受 "constraints imposed by the proprietary nature" 限制）。**照抄公式 = 把噪声当信号。**

**坑 5｜数据私有、universe 未披露、"80/101 在生产"不可验证。** 论文说 80 条仍在生产环境，但 "For proprietary reasons, we are not at liberty to state precisely which ones." —— 无法验证。股票池定义（是否含小市值、是否剔除低价股/ST）、再平衡时点、成交价假设**全都没有给出**。

**坑 6｜除交易成本外的实盘约束一概未讨论。** delay-0 alpha（#42/#48/#53/#54）假设"在收盘价或尽量接近收盘价成交"；论文自己承认 Figure 1 里 Sharpe / 波动率 / 收益的极端离群点 "are due to the delay-0 alphas" —— **最亮眼的业绩正来自最不可执行的部分**。此外未讨论：卖空可得性与借券成本、**容量（capacity）**、冲击成本、涨跌停。

**坑 7｜发表即衰减（publication decay）。** 论文 2015 年底公开，公式即成为公开知识。论文自己指出 alpha 是 "faint and ephemeral"、其universe "very fluid"。**（判断，非论文结论）** 任何人人可复制的部分，其超额收益都会在公开后被套利掉，因此"论文里的 Sharpe 均值 2.265"几乎肯定不代表今天可获得的收益。

> **一句话**：这篇论文的**学术价值 > 工程价值 > 投资价值**。正确用法是"学会怎么写因子"，而不是"拿 101 条去交易"。

---

## 8. 后续文献与生态（2020 年后）

这篇论文已经成为"公式化因子挖掘（Formulaic Alpha Factor Mining, FAFM）"这一研究方向的事实基准。

> ⚠️ 下表中除论文本身外，**均为检索所得线索，未逐篇精读**，引用前必须回原文核对。

| 方向      | 代表工作                                                                                               | 与本论文的关系                                 |
| ------- | -------------------------------------------------------------------------------------------------- | --------------------------------------- |
| 进化算法挖因子 | AutoAlpha（arXiv:2002.08245）                                                                        | 明确以 101 条为"人工设计因子"对照基线                  |
| 强化学习挖因子 | AlphaGen（Yu et al.）                                                                                | 输出形式是"公式"，与 101 条同构                     |
| LLM 挖因子 | AlphaAgent（arXiv:2502.16789）；Enhancing Prompt-Based LLM-Generated Alphas（arXiv:2509.01393）         | 用 LLM 生成/变异公式，把 101 条当作 ground truth 示例 |
| 评测基准    | AlphaBench（ICLR 2026）；AlphaEval（arXiv:2508.13174）；AlphaQCM                                         | 把 101 条作为 benchmark 组成部分直接纳入            |
| 开源实现    | `yli188/WorldQuant_alpha101_code`；DolphinDB 的 WQ101 factor 文档；`HKUDS/Vibe-Trading`（含 alpha101 因子池） | 可直接对照的 Python / DolphinDB 实现，复现时优先参考    |

> 多个后续工作都提到同一个痛点：**算子的语义歧义（obscure operator precedence / windowing / composition）使 101 条公式难以被机器正确解析** —— 与 §7 坑 2 是同一个问题。

---

## 9. 与 dayOne 体系的关系：能用来做什么、不能做什么

### 9.1 定位差异（必须先讲清楚）

| 维度   | dayOne 既有体系            | 101 Formulaic Alphas         |
| ---- | ---------------------- | ---------------------------- |
| 持有期  | 年                      | **0.6–6.4 天**                |
| 收益来源 | 企业价值增长 + 分红 + 估值回归     | 截面相对价值的短期统计偏差                |
| 组合形态 | 集中持仓（≤10 只）            | 美元中性多空，数千只股票                 |
| 数据   | 财报 + 现金流 + 产业调研        | **纯价量**（88% 不看收益序列，仅 1 条用市值） |
| 决策依据 | 护城河 / FCF / ROE / 安全边际 | 无经济理论，纯经验挖掘                  |
| 换手   | 极低                     | 极高（中位持有 2.1 天）               |

**结论：两套体系在方法论上正交，不能混用打分。** 用 101 alphas 去给茅台/长电"打分"没有意义。

### 9.2 三种"用得上"的方式（按推荐度排序）

**方式 A（推荐）｜当作"因子思想库"，用于审视自己的定性判断。**  
把可解释的模式抽象成可检验的假设，例如：

- #101（日内实体/振幅）、#41（√(high·low) − vwap）、#88（四个价格秩的线性组合）→ 本质是"**市场对当日价格分歧程度的度量**"。可用于检验"股价异动是否伴随异常分歧"，对接 `02_选股框架与工具/股价异动快速归因模板（news-pulse）.md`。
- #19 / #39（长周期累计收益 × 短期反转）→ 可检验"长期动量 + 短期反转"在 A 股核心持仓上是否成立。

**方式 B（推荐）｜当作 `weekly_harness` 的定量对照素材。**  
dayOne 与 `weekly_harness` 已有"定性 → 定量验证"的联动机制（见 `CLAUDE.md` §七）。建议路径：

1. 在 `weekly_harness` 实现算子库，先落地 **8–10 条最干净的因子**：#101、#41、#42、#43、#12、#6、#3、#13、#88、#57；
2. 计算它们与库内持仓（茅台/长电/神华/宁德/腾讯…）的 **IC / 分层收益 / 与 FCF-Yield 因子的相关系数**；
3. 目的**不是**做择时，而是回答一个真问题：**"我的持仓收益里，有多少其实来自短期价量噪声，而不是基本面？"**

**方式 C（谨慎）｜当作纯量化策略原型。**  
若要做，必须同时满足：扣双边成本后 IC 仍显著、可成交性过滤、A 股 T+1 下剔除 4 条 delay-0、以组合而非单因子形式交易。**这已超出 dayOne 的定位，只应在 `weekly_harness` 侧做研究性回测。**

### 9.3 明确不适用

- ❌ 不做**个股买卖决策**依据（无经济理论、无基本面输入）；
- ❌ 不用于**低频 / 集中持仓**组合（因子半衰期约 2 天，与年持仓期严重不匹配）；
- ❌ 不用于 **A 股 delay-0 策略**（T+1 制度下 #42/#48/#53/#54 不可实现）。

---

## 10. 待办与开放问题

- [ ] 在 `weekly_harness` 实现算子库（约 20 个算子，全部向量化），跑通"10 条最干净因子"的 IC 测试，并与 FCF-Yield 因子做相关矩阵。
- [ ] 逐条做**代数化简**，消掉 §5.2 / §5.3 的全部 10 条冗余，产出一份"洗净版公式"（clean 101）。
- [ ] 验证 §5.4 的 floor 规则是否适用于 `decay_linear` / `correlation` / `sum`（论文该句以 `ts_{O}` 表述，**对其他算子属推断**）。
- [ ] 补做"发表后衰减"的实证查找：找一篇真正做过 101 alphas 样本外复现并报告衰减幅度的论文（目前只找到"以 101 为基线"的工作，**未找到可信的衰减量化数据**）。
- [ ] A 股适用性实测：涨跌停 / 停牌 / T+1 对 IC 的实际影响。
- [ ] A 股数据口径实地核查：用 `06_工具与代码/tushare_tools/` 验证 `amount / vol` 的量纲换算与是否含盘后。

---

## 附录 A：数据与来源清单

| 内容                             | 来源                                                                                              | 获取日期       |
| ------------------------------ | ----------------------------------------------------------------------------------------------- | ---------- |
| 论文全文（101 条公式、算子定义、Table 1–5）   | arXiv:1601.00991（PDF 全文）                                                                        | 2026-09-29 |
| 论文引用信息（Wilmott 2016(84):72–81） | arXiv 页面 + 二次文献（ICLR 2026 AlphaBench 参考文献表）                                                     | 2026-09-29 |
| 后续文献清单（§8）                     | Google 检索（AutoAlpha / AlphaGen / AlphaAgent / AlphaBench / AlphaEval / AlphaQCM / Vibe-Trading） | 2026-09-29 |
| 101 条公式的结构化统计（§5）              | **本人脚本**（本地 `/tmp` 临时运行，未入库、未提交）                                                                | 2026-09-29 |

**数据纪律说明**：本文数字分三类 —— ① 论文原文数值（§2.2 表，逐字取自 PDF）；② 本人程序化统计（§5、附录 B，脚本可复跑）；③ 检索所得线索（§8，已标注"未精读"）。**未使用任何凭记忆引用的数字。**

## 附录 B：程序化核对记录（可复跑）

```text
[1] total alphas parsed: 101   (ids contiguous 1..101: True)
[2] IndNeutralize 的 alpha: 18 -> [48,58,59,63,67,69,70,76,79,80,82,87,89,90,91,93,97,100]
    使用 cap 的 alpha:        1 -> [56]
[3] 算子总出现次数: rank 167 | correlation 70 | ts_rank 62 | delta 53 | sum 48 |
    decay_linear 40 | delay 38 | ts_min 14 | ts_max 9 | scale 9 | stddev 8 | sign 8 |
    abs 5 | min 5 | max 5 | ts_argmax 4 | log 3 | signedpower 2 | covariance 2 |
    product 2 | ts_argmin 2
[4] 真·恒等冗余（同字段两次加权，权重和=1）: 4
    Alpha#59 0.728317*vwap  + (1-0.728317)*vwap  == vwap
    Alpha#66 0.96633*low    + (1-0.96633)*low    == low
    Alpha#82 0.634196*open  + (1-0.634196)*open  == open
    Alpha#89 0.967285*low   + (1-0.967285)*low   == low
    真实跨字段加权（非冗余）: 14 条 alpha / 15 处
[5] 共用完全相同的 10/20 日均线动量差核心: [46, 49, 51]
[6] 含条件分支（分段常数输出）: 11 -> [1,7,9,10,21,23,24,27,46,49,51]
    顶层为 '<' 比较（布尔输出）: 11 -> [61,62,64,65,68,74,75,79,81,86,99]
[7] 使用 >=4 位小数常量的 alpha: 40 / 101
[A] rank(rank(·)) 幂等嵌套: #29, #31, #83   （#4 的 Ts_Rank(rank(·)) 为脚本误报，已排除）
[B] X + X 自加: #62 rank(open)+rank(open) ; #71 (vwap + vwap)  → 系数有实质影响，不可删
[C] min/max 第二参数为表达式（非天数）: 9 -> [71,73,76,77,82,87,88,92,96]
[D] 分算子 alpha 计数: ts_rank 38 | decay_linear 22 | vwap 43 | volume 42 |
    adv{d} 45 | returns 12 | delay 17
    数值窗口 d 取值域: {5,10,15,20,30,40,50,60,81,120,150,180}（adv）；最长回看 250 日
```

---

## 🔍 Q-Meta 自我审计

### Q-Meta-1：我最没把握的事情是什么？

1. **`decay_linear` / `correlation` / `sum` 的窗口是否也适用 floor 规则？**
   - 没把握的原因：论文只对 `ts_{O}(x, d)` 明确写了"non-integer number of days d is converted to floor(d)"。而 `decay_linear(x, d)`、`correlation(x, y, d)`、`sum(x, d)` 在附录 A.2 中是**独立定义的算子**，严格按字面**不能直接套用** floor 规则。我把它写成"社区通行做法"，这是**我的推断，不是论文原文**。
   - 验证方式：对照权威第三方实现（DolphinDB 的 WQ101 factor 公开文档、`yli188/WorldQuant_alpha101_code`），确认 `decay_linear(x, 7.89291)` 的实际行为。
2. **§5.4 表格里"实际等价"的整数映射，建立在上一条假设之上。**
   - 没把握的原因：如果 floor 规则不适用于 `decay_linear`/`correlation`，那 #58 = `3/7/5`、#72 = `8,10,3,18,6,2` 这类映射就可能错（虽然结论"窗口只能是整数"仍然成立）。
   - 验证方式：同第 1 条。
3. **18 条 `IndNeutralize` 清单未经第二来源交叉验证。**
   - 没把握的原因：我的结论来自对 PDF 提取文本的正则匹配（能容忍大小写差异），但**如果 PDF 提取时有字符级丢失，可能漏匹配**。我没有用开源实现库逐条对齐编号。
   - 验证方式：与 DolphinDB WQ101 或 `yli188` 实现的编号逐条比对。
4. **§2.2 的论文数值是我从 PDF 提取文本中"读"出来的，未做二次校验。**
   - 没把握的原因：Table 1–5 在 PDF 里是表格，提取后有错位风险（例如 `1/τ` 行与 `τ` 行混淆）。我逐项对照了正文散见的数字（如 15.9% / 14.3% / 0.76 / 1,006 个观测 / 80 of 101），**这些都能对上**，但表内 12 个分位数没有独立来源可验。
   - 验证方式：与 Wilmott 正式版 PDF 或 SSRN 版本对照。

### Q-Meta-2：我最大的遗漏是什么？

1. **完全没有量化"发表后衰减" —— 而这才是"今天还能不能用"的唯一关键问题。**
   - 为什么重要：我在 §7 坑 7 只给了定性判断，并承认没找到可信的衰减量化数据。**如果用户真正想做的是"用这些因子赚钱"，这份笔记回答不了核心问题。**
   - 影响：§9 方式 C 因此缺乏可行性结论；若要推进，第一步不是写算子，而是先找 101 alphas 的样本外复现证据（2016 年后）。
2. **遗漏了"容量（capacity）"这一维度。**
   - 为什么重要：平均换手 0.5456、持有期 2.4 天、数千只股票的多空组合 → **这类策略的资金容量上限极低**，可能是"策略有效但赚不到钱"的决定性原因。论文完全不讨论容量，我也没补。
   - 影响：直接影响"能否落地"的判断 —— 即使 IC 显著，容量不足仍不可用。
3. **遗漏了"组合构建层"（如何把 101 条合成 mega-alpha）。**
   - 为什么重要：论文的**核心论点是"不交易单个 alpha，而是组合成 mega-alpha"**，但论文没有给出任何组合方法（定权、去相关、优化），论文自己只提到"样本协方差矩阵严重奇异"这个困难。我在 §9 也只建议"跑 IC"，没触及组合层。
   - 影响：若要做方式 B/C，**真正的工作量在组合层而非因子层**，我的笔记低估了这部分。
4. **遗漏了对 A 股数据口径的实地核查 —— §6.1 的 `vwap` 替代方案是未经验证的建议。**
   - 为什么重要：我提出 `vwap = amount / vol`，但没有真的用 `06_工具与代码/tushare_tools/` 拉一次数据验证（单位换算、是否含盘后固定价格交易、是否复权）。Tushare `vol` 单位是"手"、`amount` 单位是"千元"，换算系数我没有实测。
   - 影响：§6.1 第 2 条在动手前必须先跑一次数据验证，否则可能整条链路口径错误。

*（本笔记为论文研读整理，非投资建议；任何交易决策请自行独立验证。）*
