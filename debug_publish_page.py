"""调试发布页面结构"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, '.')

from xhs_browser import XHSBrowser
import yaml

def main():
    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    print("启动浏览器...")
    with XHSBrowser(config) as browser:
        creator_cookie = config.get("xhs", {}).get("creator_cookie", "")
        web_cookie = config.get("xhs", {}).get("web_cookie", "")
        cookie = web_cookie or creator_cookie
        browser.login_with_cookie(cookie)

        print("\n跳转到发布页面...")
        browser.page.goto("https://creator.xiaohongshu.com/publish/publish", wait_until="domcontentloaded", timeout=30000)
        browser.page.wait_for_load_state("networkidle")
        browser.human.random_delay(3, 5)

        print(f"\n当前URL: {browser.page.url}")
        print("\n=== 页面结构分析 ===\n")

        # 获取页面标题
        print(f"页面标题: {browser.page.title()}")

        # 查找所有 input 元素
        print("\n--- 所有 input 元素 ---")
        inputs = browser.page.locator('input')
        for i in range(inputs.count()):
            el = inputs.nth(i)
            try:
                attrs = {
                    'type': el.get_attribute('type'),
                    'placeholder': el.get_attribute('placeholder'),
                    'class': el.get_attribute('class'),
                    'name': el.get_attribute('name'),
                    'id': el.get_attribute('id'),
                }
                print(f"Input {i}: {attrs}")
            except Exception as e:
                print(f"Input {i}: Error - {e}")

        # 查找所有 textarea 元素
        print("\n--- 所有 textarea 元素 ---")
        textareas = browser.page.locator('textarea')
        for i in range(textareas.count()):
            el = textareas.nth(i)
            try:
                attrs = {
                    'placeholder': el.get_attribute('placeholder'),
                    'class': el.get_attribute('class'),
                    'id': el.get_attribute('id'),
                }
                print(f"Textarea {i}: {attrs}")
            except Exception as e:
                print(f"Textarea {i}: Error - {e}")

        # 查找所有 button 元素
        print("\n--- 所有 button 元素 ---")
        buttons = browser.page.locator('button')
        for i in range(buttons.count()):
            el = buttons.nth(i)
            try:
                text = el.text_content()
                attrs = {
                    'class': el.get_attribute('class'),
                    'id': el.get_attribute('id'),
                }
                print(f"Button {i}: text='{text[:30] if text else ''}', attrs={attrs}")
            except Exception as e:
                print(f"Button {i}: Error - {e}")

        # 查找包含"标题"文字的元素
        print("\n--- 查找包含'标题'的元素 ---")
        try:
            title_elements = browser.page.locator('*:has-text("标题")')
            for i in range(min(title_elements.count(), 20)):
                el = title_elements.nth(i)
                try:
                    tag = el.evaluate('el => el.tagName')
                    text = el.text_content()[:50] if el.text_content() else ''
                    print(f"元素 {i}: <{tag}> {text}")
                except:
                    pass
        except Exception as e:
            print(f"查找失败: {e}")

        # 查找包含"发布"文字的元素
        print("\n--- 查找包含'发布'的元素 ---")
        try:
            pub_elements = browser.page.locator('*:has-text("发布")')
            for i in range(min(pub_elements.count(), 20)):
                el = pub_elements.nth(i)
                try:
                    tag = el.evaluate('el => el.tagName')
                    text = el.text_content()[:50] if el.text_content() else ''
                    print(f"元素 {i}: <{tag}> {text}")
                except:
                    pass
        except Exception as e:
            print(f"查找失败: {e}")

        print("\n按回车键退出...")
        input()

if __name__ == "__main__":
    main()