#!/usr/bin/env python3
"""
下载 Mohnish Pabrai 所有讲演稿的程序
从 chaiwithpabrai.com 网站下载所有 transcript PDF 文件
"""

import os
import re
import time
import requests
from pathlib import Path
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from typing import List, Dict

class PabraiTranscriptDownloader:
    """Mohnish Pabrai Transcript 下载器"""
    
    def __init__(self, output_dir: str = "pabrai_transcripts"):
        self.base_url = "https://www.chaiwithpabrai.com"
        self.transcripts_url = f"{self.base_url}/transcripts.html"
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # 创建 session，设置 headers 避免被阻止
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
        })
        
    def get_transcript_links(self) -> List[Dict[str, str]]:
        """从 transcripts 页面提取所有 PDF 链接"""
        print(f"正在访问 {self.transcripts_url}...")
        
        try:
            response = self.session.get(self.transcripts_url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # 查找所有 PDF 链接
            pdf_links = []
            for link in soup.find_all('a', href=True):
                href = link['href']
                if href.endswith('.pdf'):
                    full_url = urljoin(self.base_url, href)
                    
                    # 提取标题（从链接文本或周围文本）
                    title = link.get_text(strip=True)
                    if not title:
                        # 尝试从父元素获取标题
                        parent = link.parent
                        if parent:
                            title = parent.get_text(strip=True)
                    
                    # 从 URL 提取文件名
                    filename = os.path.basename(urlparse(href).path)
                    
                    pdf_links.append({
                        'url': full_url,
                        'title': title or filename,
                        'filename': filename
                    })
            
            print(f"找到 {len(pdf_links)} 个 transcript PDF 文件")
            return pdf_links
            
        except Exception as e:
            print(f"获取链接时出错: {e}")
            return []
    
    def download_pdf(self, url: str, filename: str) -> bool:
        """下载单个 PDF 文件"""
        output_path = self.output_dir / filename
        
        # 如果文件已存在，跳过
        if output_path.exists():
            print(f"  ✓ 已存在，跳过: {filename}")
            return True
        
        try:
            print(f"  下载中: {filename}")
            response = self.session.get(url, timeout=60, stream=True)
            response.raise_for_status()
            
            # 写入文件
            with open(output_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            
            file_size = output_path.stat().st_size / (1024 * 1024)  # MB
            print(f"  ✓ 完成: {filename} ({file_size:.2f} MB)")
            return True
            
        except Exception as e:
            print(f"  ✗ 下载失败 {filename}: {e}")
            # 删除不完整的文件
            if output_path.exists():
                output_path.unlink()
            return False
    
    def download_all(self):
        """下载所有 transcripts"""
        print("\n" + "="*70)
        print("Mohnish Pabrai Transcripts 下载器")
        print("="*70 + "\n")
        
        # 获取所有链接
        links = self.get_transcript_links()
        
        if not links:
            print("未找到任何 transcript 链接")
            return
        
        # 按年份分组
        links_by_year = {}
        for link in links:
            # 从文件名中提取年份
            year_match = re.search(r'(20\d{2})', link['filename'])
            year = year_match.group(1) if year_match else 'unknown'
            
            if year not in links_by_year:
                links_by_year[year] = []
            links_by_year[year].append(link)
        
        # 统计
        total = len(links)
        success = 0
        failed = 0
        
        # 下载所有文件
        print(f"\n开始下载 {total} 个文件到 {self.output_dir}/\n")
        
        for year in sorted(links_by_year.keys(), reverse=True):
            year_links = links_by_year[year]
            print(f"\n【{year}年】({len(year_links)} 个文件)")
            print("-" * 70)
            
            for i, link in enumerate(year_links, 1):
                print(f"{i}/{len(year_links)}: {link['title'][:60]}...")
                
                if self.download_pdf(link['url'], link['filename']):
                    success += 1
                else:
                    failed += 1
                
                # 避免请求过快
                time.sleep(1)
        
        # 创建索引文件
        self.create_index(links)
        
        # 输出统计
        print("\n" + "="*70)
        print("下载完成！")
        print("="*70)
        print(f"总计: {total} 个文件")
        print(f"成功: {success} 个")
        print(f"失败: {failed} 个")
        print(f"保存位置: {self.output_dir.absolute()}")
        print(f"索引文件: {self.output_dir / 'INDEX.md'}")
        print("="*70 + "\n")
    
    def create_index(self, links: List[Dict[str, str]]):
        """创建索引文件"""
        index_path = self.output_dir / "INDEX.md"
        
        # 按年份分组
        links_by_year = {}
        for link in links:
            year_match = re.search(r'(20\d{2})', link['filename'])
            year = year_match.group(1) if year_match else 'unknown'
            
            if year not in links_by_year:
                links_by_year[year] = []
            links_by_year[year].append(link)
        
        with open(index_path, 'w', encoding='utf-8') as f:
            f.write("# Mohnish Pabrai Transcripts 索引\n\n")
            f.write(f"下载时间: {time.strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            f.write(f"总计: {len(links)} 个 transcript 文件\n\n")
            f.write("---\n\n")
            
            for year in sorted(links_by_year.keys(), reverse=True):
                year_links = links_by_year[year]
                f.write(f"## {year}年 ({len(year_links)} 个文件)\n\n")
                
                for i, link in enumerate(year_links, 1):
                    f.write(f"{i}. **{link['title']}**\n")
                    f.write(f"   - 文件名: `{link['filename']}`\n")
                    f.write(f"   - 原始链接: {link['url']}\n\n")
        
        print(f"\n索引文件已创建: {index_path}")


def main():
    """主函数"""
    downloader = PabraiTranscriptDownloader()
    downloader.download_all()


if __name__ == "__main__":
    main()
