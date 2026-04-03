"""检查创作中心草稿箱"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

from playwright.sync_api import sync_playwright
import yaml

def main():
    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    with sync_playwright() as p:
        context = p.chromium.launch(
            headless=False,
            args=['--disable-blink-features=AutomationControlled', '--no-sandbox']
        ).new_context(
            viewport={"width": 1280, "height": 720}
        )

        page = context.new_page()

        print("打开草稿箱...")
        page.goto("https://creator.xiaohongshu.com/draft", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3000)

        print(f"URL: {page.url}")

        # 获取草稿列表
        drafts = page.locator('.draft-item, .note-item, [class*="draft"]')
        print(f"找到 {drafts.count()} 个草稿")

        for i in range(min(drafts.count(), 10)):
            d = drafts.nth(i)
            try:
                title = d.text_content()
                print(f"草稿 {i+1}: {title[:100] if title else '无标题'}")
            except:
                pass

        page.wait_for_timeout(2000)
        context.close()

if __name__ == "__main__":
    main()