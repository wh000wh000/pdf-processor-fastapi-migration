"""
PDF 文件处理器 - FastAPI Migration Version (优化版)

将 PDF 文件转换为图片和文本，用于 Vision API 调用

特点:
- 使用 PyMuPDF (fitz) 进行文本提取（性能优化）
- 使用 pdf2image 进行图片转换
- JPEG 格式输出（节省空间）
- 支持进度回调、部分失败容错
- 图片尺寸限制（2048x2048）
- DPI=96, 质量=85（优化后的平衡值）

使用示例:
    from pdf_processor import PDFProcessor

    processor = PDFProcessor()
    result = await processor.process(pdf_bytes)
    # 返回: {"images": [base64_str1, ...], "text": "...", "pages": 10}
"""

import base64
import io
import time
from typing import Dict, List, Optional, Callable, Awaitable
from pdf2image import convert_from_bytes
from PIL import Image
from config import settings
import logging
import fitz  # PyMuPDF

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 类型别名：进度回调函数
ProgressCallback = Optional[Callable[[int, int, str], Awaitable[None]]]


class PDFProcessor:
    """PDF 文件处理器（优化版）"""

    def __init__(self):
        """初始化 PDF 处理器"""
        self.max_pages = settings.pdf_max_pages
        self.dpi = settings.pdf_dpi

    async def process(
        self,
        pdf_bytes: bytes,
        max_pages: int | None = None,
        dpi: int | None = None,
        progress_callback: ProgressCallback = None,
        allow_partial_failure: bool = True
    ) -> Dict[str, any]:
        """
        处理 PDF 文件，提取图片和文本

        Args:
            pdf_bytes: PDF 文件的字节内容
            max_pages: 最大处理页数（默认使用配置值）
            dpi: 图片 DPI（默认使用配置值）
            progress_callback: 进度回调函数 async (current, total, message) -> None
            allow_partial_failure: 是否允许部分页面失败（默认 True）

        Returns:
            {
                "images": [base64_str1, base64_str2, ...],  # PNG 图片的 base64 列表
                "text": "提取的文本内容",                    # 所有页的文本合并
                "pages": 10,                                # 实际处理的页数
                "failed_pages": [3, 7],                     # 失败的页码列表（如果有）
                "success_rate": 0.87                        # 成功率（成功页数/总页数）
            }

        Raises:
            ValueError: PDF 格式错误或全部页面处理失败
        """
        # 使用传入参数或配置值
        max_pages = max_pages or self.max_pages
        dpi = dpi or self.dpi

        try:
            start_time = time.time()
            pdf_size_mb = len(pdf_bytes) / 1024 / 1024
            logger.info(f"[PDF Processor] 开始处理 PDF | 大小: {pdf_size_mb:.2f} MB | 配置: max_pages={max_pages}, dpi={dpi}")

            # 1. PDF → 图片（使用 pdf2image）
            start_convert = time.time()
            images = await self._convert_to_images(pdf_bytes, max_pages, dpi)
            convert_time = time.time() - start_convert
            logger.info(f"[PDF Processor] PDF → 图片转换成功: {len(images)} 页 ({convert_time:.2f}s)")

            # 2. PDF → 文本（使用 PyMuPDF）
            start_text = time.time()
            if progress_callback:
                await progress_callback(len(images), len(images) * 2, "提取文本内容...")
            text = await self._extract_text(pdf_bytes, max_pages)
            text_time = time.time() - start_text
            logger.info(f"[PDF Processor] PDF → 文本提取成功: {len(text)} 字符 ({text_time:.2f}s)")

            # 3. 图片 → base64（带进度反馈和部分失败容错）
            start_base64 = time.time()
            base64_result = await self._images_to_base64(
                images,
                progress_callback=progress_callback,
                allow_partial_failure=allow_partial_failure
            )
            base64_time = time.time() - start_base64

            base64_images = base64_result["images"]
            failed_pages = base64_result["failed_pages"]
            success_rate = base64_result["success_rate"]

            logger.info(f"[PDF Processor] 图片 → base64 转换: {len(base64_images)}/{len(images)} 成功 ({base64_time:.2f}s)")

            if failed_pages:
                logger.warning(f"[PDF Processor] ⚠️ 部分页面转换失败: {failed_pages}")

            # 如果不允许部分失败且有失败页面，抛出异常
            if not allow_partial_failure and failed_pages:
                raise ValueError(f"PDF 处理失败：{len(failed_pages)} 个页面转换失败")

            # 如果所有页面都失败，抛出异常
            if success_rate == 0:
                raise ValueError("PDF 处理失败：所有页面转换均失败")

            total_time = time.time() - start_time
            total_size_mb = sum(len(img) for img in base64_images) / 1024 / 1024
            logger.info(f"[PDF Processor] ✅ 处理完成 | 总耗时: {total_time:.2f}s | 输出大小: {total_size_mb:.2f} MB | 成功率: {success_rate:.1%}")

            return {
                "images": base64_images,
                "text": text,
                "pages": len(base64_images),
                "failed_pages": failed_pages,
                "success_rate": success_rate,
                "performance": {
                    "total_time": total_time,
                    "convert_time": convert_time,
                    "text_time": text_time,
                    "base64_time": base64_time
                }
            }

        except Exception as e:
            logger.error(f"❌ PDF 处理失败: {str(e)}")
            raise ValueError(f"PDF 处理失败: {str(e)}")

    async def _convert_to_images(
        self,
        pdf_bytes: bytes,
        max_pages: int,
        dpi: int
    ) -> List[Image.Image]:
        """
        将 PDF 转换为图片列表

        Args:
            pdf_bytes: PDF 字节内容
            max_pages: 最大页数
            dpi: 图片分辨率

        Returns:
            PIL Image 对象列表
        """
        try:
            # 使用 pdf2image 转换
            # first_page 和 last_page 从 1 开始计数
            images = convert_from_bytes(
                pdf_bytes,
                dpi=dpi,
                first_page=1,
                last_page=max_pages,
                fmt='jpeg'  # 转换格式（影响中间处理）
            )

            return images

        except Exception as e:
            raise ValueError(f"PDF → 图片转换失败: {str(e)}")

    async def _extract_text(self, pdf_bytes: bytes, max_pages: int) -> str:
        """
        从 PDF 提取所有文本（使用 PyMuPDF）

        Args:
            pdf_bytes: PDF 字节内容
            max_pages: 最大页数

        Returns:
            合并后的文本字符串
        """
        try:
            text_parts = []
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")

            # 限制页数
            total_pages = min(len(doc), max_pages)

            for page_num in range(total_pages):
                page = doc[page_num]
                page_text = page.get_text()

                if page_text:
                    text_parts.append(page_text)

            doc.close()

            full_text = "\n\n".join(text_parts)

            if full_text.strip():
                logger.info(f"✅ PyMuPDF 文本提取成功，文本长度: {len(full_text)} 字符")
                return full_text

            # 如果提取为空，可能是纯图片 PDF
            raise ValueError("PDF 可能是纯图片格式（扫描件），无法提取文本内容")

        except Exception as e:
            raise ValueError(f"PDF → 文本提取失败: {str(e)}")

    async def _images_to_base64(
        self,
        images: List[Image.Image],
        progress_callback: ProgressCallback = None,
        allow_partial_failure: bool = True
    ) -> Dict[str, any]:
        """
        将 PIL 图片转换为 base64 字符串列表（支持部分失败容错）

        Args:
            images: PIL Image 对象列表
            progress_callback: 进度回调函数
            allow_partial_failure: 是否允许部分页面失败

        Returns:
            {
                "images": [base64_str1, ...],  # 成功转换的图片
                "failed_pages": [3, 7],         # 失败的页码（1-based）
                "success_rate": 0.87            # 成功率
            }
        """
        base64_images = []
        failed_pages = []
        total_resized = 0

        logger.info(f"[PDF Processor] 开始 base64 转换 ({len(images)} 张图片)")

        for idx, img in enumerate(images, 1):
            try:
                # ✅ 添加尺寸限制
                original_size = (img.width, img.height)
                if img.width > settings.image_max_width or img.height > settings.image_max_height:
                    img.thumbnail((settings.image_max_width, settings.image_max_height), Image.Resampling.LANCZOS)
                    new_size = (img.width, img.height)
                    logger.debug(f"[PDF Processor] 第 {idx} 页图片已缩放: {original_size} → {new_size}")
                    total_resized += 1

                # 确保图片为 RGB 模式（JPEG 不支持透明度）
                if img.mode != 'RGB':
                    img = img.convert('RGB')

                # 将图片转换为 JPEG 字节流（质量 85，平衡大小和清晰度）
                buffer = io.BytesIO()
                img.save(buffer, format='JPEG', quality=settings.pdf_image_quality, optimize=True, progressive=True)
                buffer.seek(0)

                # Base64 编码
                base64_str = base64.b64encode(buffer.read()).decode('utf-8')
                base64_images.append(base64_str)

                # 进度日志（每 5 张记录一次）
                if idx % 5 == 0 or idx == len(images):
                    logger.info(f"[PDF Processor] 已转换 {idx}/{len(images)} 张图片")
                    if progress_callback:
                        await progress_callback(
                            len(images) + idx,
                            len(images) * 2,
                            f"处理第 {idx}/{len(images)} 张图片"
                        )

            except Exception as e:
                error_msg = f"第 {idx} 页转换失败: {str(e)}"
                logger.error(f"[PDF Processor] ❌ {error_msg}")
                failed_pages.append(idx)

                # 如果不允许部分失败，立即抛出异常
                if not allow_partial_failure:
                    raise ValueError(error_msg)

        if total_resized > 0:
            logger.info(f"[PDF Processor] 图片缩放统计: {total_resized}/{len(images)} 张需要缩放")

        success_rate = len(base64_images) / len(images) if images else 0

        return {
            "images": base64_images,
            "failed_pages": failed_pages,
            "success_rate": success_rate
        }
