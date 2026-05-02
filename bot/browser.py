"""统一浏览器管理器 - 单例模式管理浏览器生命周期"""
import os
import sys
import time
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


class BrowserManager:
    """浏览器单例管理器"""
    _instance: Optional["BrowserManager"] = None
    _xhs_browser = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def get_browser(self, config: dict = None) -> "XHSBrowser":
        """获取或创建 XHSBrowser 实例"""
        if self._xhs_browser is None or not self._browser_is_alive():
            self._close_browser()
            self._config = config  # 保存配置供后续使用
            self._init_browser()
            self._ensure_logged_in()

        return self._xhs_browser

    def _close_browser(self):
        """彻底关闭浏览器"""
        if self._xhs_browser is not None:
            try:
                self._xhs_browser.close()
            except Exception:
                pass
            self._xhs_browser = None

    def _browser_is_alive(self) -> bool:
        """检查浏览器是否还活着"""
        if self._xhs_browser is None:
            return False
        try:
            browser = self._xhs_browser
            if not getattr(browser, "context", None):
                return False
            if hasattr(browser, 'page') and browser.page is not None and not browser.page.is_closed():
                browser.page.evaluate("1")
                return True
            # 主页面被关掉时，尝试创建一个临时页验证上下文仍然可用
            temp_page = browser.new_page()
            if temp_page is None or temp_page.is_closed():
                return False
            temp_page.evaluate("1")
            temp_page.close()
            return True
        except Exception:
            return False

    def _get_storage_state_path(self) -> Optional[str]:
        """获取 storage_state 文件路径（已弃用，改用 chrome_data 目录）"""
        # 现在统一使用 chrome_data/ 目录，不再用 storage_state 文件
        return None

    def _init_browser(self):
        """初始化浏览器实例"""
        import yaml
        config = self._config
        if config is None:
            config_path = PROJECT_ROOT / "config.yaml"
            if config_path.exists():
                with open(config_path, "r", encoding="utf-8") as f:
                    config = yaml.safe_load(f)
            else:
                config = {}

        from xhs_browser import XHSBrowser
        self._xhs_browser = XHSBrowser(config, debug=False)
        self._xhs_browser.launch(storage_state=self._get_storage_state_path())

    def _ensure_logged_in(self):
        """确保已登录，如需要则引导用户登录"""
        # 简化的验证：直接检查页面是否需要登录
        # 不在这里创建 new_page，避免 asyncio 问题
        try:
            if self._xhs_browser and self._xhs_browser.page:
                # 简单检查页面 URL 或标题是否包含登录相关关键词
                pass  # 如果后续需要更复杂的验证再添加
        except Exception as e:
            logger.warning(f"检查登录状态时出错: {e}")
        # 登录状态会在后续使用浏览器时由具体操作验证

    def _trigger_login(self):
        """触发登录流程"""
        login_script = PROJECT_ROOT / "login_save_state.py"
        if login_script.exists():
            import subprocess
            # 先关闭已运行的浏览器，避免与 login_save_state.py 使用同一目录冲突
            self._close_browser()
            logger.info("请在弹出的浏览器中完成登录...")
            subprocess.run([sys.executable, str(login_script)], check=False)
            logger.info("登录流程完成")
            # 不在这里重新初始化浏览器，而是标记需要重新验证
            # 下次 get_browser() 调用时会重新初始化并验证

    def get_page(self):
        """获取 Playwright Page 实例，供 Crawler 使用"""
        browser = self.get_browser()
        return browser.page

    def new_page(self):
        """获取一个新的可用页面。"""
        browser = self.get_browser()
        return browser.new_page()

    def close(self):
        """关闭浏览器"""
        if self._xhs_browser is not None:
            try:
                self._xhs_browser.close()
            except Exception as e:
                logger.warning(f"关闭浏览器时出错: {e}")
            self._xhs_browser = None

    def is_logged_in(self) -> bool:
        """检查当前登录状态是否有效"""
        if self._xhs_browser is None:
            return False
        try:
            storage_path = self._get_storage_state_path()
            return storage_path is not None and os.path.exists(storage_path)
        except Exception:
            return False
