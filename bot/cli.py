"""CLI 命令解析"""
import argparse
import sys
import os
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# Windows 终端 UTF-8 输出支持
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="小红书自动养号 Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # add - 添加话题
    add_parser = subparsers.add_parser("add", help="添加新话题")
    add_parser.add_argument("topic", help="话题内容")
    add_parser.add_argument("--count", "-n", type=int, default=10,
                           help="爬取参考笔记数量（默认10）")

    # status - 查看状态
    status_parser = subparsers.add_parser("status", help="查看所有任务状态")
    status_parser.add_argument("--filter", "-f",
                              choices=["all", "pending", "review", "published", "failed"],
                              default="all", help="筛选任务状态")

    # review - 审核队列
    review_parser = subparsers.add_parser("review", help="查看待审核任务")
    review_parser.add_argument("--id", type=int, help="查看指定任务详情")

    # approve - 通过审核
    approve_parser = subparsers.add_parser("approve", help="通过审核并发布")
    approve_parser.add_argument("task_id", type=int, help="任务 ID")

    # reject - 拒绝
    reject_parser = subparsers.add_parser("reject", help="拒绝任务")
    reject_parser.add_argument("task_id", type=int, help="任务 ID")
    reject_parser.add_argument("--reason", "-r", default="", help="拒绝原因")

    # edit - 编辑文案
    edit_parser = subparsers.add_parser("edit", help="编辑任务文案")
    edit_parser.add_argument("task_id", type=int, help="任务 ID")

    # retry - 重试失败任务
    retry_parser = subparsers.add_parser("retry", help="重试失败任务")
    retry_parser.add_argument("task_id", type=int, help="任务 ID")

    # worker - 启动 worker
    worker_parser = subparsers.add_parser("worker", help="启动后台 worker")

    return parser


def execute_command(command: str, args) -> int:
    """执行命令"""
    from bot.models import Status
    from bot.db import TaskDB

    db = TaskDB()

    if command == "add":
        task_id = db.add(args.topic)
        print(f"✅ 话题已添加: {args.topic} (ID: {task_id})")
        print("   正在后台处理中，请使用 'python run.py status' 查看进度")
        return 0

    elif command == "status":
        tasks = db.get_all()
        if args.filter == "all":
            pass
        elif args.filter == "pending":
            tasks = [t for t in tasks if t.status in (Status.NEW, Status.CRAWLING, Status.GENERATING)]
        elif args.filter == "review":
            tasks = [t for t in tasks if t.status == Status.REVIEW]
        elif args.filter == "published":
            tasks = [t for t in tasks if t.status == Status.PUBLISHED]
        elif args.filter == "failed":
            tasks = [t for t in tasks if t.status == Status.FAILED]

        print(f"\n{'='*60}")
        print(f"任务列表 ({len(tasks)} 个)")
        print(f"{'='*60}")
        for task in tasks:
            status_icon = {"NEW": "🆕", "CRAWLING": "🔄", "GENERATING": "🤖",
                          "REVIEW": "👀", "APPROVED": "✅", "REJECTED": "❌",
                          "PUBLISHED": "📤", "FAILED": "⚠️"}.get(task.status.value, "❓")
            title = (task.generated_title or "（标题生成中...）")[:30]
            print(f"  [{task.id}] {status_icon} {task.status.value:12} | {title}...")

        print(f"{'='*60}\n")
        return 0

    elif command == "review":
        if args.id:
            task = db.get(args.id)
            if not task:
                print(f"❌ 任务 {args.id} 不存在")
                return 1
            _print_task_detail(task)
            return 0

        review_tasks = db.list_by_status(Status.REVIEW)
        print(f"\n{'='*60}")
        print(f"待审核 ({len(review_tasks)} 个)")
        print(f"{'='*60}")
        for task in review_tasks:
            print(f"  [{task.id}] {task.topic}")
            print(f"       标题: {(task.generated_title or '（无）')[:40]}")
            print(f"       配图: {len(task.images or [])} 张")
            print()
        print(f"{'='*60}\n")
        return 0

    elif command == "approve":
        task = db.get(args.task_id)
        if not task:
            print(f"❌ 任务 {args.task_id} 不存在")
            return 1
        if task.status != Status.REVIEW:
            print(f"❌ 任务 {args.task_id} 状态是 {task.status.value}，不是 REVIEW")
            return 1
        db.update_status(args.task_id, Status.APPROVED)
        print(f"✅ 任务 {args.task_id} 已通过审核，等待发布")
        return 0

    elif command == "reject":
        task = db.get(args.task_id)
        if not task:
            print(f"❌ 任务 {args.task_id} 不存在")
            return 1
        db.update_status(args.task_id, Status.REJECTED)
        print(f"❌ 任务 {args.task_id} 已拒绝")
        return 0

    elif command == "edit":
        task = db.get(args.task_id)
        if not task:
            print(f"❌ 任务 {args.task_id} 不存在")
            return 1

        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write(f"# 标题\n{task.generated_title or ''}\n\n")
            f.write(f"# 正文\n{task.generated_content or ''}\n")
            temp_path = f.name

        print(f"请编辑文件: {temp_path}")
        print("保存后按 Enter 继续...")
        os.system(f'notepad.exe "{temp_path}"' if sys.platform == "win32" else f'vi "{temp_path}"')

        with open(temp_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        new_title = ""
        new_content = ""
        section = "title"
        for line in lines:
            if line.startswith("# 标题"):
                section = "title"
                continue
            elif line.startswith("# 正文"):
                section = "content"
                continue
            if section == "title":
                new_title += line
            else:
                new_content += line

        new_title = new_title.strip()
        new_content = new_content.strip()

        db.save_draft(args.task_id, new_title, new_content,
                     images=task.images, refs=task.source_refs)
        db.update_status(args.task_id, Status.APPROVED)

        os.unlink(temp_path)
        print(f"✅ 任务 {args.task_id} 文案已更新并提交发布")
        return 0

    elif command == "retry":
        task = db.get(args.task_id)
        if not task:
            print(f"❌ 任务 {args.task_id} 不存在")
            return 1
        if task.status != Status.FAILED:
            print(f"❌ 任务 {args.task_id} 状态是 {task.status.value}，不是 FAILED")
            return 1
        db.update_status(args.task_id, Status.NEW)
        print(f"🔄 任务 {args.task_id} 已重置为 NEW，将在下个 worker 周期处理")
        return 0

    elif command == "worker":
        print("⚠️ Worker 需要在后台持续运行，请使用: python run.py worker")
        return 0

    return 0


def _print_task_detail(task):
    """打印任务详情"""
    print(f"\n{'='*60}")
    print(f"任务详情 [ID: {task.id}]")
    print(f"{'='*60}")
    print(f"话题: {task.topic}")
    print(f"状态: {task.status.value}")
    print(f"创建: {task.created_at.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"更新: {task.updated_at.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"\n标题:\n{task.generated_title or '（无）'}")
    print(f"\n正文:\n{task.generated_content or '（无）'}")
    print(f"\n配图 ({len(task.images or [])} 张):")
    for img in (task.images or []):
        print(f"  📎 {img}")
    print(f"\n参考来源 ({len(task.source_refs or [])}):")
    for ref in (task.source_refs or []):
        print(f"  - {ref}")
    if task.error_msg:
        print(f"\n错误: {task.error_msg}")
    print(f"{'='*60}\n")