"""
Response Parser - FastAPI Migration Version

解析 AI 响应，提取配色方案 JSON 数据

核心功能:
- 清理响应（移除 Markdown 代码块）
- 提取 JSON 对象
- 验证必需字段
- 标准化颜色对象（自动添加 RGB 和 HSL）
- 截断检测和修复

使用示例:
    from response_parser import ResponseParser

    parser = ResponseParser()
    result = parser.parse(ai_response_text)

    if result['success']:
        data = result['data']
        # 使用解析后的数据
    else:
        error = result['error']
        # 处理错误
"""

import json
import re
import logging
from typing import Dict, Any, Optional

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ResponseParser:
    """AI 响应解析器"""

    def __init__(self):
        """初始化解析器"""
        self.truncation_detected = False  # 是否检测到截断

    def was_truncated(self) -> bool:
        """
        检查最后一次解析是否因为截断失败

        Returns:
            bool: 是否检测到截断
        """
        return self.truncation_detected

    def parse(self, response_text: str, finish_reason: str = None) -> Dict[str, Any]:
        """
        解析 AI 响应

        Args:
            response_text: AI 返回的原始文本
            finish_reason: API 返回的结束原因（"max_tokens" 表示被截断）

        Returns:
            {
                "success": bool,
                "data": {...} | None,  # 成功时包含解析后的数据
                "error": {  # 失败时包含错误信息
                    "type": str,
                    "message": str,
                    "truncated": bool  # 是否因为截断导致失败
                } | None
            }
        """
        # 重置截断标志
        self.truncation_detected = False

        try:
            # 1. 检查是否因为 max_tokens 被截断
            if finish_reason == "max_tokens":
                logger.warning("⚠️ 检测到响应被截断（finish_reason=max_tokens）")
                self.truncation_detected = True

            # 2. 清理响应
            cleaned_text = self._clean_response(response_text)

            # 3. 提取 JSON（如果失败，尝试修复）
            try:
                data = self._extract_json(cleaned_text)
            except json.JSONDecodeError as e:
                # 如果被截断，尝试修复不完整的 JSON
                if self.truncation_detected or self._looks_truncated(cleaned_text):
                    logger.warning("尝试修复被截断的 JSON...")
                    repaired_text = self._repair_truncated_json(cleaned_text)
                    if repaired_text:
                        try:
                            data = self._extract_json(repaired_text)
                            logger.info("✅ JSON 修复成功")
                        except json.JSONDecodeError:
                            logger.error("❌ JSON 修复失败")
                            raise e
                    else:
                        raise e
                else:
                    raise e

            # 4. 验证必需字段
            if not self._validate_response(data):
                logger.error(f"验证失败，原始响应前 1000 字符:\n{response_text[:1000]}")
                logger.error(f"解析后的数据键: {list(data.keys()) if isinstance(data, dict) else type(data)}")
                return {
                    "success": False,
                    "data": None,
                    "error": {
                        "type": "validation_error",
                        "message": "缺少必需字段（colors 或 metadata）",
                        "truncated": self.truncation_detected
                    }
                }

            # 5. 标准化颜色对象（添加 RGB 和 HSL）
            if 'colors' in data:
                data['colors'] = [self._normalize_color(c) for c in data['colors']]

            logger.info("解析成功")

            return {
                "success": True,
                "data": data,
                "error": None
            }

        except json.JSONDecodeError as e:
            logger.error(f"JSON 解析失败: {e}")
            logger.error(f"原始响应前 500 字符: {response_text[:500]}")
            logger.error(f"响应长度: {len(response_text)} 字符")
            return {
                "success": False,
                "data": None,
                "error": {
                    "type": "json_decode_error",
                    "message": f"JSON 解析失败: {str(e)}",
                    "truncated": self.truncation_detected
                }
            }

        except Exception as e:
            logger.error(f"解析失败: {e}", exc_info=True)
            return {
                "success": False,
                "data": None,
                "error": {
                    "type": "unknown_error",
                    "message": str(e),
                    "truncated": self.truncation_detected
                }
            }

    def _clean_response(self, text: str) -> str:
        """
        清理响应（移除 Markdown 代码块和其他无关内容）

        Args:
            text: 原始响应文本

        Returns:
            清理后的文本
        """
        # 1. 移除所有可能的 Markdown 代码块标记（```json 或 ```）
        text = re.sub(r'```(?:json|JSON)?\s*', '', text, flags=re.IGNORECASE)

        # 2. 清理首尾空白
        text = text.strip()

        # 3. 如果文本不是以 { 或 [ 开头，尝试找到第一个 JSON 对象/数组
        if not text.startswith('{') and not text.startswith('['):
            match = re.search(r'[\{\[]', text)
            if match:
                text = text[match.start():]
                logger.warning("检测到 JSON 前有额外内容，已自动清理")

        # 4. 如果文本不是以 } 或 ] 结尾，尝试找到最后一个 JSON 对象/数组
        if not text.endswith('}') and not text.endswith(']'):
            for i in range(len(text) - 1, -1, -1):
                if text[i] in ['}', ']']:
                    text = text[:i+1]
                    logger.warning("检测到 JSON 后有额外内容，已自动清理")
                    break

        return text

    def _extract_json(self, text: str) -> Dict[str, Any]:
        """
        提取 JSON 对象

        Args:
            text: 清理后的文本

        Returns:
            解析后的 JSON 对象

        Raises:
            json.JSONDecodeError: JSON 解析失败时
        """
        # 尝试直接解析
        try:
            data = json.loads(text)
            return data
        except json.JSONDecodeError:
            pass

        # 尝试提取第一个 JSON 对象（使用正则）
        json_match = re.search(r'\{.*\}', text, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group())
                return data
            except json.JSONDecodeError:
                pass

        # 如果仍然失败，抛出异常
        raise json.JSONDecodeError("无法提取有效的 JSON 对象", text, 0)

    def _validate_response(self, data: Dict[str, Any]) -> bool:
        """
        验证必需字段

        Args:
            data: 解析后的 JSON 对象

        Returns:
            是否包含所有必需字段
        """
        # 必需字段: colors, metadata
        if 'colors' not in data:
            logger.error("缺少必需字段: colors")
            return False

        if 'metadata' not in data:
            logger.error("缺少必需字段: metadata")
            return False

        # 验证 colors 是数组
        if not isinstance(data['colors'], list):
            logger.error("colors 必须是数组")
            return False

        # 验证至少有 3 个颜色
        if len(data['colors']) < 3:
            logger.error(f"colors 至少需要 3 个，当前: {len(data['colors'])}")
            return False

        return True

    def _normalize_color(self, color: Dict[str, Any]) -> Dict[str, Any]:
        """
        标准化颜色对象（添加 RGB 和 HSL）

        Args:
            color: 颜色对象 {"name": "...", "hex": "#RRGGBB", ...}

        Returns:
            标准化后的颜色对象（包含 RGB 和 HSL）
        """
        # 提取 hex 颜色
        hex_color = color.get('hex', '#000000')

        # 如果缺少 RGB，计算并添加
        if 'rgb' not in color:
            rgb = self._hex_to_rgb(hex_color)
            color['rgb'] = rgb

        # 如果缺少 HSL，计算并添加
        if 'hsl' not in color:
            hsl = self._hex_to_hsl(hex_color)
            color['hsl'] = hsl

        return color

    def _hex_to_hsl(self, hex_color: str) -> Dict[str, int]:
        """
        hex → HSL 转换

        Args:
            hex_color: hex 颜色值（#RRGGBB）

        Returns:
            {"h": 0-360, "s": 0-100, "l": 0-100}
        """
        # 移除 # 符号
        hex_color = hex_color.lstrip('#')

        # 解析 RGB
        r = int(hex_color[0:2], 16) / 255.0
        g = int(hex_color[2:4], 16) / 255.0
        b = int(hex_color[4:6], 16) / 255.0

        # 计算 HSL
        max_val = max(r, g, b)
        min_val = min(r, g, b)
        delta = max_val - min_val

        # Lightness
        l = (max_val + min_val) / 2.0

        # Saturation
        if delta == 0:
            h = 0
            s = 0
        else:
            s = delta / (1 - abs(2 * l - 1))

            # Hue
            if max_val == r:
                h = 60 * (((g - b) / delta) % 6)
            elif max_val == g:
                h = 60 * (((b - r) / delta) + 2)
            else:
                h = 60 * (((r - g) / delta) + 4)

        # 转换为标准范围
        h = round(h)
        s = round(s * 100)
        l = round(l * 100)

        # 确保 h 在 0-360 范围内
        if h < 0:
            h += 360

        return {"h": h, "s": s, "l": l}

    def _hex_to_rgb(self, hex_color: str) -> Dict[str, int]:
        """
        hex → RGB 转换

        Args:
            hex_color: hex 颜色值（#RRGGBB）

        Returns:
            {"r": 0-255, "g": 0-255, "b": 0-255}
        """
        # 移除 # 符号
        hex_color = hex_color.lstrip('#')

        # 解析 RGB
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)

        return {"r": r, "g": g, "b": b}

    def _looks_truncated(self, text: str) -> bool:
        """
        检测文本是否看起来被截断了

        启发式规则：
        - 不以 } 或 ] 结尾
        - 最后一行不完整（没有闭合的引号或括号）
        - 字符串突然中断

        Args:
            text: 清理后的 JSON 文本

        Returns:
            bool: 是否看起来被截断
        """
        if not text:
            return False

        text = text.strip()

        # 1. 检查是否以完整的 JSON 结尾
        if not (text.endswith('}') or text.endswith(']')):
            logger.debug("检测到截断：文本不以 } 或 ] 结尾")
            return True

        # 2. 计算括号/引号是否配对
        open_braces = text.count('{')
        close_braces = text.count('}')
        open_brackets = text.count('[')
        close_brackets = text.count(']')
        quotes = text.count('"')

        if open_braces != close_braces:
            logger.debug(f"检测到截断：花括号不配对 ({open_braces} vs {close_braces})")
            return True

        if open_brackets != close_brackets:
            logger.debug(f"检测到截断：方括号不配对 ({open_brackets} vs {close_brackets})")
            return True

        if quotes % 2 != 0:
            logger.debug(f"检测到截断：引号不配对 ({quotes})")
            return True

        return False

    def _repair_truncated_json(self, text: str) -> Optional[str]:
        """
        尝试修复被截断的 JSON

        修复策略：
        1. 移除最后一个不完整的字段
        2. 补全缺失的闭合括号和引号
        3. 确保 JSON 格式正确

        Args:
            text: 被截断的 JSON 文本

        Returns:
            Optional[str]: 修复后的 JSON，如果无法修复返回 None
        """
        if not text:
            return None

        text = text.strip()

        # 1. 找到最后一个完整的逗号位置
        last_complete_comma = -1
        for i in range(len(text) - 1, -1, -1):
            if text[i] == ',':
                # 检查这个逗号后面是否有完整的字段
                after_comma = text[i+1:].strip()
                if after_comma and not after_comma.startswith('"'):
                    continue
                last_complete_comma = i
                break

        # 2. 如果找到了不完整的最后一个字段，尝试移除它
        repaired_text = text
        if last_complete_comma > 0:
            repaired_text = text[:last_complete_comma].strip()
            logger.debug(f"移除了最后 {len(text) - last_complete_comma} 个字符的不完整字段")

        # 3. 补全缺失的引号
        quotes = repaired_text.count('"')
        if quotes % 2 != 0:
            repaired_text += '"'
            logger.debug("补全了缺失的引号")

        # 4. 补全缺失的括号
        open_braces = repaired_text.count('{')
        close_braces = repaired_text.count('}')
        open_brackets = repaired_text.count('[')
        close_brackets = repaired_text.count(']')

        # 补全方括号
        for _ in range(open_brackets - close_brackets):
            repaired_text += ']'
            logger.debug("补全了缺失的 ]")

        # 补全花括号
        for _ in range(open_braces - close_braces):
            repaired_text += '}'
            logger.debug("补全了缺失的 }")

        # 5. 验证修复结果
        try:
            json.loads(repaired_text)
            logger.info("✅ JSON 修复成功")
            return repaired_text
        except json.JSONDecodeError as e:
            logger.warning(f"⚠️ JSON 修复失败: {e}")
            return None
