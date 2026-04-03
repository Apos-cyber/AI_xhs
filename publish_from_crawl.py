"""批量发布抓包分类内容"""
import os
import sys
import yaml
import glob

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from xhs_browser import XHSBrowser
from content_processor import ContentProcessor


# 分类内容配置
POSTS = [
    # 对比成长类 - 多图
    {
        "title": "听劝改造5天记录",
        "content": """听劝第1天 vs 第5天

第1天：眼镜+紧身灰T+局促
第5天：摘眼镜+白T+自信

听取的建议：
▪️ 换掉紧身内搭
▪️ 摘眼镜更有少年感
▪️ 放松姿态

原来变帅真的不难！

#听劝 #改造 #男生穿搭 #变帅 #前后对比""",
        "images": [
            "crawl_data/images/685986c200000000100132b7.jpg",
            "crawl_data/images/68821fea0000000010027030.jpg",
        ]
    },
    # 故事生活类 - 多图
    {
        "title": "夏天就要自由地活着",
        "content": """初夏的街头
和好天气撞个满怀

穿最喜欢的衣服
见最想见的人

日子就该这样过
不被定义，只做自己

这个夏天你准备好了吗？

#初夏 #少年感 #穿搭 #生活碎片""",
        "images": [
            "crawl_data/images/684c07e0000000000f0334c8.jpg",
            "crawl_data/images/68794eca000000001202c421.jpg",
        ]
    },
    # 单品穿搭类
    {
        "title": "今夏最实用的10类穿搭单品",
        "content": """夏日高频穿搭清单：

1️⃣ 条纹衬衫
2️⃣ 白色T恤
3️⃣ 灰色印花T恤
4️⃣ 编织托特包
5️⃣ 工装短裤
6️⃣ 白色裤子

穿搭公式：
衬衫+短裤=慵懒男友风
白T+工装裤=简约帅气

收藏给男朋友看！

#男士穿搭 #夏日穿搭 #穿搭灵感""",
        "images": [
            "crawl_data/images/69bfe0ad00000000220013a9.jpg",
        ]
    },
]


def publish_all(config_path="config.yaml"):
    """批量发布"""
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    if not config.get("xhs", {}).get("cookie"):
        config["xhs"]["cookie"] = config["xhs"].get("creator_cookie", "")

    processor = ContentProcessor(config)

    # 验证所有图片
    valid_posts = []
    for post in POSTS:
        existing = [img for img in post["images"] if os.path.exists(img)]
        if existing:
            valid_posts.append({**post, "images": existing})
            print(f"OK: {post['title'][:25]}... ({len(existing)}图)")
        else:
            print(f"SKIP: {post['title']} - 无图片")

    print(f"\n有效: {len(valid_posts)} 篇\n")

    success = fail = 0

    with XHSBrowser(config, debug=True) as browser:
        browser.login_with_cookie()

        for i, post in enumerate(valid_posts):
            title = post["title"][:20]  # 标题20字以内
            content = post["content"]
            images = post["images"]

            print(f"\n发布 {i+1}/{len(valid_posts)}: {title}")

            # AI优化
            tags = ["#小红书", "#穿搭", "#分享"]
            if config.get("ai", {}).get("api_key"):
                title = processor.optimize_title(title, max_length=20)[:20]
                content = processor.optimize_content(content, max_length=1000)
                tags = processor.suggest_tags(content, count=5)

            # 发布
            ok, msg = browser.publish_note(
                title=title,
                content=content,
                images=images,
                tags=tags,
                visible_only_me=True  # 仅自己可见
            )

            if ok:
                print(f"成功!")
                success += 1
            else:
                print(f"失败: {msg}")
                fail += 1

            # 延迟
            import time, random
            delay = random.randint(20, 40)
            print(f"等待{delay}秒...")
            time.sleep(delay)

    print(f"\n完成！成功:{success} 失败:{fail}")
    return success, fail


if __name__ == "__main__":
    publish_all()
