"""自动点赞、评论脚本"""
import os
import sys
import yaml
import time
import random
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from xhs_api import XHSAPI
from xhs_browser import XHSBrowser
from content_processor import ContentProcessor


# 评论话术库（根据不同场景）
COMMENT_TEMPLATES = {
    # 经历类
    "经历": [
        "哈哈哈太真实了",
        "我也有过类似的经历",
        "笑死，想起我当年",
        "这也太真实了吧",
        "感同身受",
    ],
    # 干货类
    "干货": [
        "收藏了！",
        "这个有用",
        "已保存",
        "学到了",
        "实用贴",
    ],
    # 穿搭类
    "穿搭": [
        "这套好看",
        "学到了",
        "收藏起来",
        "搭配得不错",
        "这个风格我喜欢",
    ],
    # 通用
    "通用": [
        "写得真好",
        "赞",
        "支持一下",
        "很棒",
        "不错",
    ]
}


def get_comment_for_content(content: str, processor: ContentProcessor) -> str:
    """根据内容类型生成合适的评论"""
    content_lower = content.lower()

    # 判断内容类型
    if any(kw in content_lower for kw in ["室友", "结婚", "份子钱", "尴尬", "租房", "第一晚"]):
        category = "经历"
    elif any(kw in content_lower for kw in ["干货", "清单", "推荐", "公式", "技巧", "方法"]):
        category = "干货"
    elif any(kw in content_lower for kw in ["穿搭", "衣服", "T恤", "衬衫", "裤子"]):
        category = "穿搭"
    else:
        category = "通用"

    # 从对应类别随机选一条
    comments = COMMENT_TEMPLATES.get(category, COMMENT_TEMPLATES["通用"])

    # 如果有AI配置，尝试生成更贴合内容的评论
    # 这里可以调用 processor.generate_comment() 生成AI评论
    return random.choice(comments)


def auto_like(config_path: str = "config.yaml", keywords: list = None, count: int = 10):
    """自动点赞"""
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    config["xhs"]["cookie"] = config["xhs"].get("web_cookie", config["xhs"].get("cookie", ""))

    processor = ContentProcessor(config)

    if keywords is None:
        keywords = ["穿搭", "美妆", "干货", "生活"]

    total_liked = 0

    print(f"开始自动点赞，关键词: {keywords}，每个关键词点赞 {count} 篇")
    print("=" * 50)

    with XHSBrowser(config, debug=True) as browser:
        browser.login_with_cookie()

        for keyword in keywords:
            print(f"\n关键词: {keyword}")

            # 使用浏览器搜索
            notes = browser.search_notes(keyword, limit=count * 2)
            print(f"  找到 {len(notes)} 篇笔记")

            liked = 0
            for i, note in enumerate(notes[:count]):
                url = note.get("url", "")
                title = note.get("title", "")[:30]

                if not url:
                    continue

                # 随机延迟
                delay = random.randint(5, 15)
                print(f"  等待 {delay}s...")
                time.sleep(delay)

                # 点赞
                success, msg = browser.like_note(url)

                if success:
                    liked += 1
                    total_liked += 1
                    print(f"  [{liked}/{count}] 成功: {title}...")
                else:
                    print(f"  [-] 失败: {title} - {msg}")

            print(f"  '{keyword}' 点赞完成: {liked} 篇")

    print("\n" + "=" * 50)
    print(f"点赞任务完成！总计成功: {total_liked} 篇")
    return total_liked


def auto_comment(config_path: str = "config.yaml", keywords: list = None, count: int = 5):
    """自动评论"""
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    config["xhs"]["cookie"] = config["xhs"].get("web_cookie", config["xhs"].get("cookie", ""))

    processor = ContentProcessor(config)

    if keywords is None:
        keywords = ["穿搭", "美妆", "干货", "生活"]

    total_commented = 0

    print(f"开始自动评论，关键词: {keywords}，每个关键词评论 {count} 篇")
    print("=" * 50)

    with XHSBrowser(config, debug=True) as browser:
        browser.login_with_cookie()

        for keyword in keywords:
            print(f"\n关键词: {keyword}")

            # 使用浏览器搜索
            notes = browser.search_notes(keyword, limit=count * 2)
            print(f"  找到 {len(notes)} 篇笔记")

            commented = 0
            for i, note in enumerate(notes[:count]):
                url = note.get("url", "")
                title = note.get("title", "")[:30]
                note_content = note.get("title", "")  # 用标题判断类型

                if not url:
                    continue

                # 随机延迟
                delay = random.randint(10, 30)
                print(f"  等待 {delay}s...")
                time.sleep(delay)

                # 生成评论
                comment = get_comment_for_content(note_content, processor)

                # 评论
                success, msg = browser.comment_note(url, comment)

                if success:
                    commented += 1
                    total_commented += 1
                    print(f"  [{commented}/{count}] 成功: {title}...")
                    print(f"       评论: {comment}")
                else:
                    print(f"  [-] 失败: {title} - {msg}")

            print(f"  '{keyword}' 评论完成: {commented} 篇")

    print("\n" + "=" * 50)
    print(f"评论任务完成！总计成功: {total_commented} 篇")
    return total_commented


def auto_like_and_comment(config_path: str = "config.yaml", keywords: list = None,
                          like_count: int = 10, comment_count: int = 5):
    """先点赞再评论"""
    print("=" * 50)
    print("自动点赞 + 评论任务")
    print(f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 50)

    # 先点赞
    print("\n>>> 第一步：自动点赞\n")
    liked = auto_like(config_path, keywords, like_count)

    # 间隔
    print("\n等待 30 秒后开始评论...")
    time.sleep(30)

    # 再评论
    print("\n>>> 第二步：自动评论\n")
    commented = auto_comment(config_path, keywords, comment_count)

    print("\n" + "=" * 50)
    print(f"全部完成！点赞: {liked} 篇，评论: {commented} 篇")
    print("=" * 50)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="小红书自动互动")
    parser.add_argument("action", choices=["like", "comment", "all"],
                        help="操作类型: like=点赞, comment=评论, all=点赞+评论")
    parser.add_argument("-k", "--keywords", nargs="+",
                        help="关键词列表")
    parser.add_argument("-n", "--count", type=int, default=10,
                        help="每个关键词的操作数量")
    parser.add_argument("-c", "--config", default="config.yaml",
                        help="配置文件路径")

    args = parser.parse_args()

    if args.action == "like":
        auto_like(args.config, args.keywords, args.count)
    elif args.action == "comment":
        auto_comment(args.config, args.keywords, args.count)
    else:
        auto_like_and_comment(args.config, args.keywords, args.count)
