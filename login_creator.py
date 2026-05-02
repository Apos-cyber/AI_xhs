"""登录小红书创作者页面 - 使用与 BrowserManager 相同的 chrome_data 目录"""
import sys
import os
sys.stdout.reconfigure(encoding='utf-8')

from playwright.sync_api import sync_playwright
import yaml
import time

def main():
    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    ua = config.get("xhs", {}).get("user_agent",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36")

    # 使用与 BrowserManager 相同的 chrome_data 目录
    chrome_path = os.path.join(os.getcwd(), 'chrome_data')
    os.makedirs(chrome_path, exist_ok=True)

    print(f"使用浏览器配置目录: {chrome_path}")

    with sync_playwright() as p:
        # 使用持久化上下文 - 直接复用 chrome_data 目录
        context = p.chromium.launch_persistent_context(
            user_data_dir=chrome_path,
            headless=False,
            user_agent=ua,
            viewport={"width": 1280, "height": 720},
            args=['--disable-blink-features=AutomationControlled', '--no-sandbox']
        )

        page = context.pages[0] if context.pages else context.new_page()

        print("打开创作者页面...")
        page.goto("https://creator.xiaohongshu.com/login", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2000)

        print(f"URL: {page.url}")

        print("\n检测登录方式...")
        page_text = page.inner_text('body')

        # 检测二维码登录
        if '二维码' in page_text or '扫码' in page_text or 'qrcode' in page_text.lower():
            print("\n✓ 检测到二维码登录方式，请使用小红书APP扫码")

        print("\n等待用户扫码登录...")
        print("请在浏览器中完成验证（扫码或短信验证）")
        print("完成后告诉我")

        # 等待用户确认 - 最多等待5分钟
        max_wait = 300
        start = time.time()
        while time.time() - start < max_wait:
            if "login" not in page.url.lower() and "creator" in page.url.lower():
                print(f"\n✓ 检测到登录成功! URL: {page.url}")
                break
            page.wait_for_timeout(1)
        else:
            print("\n✗ 等待超时")

        # 状态已保存在 chrome_data 目录，不需要额外保存
        print("\n✓ 登录状态已保存在浏览器配置目录")
        print(f"  目录: {chrome_path}")

        context.close()

if __name__ == "__main__":
    main()
