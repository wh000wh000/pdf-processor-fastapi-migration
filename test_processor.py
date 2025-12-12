#!/usr/bin/env python3
"""
PDF 处理器测试脚本

测试 PDF 处理器的基本功能
"""

import asyncio
import sys
from pathlib import Path

from pdf_processor import PDFProcessor


def create_test_pdf(num_pages: int = 3) -> bytes:
    """
    创建测试 PDF（包含文本和基本形状）

    Args:
        num_pages: 页数

    Returns:
        PDF 字节内容
    """
    try:
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import letter
        import io

        buffer = io.BytesIO()
        c = canvas.Canvas(buffer, pagesize=letter)

        for page_num in range(1, num_pages + 1):
            # 标题
            c.setFont("Helvetica-Bold", 20)
            c.drawString(50, 750, f"Test Page {page_num}")

            # 文本内容
            c.setFont("Helvetica", 12)
            y = 700
            for i in range(20):
                text = f"这是第 {page_num} 页的第 {i+1} 行文本。包含中文和英文内容用于测试 PDF 文本提取功能。"
                c.drawString(50, y, text)
                y -= 20

            # 矩形（增加视觉复杂度）
            c.setLineWidth(2)
            c.rect(50, 50, 500, 100)
            c.drawString(70, 110, "测试区域")

            c.showPage()

        c.save()
        buffer.seek(0)
        return buffer.read()

    except ImportError:
        print("❌ 缺少 reportlab 库，无法创建测试 PDF")
        print("   请安装: pip install reportlab")
        return b""


async def test_pdf_processor():
    """测试 PDF 处理器"""
    print("=" * 60)
    print("PDF 处理器测试 - FastAPI Migration Version (优化版)")
    print("=" * 60)

    # 创建测试 PDF
    print("\n1. 创建测试 PDF...")
    pdf_bytes = create_test_pdf(num_pages=5)

    if not pdf_bytes:
        print("❌ 无法创建测试 PDF，退出")
        return

    print(f"✅ 测试 PDF 创建成功 ({len(pdf_bytes)/1024:.2f} KB)")

    # 保存测试 PDF
    test_pdf_path = Path("test_sample.pdf")
    with open(test_pdf_path, "wb") as f:
        f.write(pdf_bytes)
    print(f"✅ 测试 PDF 已保存到 {test_pdf_path}")

    # 测试处理器
    print("\n2. 测试 PDF 处理器...")
    processor = PDFProcessor()

    try:
        result = await processor.process(pdf_bytes)

        print("\n✅ PDF 处理成功！")
        print(f"  - 处理页数: {result['pages']}")
        print(f"  - 图片数量: {len(result['images'])}")
        print(f"  - 文本长度: {len(result['text'])} 字符")
        print(f"  - 成功率: {result['success_rate']:.1%}")

        if result['failed_pages']:
            print(f"  - 失败页面: {result['failed_pages']}")

        # 性能统计
        perf = result.get("performance", {})
        print(f"\n性能统计:")
        print(f"  - 总耗时: {perf.get('total_time', 0):.2f}s")
        print(f"  - PDF→图片: {perf.get('convert_time', 0):.2f}s")
        print(f"  - PDF→文本: {perf.get('text_time', 0):.2f}s")
        print(f"  - 图片→Base64: {perf.get('base64_time', 0):.2f}s")

        # 输出大小
        total_size_mb = sum(len(img) for img in result['images']) / 1024 / 1024
        print(f"\n输出大小:")
        print(f"  - 总大小: {total_size_mb:.2f} MB")
        print(f"  - 每页平均: {total_size_mb/result['pages']:.2f} MB")

        print("\n" + "=" * 60)
        print("✅ 所有测试通过！")
        print("=" * 60)

        return True

    except Exception as e:
        print(f"\n❌ 测试失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = asyncio.run(test_pdf_processor())
    sys.exit(0 if success else 1)
