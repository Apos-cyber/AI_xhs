"""LEGACY: 旧 MiniMax 正文生成脚本，已不再维护。

请改用 `run.py + bot/*` 的 OpenAI 主链。
"""
import json
import sys
import os
sys.stdout.reconfigure(encoding='utf-8')

from openai import OpenAI
import yaml

def load_config():
    with open("config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def generate_content(title, category, client):
    """根据标题生成匹配的正文"""
    prompt = f'''这是一个{category}类别的帖子。

标题: {title}

请根据这个标题生成一段匹配的正文内容（100字以内）：
- 要围绕标题描述的内容展开
- 可以加入适当的emoji
- 内容要和标题相关
- 仅输出JSON格式: {{"content":"正文内容"}}
'''

    try:
        response = client.chat.completions.create(
            model="MiniMax-M2.7-highspeed",
            messages=[
                {"role": "system", "content": "你是小红书文案专家"},
                {"role": "user", "content": prompt}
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
            content = result.get("content", "")
            if content:
                return content

    except Exception as e:
        print(f"生成失败: {e}")

    return None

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

    # 选择美食类前3篇
    food_notes = [n for n in notes if n.get("keyword") == "美食"][:3]

    print("=" * 60)
    print("AI 根据标题生成正文")
    print("=" * 60)

    results = []

    for i, note in enumerate(food_notes):
        title = note.get("title", "")
        category = note.get("keyword", "")

        print(f"\n[{i+1}] 标题: {title[:40]}...")
        print(f"    类别: {category}")

        content = generate_content(title, category, client)
        if content:
            print(f"    生成正文: {content[:50]}...")
            results.append({
                "title": title,
                "content": content,
                "category": category,
                "imageUrl": note.get("imageUrl", "")
            })
        else:
            print(f"    生成失败，使用原标题作为正文")
            results.append({
                "title": title,
                "content": title,  # 用标题作为正文
                "category": category,
                "imageUrl": note.get("imageUrl", "")
            })

    # 保存结果
    output_file = "generated_content.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump({"count": len(results), "results": results}, f, ensure_ascii=False, indent=2)

    print(f"\n已保存到: {output_file}")
    print("=" * 60)

if __name__ == "__main__":
    main()
