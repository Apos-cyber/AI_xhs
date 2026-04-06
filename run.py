#!/usr/bin/env python3
"""小红书自动养号 Agent - 统一入口"""
import sys
import os
import logging
import threading
import time
from pathlib import Path

# Windows 终端 UTF-8 输出支持
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

from bot.cli import build_parser, execute_command
from bot.models import Status
from bot.db import TaskDB
from bot.state_machine import StateMachine
from bot.crawler import Crawler
from bot.generator import Generator
from bot.image_handler import ImageHandler
from bot.publisher import Publisher
from bot.browser import BrowserManager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("xhs_bot.log", encoding="utf-8")
    ]
)
logger = logging.getLogger(__name__)


def run_worker():
    """后台 worker 循环"""
    import yaml

    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    db = TaskDB()
    browser_mgr = BrowserManager()

    # 先初始化浏览器（确保登录态可用）
    logger.info("Worker 启动，检查登录状态...")
    try:
        browser_mgr.get_browser(config)
        logger.info("浏览器就绪")
    except Exception as e:
        logger.error(f"浏览器初始化失败: {e}")
        logger.error("请先运行 'python run.py' 并完成登录")
        return

    # 把 browser_manager 传给 Crawler，让它可以操作已登录的页面
    sm = StateMachine(
        crawler=Crawler(config, browser_manager=browser_mgr),
        generator=Generator(config),
        image_handler=ImageHandler(config),
        publisher=Publisher(config)
    )

    logger.info("Worker 运行中，每 30 秒检查一次任务...")

    while True:
        try:
            pending = db.get_pending()
            for task in pending:
                logger.info(f"处理任务 {task.id}: {task.topic} ({task.status.value})")
                updated = sm.process(task)
                db.save_draft(
                    updated.id,
                    title=updated.generated_title or "",
                    content=updated.generated_content or "",
                    images=updated.images,
                    refs=updated.source_refs
                )
                db.update_status(updated.id, updated.status,
                                error_msg=updated.error_msg)

                if updated.status in (Status.APPROVED, Status.PUBLISHED, Status.REJECTED):
                    logger.info(f"任务 {updated.id} 状态更新为: {updated.status.value}")

        except Exception as e:
            logger.error(f"Worker 循环出错: {e}")

        time.sleep(30)


def main():
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "worker":
        run_worker()
        return

    sys.exit(execute_command(args.command, args))


if __name__ == "__main__":
    main()