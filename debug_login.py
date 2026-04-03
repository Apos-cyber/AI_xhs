"""调试登录页面"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

from playwright.sync_api import sync_playwright
import yaml

def main():
    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    ua = config.get("xhs", {}).get("user_agent",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36")

    with sync_playwright() as p:
        context = p.chromium.launch(
            headless=False,
            args=['--disable-blink-features=AutomationControlled', '--no-sandbox']
        ).new_context(
            user_agent=ua,
            viewport={"width": 1280, "height": 720}
        )

        page = context.new_page()

        print("打开小红书...")
        page.goto("https://www.xiaohongshu.com", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2000)

        print(f"URL: {page.url}")

        # 点击登录
        print("\n点击登录...")
        try:
            page.click('text=登录', timeout=5000)
        except:
            try:
                page.click('text=注册/登录', timeout=5000)
            except:
                print("尝试其他方式...")
        page.wait_for_timeout(3000)

        print(f"点击后URL: {page.url}")

        # 打印所有按钮
        print("\n=== 所有按钮 ===")
        btns = page.locator('button')
        for i in range(btns.count()):
            try:
                txt = btns.nth(i).text_content() or ''
                cls = btns.nth(i).get_attribute('class') or ''
                print(f"button[{i}]: text='{txt.strip()[:30]}' class={cls[:50]}")
            except:
                pass

        # 打印所有输入框
        print("\n=== 所有输入框 ===")
        inputs = page.locator('input')
        for i in range(inputs.count()):
            try:
                ph = inputs.nth(i).get_attribute('placeholder') or ''
                tp = inputs.nth(i).get_attribute('type') or ''
                cls = inputs.nth(i).get_attribute('class') or ''
                print(f"input[{i}]: type={tp}, placeholder='{ph[:30]}', class={cls[:40]}")
            except:
                pass

        # 打印页面文本
        print("\n=== 页面关键文本 ===")
        page.wait_for_timeout(1000)
        body_text = page.inner_text('body')
        print(body_text[:500])

        print("\n按回车退出...")
        input()
        context.close()

if __name__ == "__main__":
    main()