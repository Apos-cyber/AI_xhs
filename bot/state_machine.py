"""状态机引擎"""
import logging
from typing import Any, Dict

from .models import Status, Task

logger = logging.getLogger(__name__)


class StateMachine:
    def __init__(self,
                 crawler: "Crawler",
                 generator: "Generator",
                 image_handler: "ImageHandler",
                 publisher: "Publisher"):
        self.crawler = crawler
        self.generator = generator
        self.image_handler = image_handler
        self.publisher = publisher

    def process(self, task: Task) -> Task:
        handlers = {
            Status.NEW: self._handle_new,
            Status.CRAWLING: self._handle_crawling,
            Status.GENERATING: self._handle_generating,
            Status.REVIEW: self._handle_review,
            Status.APPROVED: self._handle_approved,
        }
        handler = handlers.get(task.status, self._noop)
        try:
            return handler(task)
        except Exception as e:
            logger.error(f"处理任务 {task.id} 时出错: {e}")
            task.status = Status.FAILED
            task.error_msg = str(e)
            return task

    def _noop(self, task: Task) -> Task:
        """对于无法自动处理的状态（如 REVIEW, REJECTED, PUBLISHED）不做任何事"""
        return task

    def _handle_new(self, task: Task) -> Task:
        """NEW -> CRAWLING"""
        logger.info(f"任务 {task.id}: 开始爬取 '{task.topic}'")
        task.status = Status.CRAWLING
        return task

    def _handle_crawling(self, task: Task) -> Task:
        """CRAWLING -> GENERATING（爬取参考笔记）"""
        try:
            notes = self.crawler.crawl(task.topic)
            task.reference_notes = notes
            task.status = Status.GENERATING
            logger.info(f"任务 {task.id}: 爬取完成，获取 {len(notes)} 篇参考笔记")
            return task
        except Exception as e:
            logger.error(f"任务 {task.id} 爬取失败: {e}")
            task.status = Status.FAILED
            task.error_msg = f"爬取失败: {e}"
            return task

    def _handle_generating(self, task: Task) -> Task:
        """GENERATING -> REVIEW（AI 生成文案 + 配图）"""
        try:
            result = self.generator.generate(
                topic=task.topic,
                reference_notes=task.reference_notes
            )
            task.generated_title = result.get("title")
            task.generated_content = result.get("content")
            task.source_refs = result.get("refs", [])

            images = self.image_handler.prepare_images(
                topic=task.topic,
                content=task.generated_content or "",
                reference_images=result.get("ref_images", [])
            )
            task.images = images

            task.status = Status.REVIEW
            logger.info(f"任务 {task.id}: 生成完成，标题='{task.generated_title}'，配图 {len(images)} 张")
            return task
        except Exception as e:
            logger.error(f"任务 {task.id} 生成失败: {e}")
            task.status = Status.FAILED
            task.error_msg = f"生成失败: {e}"
            return task

    def _handle_review(self, task: Task) -> Task:
        """REVIEW 状态等待人工审核，不自动处理"""
        return task

    def _handle_approved(self, task: Task) -> Task:
        """APPROVED -> PUBLISHED（发布到草稿箱）"""
        try:
            success = self.publisher.publish_to_draft(
                title=task.generated_title,
                content=task.generated_content,
                images=task.images or []
            )
            if success:
                task.status = Status.PUBLISHED
                logger.info(f"任务 {task.id}: 发布成功")
            else:
                task.status = Status.FAILED
                task.error_msg = "发布失败"
            return task
        except Exception as e:
            logger.error(f"任务 {task.id} 发布失败: {e}")
            task.status = Status.FAILED
            task.error_msg = f"发布失败: {e}"
            return task
