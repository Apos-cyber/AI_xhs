"""发布 AI 改写的内容 - 仅自己可见"""
import json
import sys
import os
import time
import hashlib
from datetime import datetime
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from xhs_browser import XHSBrowser
import yaml
import requests

def load_config():
    with open("config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def download_image(url, cache_dir="crawl_data/images_cache"):
    """下载图片到本地缓存"""
    os.makedirs(cache_dir, exist_ok=True)

    # 用 URL hash 作为文件名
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
    except Exception as e:
        print(f"下载图片失败: {e}")

    return None

def match_images_for_category(category, notes, count=1):
    """根据类别从笔记中获取对应的图片"""
    matched = []
    for note in notes:
        if note.get('keyword') == category and note.get('imageUrl'):
            img_path = download_image(note['imageUrl'])
            if img_path:
                matched.append(img_path)
                if len(matched) >= count:
                    break
    return matched

def set_visibility_private(browser):
    """设置发布选项为仅自己可见"""
    try:
        browser.human.random_delay(1, 2)

        # 可见性设置按钮 - 参考 xiaohongshu-mcp 项目
        visibility_selectors = [
            'div.permission-card-wrapper div.d-select-content',  # xiaohongshu-mcp 使用的
            '[class*="visibility"]',
            'button:has-text("谁可以看")',
            'button:has-text("公开")',
            'button:has-text("私密")',
        ]

        for sel in visibility_selectors:
            try:
                elements = browser.page.locator(sel)
                if elements.count() > 0:
                    for i in range(elements.count()):
                        el = elements.nth(i)
                        if el.is_visible():
                            text = el.text_content() or ''
                            browser._log(f"找到可见性选项 {sel}: {text[:50]}")
            except Exception:
                continue

        # 点击可见性下拉框
        try:
            dropdown = browser.page.locator('div.permission-card-wrapper div.d-select-content').first
            if dropdown.count() > 0 and dropdown.is_visible():
                browser._log("点击可见性下拉框...")
                dropdown.click()
                browser.human.random_delay(0.5, 1)

                # 选择"仅自己可见"选项
                private_options = [
                    'text=仅自己可见',
                    'text=私密',
                    '[class*="private"]',
                ]
                for opt_sel in private_options:
                    try:
                        opt = browser.page.locator(opt_sel).first
                        if opt.count() > 0 and opt.is_visible():
                            browser._log(f"选择私密选项: {opt_sel}")
                            opt.click()
                            browser.human.random_delay(0.3, 0.5)
                            return True
                    except:
                        continue
        except Exception as e:
            browser._log(f"设置可见性失败: {e}")

        return False

    except Exception as e:
        browser._log(f"设置可见性失败: {e}")
        return False

def publish_note_with_private(browser, title: str, content: str, images: list = None, tags: list = None):
    """发布笔记并设置为仅自己可见"""
    try:
        browser.goto_creator_center()

        # 等待页面稳定
        browser.human.random_delay(2, 4)
        browser.page.wait_for_load_state("domcontentloaded")
        browser.page.wait_for_load_state("networkidle")

        # 切换到图文模式
        browser._switch_to_image_mode()

        # 上传图片
        if images:
            browser._upload_images(images)
            browser.human.random_delay(2, 3)

        # 填写标题
        browser._fill_title(title)

        # 填写正文
        browser._fill_content(content)

        # 添加标签
        if tags:
            browser._add_tags(tags)

        # 设置可见性为仅自己可见
        set_visibility_private(browser)

        # 发布
        success = browser._submit_publish()

        if success:
            browser._log(f"笔记发布成功（仅自己可见）: {title}")
            return True, "发布成功"
        else:
            return False, "发布失败"

    except Exception as e:
        browser._log(f"发布笔记失败: {e}")
        return False, str(e)

def main():
    print("=" * 60)
    print("发布 AI 改写内容 - 仅自己可见")
    print("=" * 60)

    # 读取 AI 生成的内容
    ai_file = "ai_rewritten_20260331_102751.json"
    if not os.path.exists(ai_file):
        import glob
        files = glob.glob("ai_rewritten_*.json")
        if files:
            ai_file = max(files)
        else:
            print(f"错误: 找不到 AI 生成的文件")
            return

    with open(ai_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    results = data.get("results", [])
    print(f"\n已加载 {len(results)} 篇 AI 改写内容")

    # 读取爬取的笔记数据用于匹配图片
    with open("crawl_data/stealth_v2_final.json", "r", encoding="utf-8") as f:
        crawl_data = json.load(f)
    notes = crawl_data.get("notes", [])
    print(f"已加载 {len(notes)} 篇爬取笔记用于匹配图片")

    # 加载配置
    config = load_config()

    # 初始化浏览器
    print("\n初始化浏览器...")
    with XHSBrowser(config) as browser:
        print("使用 Storage State 登录（已包含登录状态）")

        success_count = 0
        fail_count = 0

        for i, item in enumerate(results):
            print(f"\n[{i+1}/{len(results)}] 正在发布...")
            print(f"  标题: {item.get('title', '')[:50]}")
            print(f"  类别: {item.get('category', '')}")

            title = item.get("title", "")
            content = item.get("content", "")
            category = item.get("category", "")

            # 根据类别匹配图片
            images = match_images_for_category(category, notes, count=1)
            if images:
                print(f"  匹配到 {len(images)} 张图片")
            else:
                print(f"  未匹配到图片，跳过发布")
                fail_count += 1
                continue

            # 生成标签
            tags = [category, "AI改写", "爆款文案"]

            success, msg = publish_note_with_private(browser, title, content, images=images, tags=tags)

            if success:
                success_count += 1
                print(f"  ✓ 成功")
            else:
                fail_count += 1
                print(f"  ✗ 失败: {msg}")

            time.sleep(3)

    print("\n" + "=" * 60)
    print(f"发布完成！成功: {success_count}, 失败: {fail_count}")
    print("=" * 60)

if __name__ == "__main__":
    main()