"""完成创作者页面登录"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

from playwright.sync_api import sync_playwright
import yaml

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

        # 选择国家码
        print("选择国家码...")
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

        # 输入验证码
        print("输入验证码: 599019")
        page.locator('input[placeholder="验证码"]').fill("599019")
        page.wait_for_timeout(500)

        # 点击登录
        print("点击登录...")
        page.locator('button:has-text("登 录")').click()
        page.wait_for_timeout(3000)

        print(f"登录后URL: {page.url}")

        if "login" not in page.url.lower():
            print("\n✓ 登录成功！保存状态...")
            context.storage_state(path=storage_file)
            print(f"✓ 状态已保存到: {storage_file}")
        else:
            print("\n✗ 仍在登录页，验证码可能已过期")

        page.wait_for_timeout(2000)
        context.close()

if __name__ == "__main__":
    main()