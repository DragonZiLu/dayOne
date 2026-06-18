# Mohnish Pabrai Transcripts 下载器

## 功能说明

这个程序会自动从 chaiwithpabrai.com 网站下载所有 Mohnish Pabrai 的讲演稿（Transcripts）PDF 文件。

## 特点

- ✅ 自动获取所有 transcript 链接（120+ 个文件）
- ✅ 按年份组织下载
- ✅ 避免重复下载（已存在文件会跳过）
- ✅ 自动生成索引文件
- ✅ 进度显示和统计
- ✅ 错误处理和重试机制

## 使用方法

### 1. 安装依赖

```bash
pip install requests beautifulsoup4
```

### 2. 运行程序

```bash
python download_pabrai_transcripts.py
```

### 3. 查看结果

下载的文件会保存在 `pabrai_transcripts/` 目录下，同时会生成一个 `INDEX.md` 索引文件。

## 目录结构

```
pabrai_transcripts/
├── INDEX.md                          # 索引文件（包含所有 transcript 的列表）
├── 20251201_mohnish_pabrais_...pdf   # 2025年的讲演稿
├── 20240802_mohnish_pabrais_...pdf   # 2024年的讲演稿
├── 20230515_mohnish_pabrais_...pdf   # 2023年的讲演稿
└── ...                               # 更多文件
```

## 下载内容

程序会下载 2013-2025 年期间所有的 transcript，包括：

- **大学演讲**：哈佛、哥伦比亚、MIT、牛津、剑桥等
- **投资会议**：Ben Graham Centre、SumZero、CFA Society等
- **播客访谈**：The Investors Podcast、My First Million等
- **特殊活动**：与Dakshana学者的Q&A、公司讲座等

## 注意事项

1. 下载所有文件可能需要 10-20 分钟（取决于网络速度）
2. 总文件大小约 500-800 MB
3. 程序会在每次下载之间等待1秒，避免对服务器造成过大压力
4. 如果下载中断，可以重新运行程序，已下载的文件会自动跳过

## 常见问题

### Q: 下载失败怎么办？
A: 可以重新运行程序，已下载的文件会自动跳过。

### Q: 如何只下载特定年份的文件？
A: 可以修改程序中的 `download_all()` 方法，添加年份过滤逻辑。

### Q: 文件太多，如何搜索？
A: 查看 `INDEX.md` 文件，里面有所有 transcript 的完整列表和标题。

## 技术细节

- 使用 `requests` 库进行 HTTP 请求
- 使用 `BeautifulSoup` 解析 HTML
- 自动处理相对链接和绝对链接
- 支持断点续传（已下载文件跳过）
- 文件完整性检查（下载失败会删除不完整文件）
