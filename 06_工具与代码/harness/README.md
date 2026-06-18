# DayOne 调研 Harness

> 输入「研究比亚迪」→ 自动抓数据 → 助手完成分析 → 自动归档  
> **V1.1 新增**：`--fund` 模式支持基金分析（基于博格常识投资框架）

## 快速开始

```bash
# 1. 安装依赖
pip install tushare pandas

# 2. 配置 Tushare Token（已在 tushare_tools/.env 中配置）
# 无需额外 API Key（LLM 使用当前 CodeBuddy 系统）

# 3. 个股调研
cd 06_工具与代码/harness
python harness.py 比亚迪

# 4. 基金分析（NEW!）
python harness.py --fund 沪深300ETF
python harness.py --fund 510300
```

## 双阶段工作流

### 阶段 1：数据准备（Python）

```bash
# 个股
python harness.py 比亚迪

# 基金
python harness.py --fund 510300
```

自动完成：
1. **Planner** → 识别股票/基金（Tushare 查代码/类型/市场）→ `spec.json`
2. **Sprint 1** → 抓取 Tushare 数据（个股：财务数据 / 基金：费率+净值+持仓+经理）→ `data.json` + 保存搜索任务
3. **Sprint 2** → 保存报告撰写任务 → `sprint2_report_task.json`
4. **Sprint 3** → 保存质检任务 → `sprint3_qc_task.json`
5. **Evaluator** → 保存验收任务 → `evaluator_task.json`

输出指令给 CodeBuddy 助手。

### 阶段 2：LLM 执行（CodeBuddy 助手）

助手依次执行：
1. **搜索** → 读 `sprint1_search_task.json` + web_search → 写 `search_notes.md`
2. **撰写** → 读 `sprint2_report_task.json` → 生成 → 写 `report_draft.md`
3. **质检** → 读 `sprint3_qc_task.json` → 补全 → 写 `report_final.md`
4. **验收** → 读 `evaluator_task.json` → 评分 → 写 `eval_result.json`
5. **归档** → `python harness.py --archive <ts_code>`（基金加 `--fund`）

## 基金分析 vs 个股分析

| 维度 | 个股模式 | 基金模式（`--fund`） |
|------|---------|-------------------|
| 数据源 | Tushare 利润表/现金流/分红 | Tushare fund_basic/nav/portfolio/manager/share |
| 分析框架 | 五大框架（费雪/马克斯/卡拉曼/西格尔/帕伯莱）| 博格 F1-F6（成本/基准/回报源/管理人/RTM/持仓匹配）|
| 核心武器 | 杜邦拆解 + 估值三视角 | 10年成本吞噬模拟 + 替代品测试 |
| 结论格式 | 买入候选/观察名单/排除 | 可买入/可持有/应替换/应回避 |
| 归档路径 | `03_市场调研/A股/{行业}/` | `03_市场调研/基金/{类型}/` |
| 适用标的 | A股/港股个股 | ETF/指数/主动/债券/QDII 基金 |

## 目录结构

```
harness/
├── harness.py          # 主入口（数据准备 + 归档，--fund 切换模式）
├── planner.py          # Planner Agent（股票/基金识别）
├── generator.py        # 任务调度（个股 Sprint 1/2/3 + 基金 Sprint 1/2/3）
├── evaluator.py        # 验收任务保存（自动判断资产类型）
├── llm_client.py       # 上下文构建 + Prompt 加载（含基金版构建器）
├── run_tushare.py      # 个股 Tushare 数据获取
├── run_fund.py         # 基金 Tushare 数据获取（NEW!）
├── prompts/
│   ├── planner.md
│   ├── sprint1.md / sprint2.md / sprint3.md / evaluator.md    # 个股版
│   ├── sprint1_fund.md / sprint2_fund.md                      # 基金版（NEW!）
│   ├── sprint3_fund.md / evaluator_fund.md                    # 基金版（NEW!）
├── workspace/{ts_code}/
│   ├── spec.json
│   ├── data.json
│   ├── sprint1_search_task.json / sprint1_search_done.json
│   ├── sprint2_report_task.json / sprint2_report_done.json
│   ├── sprint3_qc_task.json / sprint3_qc_done.json
│   ├── evaluator_task.json
│   ├── *_system_prompt.md
│   ├── search_notes.md      ← 助手写入
│   ├── report_draft.md      ← 助手写入
│   ├── report_final.md      ← 助手写入
│   ├── eval_result.json     ← 助手写入
│   └── run_log.md
└── README.md
```

## 报告要求

### 个股报告
- 五大框架打分（费雪/霍华德马克斯/卡拉曼/西格尔/帕伯莱，0-100）
- 估值三视角（水位 + 中枢 + 同行 + 买卖区间）
- 所有财务数字标注「（来自Tushare）」
- 投资结论「买入候选/观察名单/排除」三选一
- ≥ 3 条独立风险提示

### 基金报告（NEW!）
- F1-F6 六模块打分（/10 + 加权总分 /60）
- **10 年成本吞噬模拟**（博格核心武器）
- **替代品测试**（最便宜同类对比）
- 所有数字标注来源
- 投资结论「可买入/可持有/应替换/应回避」四选一
- ≥ 3 条独立风险提示

## 归档

验收通过后：

```bash
# 个股
python harness.py --archive 002594.SZ
# → 报告归档到 03_市场调研/A股/汽车/比亚迪_002594SZ_深度调研_202606.md

# 基金
python harness.py --archive 510300.OF --fund
# → 报告归档到 03_市场调研/基金/ETF/华泰柏瑞沪深300ETF_510300OF_基金分析_202606.md
```

→ 同步更新 `05_学习与复盘/research_log.md`
