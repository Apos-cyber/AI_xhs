#!/usr/bin/env python3
"""小红书自动养号 Agent - 统一入口"""
import sys
import os
import logging
import time
from pathlib import Path
import atexit
from typing import Optional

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
WORKER_LOCK_PATH = Path("data/worker.lock")


def _acquire_worker_lock() -> bool:
    """Ensure only one worker process is active."""
    WORKER_LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)

    if WORKER_LOCK_PATH.exists():
        try:
            pid = int(WORKER_LOCK_PATH.read_text(encoding="utf-8").strip())
        except Exception:
            pid = None

        if pid:
            try:
                os.kill(pid, 0)
                logger.error("检测到已有 worker 进程运行中 (PID=%s)，本次启动取消", pid)
                return False
            except OSError:
                logger.warning("发现陈旧 worker.lock (PID=%s)，将覆盖", pid)
        WORKER_LOCK_PATH.unlink(missing_ok=True)

    WORKER_LOCK_PATH.write_text(str(os.getpid()), encoding="utf-8")

    def _cleanup_lock():
        try:
            if WORKER_LOCK_PATH.exists():
                lock_pid = WORKER_LOCK_PATH.read_text(encoding="utf-8").strip()
                if lock_pid == str(os.getpid()):
                    WORKER_LOCK_PATH.unlink()
        except Exception:
            pass

    atexit.register(_cleanup_lock)
    return True


def run_worker(max_cycles: Optional[int] = None, sleep_seconds: int = 30):
    """后台 worker 循环"""
    import yaml

    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    if not _acquire_worker_lock():
        return

    ai_cfg = config.get("ai", {})
    logger.info(
        "AI 配置: provider=%s base_url=%s text_model=%s vision_model=%s",
        ai_cfg.get("provider"),
        ai_cfg.get("base_url"),
        ai_cfg.get("text_model"),
        ai_cfg.get("vision_model"),
    )
    generator_module = sys.modules.get(Generator.__module__)
    image_handler_module = sys.modules.get(ImageHandler.__module__)
    provider_module = sys.modules.get("bot.openai_provider")
    logger.info(
        "代码来源: run=%s generator=%s image_handler=%s provider=%s",
        Path(__file__).resolve(),
        getattr(generator_module, "__file__", "unknown"),
        getattr(image_handler_module, "__file__", "unknown"),
        getattr(provider_module, "__file__", "unknown"),
    )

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

    cycles = 0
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

        cycles += 1
        if max_cycles is not None and cycles >= max_cycles:
            logger.info("达到最大轮询次数 %s，worker 退出", max_cycles)
            break
        time.sleep(max(1, int(sleep_seconds)))


def main():
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "worker":
        worker_cycles = args.max_cycles
        if args.once and worker_cycles is None:
            worker_cycles = 1
        run_worker(max_cycles=worker_cycles, sleep_seconds=args.sleep_seconds)
        return

    sys.exit(execute_command(args.command, args))


if __name__ == "__main__":
    main()
