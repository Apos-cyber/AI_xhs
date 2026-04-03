"""自动回复自己帖子下的评论"""
import os
import sys
import yaml
import time
import random
import json
import hashlib
from datetime import datetime

# 修复Windows控制台编码问题
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from xhs_browser import XHSBrowser
from human_simulator import HumanSimulator
from content_processor import ContentProcessor


# 已回复评论记录文件
REPLIED_COMMENTS_FILE = "replied_comments.json"


def load_replied_comments() -> set:
    """加载已回复的评论ID集合"""
    try:
        if os.path.exists(REPLIED_COMMENTS_FILE):
            with open(REPLIED_COMMENTS_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return set(data.get('replied', []))
    except:
        pass
    return set()


def save_replied_comment(comment_id: str):
    """保存已回复的评论ID"""
    replied = load_replied_comments()
    replied.add(comment_id)
    try:
        with open(REPLIED_COMMENTS_FILE, 'w', encoding='utf-8') as f:
            json.dump({'replied': list(replied)}, f, ensure_ascii=False, indent=2)
    except:
        pass


def get_comment_id(comment: dict, note_url: str) -> str:
    """生成评论的唯一ID"""
    import re
    # 去除 xsec_token 等参数，只保留 note ID
    note_id_match = re.search(r'/explore/([a-f0-9]+)', note_url)
    if note_id_match:
        note_id = note_id_match.group(1)
    else:
        note_id = note_url
    # 使用 note_id + 评论内容生成唯一ID
    key = f"{note_id}_{comment.get('content', '')[:50]}"
    return hashlib.md5(key.encode()).hexdigest()


# 回复话术库（根据评论内容匹配）
REPLY_TEMPLATES = {
    # 点赞类
    "点赞": [
        "谢谢支持！",
        "感谢喜欢~",
        "谢谢呀",
        "有缘看到你",
    ],
    # 疑问类
    "疑问": [
        "哈哈这个嘛...其实我也不太清楚",
        "这个可以评论区讨论一下",
        "我也想知道",
        "你是什么想法呀",
    ],
    # 共鸣类
    "共鸣": [
        "哈哈哈太真实了",
        "感同身受！",
        "懂的都懂",
        "哈哈你也是吗",
    ],
    # 调侃类
    "调侃": [
        "被发现了",
        "不要揭穿我",
        "嘘",
        "这你也知道",
    ],
    # 求助类
    "求助": [
        "可以私信我详细聊聊",
        "我也还在摸索",
        "一起交流呀",
        "蹲一个评论区",
    ],
    # 夸赞类
    "夸赞": [
        "谢谢喜欢！",
        "有眼光~",
        "承蒙厚爱",
        "谢谢宝贝",
    ],
    # 通用
    "通用": [
        "谢谢~",
        "来了来了",
        "收到",
        "嗯嗯",
        "好嘞",
    ]
}


def get_note_detail(browser: XHSBrowser, note_url: str) -> dict:
    """获取笔记详情（标题、正文、图片）"""
    try:
        browser.page.goto(note_url, wait_until="domcontentloaded")
        time.sleep(3)

        # 从页面提取信息
        title = ""
        content = ""
        images = []

        # 获取标题
        try:
            title_elem = browser.page.locator('h1.title, [class*="title"]').first
            if title_elem.count() > 0:
                title = title_elem.text_content().strip()
        except:
            pass

        # 获取正文
        try:
            content_elem = browser.page.locator('[class*="desc"], [class*="content"], [class*="text"]').first
            if content_elem.count() > 0:
                content = content_elem.text_content().strip()
        except:
            pass

        # 获取图片
        try:
            img_elems = browser.page.locator('[class*="image"] img, [class*="note-image"] img')
            for img in img_elems.all():
                src = img.get_attribute("src") or img.get_attribute("data-src")
                if src and "avatar" not in src:
                    images.append(src)
        except:
            pass

        return {
            "title": title[:100] if title else "",
            "content": content[:500] if content else "",
            "images": images[:3]  # 最多取3张图片
        }
    except Exception as e:
        print(f"    获取笔记详情失败: {e}")
        return {"title": "", "content": "", "images": []}


def generate_ai_reply(note_detail: dict, comment: str, processor: ContentProcessor) -> str:
    """根据笔记详情和评论生成AI回复"""
    if not processor or not processor.client:
        return "谢谢~"

    # 计算回复字数（约为评论字数的50%）
    comment_len = len(comment)
    reply_len = max(3, int(comment_len * 0.5))
    # 限制在3-30字之间
    reply_len = min(30, max(3, reply_len))

    # 加载评论风格指南
    style_guide = processor._load_style_guide("comment_guidance.md")

    prompt = f"""你是小红书博主，正在回复粉丝的评论。

【帖子信息】
标题：{note_detail.get('title', '')}
正文：{note_detail.get('content', '')}

【粉丝评论】
{comment}

【回复风格要求】
{style_guide}

【回复要求】
1. 根据帖子内容和评论类型，生成合适的回复
2. 回复字数：{reply_len}字左右
3. 像真人聊天，口语化，有情绪
4. 不要客服语气，不要标准回复
5. 直接输出回复内容，不要分析过程

回复："""

    # 打印 prompt 供调试
    print(f"\n    ====== LLM Prompt ======")
    print(f"    帖子标题: {note_detail.get('title', '')}")
    print(f"    帖子正文: {note_detail.get('content', '')[:100]}...")
    print(f"    评论: {comment}")
    print(f"    回复风格指南:\n{style_guide}")
    print(f"    字数要求: ~{reply_len}字")
    print(f"    ======================")

    try:
        response = processor._call_ai(prompt)
        # 清理回复内容，只保留纯回复
        import re
        # 去除 <thinking> 标签内容
        response = re.sub(r'<think>.*?</think>', '', response, flags=re.DOTALL)
        response = re.sub(r'<\/?thoughts?>', '', response, flags=re.IGNORECASE)
        response = response.strip()

        # 如果整个响应都是思考内容或为空
        if not response or response.startswith('<think>') or len(response) < 2:
            return "谢谢~"

        # 尝试提取回复内容
        lines = [l.strip() for l in response.split('\n') if l.strip()]

        # 跳过可能的思考/分析前缀
        skip_keywords = ('思考', '分析', '说明', '解释', '回复内容', '输出', '以下是')
        for line in lines:
            if any(line.startswith(kw) for kw in skip_keywords):
                continue
            # 去除可能的引号
            line = line.strip('"\'')
            if line and len(line) > 1:
                return line

        return lines[0].strip() if lines else "谢谢~"
    except Exception as e:
        print(f"    AI生成回复失败: {e}")
        return "谢谢~"


def get_user_notes(browser: XHSBrowser, user_id: str = None) -> list:
    """获取用户发布的笔记列表"""
    notes = []

    try:
        # 访问个人主页
        if not user_id:
            user_id = "6667b6a30000000003031d01"
        url = f"https://www.xiaohongshu.com/user/profile/{user_id}"

        browser.page.goto(url, wait_until="domcontentloaded")
        time.sleep(5)

        # 滚动加载更多笔记
        for _ in range(5):
            browser.human.random_scroll(browser.page, "down")
            time.sleep(2)

        # 查找笔记链接 - 用户主页笔记链接格式
        selectors = [
            'a[href*="/user/profile/"][href*="xsec_source=pc_user"]',
            'a[href*="/discovery/item/"]',
        ]

        note_links = None
        for sel in selectors:
            note_links = browser.page.locator(sel)
            if note_links.count() > 0:
                print(f"  使用选择器: {sel}, 找到 {note_links.count()} 个链接")
                break

        if note_links and note_links.count() > 0:
            seen = set()
            for i in range(min(note_links.count(), 20)):
                try:
                    link = note_links.nth(i).get_attribute("href")
                    if link and link not in seen and ("/discovery/item/" in link or ("/user/profile/" in link and "xsec_source=pc_user" in link)):
                        seen.add(link)
                        if not link.startswith("http"):
                            link = "https://www.xiaohongshu.com" + link

                        # 从链接提取note_id和xsec_token
                        # 格式: /user/profile/{userId}/{noteId}?xsec_token=xxx&xsec_source=pc_user
                        # 或: /discovery/item/{noteId}
                        if "/user/profile/" in link:
                            import re
                            # 提取 xsec_token
                            match = re.search(r'xsec_token=([^&]+)', link)
                            xsec_token = match.group(1) if match else ""
                            # 提取 note_id
                            parts = link.split("/")
                            note_id = None
                            for j, p in enumerate(parts):
                                if p == user_id and j + 1 < len(parts):
                                    note_id = parts[j + 1].split("?")[0]
                                    break
                            if note_id:
                                # 正确格式: /explore/{noteId}?xsec_token=xxx&xsec_source=pc_user
                                link = f"https://www.xiaohongshu.com/explore/{note_id}?xsec_token={xsec_token}&xsec_source=pc_user"

                        notes.append({
                            "url": link,
                            "title": f"笔记{len(notes)+1}"
                        })
                except Exception as e:
                    print(f"  获取链接 {i} 失败: {e}")

    except Exception as e:
        print(f"获取笔记列表失败: {e}")

    return notes


def get_note_comments(browser: XHSBrowser, note_url: str) -> list:
    """获取笔记的评论列表"""
    comments = []

    try:
        browser.page.goto(note_url, wait_until="domcontentloaded")
        time.sleep(3)

        # 滚动到评论区
        try:
            browser.page.evaluate("""
                () => {
                    const el = document.querySelector('.comments-container');
                    if (el) el.scrollIntoView();
                }
            """)
            time.sleep(2)
        except:
            pass

        # 滚动加载评论
        for _ in range(5):
            browser.human.random_scroll(browser.page, "down")
            time.sleep(2)

        # 检查是否有评论
        no_comments = browser.page.locator('.no-comments-text').count()
        if no_comments > 0:
            text = browser.page.locator('.no-comments-text').first.text_content()
            if '荒地' in text or '暂无' in text:
                return []

        # 获取主评论列表
        comment_items = browser.page.locator('.parent-comment')

        if comment_items.count() == 0:
            # 尝试其他选择器
            comment_items = browser.page.locator('.comment-item, .comment')

        if comment_items and comment_items.count() > 0:
            for i in range(min(comment_items.count(), 50)):
                try:
                    item = comment_items.nth(i)

                    # 评论内容 - 尝试多种选择器
                    content = ""
                    for sel in ['[class*="content"]', '.text', '[class*="text"]']:
                        if item.locator(sel).count() > 0:
                            content = item.locator(sel).first.text_content()
                            if content:
                                break

                    # 评论者
                    user = ""
                    for sel in ['[class*="user"]', '.nickname', '[class*="nickname"]']:
                        if item.locator(sel).count() > 0:
                            user = item.locator(sel).first.text_content()
                            if user:
                                break

                    if content:
                        comments.append({
                            "user": (user or "匿名").strip()[:20],
                            "content": content.strip()[:200],
                            "index": i
                        })
                except:
                    continue

    except Exception as e:
        print(f"获取评论失败: {e}")

    return comments


def reply_to_comment(browser: XHSBrowser, note_url: str, comment_index: int, reply_text: str) -> bool:
    """回复指定评论"""
    try:
        # 确保在笔记详情页
        if browser.page.url != note_url:
            browser.page.goto(note_url, wait_until="domcontentloaded")
            time.sleep(3)

        # 滚动到评论区
        browser.page.evaluate("""
            () => {
                const el = document.querySelector('.comments-container');
                if (el) el.scrollIntoView();
            }
        """)
        time.sleep(2)

        # 找到目标评论并点击它的回复按钮
        comment_items = browser.page.locator('.parent-comment')
        if comment_items.count() == 0:
            comment_items = browser.page.locator('.comment-item, .comment')

        if comment_items.count() <= comment_index:
            print(f"    评论索引 {comment_index} 不存在")
            return False

        # 获取评论元素
        comment_elem = comment_items.nth(comment_index)

        # 滚动到评论
        comment_elem.scroll_into_view_if_needed()
        time.sleep(1)

        # 点击回复按钮
        reply_btn = comment_elem.locator('.right .interactions .reply')
        if reply_btn.count() == 0:
            reply_btn = comment_elem.locator('[class*="reply"]').first

        if reply_btn.count() > 0 and reply_btn.first.is_visible():
            reply_btn.first.click()
            time.sleep(1)
        else:
            print(f"    未找到回复按钮")
            return False

        # 找到回复输入框并输入
        input_elem = browser.page.locator('div.input-box div.content-edit p.content-input')
        if input_elem.count() == 0:
            input_elem = browser.page.locator('p.content-input')

        if input_elem.count() == 0 or not input_elem.first.is_visible():
            print(f"    未找到回复输入框")
            return False

        input_elem.first.click()
        time.sleep(0.5)
        input_elem.first.fill(reply_text)
        time.sleep(0.5)

        # 点击发送按钮
        send_btn = browser.page.locator('div.bottom button.submit')
        if send_btn.count() == 0:
            send_btn = browser.page.locator('button.submit')

        if send_btn.count() > 0 and send_btn.first.is_visible():
            send_btn.first.click()
            time.sleep(1)
            return True
        else:
            print(f"    未找到发送按钮")
            return False

    except Exception as e:
        print(f"    回复失败: {e}")
        return False


def auto_reply_own_notes(config_path: str = "config.yaml", note_count: int = 10,
                         reply_count: int = 5):
    """自动回复自己帖子的评论"""
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    print("=" * 50)
    print("自动回复评论")
    print(f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"处理笔记数: {note_count}, 每篇回复数: {reply_count}")
    print("=" * 50)

    total_replied = 0

    # 使用storage_state登录
    storage_file = "xhs_storage_state.json"

    if not os.path.exists(storage_file):
        print("错误：找不到登录状态文件，请先运行 login_save_state.py")
        return 0

    print(f"使用已保存的登录状态: {storage_file}")

    # 直接用storage_state启动，不走context manager
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    browser_config = config.get("browser", {})
    user_agent = config.get("xhs", {}).get("user_agent", "")

    b = pw.chromium.launch(
        headless=browser_config.get("headless", False),
        slow_mo=browser_config.get("slow_mo", 50),
        args=['--disable-blink-features=AutomationControlled', '--no-sandbox']
    )
    ctx = b.new_context(
        viewport=browser_config.get("viewport", {"width": 1280, "height": 720}),
        user_agent=user_agent,
        storage_state=storage_file
    )
    page = ctx.new_page()

    # 包装成与XHSBrowser接口兼容的对象
    class BrowserWrapper:
        def __init__(self, browser, context, page):
            self.browser = browser
            self.context = context
            self.page = page
            self.human = HumanSimulator(config.get("human_behavior", {}))
        def close(self):
            self.browser.close()
            pw.stop()
        def _verify_login(self):
            self.page.goto("https://www.xiaohongshu.com/user/profile", wait_until="domcontentloaded")
            time.sleep(3)
            if self.page.locator('text=登录, text=注册').count() > 0:
                print("警告：可能未登录（发现登录按钮）")
            else:
                print("登录状态验证通过")

    browser = BrowserWrapper(b, ctx, page)
    browser._verify_login()

    # 初始化AI处理器（加载comment_guidance.md）
    processor = ContentProcessor(config)

    try:
        print("\n获取我的笔记列表...")
        notes = get_user_notes(browser)

        if not notes:
            print("未找到笔记，请检查是否已登录")
            return 0

        print(f"找到 {len(notes)} 篇笔记")

        # 加载已回复的评论
        replied_comments = load_replied_comments()
        print(f"已回复评论数: {len(replied_comments)}")

        for i, note in enumerate(notes[:note_count]):
            print(f"\n[{i+1}/{min(len(notes), note_count)}] {note['title']}")

            # 获取笔记详情（标题、正文、图片）
            note_detail = get_note_detail(browser, note["url"])
            print(f"  笔记: {note_detail.get('title', '')[:30]}...")

            # 获取评论
            comments = get_note_comments(browser, note["url"])
            print(f"  共有 {len(comments)} 条评论")

            if not comments:
                continue

            # 过滤掉已回复的评论
            unresponded = []
            for c in comments:
                cid = get_comment_id(c, note["url"])
                if cid not in replied_comments:
                    unresponded.append(c)

            print(f"  未回复评论: {len(unresponded)} 条")

            if not unresponded:
                continue

            # 随机选择要回复的评论
            to_reply = min(reply_count, len(unresponded))
            selected = random.sample(unresponded, to_reply) if len(unresponded) >= to_reply else unresponded

            replied = 0
            for comment in selected:
                # 延迟
                delay = random.randint(5, 15)
                time.sleep(delay)

                # 生成回复 - 使用AI生成，传入笔记详情
                reply = generate_ai_reply(note_detail, comment["content"], processor)
                print(f"  回复 [{comment['user']}]: {comment['content'][:30]}...")
                print(f"    -> {reply}")

                # 执行回复
                if reply_to_comment(browser, note["url"], comment["index"], reply):
                    # 记录已回复
                    cid = get_comment_id(comment, note["url"])
                    save_replied_comment(cid)
                    replied_comments.add(cid)

                    replied += 1
                    total_replied += 1
                    print(f"    [OK]")
                else:
                    print(f"    [FAIL]")

            print(f"  本篇回复: {replied}/{len(selected)}")
    finally:
        browser.close()

    print("\n" + "=" * 50)
    print(f"完成！共回复: {total_replied} 条")
    print("=" * 50)
    return total_replied


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="自动回复帖子评论")
    parser.add_argument("-n", "--note_count", type=int, default=10,
                       help="处理的笔记数量")
    parser.add_argument("-r", "--reply_count", type=int, default=5,
                       help="每篇笔记回复的评论数")
    parser.add_argument("-c", "--config", default="config.yaml",
                       help="配置文件路径")

    args = parser.parse_args()

    auto_reply_own_notes(args.config, args.note_count, args.reply_count)
