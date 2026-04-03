"""发布笔记 - 图片匹配的原标题文案，标题20字以内"""
import json
import sys
import os
import time
import hashlib
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8')

from xhs_browser import XHSBrowser
import yaml
import requests

def load_config():
    with open("config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def download_image(url, cache_dir="crawl_data/images_cache"):
    """下载图片到本地缓存"""
    os.makedirs(cache_dir, exist_ok=True)
    url_hash = hashlib.md5(url.encode()).hexdigest()
    ext = os.path.splitext(url.split('?')[0])[1] or '.jpg'
    local_path = os.path.join(cache_dir, f"{url_hash}{ext}")

    if os.path.exists(local_path):
        return local_path

    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            with open(local_path, 'wb') as f:
                f.write(resp.content)
            return local_path
    except:
        pass
    return None

def truncate_title(title, max_len=20):
    """截断标题到指定长度"""
    # 移除emoji（因为emoji占2个字符）
    import re
    title = re.sub(r'[\U00010000-\U0010ffff]', '', title)
    if len(title) <= max_len:
        return title
    return title[:max_len-2] + '..'

def set_visibility_private(browser):
    """设置发布选项为仅自己可见"""
    try:
        browser.human.random_delay(1, 2)
        dropdown = browser.page.locator('div.permission-card-wrapper div.d-select-content').first
        if dropdown.count() > 0 and dropdown.is_visible():
            dropdown.click()
            browser.human.random_delay(0.5, 1)
            private_options = ['text=仅自己可见', 'text=私密', '[class*="private"]']
            for opt_sel in private_options:
                try:
                    opt = browser.page.locator(opt_sel).first
                    if opt.count() > 0 and opt.is_visible():
                        opt.click()
                        browser.human.random_delay(0.3, 0.5)
                        return True
                except:
                    continue
    except:
        pass
    return False

def publish_note(browser, note):
    """发布单篇笔记"""
    try:
        browser.goto_creator_center()
        browser.human.random_delay(2, 4)
        browser.page.wait_for_load_state("domcontentloaded")
        browser.page.wait_for_load_state("networkidle")

        browser._switch_to_image_mode()
        browser.human.random_delay(2, 3)

        # 下载图片
        image_url = note.get("imageUrl", "")
        if not image_url:
            return False, "无图片URL"

        image_path = download_image(image_url)
        if not image_path:
            return False, "图片下载失败"

        # 上传图片
        browser._upload_images([image_path])
        browser.human.random_delay(2, 3)

        # 标题：截断到20字以内
        title = note.get("title", "")
        title = truncate_title(title, 20)
        browser._fill_title(title)

        # 内容：使用原始标题（因为已经描述了图片内容）
        content = note.get("title", "")  # 使用原始标题作为内容
        browser._fill_content(content)

        # 添加标签
        category = note.get("keyword", "日常")
        browser._add_tags([category])

        # 设置仅自己可见
        set_visibility_private(browser)

        # 发布
        success = browser._submit_publish()
        return success, "成功" if success else "失败"

    except Exception as e:
        return False, str(e)

def main():
    print("=" * 60)
    print("发布笔记 - 图片匹配，标题20字以内")
    print("=" * 60)

    # 读取爬取的数据
    with open("crawl_data/stealth_v2_final.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    notes = data.get("notes", [])
    print(f"\n已加载 {len(notes)} 篇笔记")

    # 按类别统计
    categories = {}
    for note in notes:
        cat = note.get("keyword", "其他")
        categories[cat] = categories.get(cat, 0) + 1
    print("类别分布:", categories)

    # 选择要发布的笔记（美食类前3篇）
    selected_notes = [n for n in notes if n.get("keyword") == "美食"][:3]
    print(f"\n选择发布 {len(selected_notes)} 篇美食笔记")

    config = load_config()

    print("\n初始化浏览器...")
    with XHSBrowser(config) as browser:
        print("使用 Storage State 登录")

        success_count = 0
        fail_count = 0

        for i, note in enumerate(selected_notes):
            title = note.get("title", "")
            title_short = truncate_title(title, 20)
            print(f"\n[{i+1}/{len(selected_notes)}] 原标题: {title[:30]}...")
            print(f"    截断标题: {title_short}")

            success, msg = publish_note(browser, note)

            if success:
                success_count += 1
                print(f"    ✓ 成功")
            else:
                fail_count += 1
                print(f"    ✗ 失败: {msg}")

            time.sleep(3)

    print("\n" + "=" * 60)
    print(f"发布完成！成功: {success_count}, 失败: {fail_count}")
    print("=" * 60)

if __name__ == "__main__":
    main()