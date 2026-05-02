"""小红书登录并保存状态 - 先运行此脚本完成登录"""
import os
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

from playwright.sync_api import sync_playwright
import yaml

print("=" * 60)
print("小红书登录 - 保存 Storage State")
print("=" * 60)


def log(msg):
    from datetime import datetime
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")


def main():
    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    ua = config.get("xhs", {}).get("user_agent",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36")

    storage_file = Path("xhs_storage_state.json")

    log(f"状态文件: {storage_file.absolute()}")

    with sync_playwright() as p:
        # 使用 chrome_data 目录（与 xhs_browser.py 保持一致）
        import platform
        if platform.system() == 'Windows':
            chrome_data_dir = os.path.join(os.getcwd(), 'chrome_data')
        else:
            chrome_data_dir = os.path.join(os.path.expanduser('~'), '.config', 'xhs_chrome')
        os.makedirs(chrome_data_dir, exist_ok=True)

        context = p.chromium.launch_persistent_context(
            user_data_dir=chrome_data_dir,
            headless=False,
            user_agent=ua,
            viewport={"width": 1280, "height": 720},
            args=['--disable-blink-features=AutomationControlled', '--no-sandbox']
        )

        page = context.pages[0] if context.pages else context.new_page()

        log("打开小红书登录页面...")
        page.goto("https://www.xiaohongshu.com", wait_until="domcontentloaded")
        time.sleep(2)

        log("请在浏览器中扫码或账号密码登录...")
        log("登录成功后，浏览器会自动关闭，状态保存完成")

        # 等待用户登录 - 检测到登录成功后等待几秒保存状态
        login_success = False
        for _ in range(120):  # 最多等2分钟
            try:
                page_text = page.inner_text("body")[:300]
                # 登录成功后通常会跳转到首页，显示用户信息
                if "手机号" not in page_text and "登录" not in page_text[:50]:
                    # 检查是否有用户头像或昵称出现
                    if page.query_selector('.user-name, [class*="nickname"], [class*="avatar"]'):
                        login_success = True
                        log("检测到登录成功!")
                        break
            except:
                pass
            time.sleep(1)

        if login_success:
            time.sleep(3)  # 等待页面完全加载
            log("保存登录状态...")
            context.storage_state(path=str(storage_file))
            log(f"状态已保存到: {storage_file.absolute()}")
        else:
            log("登录超时，请重试")

        context.close()


if __name__ == "__main__":
    main()
