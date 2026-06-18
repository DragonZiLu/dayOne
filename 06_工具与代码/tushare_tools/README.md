# Tushare Pro A股数据获取工具包

> 本工具包用于通过 Tushare Pro API 程序化获取A股公司财务数据、财报、估值指标等  
> 参考 `~/Work/weekly_harness` 项目的实现模式

## 一、快速开始

### 1. 安装依赖
```bash
pip install -r requirements.txt
```

### 2. 配置 Token
```bash
# 复制配置模板
cp .env.template .env

# 编辑 .env 文件，填入你的 Tushare Pro token
# Token 获取地址: https://tushare.pro/register
```

或者从 `weekly_harness` 项目复制已有配置：
```bash
cp ~/Work/weekly_harness/.env ./
```

### 3. 运行示例
```bash
# 获取贵州茅台（600519.SH）的基本信息和财务数据
python tushare_helper.py
```

---

## 二、核心功能

### 2.1 获取股票基本信息
```python
from tushare_helper import init_pro, get_stock_basic_info

pro = init_pro()
basic_info = get_stock_basic_info(pro, "600519.SH")
print(basic_info)
```

返回数据包括：
- 股票代码、名称、行业、上市日期
- 最新 PE(TTM)、PB、PS(TTM)、股息率
- 总市值、流通市值

### 2.2 获取财务数据（年报）
```python
from tushare_helper import get_financial_data

# 获取2025年年报数据
data = get_financial_data(pro, "600519.SH", year=2025)
```

返回数据包括：
- **利润表**：营业收入、营业成本、利润总额、净利润、归母净利润
- **现金流量表**：经营/投资/筹资现金流净额、自由现金流
- **资产负债表**：总资产、总负债、股东权益、资本公积

### 2.3 获取分红数据
```python
from tushare_helper import get_dividend_data

# 获取2020年以来的分红数据
dividend_df = get_dividend_data(pro, "600519.SH", start_year=2020)
print(dividend_df)
```

---

## 三、在深度调研报告中使用

### 3.1 数据获取流程
```python
"""
在撰写 A股公司深度调研报告时，应按以下流程获取数据：
1. 使用本工具包通过 Tushare API 获取财务数据
2. 将数据整理为结构化格式
3. 填入深度调研报告模板
"""

# 示例：获取贵州茅台完整财务数据
import pandas as pd
from tushare_helper import init_pro, get_stock_basic_info, get_financial_data, get_dividend_data

pro = init_pro()
ts_code = "600519.SH"

# 1. 基本信息
basic = get_stock_basic_info(pro, ts_code)

# 2. 多年财务数据（用于趋势分析）
financial_data = {}
for year in range(2020, 2026):
    data = get_financial_data(pro, ts_code, year)
    if data:
        financial_data[year] = data

# 3. 分红历史
dividends = get_dividend_data(pro, ts_code, start_year=2020)
```

### 3.2 数据缓存
- 获取的数据建议缓存到 `cache/` 目录
- 避免重复调用 API（有请求频率限制）
- 缓存文件命名：`cache/{ts_code}_{data_type}_{year}.json`

---

## 四、API 速率限制

Tushare Pro 根据积分不同，有不同速率限制：
- **免费用户**：120次/分钟
- **付费用户**：200-500次/分钟（根据档位）

本工具包已内置速率限制（`config.py` 中的 `requests_per_minute` 参数），可根据你的积分档位调整。

---

## 五、常见问题

### Q1: 提示 "TUSHARE_TOKEN 未配置"
**A**: 确保已创建 `.env` 文件并填入正确的 token。可以从 `weekly_harness/.env` 复制。

### Q2: 提示 "API 调用次数不足"
**A**: Tushare Pro 有每日/每分钟调用限制。建议：
1. 使用缓存，避免重复调用
2. 升级到更高积分档位
3. 调整 `requests_per_minute` 参数

### Q3: 如何获取更多历史数据？
**A**: 部分数据需要更高积分才能获取。可以考虑：
1. 在 Tushare 官网获取积分（邀请好友、付费等）
2. 使用 `weekly_harness` 项目中已下载的缓存数据

---

## 六、参考项目

本工具包参考 `~/Work/weekly_harness` 项目的实现：
- 配置文件结构：`config/settings.py`
- Tushare 调用模式：`download_*.py` 系列脚本
- 数据缓存策略：`data/` 目录

---

## 七、后续改进方向

- [ ] 添加数据缓存机制（避免重复 API 调用）
- [ ] 支持批量获取多只股票数据
- [ ] 添加财务数据自动计算（如 ROE、ROA、FCF 等）
- [ ] 生成 Markdown 格式财务报告（可直接插入调研报告）
- [ ] 支持实时行情数据获取

---

*最后更新：2026-06-08*
