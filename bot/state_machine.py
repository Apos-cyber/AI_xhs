"""状态机引擎"""
import logging

from .models import Status, Task
from .review_utils import save_review_report, save_style_check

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
            Status.FAILED: self._handle_failed,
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

    def _handle_failed(self, task: Task) -> Task:
        """FAILED -> CRAWLING（重试）"""
        logger.info(f"任务 {task.id}: 重试，状态从 FAILED 恢复为 CRAWLING")
        task.status = Status.CRAWLING
        task.error_msg = None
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
            if not notes:
                logger.error(f"任务 {task.id}: 爬取结果为空")
                task.status = Status.FAILED
                task.error_msg = "爬取结果为空，请检查 cookie 或网络"
                return task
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
            title = result.get("title")
            content = result.get("content")
            if not title or not content:
                logger.error(f"任务 {task.id}: AI 生成内容为空")
                task.status = Status.FAILED
                task.error_msg = "AI 生成内容为空"
                return task
            task.generated_title = title
            task.generated_content = content
            task.source_refs = result.get("refs", [])
            save_style_check(task.topic, result.get("style_check", {}))

            # 获取参考笔记的完整数据（包含图片URL等）
            ref_notes = self.crawler.get_cached_reference(task.topic)

            images = self.image_handler.prepare_images(
                topic=task.topic,
                content=task.generated_content or "",
                reference_images=result.get("ref_images", []),
                reference_notes=ref_notes
            )
            task.images = images
            self._save_image_review(task.topic, images, task.generated_content or "")

            # 创建话题文件夹并保存AI生成的内容
            self._save_topic_folder(task.topic, title, content, ref_notes)

            task.status = Status.REVIEW
            logger.info(f"任务 {task.id}: 生成完成，标题='{task.generated_title}'，配图 {len(images)} 张")
            return task
        except Exception as e:
            logger.error(f"任务 {task.id} 生成失败: {e}")
            task.status = Status.FAILED
            task.error_msg = f"生成失败: {e}"
            return task

    def _save_topic_folder(self, topic: str, title: str, content: str, ref_notes: list):
        """创建话题文件夹，保存AI生成的内容和参考图片"""
        import os
        from pathlib import Path

        topic_dir = Path("data") / topic
        topic_dir.mkdir(parents=True, exist_ok=True)

        # 保存AI生成的内容
        ai_content = topic_dir / "AI生成内容.txt"
        with open(ai_content, "w", encoding="utf-8") as f:
            f.write(f"标题：{title}\n")
            f.write(f"正文：{content}\n")
        logger.debug(f"保存AI内容到: {ai_content}")

    def _save_image_review(self, topic: str, images: list, content: str):
        """保存图片审核结果，便于 review 命令直接展示。"""
        try:
            from .image_understand import ImageUnderstander

            understander = ImageUnderstander(getattr(self.generator, "config", {}))
            report = understander.batch_check_images(images, content_hint=content)
            save_review_report(topic, report)
        except Exception as e:
            logger.warning("保存图片审核结果失败: %s", e)
            save_review_report(topic, [])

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
