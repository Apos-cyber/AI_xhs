"""定时任务调度器 - 自动化运营"""
import os
import time
import random
import logging
import threading
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Callable

logger = logging.getLogger(__name__)


class TaskScheduler:
    """定时任务调度器"""

    def __init__(self, config: dict):
        self.config = config
        self.schedule_times = config.get("xhs", {}).get("publish_schedule", ["09:00", "12:00", "20:00"])

        self.daily_limits = config.get("xhs", {}).get("daily_limit", {
            "publish": 3,
            "like": 20,
            "comment": 10
        })

        self.today_counts = {
            "publish": 0,
            "like": 0,
            "comment": 0
        }

        self.tasks: List[Dict] = []
        self.running = False
        self._thread: Optional[threading.Thread] = None

    def reset_daily_counts(self):
        """重置每日计数"""
        self.today_counts = {"publish": 0, "like": 0, "comment": 0}
        logger.info("每日计数已重置")

    def can_execute(self, task_type: str) -> bool:
        """检查是否可以执行任务"""
        if task_type not in self.today_counts:
            return True

        limit = self.daily_limits.get(task_type, 999)
        return self.today_counts[task_type] < limit

    def record_execution(self, task_type: str):
        """记录任务执行"""
        if task_type in self.today_counts:
            self.today_counts[task_type] += 1
            logger.info(f"{task_type} 今日已执行 {self.today_counts[task_type]} 次")

    def add_publish_task(self, title: str, content: str, images: List[str],
                         tags: Optional[List[str]] = None, time_str: Optional[str] = None):
        """添加发布任务"""
        task = {
            "type": "publish",
            "title": title,
            "content": content,
            "images": images,
            "tags": tags or [],
            "time": time_str or self._get_next_schedule_time(),
            "callback": None
        }
        self.tasks.append(task)
        logger.info(f"添加发布任务: {title}，计划时间: {task['time']}")

    def add_like_task(self, note_url: str, delay_range: tuple = (5, 15)):
        """添加点赞任务"""
        task = {
            "type": "like",
            "url": note_url,
            "delay_range": delay_range,
            "callback": None
        }
        self.tasks.append(task)
        logger.info(f"添加点赞任务: {note_url}")

    def add_comment_task(self, note_url: str, comment: str,
                          delay_range: tuple = (10, 30)):
        """添加评论任务"""
        task = {
            "type": "comment",
            "url": note_url,
            "comment": comment,
            "delay_range": delay_range,
            "callback": None
        }
        self.tasks.append(task)
        logger.info(f"添加评论任务: {note_url}，评论: {comment}")

    def _get_next_schedule_time(self) -> str:
        """获取下一个计划发布时间"""
        now = datetime.now()
        for time_str in self.schedule_times:
            hour, minute = map(int, time_str.split(":"))
            scheduled = now.replace(hour=hour, minute=minute, second=0)
            if scheduled > now:
                return time_str
        # 如果今天已过，返回明天第一个时间
        return self.schedule_times[0]

    def _parse_time(self, time_str: str) -> datetime:
        """解析时间字符串"""
        hour, minute = map(int, time_str.split(":"))
        now = datetime.now()
        scheduled = now.replace(hour=hour, minute=minute, second=0)
        if scheduled < now:
            scheduled += timedelta(days=1)
        return scheduled

    def start(self):
        """启动调度器"""
        self.running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info("调度器已启动")

    def stop(self):
        """停止调度器"""
        self.running = False
        if self._thread:
            self._thread.join(timeout=2)
        logger.info("调度器已停止")

    def _run_loop(self):
        """主循环"""
        while self.running:
            now = datetime.now()

            # 检查是否需要重置每日计数（每天0点）
            if now.hour == 0 and now.minute == 0:
                self.reset_daily_counts()

            # 检查发布任务
            for task in self.tasks[:]:
                if task["type"] == "publish":
                    scheduled_time = self._parse_time(task["time"])
                    if now >= scheduled_time:
                        if self.can_execute("publish"):
                            self._execute_publish_task(task)
                            self.tasks.remove(task)
                        else:
                            logger.warning("今日发布次数已达上限")
                            self.tasks.remove(task)

            time.sleep(30)  # 每30秒检查一次

    def _execute_publish_task(self, task: dict):
        """执行发布任务"""
        try:
            from xhs_browser import XHSBrowser
            import yaml

            with open("config.yaml", "r", encoding="utf-8") as f:
                config = yaml.safe_load(f)

            with XHSBrowser(config) as browser:
                browser.login_with_cookie()
                success, msg = browser.publish_note(
                    title=task["title"],
                    content=task["content"],
                    images=task["images"],
                    tags=task["tags"]
                )

                if success:
                    self.record_execution("publish")
                    logger.info(f"任务执行成功: {task['title']}")
                else:
                    logger.error(f"任务执行失败: {msg}")

        except Exception as e:
            logger.error(f"执行发布任务异常: {e}")

    def execute_like_task(self, note_url: str) -> bool:
        """执行点赞任务"""
        if not self.can_execute("like"):
            logger.warning("今日点赞次数已达上限")
            return False

        try:
            from xhs_browser import XHSBrowser
            import yaml

            with open("config.yaml", "r", encoding="utf-8") as f:
                config = yaml.safe_load(f)

            with XHSBrowser(config) as browser:
                browser.login_with_cookie()
                success, msg = browser.like_note(note_url)

                if success:
                    self.record_execution("like")

            return success

        except Exception as e:
            logger.error(f"执行点赞任务异常: {e}")
            return False

    def execute_comment_task(self, note_url: str, comment: str) -> bool:
        """执行评论任务"""
        if not self.can_execute("comment"):
            logger.warning("今日评论次数已达上限")
            return False

        try:
            from xhs_browser import XHSBrowser
            import yaml

            with open("config.yaml", "r", encoding="utf-8") as f:
                config = yaml.safe_load(f)

            with XHSBrowser(config) as browser:
                browser.login_with_cookie()
                success, msg = browser.comment_note(note_url, comment)

                if success:
                    self.record_execution("comment")

            return success

        except Exception as e:
            logger.error(f"执行评论任务异常: {e}")
            return False

    def auto_interaction(self, target_keywords: List[str], like_count: int = 10,
                         comment_count: int = 5):
        """自动互动（搜索关键词，点赞/评论）"""
        try:
            from xhs_api import XHSAPI
            import yaml

            with open("config.yaml", "r", encoding="utf-8") as f:
                config = yaml.safe_load(f)

            api = XHSAPI(config)

            for keyword in target_keywords:
                notes = api.search_notes(keyword, limit=like_count + comment_count)

                # 点赞
                for note in notes[:like_count]:
                    note_id = note.get("id", "")
                    if note_id:
                        # 随机延迟
                        delay = random.randint(5, 15)
                        time.sleep(delay)
                        self.execute_like_task(f"https://www.xiaohongshu.com/discovery/item/{note_id}")

                # 评论
                from content_processor import ContentProcessor
                processor = ContentProcessor(config)

                for note in notes[:comment_count]:
                    note_id = note.get("id", "")
                    if note_id:
                        comment = processor.generate_comment()
                        delay = random.randint(10, 30)
                        time.sleep(delay)
                        self.execute_comment_task(
                            f"https://www.xiaohongshu.com/discovery/item/{note_id}",
                            comment
                        )

        except Exception as e:
            logger.error(f"自动互动异常: {e}")

    def get_status(self) -> dict:
        """获取调度器状态"""
        return {
            "running": self.running,
            "pending_tasks": len(self.tasks),
            "today_counts": self.today_counts.copy(),
            "daily_limits": self.daily_limits.copy()
        }


def test_scheduler():
    """测试调度器"""
    import yaml

    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    scheduler = TaskScheduler(config)

    # 添加测试任务
    scheduler.add_publish_task(
        title="测试标题",
        content="测试内容",
        images=["素材/图片/test.jpg"]
    )

    print(scheduler.get_status())


if __name__ == "__main__":
    test_scheduler()