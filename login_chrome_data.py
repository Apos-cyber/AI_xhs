"""在 chrome_data 目录下登录小红书"""
import sys
import time
sys.stdout.reconfigure(encoding='utf-8')

from playwright.sync_api import sync_playwright
import yaml

def main():
    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    ua = config.get("xhs", {}).get("user_agent",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36")

    storage_file = "xhs_storage_state.json"

    # 使用项目目录下的 chrome_data
    import os
    user_data_dir = os.path.join(os.getcwd(), 'chrome_data')
    os.makedirs(user_data_dir, exist_ok=True)

    with sync_playwright() as p:
        context = p.chromium.launch(
            headless=False,
            args=['--disable-blink-features=AutomationControlled', '--no-sandbox']
        ).new_context(
            user_agent=ua,
            viewport={"width": 1280, "height": 720}
        )

        page = context.new_page()

        # 打开小红书
        print("打开小红书...")
        page.goto("https://www.xiaohongshu.com", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2000)

        print(f"URL: {page.url}")

        # 点击登录按钮
        print("\n点击登录按钮...")
        page.locator('button').nth(0).click()
        page.wait_for_timeout(2000)

        # 点击手机号登录tab
        print("点击手机号登录...")
        try:
            page.locator('text=手机号登录').click()
            page.wait_for_timeout(1000)
        except Exception as e:
            print(f"点击失败: {e}")

        # 点击同意协议
        print("点击同意协议...")
        try:
            agree = page.locator('text=我已阅读并同意')
            if agree.count() > 0:
                agree.first.click()
        except:
            pass
        page.wait_for_timeout(500)

        # 输入手机号
        print("输入手机号...")
        page.locator('input[placeholder="输入手机号"]').fill("13265834995")
        page.wait_for_timeout(500)

        # 点击获取验证码
        print("点击获取验证码...")
        page.locator('text=获取验证码').click()
        page.wait_for_timeout(1000)

        # 输入验证码
        print("输入验证码...")
        page.locator('input[placeholder="输入验证码"]').fill("162665")
        page.wait_for_timeout(500)

        # 点击登录
        print("点击登录...")
        page.locator('button').nth(0).click()
        page.wait_for_timeout(3000)

        print(f"\n登录后URL: {page.url}")

        # 检查是否成功
        if "login" not in page.url.lower():
            print("\n✓ 登录成功！")

            # 保存状态
            print("保存登录状态...")
            context.storage_state(path=storage_file)
            print(f"✓ 状态已保存到: {storage_file}")
        else:
            print("\n✗ 仍在登录页")

        page.wait_for_timeout(2000)
        context.close()

if __name__ == "__main__":
    main()