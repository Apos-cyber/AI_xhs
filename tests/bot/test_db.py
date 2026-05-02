import pytest
import tempfile
import os
import uuid
from datetime import datetime
from bot.models import Status, Task
from bot.db import TaskDB

def _make_db_path():
    return os.path.join(tempfile.gettempdir(), f"test_{os.getpid()}_{uuid.uuid4().hex[:8]}.db")

def test_db_add_task():
    db_path = _make_db_path()
    try:
        db = TaskDB(db_path)
        task_id = db.add("美食探店")
        assert task_id == 1
        task = db.get(task_id)
        assert task is not None
        assert task.topic == "美食探店"
        assert task.status == Status.NEW
    finally:
        import gc
        gc.collect()  # 强制回收 SQLite 连接
        try:
            if os.path.exists(db_path):
                os.unlink(db_path)
        except PermissionError:
            pass  # Windows 上 SQLite 连接池可能残留文件锁，忽略 cleanup 错误

def test_db_update_status():
    db_path = _make_db_path()
    try:
        db = TaskDB(db_path)
        task_id = db.add("测试话题")
        db.update_status(task_id, Status.CRAWLING)
        task = db.get(task_id)
        assert task.status == Status.CRAWLING
    finally:
        import gc
        gc.collect()
        try:
            if os.path.exists(db_path):
                os.unlink(db_path)
        except PermissionError:
            pass

def test_db_save_draft():
    db_path = _make_db_path()
    try:
        db = TaskDB(db_path)
        task_id = db.add("测试话题")
        db.save_draft(
            task_id,
            title="测试标题",
            content="测试内容",
            images=["/tmp/img1.jpg", "/tmp/img2.jpg"],
            refs=["参考1", "参考2"]
        )
        task = db.get(task_id)
        assert task.generated_title == "测试标题"
        assert task.generated_content == "测试内容"
        assert task.images == ["/tmp/img1.jpg", "/tmp/img2.jpg"]
        assert task.source_refs == ["参考1", "参考2"]
    finally:
        import gc
        gc.collect()
        try:
            if os.path.exists(db_path):
                os.unlink(db_path)
        except PermissionError:
            pass

def test_db_list_by_status():
    db_path = _make_db_path()
    try:
        db = TaskDB(db_path)
        id1 = db.add("话题1")
        id2 = db.add("话题2")
        id3 = db.add("话题3")
        db.update_status(id1, Status.REVIEW)
        db.update_status(id2, Status.REVIEW)
        db.update_status(id3, Status.CRAWLING)
        review_tasks = db.list_by_status(Status.REVIEW)
        assert len(review_tasks) == 2
        crawling_tasks = db.list_by_status(Status.CRAWLING)
        assert len(crawling_tasks) == 1
    finally:
        import gc
        gc.collect()
        try:
            if os.path.exists(db_path):
                os.unlink(db_path)
        except PermissionError:
            pass

def test_db_get_pending():
    db_path = _make_db_path()
    try:
        db = TaskDB(db_path)
        id1 = db.add("话题1")
        id2 = db.add("话题2")
        id3 = db.add("话题3")
        db.update_status(id1, Status.NEW)
        db.update_status(id2, Status.FAILED)
        db.update_status(id3, Status.REVIEW)
        pending = db.get_pending()
        assert len(pending) == 1
        pending_ids = [t.id for t in pending]
        assert id1 in pending_ids
        assert id2 not in pending_ids
        assert id3 not in pending_ids
    finally:
        import gc
        gc.collect()
        try:
            if os.path.exists(db_path):
                os.unlink(db_path)
        except PermissionError:
            pass
