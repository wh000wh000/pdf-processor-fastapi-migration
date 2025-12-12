"""
AI Client - FastAPI Migration Version (简化版)

封装 Claude Vision API 调用

简化说明:
- 移除了 Key Pool、Cost Service 等依赖
- 保留核心的 AI 调用功能
- 保留智能重试机制
- 支持 Prompt Caching
"""

import logging
import asyncio
import os
from typing import Dict, Any, List
from anthropic import AsyncAnthropic
from anthropic import (
    APIError,
    APIStatusError,
    APIConnectionError,
    APITimeoutError,
    RateLimitError,
    InternalServerError,
    AuthenticationError,
    BadRequestError
)

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class AiClient:
    """AI Client 类 - 简化版"""

    def __init__(self, api_key: str = None):
        """
        初始化 AI Client

        Args:
            api_key: Claude API Key（如果不提供，从环境变量读取）
        """
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY") or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("未找到 API Key，请设置 ANTHROPIC_API_KEY 或 OPENAI_API_KEY 环境变量")

        self.model = "claude-sonnet-4-5-20250929"  # Claude Sonnet 4.5
        self.base_url = "https://api.moleapi.com"  # Moleapi 中转
        self.max_tokens = 8000
        self.temperature = 1.0
        self.timeout_vision = 300.0  # 5 分钟超时

        # 重试配置
        self.max_retries = 3
        self.base_delay = 1.0
        self.max_delay = 60.0

    def _is_retryable_error(self, error: Exception) -> bool:
        """判断错误是否可重试"""
        retryable_types = (
            RateLimitError,
            InternalServerError,
            APITimeoutError,
            APIConnectionError,
        )

        if isinstance(error, retryable_types):
            return True

        if isinstance(error, APIStatusError):
            status_code = error.status_code
            if 500 <= status_code < 600:
                return True

        return False

    def _calculate_backoff_delay(self, attempt: int) -> float:
        """计算指数退避延迟时间"""
        delay = self.base_delay * (2 ** attempt)
        return min(delay, self.max_delay)

    def _get_error_info(self, error: Exception) -> Dict[str, str]:
        """提取错误信息"""
        if isinstance(error, RateLimitError):
            return {"type": "rate_limit", "message": "API 速率限制，请稍后重试"}
        elif isinstance(error, APITimeoutError):
            return {"type": "timeout", "message": "API 调用超时"}
        elif isinstance(error, APIConnectionError):
            return {"type": "connection_error", "message": "网络连接失败"}
        elif isinstance(error, InternalServerError):
            return {"type": "server_error", "message": "服务器内部错误"}
        elif isinstance(error, AuthenticationError):
            return {"type": "auth_error", "message": "API Key 认证失败"}
        elif isinstance(error, BadRequestError):
            return {"type": "bad_request", "message": "请求参数错误"}
        elif isinstance(error, APIStatusError):
            return {"type": f"http_{error.status_code}", "message": f"HTTP {error.status_code} 错误"}
        else:
            return {"type": "unknown_error", "message": str(error)}

    async def call_ai_vision(
        self,
        system_prompt: str,
        user_prompt: str,
        images: List[str],
        text: str = "",
        use_caching: bool = True
    ) -> Dict[str, Any]:
        """
        调用 Claude Vision API

        Args:
            system_prompt: 系统提示词
            user_prompt: 用户提示词
            images: Base64 编码的图片列表（JPEG 格式）
            text: 附加文本内容（如 PDF 提取的文本）
            use_caching: 是否启用 Prompt Caching

        Returns:
            {
                "content": str,  # AI 响应内容
                "usage": {
                    "prompt_tokens": int,
                    "completion_tokens": int,
                    "total_tokens": int,
                    "cache_creation_input_tokens": int,
                    "cache_read_input_tokens": int
                },
                "cost": float,  # 本次请求成本（美元）
                "model": str
            }

        Raises:
            Exception: API 调用失败时
        """
        logger.info(f"[AI Client Vision] 使用模型: {self.model}, "
                   f"图片数量: {len(images)}, Prompt Caching: {'启用' if use_caching else '禁用'}")

        # 智能重试机制
        last_error = None
        for attempt in range(self.max_retries):
            try:
                # 创建 Anthropic 客户端
                client = AsyncAnthropic(
                    api_key=self.api_key,
                    base_url=self.base_url,
                    timeout=self.timeout_vision,
                    max_retries=0
                )

                # 构建 System Prompt（带 cache_control）
                if use_caching:
                    system = [
                        {
                            "type": "text",
                            "text": system_prompt,
                            "cache_control": {"type": "ephemeral"}  # 5 分钟 TTL
                        }
                    ]
                else:
                    system = system_prompt

                # 构建多模态消息内容
                user_content = []

                # 添加文本部分
                combined_text = user_prompt
                if text:
                    combined_text += f"\n\n# 提取的文本内容\n\n{text}"

                user_content.append({
                    "type": "text",
                    "text": combined_text
                })

                # 添加图片部分
                for img_base64 in images:
                    user_content.append({
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/jpeg",
                            "data": img_base64
                        }
                    })

                # 构建完整消息
                messages = [
                    {"role": "user", "content": user_content}
                ]

                logger.info(f"[AI Client Vision] 消息内容: "
                           f"{len(images)} 张图片 + 文本 {len(combined_text)} 字符")

                # 调用 Messages API
                extra_headers = {}
                if use_caching:
                    extra_headers["anthropic-beta"] = "prompt-caching-2024-07-31"

                response = await client.messages.create(
                    model=self.model,
                    max_tokens=self.max_tokens,
                    temperature=self.temperature,
                    system=system,
                    messages=messages,
                    extra_headers=extra_headers if extra_headers else None
                )

                # 成功调用，跳出重试循环
                break

            except Exception as e:
                last_error = e
                error_info = self._get_error_info(e)

                # 判断是否可重试
                if not self._is_retryable_error(e):
                    logger.error(f"[AI Client Vision] ❌ 不可重试的错误 ({error_info['type']}): {error_info['message']}")
                    raise Exception(f"Vision API 调用失败: {error_info['message']}")

                # 检查是否还有重试机会
                if attempt < self.max_retries - 1:
                    delay = self._calculate_backoff_delay(attempt)
                    logger.warning(
                        f"[AI Client Vision] ⚠️ 第 {attempt + 1}/{self.max_retries} 次尝试失败 "
                        f"({error_info['type']}): {error_info['message']}，"
                        f"{delay:.1f}s 后重试..."
                    )
                    await asyncio.sleep(delay)
                else:
                    logger.error(
                        f"[AI Client Vision] ❌ 已达到最大重试次数 ({self.max_retries})，"
                        f"最后错误: {error_info['message']}"
                    )
                    raise Exception(f"Vision API 调用失败（已重试 {self.max_retries} 次）: {error_info['message']}")

        # 处理响应
        if last_error and attempt > 0:
            logger.info(f"[AI Client Vision] ✅ 重试成功（第 {attempt + 1} 次尝试）")

        # 提取响应内容
        if not response.content or len(response.content) == 0:
            raise Exception("API 响应 content 为空")

        content = response.content[0].text
        finish_reason = response.stop_reason

        if finish_reason == "max_tokens":
            logger.warning(f"[AI Client Vision] ⚠️ 响应因达到 max_tokens 限制被截断！")

        # 提取 Token 使用情况
        usage = response.usage
        input_tokens = usage.input_tokens
        output_tokens = usage.output_tokens
        cache_creation_tokens = usage.cache_creation_input_tokens or 0
        cache_read_tokens = usage.cache_read_input_tokens or 0

        logger.info(f"[AI Client Vision] Token 使用: "
                   f"输入={input_tokens}, 输出={output_tokens}, "
                   f"缓存创建={cache_creation_tokens}, 缓存读取={cache_read_tokens}")

        # 计算成本
        # Claude Sonnet 4.5 定价: 输入 $3/1M, 输出 $15/1M, 缓存读取 $0.30/1M
        input_cost = (input_tokens / 1_000_000) * 3
        output_cost = (output_tokens / 1_000_000) * 15
        cache_read_cost = (cache_read_tokens / 1_000_000) * 0.30
        total_cost = input_cost + output_cost + cache_read_cost

        logger.info(f"[AI Client Vision] 成本: ${total_cost:.4f}")

        return {
            "content": content,
            "finish_reason": finish_reason,
            "usage": {
                "prompt_tokens": input_tokens,
                "completion_tokens": output_tokens,
                "total_tokens": input_tokens + output_tokens,
                "cache_creation_input_tokens": cache_creation_tokens,
                "cache_read_input_tokens": cache_read_tokens
            },
            "cost": total_cost,
            "model": self.model
        }
