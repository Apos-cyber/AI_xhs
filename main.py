"""小红书自动养号 Agent - 主入口"""
import os
import sys
import logging
import argparse
from pathlib import Path

import yaml

from xhs_browser import XHSBrowser
from xhs_api import XHSAPI
from content_processor import ContentProcessor
from scheduler import TaskScheduler


# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('xhs_bot.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)


class XiaohongshuBot:
    """小红书自动养号机器人"""

    def __init__(self, config_path: str = "config.yaml"):
        self.config = self._load_config(config_path)
        self.browser = XHSBrowser(self.config)
        self.api = XHSAPI(self.config)
        self.processor = ContentProcessor(self.config)
        self.scheduler = TaskScheduler(self.config)

    def _load_config(self, config_path: str) -> dict:
        """加载配置文件"""
        if not os.path.exists(config_path):
            raise FileNotFoundError(f"配置文件不存在: {config_path}")
        with open(config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def publish_material(self, material_type: str = "auto"):
        """发布素材

        Args:
            material_type: 素材类型（text/image/video/auto）
        """
        content_config = self.config.get("content", {})
        text_dir = content_config.get("text_dir", "素材/文字")
        image_dir = content_config.get("image_dir", "素材/图片")

        # 获取素材文件
        materials = self._collect_materials(text_dir, image_dir)

        if not materials:
            logger.warning("没有找到可用的素材")
            return False

        for material in materials:
            title = material.get("title", "")
            content = material.get("content", "")
            images = material.get("images", [])

            # AI 优化
            if self.config.get("ai", {}).get("api_key"):
                title = self.processor.optimize_title(title)
                content = self.processor.optimize_content(content)

            # 获取标签
            tags = self.processor.suggest_tags(content)

            # 发布
            with self.browser as browser:
                browser.login_with_cookie()
                success, msg = browser.publish_note(title, content, images, tags)

                if success:
                    logger.info(f"发布成功: {title}")
                else:
                    logger.error(f"发布失败: {msg}")

        return True

    def _collect_materials(self, text_dir: str, image_dir: str) -> list:
        """收集素材"""
        materials = []

        # 获取文本文件
        if os.path.exists(text_dir):
            for file in os.listdir(text_dir):
                if file.endswith(('.txt', '.md')):
                    text_path = os.path.join(text_dir, file)
                    with open(text_path, "r", encoding="utf-8") as f:
                        content = f.read().strip()

                    # 提取标题（第一行或从内容中提取）
                    lines = content.split("\n")
                    title = lines[0] if lines else "无标题"
                    body = "\n".join(lines[1:]) if len(lines) > 1 else ""

                    # 查找对应图片
                    base_name = os.path.splitext(file)[0]
                    images = []
                    for ext in ['.jpg', '.jpeg', '.png', '.gif']:
                        img_path = os.path.join(image_dir, base_name + ext)
                        if os.path.exists(img_path):
                            images.append(img_path)

                    if title or body:
                        materials.append({
                            "title": title,
                            "content": body or title,
                            "images": images,
                            "source": file
                        })

        return materials

    def auto_like(self, keywords: list, count: int = 10):
        """自动点赞"""
        logger.info(f"开始自动点赞，关键词: {keywords}，数量: {count}")

        for keyword in keywords:
            notes = self.api.search_notes(keyword, limit=count)
            for note in notes:
                note_id = note.get("id", "")
                if note_id:
                    success, msg = self.browser.like_note(
                        f"https://www.xiaohongshu.com/discovery/item/{note_id}"
                    )
                    if success:
                        logger.info(f"点赞成功: {note.get('title', note_id)}")
                    else:
                        logger.warning(f"点赞失败: {msg}")

    def auto_comment(self, keywords: list, count: int = 5):
        """自动评论"""
        logger.info(f"开始自动评论，关键词: {keywords}，数量: {count}")

        for keyword in keywords:
            notes = self.api.search_notes(keyword, limit=count)
            for note in notes:
                note_id = note.get("id", "")
                if note_id:
                    # AI 生成评论
                    comment = self.processor.generate_comment(note.get("title", ""))

                    success, msg = self.browser.comment_note(
                        f"https://www.xiaohongshu.com/discovery/item/{note_id}",
                        comment
                    )
                    if success:
                        logger.info(f"评论成功: {comment}")
                    else:
                        logger.warning(f"评论失败: {msg}")

    def run_schedule(self):
        """运行定时任务"""
        logger.info("启动定时任务调度器...")
        self.scheduler.start()

        # 保持运行
        try:
            while True:
                import time
                time.sleep(60)
        except KeyboardInterrupt:
            logger.info("收到停止信号")
            self.scheduler.stop()

    def get_info(self):
        """获取账号信息"""
        info = self.api.get_user_info()
        if info:
            logger.info(f"用户信息: {info}")
            return info
        else:
            logger.error("获取用户信息失败，请检查 Cookie")
            return None


def main():
    parser = argparse.ArgumentParser(description="小红书自动养号 Agent")
    parser.add_argument("action", choices=[
        "publish", "like", "comment", "info", "schedule"
    ], help="操作类型")
    parser.add_argument("--config", "-c", default="config.yaml", help="配置文件路径")
    parser.add_argument("--keywords", "-k", nargs="+", help="搜索关键词")
    parser.add_argument("--count", "-n", type=int, default=10, help="执行数量")

    args = parser.parse_args()

    bot = XiaohongshuBot(args.config)

    if args.action == "publish":
        bot.publish_material()
    elif args.action == "like":
        if not args.keywords:
            args.keywords = ["穿搭", "美妆", "种草"]
        bot.auto_like(args.keywords, args.count)
    elif args.action == "comment":
        if not args.keywords:
            args.keywords = ["穿搭", "美妆", "种草"]
        bot.auto_comment(args.keywords, args.count)
    elif args.action == "info":
        bot.get_info()
    elif args.action == "schedule":
        bot.run_schedule()


if __name__ == "__main__":
    main()