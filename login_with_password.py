"""使用手机号密码登录小红书 - 自动检测版"""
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

        print(f"当前URL: {page.url}")

        print("\n请在浏览器中登录（手机号: 13265834995）")
        print("等待登录成功（检测页面变化）...")

        # 等待URL变化或检测到登录成功
        max_wait = 120  # 最多等2分钟
        start_time = time.time()

        while time.time() - start_time < max_wait:
            current_url = page.url
            # 如果URL不再是登录页，认为登录成功
            if "login" not in current_url.lower():
                print(f"\n✓ 检测到登录成功! URL: {current_url}")
                break
            page.wait_for_timeout(1000)
            print(".", end="", flush=True)
        else:
            print("\n✗ 等待超时，请在浏览器中完成登录")

        print("\n保存登录状态...")
        context.storage_state(path=storage_file)
        print(f"✓ 状态已保存到: {storage_file}")

        print("\n按回车键关闭浏览器...")
        try:
            input()
        except:
            pass

        context.close()

if __name__ == "__main__":
    main()