"""AI生成故事图片并发布到小红书"""
import os
import sys
import json
import base64
import requests
import time
import random
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from xhs_browser import XHSBrowser
import yaml

# LEGACY: 旧 MiniMax 生图发布脚本，已不再维护。
API_KEY = "sk-cp-T4tTDdRkiRHg4A_qlSmV_fqH_3hzNjFhcMZo5FvkbxiKTsCLB3-vAMyAMK7Y9G-k5FpU0d1-P3-bGs9k_Y6bYfzCZqTtD88CVV6HBchUTyyDJvUwZQzYLck"
BASE_URL = "https://api.minimax.chat/v1"

# AI生成的故事内容
STORIES = [
    {
        "title": "毕业后五年我活成了这样",
        "prompt": "一个25岁中国男生，穿着简约的白色T恤和深色休闲裤，站在城市天台，夕阳西下，背对着镜头看向远方，城市 skyline，胶片感，电影构图，写实摄影风格",
        "content": """毕业后五年，我活成了曾经最不想成为的人

▪️ 每天挤地铁加班到深夜
▪️ 工资涨了但快乐没涨
▪️ 忘记了当初的梦想

但最近想通了：

✨ 不是每个人都要成功
✨ 活在当下也很重要
✨ 知足常乐不是鸡汤

你们毕业后过得怎么样？

#毕业后 #成长 #城市生活 #感悟"""
    },
    {
        "title": "室友结婚我没去，份子钱尴尬了",
        "prompt": "三个大学男生室友，穿着学士服，站在大学校门前，青春洋溢，笑容灿烂，阳光明媚，友谊，纯真友谊氛围，写实摄影",
        "content": """室友结婚我没去，份子钱给了800

他说：没关系人到了就行

结果我因为加班去不了

尴尬到想找个地缝钻进去

你们有没有遇到过这种事？

#室友 #结婚 #份子钱 #尴尬 #友情"""
    },
    {
        "title": "一个人租房的第一晚",
        "prompt": "一个年轻男生独自坐在出租屋地板上，周围纸箱堆满，窗外城市夜景，孤独感，暖色小台灯，极简主义，写实摄影，氛围感",
        "content": """一个人租房的第一晚

坐在地板上吃着外卖

看着周围堆满的纸箱

突然就笑了

这大概就是所谓的"独立"吧

你们第一次租房是什么感受？

#租房 #独居 #第一晚 #成长 #北漂"""
    },
]


def generate_image(prompt, output_path):
    """用 MiniMax image-01 生成图片"""
    url = f"{BASE_URL}/image_generation"

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": "image-01",
        "prompt": prompt,
    }

    try:
        print(f"  生图中...")
        response = requests.post(url, headers=headers, json=payload, timeout=120)
        print(f"  Status: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            if data.get("data") and data["data"].get("image_urls"):
                image_url = data["data"]["image_urls"][0]
                print(f"  下载图片...")

                img_response = requests.get(image_url, timeout=30)
                if img_response.status_code == 200:
                    with open(output_path, 'wb') as f:
                        f.write(img_response.content)
                    print(f"  已保存: {output_path}")
                    return output_path

        print(f"  失败: {response.text[:200]}")
        return None

    except Exception as e:
        print(f"  异常: {e}")
        return None


def publish_stories(config_path="config.yaml"):
    """生成故事图片并发布"""
    # 加载配置
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    if not config.get("xhs", {}).get("cookie"):
        config["xhs"]["cookie"] = config["xhs"].get("creator_cookie", "")

    # 创建生图目录
    ai_image_dir = "素材/图片/ai_stories"
    os.makedirs(ai_image_dir, exist_ok=True)

    # 生成并发布
    with XHSBrowser(config, debug=True) as browser:
        browser.login_with_cookie()

        success = fail = 0

        for i, story in enumerate(STORIES):
            title = story["title"][:20]
            content = story["content"]
            prompt = story["prompt"]

            print(f"\n{'='*50}")
            print(f"Story {i+1}/{len(STORIES)}: {title}")

            # 生成图片
            timestamp = datetime.now().strftime("%H%M%S")
            image_path = os.path.join(ai_image_dir, f"story_{i+1}_{timestamp}.png")

            img_result = generate_image(prompt, image_path)

            if not img_result or not os.path.exists(img_result):
                print(f"生图失败，跳过")
                fail += 1
                continue

            # 发布
            print(f"  发布中...")
            ok, msg = browser.publish_note(
                title=title,
                content=content,
                images=[image_path],
                tags=["#故事", "#成长", "#记录"],
                visible_only_me=True
            )

            if ok:
                print(f"  成功!")
                success += 1
            else:
                print(f"  失败: {msg}")
                fail += 1

            # 延迟
            delay = random.randint(20, 40)
            print(f"  等待{delay}秒...")
            time.sleep(delay)

    print(f"\n完成！成功:{success} 失败:{fail}")
    return success, fail


if __name__ == "__main__":
    publish_stories()
