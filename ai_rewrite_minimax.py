"""LEGACY: 旧 MiniMax 改写脚本，已不再维护。

请改用 `python run.py add "<话题>"` 进入新的 OpenAI 主链。
"""
import json
import sys
import os
import time
from datetime import datetime
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

try:
    from openai import OpenAI
except ImportError:
    print("请安装 openai: pip install openai")
    sys.exit(1)

import yaml

print("=" * 60)
print("LEGACY 脚本：MiniMax AI 改写爆款笔记")
print("=" * 60)

def load_config():
    with open("config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def rewrite_with_ai(client, category: str, sample_titles: list) -> dict:
    """使用 AI 改写"""

    # 用英文 prompt 避免编码问题
    prompt = f'''Create a JSON object for a 小红书 social media post.

Category: {category}
Examples: {sample_titles}

Rules:
- Title: under 20 Chinese characters, catchy
- Content: 100-200 Chinese characters, emoji included
- Output ONLY this JSON format, nothing else:
{{"title":"标题","content":"文案内容"}}

Now output the JSON:'''

    try:
        response = client.chat.completions.create(
            model="MiniMax-M2.7-highspeed",
            messages=[
                {"role": "system", "content": "You are a social media expert."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.8,
            max_tokens=500
        )

        result_text = response.choices[0].message.content.strip()
        print(f"    [raw: {result_text[:100]}]")

        # 尝试提取 JSON - 从思考过程中提取
        if '{' in result_text:
            try:
                # 找最后一个 { 到最后一个 } 之间的内容
                start = result_text.rfind('{')
                end = result_text.rfind('}') + 1
                if start > 0 and end > start:
                    json_str = result_text[start:end]
                    return json.loads(json_str)
            except:
                pass

        # 尝试整个字符串解析
        try:
            return json.loads(result_text)
        except:
            pass

        return None

    except Exception as e:
        print(f"    Error: {e}")
        return None

def main():
    config = load_config()
    ai_config = config.get("ai", {})
    client = OpenAI(api_key=ai_config.get('api_key', ''), base_url=ai_config.get('base_url', ''))

    # 读取数据
    with open("crawl_data/stealth_v2_final.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    notes = data.get("notes", [])
    print(f"\nLoaded {len(notes)} notes")

    # 按类别分组
    categories = {}
    for note in notes:
        cat = note.get("keyword", "其他")
        if cat not in categories:
            categories[cat] = []
        categories[cat].append(note)

    all_results = []

    print("\n" + "=" * 60)
    print("Generating AI rewritten content")
    print("=" * 60)

    for category, items in categories.items():
        print(f"\n【{category}】")

        sorted_items = sorted(items, key=lambda x: int(x.get("likes", 0) or 0), reverse=True)
        sample_titles = [item.get("title", "") for item in sorted_items[:3]]

        for i in range(2):  # 每类别2篇
            print(f"  Generating {i+1}...", end=" ", flush=True)
            result = rewrite_with_ai(client, category, sample_titles)
            if result:
                all_results.append({
                    "index": len(all_results) + 1,
                    "category": category,
                    "title": result.get("title", ""),
                    "content": result.get("content", ""),
                })
                print(f"OK - {result.get('title', '')[:30]}")
            else:
                print("Failed")
            time.sleep(1)

    # 保存
    if all_results:
        output_file = f"ai_rewritten_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump({"count": len(all_results), "results": all_results}, f, ensure_ascii=False, indent=2)

        print(f"\n{'='*60}")
        print(f"Done! {len(all_results)} posts generated")
        print(f"Saved to: {output_file}")
        print(f"{'='*60}")

        for r in all_results:
            print(f"\n{r['index']}. 【{r['category']}】")
            print(f"   Title: {r['title']}")
            print(f"   Content: {r['content']}")

if __name__ == "__main__":
    main()
