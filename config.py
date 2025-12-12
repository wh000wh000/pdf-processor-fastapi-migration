"""
PDF 处理器配置文件
"""

from pydantic_settings import BaseSettings


class PDFProcessorSettings(BaseSettings):
    """PDF 处理器配置"""

    # PDF 处理配置
    pdf_max_pages: int = 10              # 最多处理 10 页
    pdf_dpi: int = 96                    # PDF 转图片的分辨率（优化后的值）
    pdf_image_quality: int = 85          # JPEG 质量 (1-100)
    image_max_width: int = 2048          # 图片最大宽度
    image_max_height: int = 2048         # 图片最大高度
    max_pdf_size_mb: float = 100.0       # PDF 最大 100 MB


# 创建全局配置实例
settings = PDFProcessorSettings()
