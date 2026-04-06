"""统一浏览器管理器 - 单例模式管理浏览器生命周期"""
import os
import sys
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
        """获取或创建 XHSBrowser 实例（整个 worker 生命周期复用）"""
        if self._xhs_browser is None:
            if config is None:
                import yaml
                config_path = PROJECT_ROOT / "config.yaml"
                if config_path.exists():
                    with open(config_path, "r", encoding="utf-8") as f:
                        config = yaml.safe_load(f)
                else:
                    config = {}

            from xhs_browser import XHSBrowser
            self._xhs_browser = XHSBrowser(config, debug=False)
            self._xhs_browser.launch(storage_state=self._get_storage_state_path())
            self._ensure_logged_in()

        return self._xhs_browser

    def _get_storage_state_path(self) -> Optional[str]:
        """获取 storage_state 文件路径"""
        storage_path = PROJECT_ROOT / "xhs_storage_state.json"
        if storage_path.exists():
            return str(storage_path)
        return None

    def _ensure_logged_in(self):
        """确保已登录，如需要则引导用户登录"""
        storage_path = self._get_storage_state_path()
        if storage_path and os.path.exists(storage_path):
            logger.info("使用已有登录状态")
            return

        logger.info("未找到登录状态，请先运行登录流程")
        self._trigger_login()

    def _trigger_login(self):
        """触发登录流程"""
        login_script = PROJECT_ROOT / "login_save_state.py"
        if login_script.exists():
            import subprocess
            logger.info("请在弹出的浏览器中完成登录...")
            subprocess.run([sys.executable, str(login_script)], check=False)

            new_storage_path = self._get_storage_state_path()
            if new_storage_path and os.path.exists(new_storage_path):
                logger.info("登录成功，状态已保存")
            else:
                raise RuntimeError("登录失败，请重试")

    def get_page(self):
        """获取 Playwright Page 实例，供 Crawler 使用"""
        browser = self.get_browser()
        return browser.page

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
