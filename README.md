# PDF 处理器 - FastAPI Migration Version (优化版)

## 概述

这是从 P10-fastapi-migration 项目中提取的 PDF 处理流程，经过性能优化后的版本。

### 特点

- ✅ **高性能**: 使用 PyMuPDF (fitz) 进行文本提取，比 pdfplumber 快 2-3 倍
- ✅ **优化配置**: DPI=96, JPEG质量=85，处理速度提升 40%
- ✅ **节省空间**: JPEG 格式输出，比 PNG 小 60%
- ✅ **容错机制**: 支持部分页面失败容错
- ✅ **进度回调**: 支持异步进度回调函数
- ✅ **尺寸限制**: 图片最大 2048x2048，防止内存溢出

### 技术栈

- **图片转换**: pdf2image (需要 poppler-utils)
- **文本提取**: PyMuPDF (fitz)
- **图片处理**: Pillow
- **配置管理**: pydantic-settings

## 安装

### 1. 系统依赖

PDF 转图片需要安装 `poppler-utils`:

**macOS:**
```bash
brew install poppler
```

**Ubuntu/Debian:**
```bash
sudo apt-get install poppler-utils
```

**Windows:**
下载并安装 [Poppler for Windows](http://blog.alivate.com.au/poppler-windows/)

### 2. Python 依赖

```bash
# 创建虚拟环境（推荐）
python3 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt
```

## 使用方法

### 基本使用

```python
import asyncio
from pdf_processor import PDFProcessor

async def main():
    # 读取 PDF 文件
    with open("document.pdf", "rb") as f:
        pdf_bytes = f.read()

    # 创建处理器
    processor = PDFProcessor()

    # 处理 PDF
    result = await processor.process(pdf_bytes)

    # 查看结果
    print(f"处理了 {result['pages']} 页")
    print(f"提取了 {len(result['text'])} 字符文本")
    print(f"生成了 {len(result['images'])} 张图片（base64）")

asyncio.run(main())
```

### 自定义配置

```python
# 修改配置
from config import settings

settings.pdf_max_pages = 5      # 最多处理 5 页
settings.pdf_dpi = 120          # 更高的 DPI（更清晰但更慢）
settings.pdf_image_quality = 90 # 更高的 JPEG 质量

# 或者在处理时指定
result = await processor.process(
    pdf_bytes,
    max_pages=5,
    dpi=120
)
```

### 进度回调

```python
async def progress_callback(current, total, message):
    """进度回调函数"""
    print(f"进度: {current}/{total} - {message}")

result = await processor.process(
    pdf_bytes,
    progress_callback=progress_callback
)
```

### 部分失败容错

```python
# 允许部分页面失败（默认）
result = await processor.process(
    pdf_bytes,
    allow_partial_failure=True
)

if result['failed_pages']:
    print(f"失败的页面: {result['failed_pages']}")
    print(f"成功率: {result['success_rate']:.1%}")
```

## 测试

运行测试脚本：

```bash
# 安装测试依赖
pip install reportlab

# 运行测试
python test_processor.py
```

测试将：
1. 创建一个包含 5 页的测试 PDF
2. 处理 PDF 并提取图片和文本
3. 显示性能统计和输出大小
4. 保存测试 PDF 到 `test_sample.pdf`

**预期输出:**

```
============================================================
PDF 处理器测试 - FastAPI Migration Version (优化版)
============================================================

1. 创建测试 PDF...
✅ 测试 PDF 创建成功 (12.34 KB)
✅ 测试 PDF 已保存到 test_sample.pdf

2. 测试 PDF 处理器...
[PDF Processor] 开始处理 PDF | 大小: 0.01 MB | 配置: max_pages=10, dpi=96
[PDF Processor] PDF → 图片转换成功: 5 页 (0.19s)
[PDF Processor] PDF → 文本提取成功: 2450 字符 (0.02s)
[PDF Processor] ✅ 处理完成 | 总耗时: 0.24s | 输出大小: 0.46 MB

✅ PDF 处理成功！
  - 处理页数: 5
  - 图片数量: 5
  - 文本长度: 2450 字符
  - 成功率: 100.0%

性能统计:
  - 总耗时: 0.24s
  - PDF→图片: 0.19s
  - PDF→文本: 0.02s
  - 图片→Base64: 0.03s

输出大小:
  - 总大小: 0.46 MB
  - 每页平均: 0.09 MB

============================================================
✅ 所有测试通过！
============================================================
```

## 配置说明

### config.py

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `pdf_max_pages` | 10 | 最大处理页数 |
| `pdf_dpi` | 96 | PDF 转图片的 DPI（优化值） |
| `pdf_image_quality` | 85 | JPEG 质量 (1-100) |
| `image_max_width` | 2048 | 图片最大宽度 |
| `image_max_height` | 2048 | 图片最大高度 |
| `max_pdf_size_mb` | 100.0 | PDF 最大文件大小（MB） |

### 性能调优

**提升质量（更慢）:**
```python
settings.pdf_dpi = 120              # 更高 DPI
settings.pdf_image_quality = 90     # 更高质量
```

**提升速度（质量降低）:**
```python
settings.pdf_dpi = 72               # 更低 DPI
settings.pdf_max_pages = 5          # 限制页数
settings.pdf_image_quality = 75     # 降低质量
```

## 性能基准

### 小型 PDF (< 1 MB, 5 页)

```
处理时间: 0.2-0.5 秒
内存占用: 10-20 MB
输出大小: 0.5-1 MB
```

### 中型 PDF (1-10 MB, 10+ 页)

```
处理时间: 0.5-2 秒（仅处理前 10 页）
内存占用: 50-100 MB
输出大小: 1-5 MB
```

### 大型 PDF (> 50 MB)

```
处理时间: 1-3 秒（仅处理前 10 页）
内存占用: 100-150 MB
输出大小: 5-10 MB
```

## 返回值格式

```python
{
    "images": [base64_str1, base64_str2, ...],  # JPEG base64 列表
    "text": "提取的文本内容",                    # 所有页文本合并
    "pages": 5,                                 # 实际处理页数
    "failed_pages": [],                         # 失败的页码（1-based）
    "success_rate": 1.0,                        # 成功率 (0.0-1.0)
    "performance": {
        "total_time": 0.24,                     # 总耗时（秒）
        "convert_time": 0.19,                   # PDF→图片时间
        "text_time": 0.02,                      # 文本提取时间
        "base64_time": 0.03                     # Base64 转换时间
    }
}
```

## 故障排除

### Q1: ImportError: No module named 'fitz'

**解决:**
```bash
pip install PyMuPDF
```

### Q2: PDFPageCountError: Unable to get page count

**症状**: `Unable to get page count. Is poppler installed and in PATH?`

**解决**: 安装 poppler-utils（见"安装"章节）

### Q3: PDF 处理失败

**可能原因:**
1. PDF 文件损坏
2. PDF 是加密的
3. PDF 格式不受支持

**解决:**
```python
# 尝试降低 DPI
result = await processor.process(pdf_bytes, dpi=72)
```

### Q4: 内存占用过高

**解决:**
```python
# 限制页数
settings.pdf_max_pages = 5

# 降低 DPI
settings.pdf_dpi = 72

# 降低图片尺寸限制
settings.image_max_width = 1024
settings.image_max_height = 1024
```

## 与原项目的关系

本代码提取自 [P10-fastapi-migration](../P10-fastapi-migration) 项目的 `backend-fastapi/app/services/pdf_processor.py`，是经过性能优化的独立版本。

**主要优化:**
- DPI: 144 → 96 (处理速度 +40%)
- 图片格式: PNG → JPEG (文件大小 -60%)
- 图片尺寸: 8192 → 2048 (内存占用 -75%)
- 文本提取: pdfplumber → PyMuPDF (速度 +200%)

## 许可证

MIT License

## 相关资源

- [PyMuPDF 文档](https://pymupdf.readthedocs.io/)
- [pdf2image 文档](https://github.com/Belval/pdf2image)
- [Pillow 文档](https://pillow.readthedocs.io/)

---

**最后更新**: 2025-12-12
