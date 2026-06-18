# 讨论：Microsoft RD-Agent 项目调研

> 状态：进入规划阶段 | 轮次：R3 | 日期：2026-03-30

## 🔵 当前焦点

- **RD-Agent 与 a-quant 现有基础设施的接入方案（已有足够信息进入规划）**

## ✅ 已确认

- 运行环境：macOS（conda env: qlib-quant, Python 3.10）
- 量化目标市场：A 股（CSI300，516只，2016-2020）
- 数据来源：tushare（已采集到 PostgreSQL a_quant 库）
- 已有 Qlib 数据：`data/qlib_data/cn_data`（3875只股票，1999-2020）
- 已有 Qlib 格式基本面因子：`FundamentalHandler`（575,340行，PIT延迟验证通过）
- 已有完整因子管线：月频 ICIR 0.6968，Enhanced 月频 IC +46% vs Baseline
- 已有 tushare converter：`src/qlib_converter/converter.py`
- 已有 TradingAgents-CN（本地 clone）

## ⚪ 待规划

- [ ] 实施方案选择：直接接入 vs 借鉴架构自建（核心决策）
- [ ] macOS 环境的 Docker Desktop 绕过方案验证
- [ ] A 股财报 Copilot 模式适配（中文 PDF + DeepSeek）

## ❌ 已否决

（暂无）

---

## 关键发现：a-quant 现有基础 vs RD-Agent 需求对照

| RD-Agent(Q) 需要 | a-quant 现有状态 | Gap |
|-----------------|----------------|-----|
| Qlib 格式数据 | ✅ `data/qlib_data/cn_data` 已就绪 | 无 |
| 财务因子数据（Qlib Handler） | ✅ `FundamentalHandler` 已实现 | 无 |
| PIT 时间点数据 | ✅ 四表均有 PIT 语义，延迟验证通过 | 无 |
| 中文股票宇宙（CSI300） | ✅ 516只，2016-2020 | 无 |
| Linux 运行环境 | ❌ macOS | 需要 Docker Desktop 绕过 |
| LLM API | ❌ 未配置 | 需要 DeepSeek/OpenAI API Key |

## 📐 推荐实施路径（待规划阶段验证）

**推荐：直接接入 RD-Agent(Q)**，原因：
1. Qlib 数据和 Handler 已就绪，几乎零准备工作
2. 复现 $10/次因子挖掘的官方承诺，需要亲自验证
3. `fin_factor_report` 模式可直接读取中文财报提取因子
4. 架构借鉴可以在跑通后再考虑

**替代：借鉴 R-D 循环架构，用 a-quant 自建**
- 适合：对 RD-Agent 依赖度要求低，或 macOS 跑不通时
- 复杂度更高，开发周期更长
