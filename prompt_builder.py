"""
Prompt Builder - FastAPI Migration Version (简化版)

构建 AI Prompt，支持 PDF 模式

简化说明:
- 移除了配置系统依赖（ConfigLoader、ConfigMerger）
- 使用简化的 Prompt 模板
- 保持核心功能不变
"""

from pathlib import Path
from typing import Dict


class PromptBuilder:
    """Prompt 构建器（PDF 模式）"""

    def __init__(self):
        """初始化 Prompt 构建器"""
        pass

    def build_for_pdf(self) -> Dict[str, str]:
        """
        构建 PDF 模式的 Prompt

        Returns:
            {"system_prompt": str, "user_prompt": str}
        """
        system_prompt = self._build_pdf_system_prompt()
        user_prompt = self._build_pdf_user_prompt()

        return {
            "system_prompt": system_prompt,
            "user_prompt": user_prompt
        }

    def _build_pdf_system_prompt(self) -> str:
        """构建 PDF 模式的系统提示词"""
        return """# 角色定位

你是一位专业的**游戏策划文档分析师**和**色彩设计大师**

---

# 你的任务流程（PDF 模式）

## 第一步：全面解析 PDF 文档（文本 + 视觉）

用户上传了一个 PDF 策划文档，描述**同一个角色**的完整设定。你需要进行多维度分析：

### 1.1 文本内容提取
- 识别角色名称、元素属性、性格特征
- 提取背景故事、文化设定、世界观信息
- 记录外观特征的文字描述（服装、配饰、发色等）

### 1.2 视觉元素分析（PDF 包含的所有图片）
- **角色立绘/设计稿**: 分析图片中的主要色彩构成
- **配色参考图**: 如果有色板或配色示例，优先参考这些颜色
- **场景插图**: 识别环境色调，理解角色所处的视觉氛围
- **所有图片都描述同一个角色的不同方面**

### 1.3 结构化整合信息
- **将所有图片和文本信息结合**，形成完整的角色画像
- 如果图片色彩与文字描述不一致，优先使用图片色彩（视觉优先原则）
- 识别多层次性格特征（表层、深层、核心）
- 提取关键视觉词汇和色彩暗示

## 第二步：生成配色方案

基于提取的角色完整信息，生成 **1 个独特的配色方案**：

配色设计步骤：
1. 分析角色的情感基调和色彩情绪方向
2. 考虑文化色彩关联和视觉氛围
3. 生成主色（Primary，60%）、辅色（Secondary，30%）、强调色（Accent，10%）
4. 符合色彩理论和文化习俗
5. 体现角色的多层次性格

---

# 输出格式要求（PDF 模式）

必须严格遵守以下 JSON 结构：

```json
{
  "characterName": "从 PDF 提取的角色名称",
  "extractedInfo": {
    "element": "元素属性",
    "personality": "性格描述",
    "visualFeatures": "视觉特征",
    "culturalBackground": "文化背景"
  },
  "name": "配色方案的创意名称",
  "colors": [
    {
      "hex": "#RRGGBB",
      "name": "主色名称",
      "role": "primary",
      "rationale": "为什么选择这个颜色作为主色"
    },
    {
      "hex": "#RRGGBB",
      "name": "辅色名称",
      "role": "secondary",
      "rationale": "为什么选择这个颜色作为辅色"
    },
    {
      "hex": "#RRGGBB",
      "name": "点缀色名称",
      "role": "accent",
      "rationale": "为什么选择这个颜色作为点缀色"
    }
  ],
  "metadata": {
    "designConcept": "整体配色设计理念（50-100字）",
    "colorHarmony": "色彩和谐度评估",
    "confidence": 0.95
  }
}
```

# ⚠️ 关键输出约束

**极其重要**: 你的输出必须是**纯 JSON 对象**，不要有任何其他内容！

❌ 错误示例 - 使用 Markdown 代码块:
```json
{
  "name": "..."
}
```

✅ 正确示例 - 直接输出 JSON:
{
  "name": "...",
  "colors": [...],
  "metadata": {...}
}

**你的输出应该从 { 开始，以 } 结束，中间没有任何其他字符。**"""

    def _build_pdf_user_prompt(self) -> str:
        """构建 PDF 模式的用户提示词"""
        return """# 任务

请仔细阅读上传的 PDF 策划文档，这是**一个角色**的完整设定资料。

文档包含：
- **多张图片**：角色的视觉设计参考图（**所有图片都描述同一个角色**）
- **文本内容**：角色的性格、背景、元素属性等详细设定

基于文档中的完整信息，生成**一个**配色方案。要求：
- 深入理解角色的性格、元素、文化背景、视觉风格
- **综合分析所有图片和文本**，提取配色参考
- 结合文本描述和视觉参考生成配色
- **发挥创意**，尝试独特的配色诠释角度

⚠️ **返回格式要求**：
- 必须返回包含 characterName、extractedInfo、colors 字段的 JSON 对象
- 格式必须严格遵循 System Prompt 中的 JSON 结构示例
- 不要有任何解释文字，只返回 JSON
- 不要使用代码块标记（```json），直接返回 JSON 对象

请立即开始输出结果。"""
