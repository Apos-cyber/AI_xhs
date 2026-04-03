"""登录小红书创作者页面 - 等待用户完成验证"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

from playwright.sync_api import sync_playwright
import yaml
import time

def main():
    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    ua = config.get("xhs", {}).get("user_agent",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36")

    storage_file = "xhs_storage_state.json"

    with sync_playwright() as p:
        context = p.chromium.launch(
            headless=False,
            args=['--disable-blink-features=AutomationControlled', '--no-sandbox']
        ).new_context(
            user_agent=ua,
            viewport={"width": 1280, "height": 720}
        )

        page = context.new_page()

        print("打开创作者页面...")
        page.goto("https://creator.xiaohongshu.com/login", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2000)

        print(f"URL: {page.url}")

        # 选择国家码 (+86)
        print("\n选择国家码...")
        page.locator('input[placeholder="请选择选项"]').click()
        page.wait_for_timeout(500)
        page.locator('text=+86').click()
        page.wait_for_timeout(500)

        # 输入手机号
        print("输入手机号...")
        page.locator('input[placeholder="手机号"]').fill("13265834995")
        page.wait_for_timeout(500)

        # 点击发送验证码
        print("点击发送验证码...")
        page.locator('text=发送验证码').click()
        page.wait_for_timeout(2000)

        # 检查是否出现了二维码验证
        page_text = page.inner_text('body')
        if '二维码' in page_text or '扫码' in page_text:
            print("\n检测到需要扫码验证，请使用小红书APP扫码")

        print("\n等待用户完成验证...")
        print("请在浏览器中完成验证（扫码或短信验证）")
        print("完成后告诉我")

        # 等待用户确认
        # 最多等待5分钟
        max_wait = 300
        start = time.time()
        while time.time() - start < max_wait:
            if "login" not in page.url.lower():
                print(f"\n✓ 检测到登录成功! URL: {page.url}")
                break
            page.wait_for_timeout(1)
        else:
            print("\n✗ 等待超时")

        # 保存状态
        print("\n保存登录状态...")
        context.storage_state(path=storage_file)
        print(f"✓ 状态已保存到: {storage_file}")

        context.close()

if __name__ == "__main__":
    main()