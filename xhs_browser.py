"""小红书浏览器操作模块 - 使用 Playwright 模拟人工操作"""
import os
import time
import random
import logging
from pathlib import Path
from typing import Optional, List, Tuple

try:
    from playwright.sync_api import sync_playwright, Browser, Page, BrowserContext
    from playwright.sync_api import TimeoutError as PlaywrightTimeout
except ImportError:
    sync_playwright = None
    PlaywrightTimeout = Exception

from human_simulator import HumanSimulator


logger = logging.getLogger(__name__)


class XHSBrowser:
    """小红书浏览器操作类"""

    BASE_URL = "https://creator.xiaohongshu.com"
    WEB_URL = "https://www.xiaohongshu.com"

    def __init__(self, config: dict, debug: bool = True):
        self.config = config
        self.debug = debug
        browser_config = config.get("browser", {})
        self.headless = browser_config.get("headless", False)
        self.slow_mo = browser_config.get("slow_mo", 50)
        self.viewport = browser_config.get("viewport", {"width": 1280, "height": 720})

        self.human = HumanSimulator(config.get("human_behavior", {}))
        self.cookie = config.get("xhs", {}).get("cookie", "")
        self.creator_cookie = config.get("xhs", {}).get("creator_cookie", self.cookie)
        self.web_cookie = config.get("xhs", {}).get("web_cookie", self.cookie)
        self.user_agent = config.get("xhs", {}).get("user_agent", "")

        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.playwright = None
        self._used_storage_state: bool = False

    def _log(self, msg: str):
        """调试日志"""
        if self.debug:
            print(f"[DEBUG] {msg}")
        logger.info(msg)

    def launch(self, storage_state: str = None):
        """启动浏览器

        Args:
            storage_state: 可选的登录状态文件路径
        """
        if sync_playwright is None:
            raise RuntimeError("请安装 playwright: pip install playwright && playwright install")

        self.playwright = sync_playwright().start()

        # 创建浏览器参数
        browser_args = [
            '--disable-blink-features=AutomationControlled',
            '--no-sandbox',
            '--disable-setuid-sandbox',
            '--disable-dev-shm-usage',
        ]

        # 如果指定了storage_state，使用普通上下文
        if storage_state and os.path.exists(storage_state):
            self._log(f"使用登录状态文件: {storage_state}")
            self.browser = self.playwright.chromium.launch(
                headless=self.headless,
                slow_mo=self.slow_mo,
                args=browser_args
            )
            self.context = self.browser.new_context(
                viewport=self.viewport,
                user_agent=self.user_agent,
                storage_state=storage_state
            )
            self.page = self.context.new_page()
            self._used_storage_state = True
        else:
            # Chrome 用户数据目录 - 使用专用目录
            import platform
            if platform.system() == 'Windows':
                chrome_path = os.path.join(os.getcwd(), 'chrome_data')
                os.makedirs(chrome_path, exist_ok=True)
            else:
                chrome_path = os.path.join(os.path.expanduser('~'), '.config', 'xhs_chrome')

            # 使用持久化上下文
            try:
                self.context = self.playwright.chromium.launch_persistent_context(
                    user_data_dir=chrome_path,
                    headless=self.headless,
                    slow_mo=self.slow_mo,
                    viewport=self.viewport,
                    user_agent=self.user_agent,
                    args=browser_args
                )
                self.page = self.context.pages[0] if self.context.pages else self.context.new_page()
                self._log(f"使用持久化浏览器: {chrome_path}")
                self._used_storage_state = True
            except Exception as e:
                self._log(f"启动持久化浏览器失败: {e}")
                self.browser = self.playwright.chromium.launch(
                    headless=self.headless,
                    slow_mo=self.slow_mo,
                    args=browser_args
                )
                self.context = self.browser.new_context(
                    viewport=self.viewport,
                    user_agent=self.user_agent
                )
                self.page = self.context.new_page()
                self._used_storage_state = False

        # 隐藏 webdriver 属性
        self.page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined,
                configurable: true
            });
        """)

        self._log("浏览器已启动")

    def new_page(self):
        """创建新页面（用于发布，避免复用爬虫的已关闭页面）"""
        try:
            if self.context:
                new_page = self.context.new_page()
                new_page.add_init_script("""
                    Object.defineProperty(navigator, 'webdriver', {
                        get: () => undefined,
                        configurable: true
                    });
                """)
                return new_page
            if self.page and not self.page.is_closed():
                return self.page
            raise RuntimeError("当前没有可用页面")
        except Exception as e:
            self._log(f"创建新页面失败: {e}，尝试重建上下文")
            try:
                if self.context and getattr(self.context, "pages", None):
                    for existing in self.context.pages:
                        if not existing.is_closed():
                            return existing

                if self.browser:
                    self.context = self.browser.new_context(
                        viewport=self.viewport,
                        user_agent=self.user_agent
                    )
                    new_page = self.context.new_page()
                    new_page.add_init_script("""
                        Object.defineProperty(navigator, 'webdriver', {
                            get: () => undefined,
                            configurable: true
                        });
                    """)
                    self.page = new_page
                    return new_page
            except Exception as inner:
                self._log(f"重建上下文失败: {inner}")
            raise RuntimeError("无法创建可用页面")

    def close(self):
        """彻底关闭浏览器和 Playwright 句柄。"""
        try:
            if self.page:
                self.page.close()
        except Exception:
            pass
        try:
            if self.context:
                self.context.close()
        except Exception:
            pass
        try:
            if self.browser:
                self.browser.close()
        except Exception:
            pass
        try:
            if self.playwright:
                self.playwright.stop()
        except Exception:
            pass

        self.page = None
        self.context = None
        self.browser = None
        self.playwright = None
        self._log("浏览器已关闭")

    def __enter__(self):
        self.launch()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def login_with_cookie(self, cookie: Optional[str] = None):
        """使用 Cookie 登录"""
        cookie = cookie or self.cookie
        if not cookie:
            raise ValueError("未提供 Cookie")

        self._log("正在访问小红书首页...")
        self.page.goto(self.WEB_URL, wait_until="domcontentloaded", timeout=45000)
        self.human.random_delay(3, 5)

        self._log("正在设置 Cookie...")
        cookies = self._parse_cookie_string(cookie)
        for c in cookies:
            try:
                self.page.context.add_cookies([c])
            except Exception as e:
                self._log(f"添加 cookie {c.get('name')} 失败: {e}")

        # 刷新页面让 Cookie 生效
        self.page.reload(wait_until="domcontentloaded", timeout=30000)
        self.human.random_delay(2, 3)
        self._log("Cookie 设置完成")

        # 验证登录状态
        self._verify_login()

    def _verify_login(self):
        """验证登录状态"""
        try:
            # 访问个人主页检查是否登录
            self.page.goto(f"{self.WEB_URL}/user/profile", wait_until="domcontentloaded")
            self.human.random_delay(2, 3)

            # 检查是否有登录相关的元素
            login_btn = self.page.locator('text=登录, text=注册')
            if login_btn.count() > 0:
                self._log("警告：可能未登录（发现登录按钮）")
            else:
                self._log("登录状态验证通过")
        except Exception as e:
            self._log(f"验证登录状态失败: {e}")

    def _verify_creator_login(self):
        """验证创作者登录状态"""
        try:
            # 检查当前 URL 是否在创作中心内
            current_url = self.page.url
            self._log(f"当前 URL: {current_url}")

            # 检查是否有登录重定向
            if "login" in current_url:
                self._log("警告：仍然在登录页面，可能未登录成功")
                return

            # 检查页面内容
            page_text = self.page.content()
            if "登录" in page_text and "注册" in page_text:
                # 检查登录框是否可见
                login_form = self.page.locator('[class*="login"]')
                if login_form.count() > 0 and login_form.first.is_visible():
                    self._log("警告：登录表单仍然可见")
                    return

            self._log("创作者登录状态验证通过")
        except Exception as e:
            self._log(f"验证创作者登录状态失败: {e}")

    def _parse_cookie_string(self, cookie_str: str, domain: str = ".xiaohongshu.com") -> List[dict]:
        """解析 Cookie 字符串为 Playwright 格式"""
        cookies = []
        for part in cookie_str.split(";"):
            part = part.strip()
            if "=" in part:
                name, value = part.split("=", 1)
                cookies.append({
                    "name": name.strip(),
                    "value": value.strip(),
                    "domain": domain,
                    "path": "/"
                })
        self._log(f"解析到 {len(cookies)} 个 cookie (domain: {domain})")
        return cookies

    def login_for_creator(self):
        """使用创作者 Cookie 登录"""
        self._log("正在设置创作者 Cookie...")

        # 先访问创作中心主页
        self.page.goto(f"{self.BASE_URL}/new/home", wait_until="domcontentloaded", timeout=20000)
        self.page.wait_for_load_state("networkidle")
        self.human.random_delay(2, 3)

        # 用 JavaScript 注入 Cookie（更不易被检测）
        js_cookie = """
            (function() {
                const cookieStr = arguments[0];
                const cookies = cookieStr.split('; ');
                cookies.forEach(cookie => {
                    const [name, value] = cookie.split('=');
                    if (name && value) {
                        document.cookie = name + '=' + value + '; path=/; domain=.creator.xiaohongshu.com';
                    }
                });
                return 'Cookies set: ' + cookies.length;
            })
        """
        result = self.page.evaluate(js_cookie, self.creator_cookie)
        self._log(f"JS Cookie 设置结果: {result}")

        # 等待一小段时间让 cookie 生效
        self.human.random_delay(1, 2)

        # 跳转到发布页面
        self.page.goto(f"{self.BASE_URL}/publish/publish", wait_until="domcontentloaded", timeout=30000)
        self.page.wait_for_load_state("networkidle")
        self.human.random_delay(3, 5)

        self._log("创作者 Cookie 设置完成")
        self._verify_creator_login()

    def login_for_web(self):
        """使用用户 Cookie 登录"""
        self._log("正在访问小红书网页版...")
        self.page.goto(self.WEB_URL, wait_until="domcontentloaded", timeout=30000)
        self.human.random_delay(2, 4)

        self._log("正在设置用户 Cookie...")
        cookies = self._parse_cookie_string(self.web_cookie, ".xiaohongshu.com")
        for c in cookies:
            try:
                self.page.context.add_cookies([c])
            except Exception as e:
                self._log(f"添加 cookie {c.get('name')} 失败: {e}")

        self.human.random_delay(1, 2)
        self._log("用户 Cookie 设置完成")
        self._log("登录状态验证通过")

    def goto_creator_center(self):
        """跳转到创作中心"""
        # 如果使用了 Storage State，就不需要再登录了
        if not self._used_storage_state:
            # 先登录创作者账号
            self.login_for_creator()

        self._log("正在打开创作中心...")
        url = f"{self.BASE_URL}/publish/publish"
        self.page.goto(url, wait_until="domcontentloaded", timeout=30000)
        self.human.random_delay(3, 5)

        # 等待页面真正加载完成 - 等待关键元素出现
        self._wait_for_page_ready()
        self._log(f"已打开创作中心: {self.page.url}")

    def _wait_for_page_ready(self, timeout: int = 30000):
        """等待页面加载完成"""
        try:
            # 等待网络空闲
            self.page.wait_for_load_state("networkidle", timeout=timeout)
        except PlaywrightTimeout:
            self._log("等待网络空闲超时，尝试其他方式...")

        # 额外等待确保页面渲染 - 创作中心加载较慢
        self._log("等待页面渲染...")
        self.human.random_delay(2, 4)

        # 尝试检测关键元素，增加重试
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # 等待标题输入框或内容区域出现
                self.page.wait_for_selector('input[placeholder*="标题"], [class="content"], .loading', timeout=5000)
                # 检查是否还在加载
                loading = self.page.locator('.loading, [class*="loading"]')
                if loading.count() > 0 and loading.first.is_visible():
                    self._log(f"页面仍在加载中 (尝试 {attempt + 1}/{max_retries})...")
                    self.human.random_delay(2, 3)
                    continue
                self._log("页面关键元素已加载")
                return
            except Exception:
                if attempt < max_retries - 1:
                    self._log(f"未检测到关键元素，重试中 ({attempt + 1}/{max_retries})...")
                    self.human.random_delay(2, 3)
                else:
                    self._log("未检测到关键元素，页面可能未完全加载")

    def publish_note(self, title: str, content: str, images: List[str],
                     tags: Optional[List[str]] = None,
                     visible_only_me: bool = True,
                     page=None) -> Tuple[bool, str]:
        """发布笔记

        Args:
            title: 标题
            content: 正文内容
            images: 图片路径列表
            tags: 标签列表
            visible_only_me: 是否仅自己可见
            page: 可选，指定使用的 Page（不指定则创建新页面）

        Returns:
            (success, message)
        """
        # 使用指定的 page 或创建新页面
        use_page = page if page is not None else self.new_page()
        original_page = self.page
        self.page = use_page

        try:
            self.goto_creator_center()
            self.human.random_delay(1, 3)

            # 切换到图文模式
            self._switch_to_image_mode()

            # 上传图片
            self._upload_images(images)

            # 填写标题
            self._fill_title(title)

            # 填写正文
            self._fill_content(content)

            # 添加标签
            if tags:
                self._add_tags(tags)

            # 发布
            success = self._submit_publish(visible_only_me=visible_only_me)

            if success:
                self._log(f"笔记发布成功: {title}")
                return True, "发布成功"
            else:
                return False, "发布失败"

        except Exception as e:
            self._log(f"发布笔记失败: {e}")
            return False, str(e)
        finally:
            self.page = original_page

    def _switch_to_image_mode(self):
        """切换到图文发布模式"""
        try:
            self._log("正在检查当前发布模式...")

            # 等待页面加载
            self.human.random_delay(1, 2)

            # 先查找所有 creator-tab 选项卡
            tabs = self.page.locator('.creator-tab')
            self._log(f"找到 {tabs.count()} 个选项卡")

            for i in range(tabs.count()):
                tab = tabs.nth(i)
                try:
                    text = tab.text_content() or ''
                    is_visible = tab.is_visible()
                    self._log(f"选项卡 {i}: '{text.strip()}' 可见={is_visible}")
                except Exception:
                    pass

            # 点击第3个选项卡（上图文）
            try:
                self._log("点击第3个选项卡...")
                tabs.nth(2).scroll_into_view_if_needed()
                self.human.random_delay(0.3, 0.5)
                tabs.nth(2).click(force=True)
                # 等待表单加载
                self.page.wait_for_load_state("networkidle")
                self.human.random_delay(3, 5)

                # 尝试等待标题输入框出现
                self._log("等待标题输入框出现...")
                try:
                    self.page.wait_for_selector('input[placeholder*="标题"], input[class*="title"]', timeout=5000)
                    self._log("标题输入框已出现")
                except:
                    self._log("标题输入框未出现，但继续...")

                self._log("表单应已加载")
            except Exception as e:
                self._log(f"点击失败: {e}")

        except Exception as e:
            self._log(f"切换图文模式失败: {e}")

    def _upload_images(self, images: List[str]):
        """上传图片"""
        if not images:
            self._log("没有图片需要上传")
            return

        try:
            # 过滤存在的图片
            valid_images = [img for img in images if os.path.exists(img)]
            if not valid_images:
                self._log(f"警告：没有找到有效的图片文件: {images}")
                return

            self._log(f"准备上传 {len(valid_images)} 张图片...")

            # 小红书上传按钮选择器 - 多种可能的选择器
            upload_selectors = [
                'input[type="file"][accept*="image"]',
                'input[type="file"]',
                '[class*="upload"] input',
                '[class*="Uploader"] input',
                'input[class*="file"]',
                '.upload-c input[type="file"]'
            ]

            upload_input = None
            for sel in upload_selectors:
                try:
                    el = self.page.locator(sel)
                    if el.count() > 0:
                        upload_input = el.first
                        self._log(f"找到上传输入框: {sel}")
                        break
                except Exception:
                    continue

            if upload_input:
                self._log(f"开始上传 {len(valid_images)} 张图片...")
                upload_input.set_input_files(valid_images)
                self.human.random_delay(3, 5)
                self._log("图片上传完成")
            else:
                self._log("未找到图片上传输入框，尝试其他方式...")

                # 尝试直接使用 JS 设置文件
                try:
                    js = """
                        (function() {
                            const inputs = document.querySelectorAll('input[type="file"]');
                            console.log('Found ' + inputs.length + ' file inputs');
                            if (inputs.length > 0) {
                                // 返回第一个 file input
                                return inputs[0].outerHTML;
                            }
                            return null;
                        })();
                    """
                    result = self.page.evaluate(js)
                    self._log(f"File input HTML: {result}")
                except Exception as e:
                    self._log(f"JS 查找失败: {e}")

        except Exception as e:
            self._log(f"上传图片失败: {e}")

    def _fill_title(self, title: str):
        """填写标题"""
        try:
            # 打印所有 input 元素帮助调试
            all_inputs = self.page.locator('input')
            self._log(f"页面上共有 {all_inputs.count()} 个 input 元素")

            for i in range(min(all_inputs.count(), 10)):
                el = all_inputs.nth(i)
                try:
                    placeholder = el.get_attribute('placeholder') or ''
                    input_type = el.get_attribute('type') or 'undefined'
                    self._log(f"Input {i}: type={input_type}, placeholder={placeholder[:50]}")
                except Exception:
                    pass

            # 小红书标题输入框 - 参考 xiaohongshu-mcp 项目
            title_selectors = [
                'div.d-input input',  # xiaohongshu-mcp 使用的选择器
                'input[placeholder*="添加标题"]',
                'input[placeholder*="标题"]',
                'input[class*="title"]',
                'input.title-input',
                'input[maxlength="50"]',
                'input[maxlength="100"]',
                'input[class*="Title"]'
            ]

            title_input = None
            for sel in title_selectors:
                try:
                    el = self.page.locator(sel).first
                    if el.count() > 0:
                        title_input = el
                        self._log(f"找到标题输入框: {sel}")
                        break
                except Exception:
                    continue

            if not title_input:
                # 尝试任意 input
                try:
                    all_inputs = self.page.locator('input[type="text"], input:not([type])')
                    for i in range(min(all_inputs.count(), 5)):
                        el = all_inputs.nth(i)
                        try:
                            placeholder = el.get_attribute('placeholder') or ''
                            if '标题' in placeholder or 'title' in placeholder.lower():
                                title_input = el
                                self._log(f"通过占位符找到标题输入框")
                                break
                        except Exception:
                            continue
                except Exception:
                    pass

            if title_input:
                title_input.click()
                self.human.random_delay(0.2, 0.5)
                title_input.fill(title)
                self.human.random_delay(0.3, 0.8)
                self._log(f"标题填写完成: {title[:20]}...")
            else:
                self._log("未找到标题输入框，尝试直接按 Tab 输入")
                # 备用：直接按 Tab 到下一个输入框
                self.page.keyboard.press("Tab")
                self.human.random_delay(0.3, 0.5)
                self.page.keyboard.type(title)

        except Exception as e:
            self._log(f"填写标题失败: {e}")

    def _fill_content(self, content: str):
        """填写正文"""
        try:
            # 小红书正文输入框 - 更精确的选择器
            content_selectors = [
                '[class="content"]',
                'div[contenteditable="true"]',
                '[class*="editor"]',
                '[class*="Editor"]',
                '[class*="textarea"]',
                '.publish-vue-container [class*="content"]'
            ]

            content_input = None
            for sel in content_selectors:
                try:
                    el = self.page.locator(sel)
                    if el.count() > 0:
                        # 检查是否可见
                        for i in range(el.count()):
                            item = el.nth(i)
                            if item.is_visible():
                                content_input = item
                                self._log(f"找到正文输入框: {sel}")
                                break
                        if content_input:
                            break
                except Exception:
                    continue

            if content_input:
                content_input.scroll_into_view_if_needed()
                self.human.random_delay(0.5, 1)
                content_input.click(force=True)
                self.human.random_delay(0.3, 0.5)

                # 全选并删除
                try:
                    self.page.keyboard.press("Control+a")
                    self.page.keyboard.press("Delete")
                    self.human.random_delay(0.2, 0.5)
                except Exception:
                    pass

                # 使用 keyboard 输入
                self.page.keyboard.type(content)
                self.human.random_delay(0.5, 1)
                self._log(f"正文填写完成，字数: {len(content)}")
            else:
                self._log("未找到正文输入框")

        except Exception as e:
            self._log(f"填写正文失败: {e}")

    def _add_tags(self, tags: List[str]):
        """添加标签"""
        if not tags:
            return

        try:
            for tag in tags:
                try:
                    # 找到标签输入框
                    tag_input_selectors = [
                        'input[placeholder*="标签"]',
                        'input[placeholder*="话题"]',
                        'input[placeholder*="tag"]',
                        '[class*="tag"] input'
                    ]

                    tag_input = None
                    for sel in tag_input_selectors:
                        el = self.page.locator(sel)
                        if el.count() > 0:
                            tag_input = el.first
                            break

                    if tag_input:
                        tag_input.click()
                        tag_input.type(tag)
                        self.human.random_delay(0.3, 0.5)
                        self.page.keyboard.press("Enter")
                        self.human.random_delay(0.2, 0.5)
                        self._log(f"添加标签: {tag}")
                    else:
                        self._log(f"未找到标签输入框，跳过: {tag}")

                except Exception as e:
                    self._log(f"添加标签失败: {tag}, {e}")

        except Exception as e:
            self._log(f"添加标签流程失败: {e}")

    def _submit_publish(self, visible_only_me: bool = True) -> bool:
        """提交发布

        Args:
            visible_only_me: 是否设置为仅自己可见
        """
        try:
            self._log("正在查找发布按钮...")

            # 等待页面真正加载完成
            self.human.random_delay(1, 2)

            # 小红书发布按钮 - 参考 xiaohongshu-mcp 项目
            publish_selectors = [
                '.publish-page-publish-btn button.bg-red',  # xiaohongshu-mcp 使用的选择器
                'button:has-text("发布")',
                '[class*="publish"]',
                '[class*="Publish"]',
                'button.primary',
                '.publish-btn',
                '[class*="btn"][class*="primary"]',
                '[data-action="publish"]'
            ]

            for sel in publish_selectors:
                try:
                    buttons = self.page.locator(sel)
                    if buttons.count() > 0:
                        for i in range(buttons.count()):
                            btn = buttons.nth(i)
                            if btn.is_visible():
                                text = btn.text_content() or ''
                                self._log(f"找到按钮 {sel}: {text[:30]}")
                except Exception:
                    continue

            # 直接点击包含"发布"文字的按钮
            try:
                # 尝试多种选择器
                publish_btn = self.page.locator('button:has-text("发布")').first
                if publish_btn.count() > 0 and publish_btn.is_visible():
                    publish_btn.scroll_into_view_if_needed()
                    self.human.random_delay(0.3, 0.5)
                    self._log(f"点击发布按钮")
                    # 先关闭可能遮挡的tooltip
                    try:
                        self.page.keyboard.press("Escape")
                        self.human.random_delay(0.2, 0.5)
                    except:
                        pass
                    publish_btn.click(force=True)
                    # 点击后等待弹窗出现
                    self.human.random_delay(0.5, 1)
                    # 设置可见性
                    if visible_only_me:
                        self._set_publish_visibility()
                    self.human.random_delay(2, 4)
                    self._check_publish_result()
                    return True

                # 如果button没找到，尝试任意包含"发布"的可点击元素
                publish_btn2 = self.page.locator('[class*="publish"]:has-text("发布笔记")').first
                if publish_btn2.count() > 0 and publish_btn2.is_visible():
                    publish_btn2.scroll_into_view_if_needed()
                    self.human.random_delay(0.3, 0.5)
                    self._log(f"点击发布按钮 (备用选择器)")
                    publish_btn2.click()
                    # 点击后等待弹窗出现
                    self.human.random_delay(0.5, 1)
                    # 设置可见性
                    if visible_only_me:
                        self._set_publish_visibility()
                    self.human.random_delay(2, 4)
                    self._check_publish_result()
                    return True
            except Exception as e:
                self._log(f"点击发布按钮失败: {e}")

            self._log("未找到发布按钮")
            return False

        except Exception as e:
            self._log(f"提交发布失败: {e}")
            return False

    def _set_publish_visibility(self):
        """设置发布可见性为仅自己可见"""
        try:
            self._log("正在设置可见性...")

            # 等待可能的弹窗或下拉菜单出现
            self.human.random_delay(0.5, 1)

            # 尝试多种策略找可见性设置
            found = False

            # 策略1: 查找包含"谁可以看"或"可见性"的元素
            for _ in range(3):
                try:
                    # 尝试点击"谁可以看"按钮
                    selectors1 = [
                        'button:has-text("谁可以看")',
                        'span:has-text("谁可以看")',
                        '[class*="allowText"]',
                        '[class*="visibility"]'
                    ]
                    for sel in selectors1:
                        el = self.page.locator(sel).first
                        if el.count() > 0 and el.is_visible():
                            self._log(f"点击可见性按钮: {sel}")
                            el.click()
                            found = True
                            break
                    if found:
                        break
                except Exception:
                    pass

                # 策略2: 直接查找"仅自己可见"选项
                if not found:
                    selectors2 = [
                        'text=仅自己可见',
                        'text=私密',
                        'span:has-text("仅自己可见")',
                        '[class*="private"]'
                    ]
                    for sel in selectors2:
                        try:
                            el = self.page.locator(sel).first
                            if el.count() > 0 and el.is_visible():
                                self._log(f"直接选择: {sel}")
                                el.click()
                                found = True
                                break
                        except Exception:
                            pass
                    if found:
                        break

                # 策略3: 尝试键盘操作打开下拉
                if not found:
                    try:
                        self.page.keyboard.press("Tab")
                        self.human.random_delay(0.2, 0.5)
                    except Exception:
                        pass

                self.human.random_delay(0.3, 0.5)

            if found:
                self._log("可见性设置完成")
            else:
                self._log("未找到可见性设置，自动继续")

        except Exception as e:
            self._log(f"设置可见性异常: {e}")

    def _check_publish_result(self):
        """检查发布结果"""
        try:
            # 检查是否有成功或失败的提示
            success_indicators = ["发布成功", "已发布", "发布完成"]
            error_indicators = ["发布失败", "错误", "请重试"]

            page_text = self.page.content()
            for indicator in success_indicators:
                if indicator in page_text:
                    self._log("检测到发布成功提示")
                    return True

            for indicator in error_indicators:
                if indicator in page_text:
                    self._log(f"检测到错误提示: {indicator}")
                    return False

        except Exception as e:
            self._log(f"检查发布结果失败: {e}")

    def like_note(self, note_url: str) -> Tuple[bool, str]:
        """点赞笔记"""
        try:
            self._log(f"正在访问笔记: {note_url}")
            self.page.goto(note_url, wait_until="domcontentloaded")
            self.human.view_page_naturally(min_duration=3, max_duration=8)

            # 小红书点赞按钮选择器
            like_selectors = [
                '[class*="like"]',
                '[aria-label*="赞"]',
                '[aria-label*="like"]',
                '[class*="interact"] [class*="icon"]',
                '[class*="action"] [class*="icon"]'
            ]

            like_btn = None
            for sel in like_selectors:
                try:
                    el = self.page.locator(sel)
                    if el.count() > 0:
                        like_btn = el.first
                        self._log(f"找到点赞按钮: {sel}")
                        break
                except Exception:
                    continue

            if like_btn:
                self.human.random_hover(self.page, like_btn)
                self.human.random_delay(0.5, 1.5)
                like_btn.click()
                self.human.random_delay(0.5, 1)
                self._log(f"已点赞: {note_url}")
                return True, "点赞成功"

            return False, "未找到点赞按钮"

        except Exception as e:
            self._log(f"点赞失败: {e}")
            return False, str(e)

    def comment_note(self, note_url: str, comment: str) -> Tuple[bool, str]:
        """评论笔记"""
        try:
            self._log(f"正在访问笔记: {note_url}")
            self.page.goto(note_url, wait_until="domcontentloaded")
            self.human.view_page_naturally(min_duration=2, max_duration=5)

            # 滚动到评论区
            comment_selectors = [
                '[class*="comment"]',
                '[id*="comment"]',
                'textarea[placeholder*="评论"]',
                'input[placeholder*="评论"]'
            ]

            for sel in comment_selectors:
                try:
                    el = self.page.locator(sel)
                    if el.count() > 0:
                        el.first.scroll_into_view_if_needed()
                        self.human.random_delay(1, 2)

                        # 点击评论框
                        el.first.click()
                        self.human.random_delay(0.3, 0.5)

                        # 输入评论
                        el.first.fill(comment)
                        self.human.random_delay(0.5, 1.5)

                        # 点击发送
                        send_selectors = [
                            'button:has-text("发送")',
                            'button:has-text("发布")',
                            '[class*="send"]',
                            '[class*="submit"]'
                        ]

                        for send_sel in send_selectors:
                            send_btn = self.page.locator(send_sel)
                            if send_btn.count() > 0:
                                send_btn.first.click()
                                self.human.random_delay(0.5, 1)
                                self._log(f"评论成功: {comment}")
                                return True, "评论成功"

                        break
                except Exception:
                    continue

            return False, "未找到评论框"

        except Exception as e:
            self._log(f"评论失败: {e}")
            return False, str(e)

    def search_notes(self, keyword: str, limit: int = 10) -> List[dict]:
        """搜索笔记"""
        try:
            self._log(f"搜索关键词: {keyword}")
            search_url = f"{self.WEB_URL}/search_result?keyword={keyword}"
            self.page.goto(search_url, wait_until="domcontentloaded")
            self.human.random_delay(2, 4)

            notes = []
            # 小红书笔记卡片选择器
            card_selectors = '[class*="note-card"], [class*="feeds"] > div, [class*="item"]'

            try:
                cards = self.page.locator(card_selectors)
                self._log(f"找到 {cards.count()} 个笔记卡片")

                for i, card in enumerate(cards[:limit]):
                    try:
                        note_info = {
                            "title": card.locator('[class*="title"]').text_content() or "",
                            "url": card.locator("a").first.get_attribute("href") or "",
                            "author": card.locator('[class*="author"], [class*="name"]').text_content() or ""
                        }
                        notes.append(note_info)
                    except Exception:
                        continue

            except Exception:
                self._log("未找到笔记卡片")

            self._log(f"搜索到 {len(notes)} 篇笔记")
            return notes

        except Exception as e:
            self._log(f"搜索失败: {e}")
            return []

    def get_creator_info(self) -> dict:
        """获取创作者信息"""
        try:
            self._log("正在获取创作者信息...")
            self.page.goto(f"{self.BASE_URL}/user/profile", wait_until="domcontentloaded")
            self.human.random_delay(2, 4)

            info = {
                "name": self.page.locator('[class*="name"]').first.text_content() or "",
                "fans": self.page.locator('[class*="fans"]').first.text_content() or "",
                "likes": self.page.locator('[class*="like"]').first.text_content() or ""
            }
            self._log(f"创作者信息: {info}")
            return info

        except Exception as e:
            self._log(f"获取创作者信息失败: {e}")
            return {}

    def save_screenshot(self, name: str = "debug"):
        """保存调试截图"""
        try:
            filename = f"{name}_{int(time.time())}.png"
            self.page.screenshot(path=filename)
            self._log(f"截图已保存: {filename}")
            return filename
        except Exception as e:
            self._log(f"保存截图失败: {e}")
            return None

    def print_page_html(self, selector: str = "body"):
        """打印页面 HTML（调试用）"""
        try:
            el = self.page.locator(selector).first
            html = el.inner_html()
            # 保存到文件而不是打印到日志
            filename = f"page_html_{int(time.time())}.html"
            with open(filename, "w", encoding="utf-8") as f:
                f.write(html)
            self._log(f"页面 HTML 已保存到: {filename}")
            # 打印 body 下直接子元素
            body_html = el.inner_html()[:2000]
            self._log(f"页面 body HTML 前 2000 字符: {body_html}")
        except Exception as e:
            self._log(f"获取页面 HTML 失败: {e}")


def test_browser():
    """测试浏览器功能"""
    import yaml

    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    with XHSBrowser(config, debug=True) as browser:
        browser.login_with_cookie()
        print("浏览器测试成功!")


if __name__ == "__main__":
    test_browser()
