# archive_adhoc — 历史一次性脚本归档

> 归档时间：2026-12-12

本目录存放 2026 年 7–12 月期间为单只股票/单次专题临时编写的一次性脚本：

- 第一批（`fetch_<代码>_*.py`、`analyze_<代码>_*.py`、`append_weekly_*.py`、`append_log_*.py`）
- 第二批（`calc_*.py`、`scan_*.py`、`csi_*.py`、`hk_metrics_*.py`、`valuation_*.py` 等单标的/单专题计算脚本）

## 约束

- **不再维护**：这些脚本是历史分析过程的留痕，不作为工具链入口；新调研请复用根目录的 `fetch.py`、`tushare_helper.py`、`financial_rigor.py`。
- **文档引用**：部分研报/复盘仍按旧路径引用归档脚本（如 `calc_xxx.py`），仅作方法溯源，不影响报告结论。
- **运行方式**：脚本依赖 `tushare_tools/` 根目录模块（如 `tushare_helper`、`config`），在 `tushare_tools/` 下执行：

  ```bash
  cd 06_工具与代码/tushare_tools
  PYTHONPATH=. python3 archive_adhoc/fetch_600885_deep.py
  ```

- **周报正文仍由根目录脚本生成**：`gen_weekly_board.py`、`gen_holdings_checkup_report.py`、`update_reports.py`、`batch_reports.py` 保留在根目录；`append_weekly_*.py` 仅是当周追加正文的留痕。

## 当前保留在根目录的核心可复用模块

| 模块 | 用途 |
|---|---|
| `fetch.py` | 单只股票全量数据参数化拉取 |
| `fetch_hk_financials.py` / `fetch_us_financials.py` / `fetch_us_sec.py` | 港股/美股通用拉取器 |
| `fetch_hk_batch.py` / `fetch_hk_batch2.py` / `fetch_ashare_weekly.py` / `fetch_hk_weekly.py` | 批量/周度行情拉取 |
| `fetch_sw_industry.py` / `fetch_sector_pe_percentile.py` / `fetch_peers_analysis.py` | 行业与同业通用查询 |
| `financial_rigor.py` / `tushare_helper.py` / `baggers_screener.py` | 验算、API 封装、筛选 |
| `gen_weekly_board.py` / `gen_holdings_checkup_report.py` / `update_reports.py` / `batch_reports.py` | 周报与批量报告生成 |
