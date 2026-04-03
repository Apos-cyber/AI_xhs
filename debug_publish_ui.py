"""调试发布页面UI"""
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

        print("打开创作中心发布页...")
        page.goto("https://creator.xiaohongshu.com/publish/publish", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3000)

        print(f"URL: {page.url}")

        # 点击上传图文选项卡
        print("\n点击上传图文...")
        tabs = page.locator('.creator-tab')
        print(f"找到 {tabs.count()} 个选项卡")
        for i in range(tabs.count()):
            txt = tabs.nth(i).text_content() or ''
            print(f"  选项卡 {i}: '{txt.strip()}'")

        tabs.nth(2).click()
        page.wait_for_timeout(3000)

        # 打印所有 input 元素
        print("\n=== 所有 input 元素 ===")
        inputs = page.locator('input')
        for i in range(inputs.count()):
            el = inputs.nth(i)
            try:
                tp = el.get_attribute('type') or ''
                ph = el.get_attribute('placeholder') or ''
                cls = el.get_attribute('class') or ''
                print(f"input[{i}]: type={tp}, placeholder='{ph}', class={cls[:50]}")
            except:
                pass

        # 打印页面文本
        print("\n=== 页面关键文本 ===")
        body = page.inner_text('body')
        print(body[:1000])

        print("\n按回车退出...")
        input()
        context.close()

if __name__ == "__main__":
    main()