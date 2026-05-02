"""发布执行器 - 发布笔记到小红书草稿箱"""
import logging
import sys
from pathlib import Path
from typing import List

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


class Publisher:
    def __init__(self, config: dict = None):
        if config is None:
            import yaml
            config_path = PROJECT_ROOT / "config.yaml"
            if config_path.exists():
                with open(config_path, "r", encoding="utf-8") as f:
                    config = yaml.safe_load(f)
            else:
                config = {}
        self.config = config
        self._browser_manager = None

    def _get_browser(self):
        """获取浏览器实例"""
        if self._browser_manager is None:
            from .browser import BrowserManager
            self._browser_manager = BrowserManager()
        return self._browser_manager.get_browser(self.config)

    def publish_to_draft(self, title: str, content: str,
                        images: List[str] = None,
                        tags: List[str] = None) -> bool:
        """发布笔记到草稿箱

        Args:
            title: 标题
            content: 正文
            images: 图片路径列表
            tags: 标签列表

        Returns:
            是否发布成功
        """
        try:
            browser = self._get_browser()
            publish_page = browser.new_page()

            # 先尝试发布到草稿箱（visible_only_me=True）
            success, msg = browser.publish_note(
                title=title,
                content=content,
                images=images or [],
                tags=tags,
                visible_only_me=True,  # 先保存到草稿箱
                page=publish_page
            )

            publish_page.close()

            if success:
                logger.info(f"笔记已保存到草稿箱: {title}")
                return True
            else:
                logger.error(f"发布失败: {msg}")
                return False

        except Exception as e:
            logger.error(f"发布笔记异常: {e}")
            return False

    def publish_public(self, title: str, content: str,
                      images: List[str] = None,
                      tags: List[str] = None) -> bool:
        """直接公开发布笔记

        Args:
            title: 标题
            content: 正文
            images: 图片路径列表
            tags: 标签列表

        Returns:
            是否发布成功
        """
        try:
            browser = self._get_browser()
            publish_page = browser.new_page()
            success, msg = browser.publish_note(
                title=title,
                content=content,
                images=images or [],
                tags=tags,
                visible_only_me=False,  # 直接发布
                page=publish_page
            )
            publish_page.close()
            return success
        except Exception as e:
            logger.error(f"直接发布异常: {e}")
            return False
