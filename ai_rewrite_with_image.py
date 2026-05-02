"""LEGACY: 旧 MiniMax 图片改写脚本，已不再维护。

请改用新的 OpenAI 主链，不要继续依赖这个脚本。
"""
import json
import sys
import os
import base64
sys.stdout.reconfigure(encoding='utf-8')

from openai import OpenAI
import yaml

def load_config():
    with open("config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def encode_image_to_base64(image_path):
    """将图片转为 base64"""
    with open(image_path, 'rb') as f:
        return base64.b64encode(f.read()).decode('utf-8')

def recognize_and_generate(title, category, image_path, client):
    """识别图片内容并生成匹配文案"""
    # 先用 AI 识别图片内容
    image_base64 = encode_image_to_base64(image_path)

    # 识别图片内容
    vision_prompt = f'''请描述这张图片的主要内容，用简洁的中文描述。这是一个{category}类别的图片。
描述要求：
- 描述图片中的主要食物/物品/场景
- 如果是美食，说明是什么菜式、什么食材
- 50字以内'''

    try:
        response = client.chat.completions.create(
            model="MiniMax-M2.7-highspeed",
            messages=[
                {"role": "user", "content": [
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"}},
                    {"type": "text", "text": vision_prompt}
                ]}
            ],
            max_tokens=200
        )
        image_desc = response.choices[0].message.content.strip()
    except Exception as e:
        image_desc = ""
        print(f"识别图片失败: {e}")

    # 根据图片描述生成匹配的文案
    rewrite_prompt = f'''这是一个{category}类别的帖子。

原始标题: {title}
图片描述: {image_desc}

请根据图片内容生成一个匹配的标题和文案：
- 标题要能准确描述图片内容
- 文案要围绕图片中的内容来写
- 可以加入适当的emoji
- 100字以内
- 仅输出JSON格式: {{"title":"标题","content":"文案内容"}}
'''

    try:
        response = client.chat.completions.create(
            model="MiniMax-M2.7-highspeed",
            messages=[
                {"role": "system", "content": "你是小红书文案专家"},
                {"role": "user", "content": rewrite_prompt}
            ],
            temperature=0.8,
            max_tokens=300
        )

        result_text = response.choices[0].message.content.strip()

        # 提取 JSON
        if '{' in result_text:
            start = result_text.rfind('{')
            end = result_text.rfind('}') + 1
            json_str = result_text[start:end]
            result = json.loads(json_str)
            return result.get("title", title), result.get("content", ""), image_desc
    except Exception as e:
        print(f"生成文案失败: {e}")

    return title, "", image_desc

def main():
    config = load_config()
    ai_config = config.get("ai", {})
    client = OpenAI(
        api_key=ai_config.get('api_key', ''),
        base_url=ai_config.get('base_url', '')
    )

    # 读取爬取的数据
    with open("crawl_data/stealth_v2_final.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    notes = data.get("notes", [])
    print(f"已加载 {len(notes)} 篇爬取笔记")

    # 读取 AI 生成的内容（用于获取标题）
    ai_file = "ai_rewritten_20260331_102751.json"
    if os.path.exists(ai_file):
        with open(ai_file, "r", encoding="utf-8") as f:
            ai_data = json.load(f)
        ai_results = ai_data.get("results", [])
    else:
        ai_results = []

    # 选择几篇笔记测试
    test_notes = notes[:3]

    print("\n" + "=" * 60)
    print("AI 图片识别 + 文案匹配")
    print("=" * 60)

    for i, note in enumerate(test_notes):
        title = note.get("title", "")
        category = note.get("keyword", "")
        image_url = note.get("imageUrl", "")

        print(f"\n[{i+1}] 原始标题: {title[:30]}...")
        print(f"    类别: {category}")

        # 下载图片
        from publish_ai_content import download_image
        image_path = download_image(image_url)

        if image_path:
            print(f"    图片: {image_path}")

            # 如果有 AI 标题就用，没有就用原始标题
            ai_title = ai_results[i].get("title", "") if i < len(ai_results) else title

            new_title, new_content, image_desc = recognize_and_generate(ai_title, category, image_path, client)

            print(f"    图片描述: {image_desc[:50]}...")
            print(f"    新标题: {new_title[:50]}")
            print(f"    新文案: {new_content[:50]}...")

            # 保存结果
            result = {
                "index": i + 1,
                "category": category,
                "title": new_title,
                "content": new_content,
                "image_path": image_path,
                "image_desc": image_desc
            }

            output_file = f"ai_rewritten_with_image_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump({"count": len(test_notes), "results": [result]}, f, ensure_ascii=False, indent=2)
            print(f"    已保存到: {output_file}")

    print("\n" + "=" * 60)

from datetime import datetime

if __name__ == "__main__":
    main()
