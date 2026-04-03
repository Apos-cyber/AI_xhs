import pytest
import tempfile
import os
from datetime import datetime
from bot.models import Status, Task
from bot.db import TaskDB

def test_db_add_task():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    try:
        db = TaskDB(db_path)
        task_id = db.add("美食探店")
        assert task_id == 1
        task = db.get(task_id)
        assert task is not None
        assert task.topic == "美食探店"
        assert task.status == Status.NEW
    finally:
        os.unlink(db_path)

def test_db_update_status():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    try:
        db = TaskDB(db_path)
        task_id = db.add("测试话题")
        db.update_status(task_id, Status.CRAWLING)
        task = db.get(task_id)
        assert task.status == Status.CRAWLING
    finally:
        os.unlink(db_path)

def test_db_save_draft():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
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
        os.unlink(db_path)

def test_db_list_by_status():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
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
        os.unlink(db_path)

def test_db_get_pending():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    try:
        db = TaskDB(db_path)
        id1 = db.add("话题1")
        id2 = db.add("话题2")
        id3 = db.add("话题3")
        db.update_status(id1, Status.NEW)
        db.update_status(id2, Status.FAILED)
        db.update_status(id3, Status.REVIEW)
        pending = db.get_pending()
        assert len(pending) == 2
        pending_ids = [t.id for t in pending]
        assert id1 in pending_ids
        assert id2 in pending_ids
        assert id3 not in pending_ids
    finally:
        os.unlink(db_path)