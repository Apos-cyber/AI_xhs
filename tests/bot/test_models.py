import pytest
from datetime import datetime
from bot.models import Status, Task

def test_status_enum_values():
    assert Status.NEW == "NEW"
    assert Status.CRAWLING == "CRAWLING"
    assert Status.GENERATING == "GENERATING"
    assert Status.REVIEW == "REVIEW"
    assert Status.APPROVED == "APPROVED"
    assert Status.REJECTED == "REJECTED"
    assert Status.PUBLISHED == "PUBLISHED"
    assert Status.FAILED == "FAILED"

def test_task_creation():
    task = Task(
        id=1,
        topic="美食探店",
        status=Status.NEW,
        created_at=datetime.now(),
        updated_at=datetime.now(),
        reference_notes=[],
    )
    assert task.id == 1
    assert task.topic == "美食探店"
    assert task.status == Status.NEW
    assert task.generated_title is None
    assert task.images is None

def test_task_defaults():
    task = Task(
        id=1,
        topic="测试话题",
        status=Status.NEW,
        created_at=datetime.now(),
        updated_at=datetime.now(),
        reference_notes=[],
    )
    assert task.generated_title is None
    assert task.generated_content is None
    assert task.source_refs is None
    assert task.images is None
    assert task.error_msg is None
