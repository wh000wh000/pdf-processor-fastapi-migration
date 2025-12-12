#!/usr/bin/env python3
"""
完整的 PDF 处理工作流示例 - FastAPI Migration Version

展示完整的业务流程：
1. PDF 处理（图片 + 文字提取）
2. Prompt 构建（拼接成 AI 输入）
3. AI 调用（Claude Vision API）
4. 响应解析（JSON 配色方案）

使用方法:
    export ANTHROPIC_API_KEY="your-api-key"
    python example_full_workflow.py path/to/your.pdf
"""

import asyncio
import sys
import json
from pathlib import Path

from pdf_processor import PDFProcessor
from prompt_builder import PromptBuilder
from ai_client import AiClient
from response_parser import ResponseParser


async def process_pdf_workflow(pdf_path: str):
    """
    完整的 PDF 处理工作流

    Args:
        pdf_path: PDF 文件路径
    """
    print("=" * 80)
    print("完整 PDF 处理工作流示例 - FastAPI Migration Version")
    print("=" * 80)

    # ============================================================
    # 步骤 1: PDF 处理（图片 + 文字提取）
    # ============================================================
    print("\n[步骤 1/4] PDF 处理：提取图片和文字")
    print("-" * 80)

    # 读取 PDF 文件
    with open(pdf_path, "rb") as f:
        pdf_bytes = f.read()

    print(f"✅ 读取 PDF: {pdf_path} ({len(pdf_bytes)/1024:.2f} KB)")

    # 处理 PDF
    processor = PDFProcessor()
    pdf_result = await processor.process(pdf_bytes)

    print(f"✅ PDF 处理完成:")
    print(f"  - 提取图片: {pdf_result['pages']} 张")
    print(f"  - 提取文字: {len(pdf_result['text'])} 字符")
    print(f"  - 成功率: {pdf_result['success_rate']:.1%}")
    print(f"  - 处理耗时: {pdf_result['performance']['total_time']:.2f}s")

    # ============================================================
    # 步骤 2: Prompt 构建（拼接成 AI 输入）
    # ============================================================
    print("\n[步骤 2/4] Prompt 构建：拼接 System 和 User Prompt")
    print("-" * 80)

    builder = PromptBuilder()
    prompts = builder.build_for_pdf()

    system_prompt = prompts["system_prompt"]
    user_prompt = prompts["user_prompt"]

    print(f"✅ Prompt 构建完成:")
    print(f"  - System Prompt: {len(system_prompt)} 字符")
    print(f"  - User Prompt: {len(user_prompt)} 字符")

    # ============================================================
    # 步骤 3: AI 调用（Claude Vision API）
    # ============================================================
    print("\n[步骤 3/4] AI 调用：发送到 Claude Vision API")
    print("-" * 80)
    print("⏳ 正在调用 Claude API，请稍候...")
    print("   （包含图片处理，可能需要 30-60 秒）")

    ai_client = AiClient()

    ai_response = await ai_client.call_ai_vision(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        images=pdf_result['images'],
        text=pdf_result['text'],
        use_caching=True  # 启用 Prompt Caching
    )

    print(f"✅ AI 调用完成:")
    print(f"  - 响应长度: {len(ai_response['content'])} 字符")
    print(f"  - 输入 Tokens: {ai_response['usage']['prompt_tokens']}")
    print(f"  - 输出 Tokens: {ai_response['usage']['completion_tokens']}")
    print(f"  - 缓存读取: {ai_response['usage']['cache_read_input_tokens']} tokens")
    print(f"  - 成本: ${ai_response['cost']:.4f}")
    print(f"  - 模型: {ai_response['model']}")

    # ============================================================
    # 步骤 4: 响应解析（JSON 配色方案）
    # ============================================================
    print("\n[步骤 4/4] 响应解析：提取配色方案")
    print("-" * 80)

    # 使用 ResponseParser 解析 AI 响应
    parser = ResponseParser()
    parse_result = parser.parse(
        ai_response['content'],
        finish_reason=ai_response.get('finish_reason')
    )

    if not parse_result['success']:
        error = parse_result['error']
        print(f"❌ 配色方案解析失败: {error['message']}")

        if error.get('truncated'):
            print("⚠️ 检测到响应被截断，这可能是因为 max_tokens 设置过低")

        # 保存原始响应用于调试
        with open("ai_response_raw.txt", "w", encoding="utf-8") as f:
            f.write(ai_response['content'])
        print(f"\n原始响应已保存到: ai_response_raw.txt")
        sys.exit(1)

    # 提取解析后的配色方案
    color_scheme = parse_result['data']

    print(f"✅ 配色方案解析成功:")
    print(f"\n角色名称: {color_scheme.get('characterName', 'N/A')}")

        # 显示提取的角色信息
        if 'extractedInfo' in color_scheme:
            extracted = color_scheme['extractedInfo']
            print(f"\n提取的角色信息:")
            print(f"  - 元素: {extracted.get('element', 'N/A')}")
            print(f"  - 性格: {extracted.get('personality', 'N/A')}")
            print(f"  - 视觉特征: {extracted.get('visualFeatures', 'N/A')}")
            print(f"  - 文化背景: {extracted.get('culturalBackground', 'N/A')}")

        # 显示配色方案
        print(f"\n配色方案: {color_scheme.get('name', 'N/A')}")

        if 'colors' in color_scheme:
            print(f"\n配色详情:")
            for color in color_scheme['colors']:
                role_name = {
                    'primary': '主色',
                    'secondary': '辅色',
                    'accent': '点缀色'
                }.get(color.get('role'), color.get('role'))

                print(f"\n  {role_name}: {color.get('name', 'N/A')}")
                print(f"    Hex: {color.get('hex', 'N/A')}")
                print(f"    理由: {color.get('rationale', 'N/A')}")

        # 显示设计理念
        if 'metadata' in color_scheme:
            meta = color_scheme['metadata']
            if 'designConcept' in meta:
                print(f"\n设计理念: {meta['designConcept']}")

        # 保存完整结果
        output_path = "color_scheme_result.json"
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(color_scheme, f, ensure_ascii=False, indent=2)

        print(f"\n✅ 完整结果已保存到: {output_path}")

    # ============================================================
    # 总结
    # ============================================================
    print("\n" + "=" * 80)
    print("✅ 完整工作流执行完成！")
    print("=" * 80)
    print("\n工作流总结:")
    print(f"  1. PDF 处理: {pdf_result['pages']} 张图片 + {len(pdf_result['text'])} 字符文本")
    print(f"  2. Prompt 构建: System ({len(system_prompt)} 字符) + User ({len(user_prompt)} 字符)")
    print(f"  3. AI 调用: {ai_response['usage']['total_tokens']} tokens, ${ai_response['cost']:.4f}")
    print(f"  4. 响应解析: 配色方案 JSON")
    print("")


async def main():
    """主函数"""
    # 检查命令行参数
    if len(sys.argv) < 2:
        print("使用方法:")
        print(f"  python {sys.argv[0]} <PDF文件路径>")
        print("")
        print("示例:")
        print(f"  python {sys.argv[0]} test_sample.pdf")
        print("")
        print("注意: 需要设置环境变量 ANTHROPIC_API_KEY 或 OPENAI_API_KEY")
        sys.exit(1)

    pdf_path = sys.argv[1]

    # 检查文件是否存在
    if not Path(pdf_path).exists():
        print(f"❌ PDF 文件不存在: {pdf_path}")
        sys.exit(1)

    # 检查 API Key
    import os
    if not os.getenv("ANTHROPIC_API_KEY") and not os.getenv("OPENAI_API_KEY"):
        print("❌ 未找到 API Key")
        print("   请设置环境变量: export ANTHROPIC_API_KEY='your-api-key'")
        sys.exit(1)

    # 执行完整工作流
    try:
        await process_pdf_workflow(pdf_path)
    except Exception as e:
        print(f"\n❌ 工作流执行失败: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
