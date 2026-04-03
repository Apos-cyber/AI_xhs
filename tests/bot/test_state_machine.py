import pytest
from unittest.mock import MagicMock, patch
from datetime import datetime
from bot.models import Status, Task
from bot.state_machine import StateMachine

@pytest.fixture
def mock_deps():
    return {
        "crawler": MagicMock(),
        "generator": MagicMock(),
        "image_handler": MagicMock(),
        "publisher": MagicMock(),
    }

def test_new_task_transitions_to_crawling(mock_deps):
    sm = StateMachine(**mock_deps)
    task = Task(
        id=1, topic="美食", status=Status.NEW,
        created_at=datetime.now(), updated_at=datetime.now(),
        reference_notes=[]
    )
    result = sm.process(task)
    assert result.status == Status.CRAWLING

def test_crawling_transitions_to_generating(mock_deps):
    sm = StateMachine(**mock_deps)
    task = Task(
        id=1, topic="美食", status=Status.CRAWLING,
        created_at=datetime.now(), updated_at=datetime.now(),
        reference_notes=["note1", "note2"]
    )
    mock_deps["crawler"].crawl.return_value = ["note1", "note2", "note3"]
    result = sm.process(task)
    assert result.status == Status.GENERATING
    assert result.reference_notes == ["note1", "note2", "note3"]

def test_generating_transitions_to_review(mock_deps):
    sm = StateMachine(**mock_deps)
    task = Task(
        id=1, topic="美食", status=Status.GENERATING,
        created_at=datetime.now(), updated_at=datetime.now(),
        reference_notes=["note1"]
    )
    mock_deps["generator"].generate.return_value = {
        "title": "生成的标题",
        "content": "生成的内容",
        "refs": ["ref1"],
    }
    mock_deps["image_handler"].prepare_images.return_value = ["/tmp/img1.jpg"]
    result = sm.process(task)
    assert result.status == Status.REVIEW
    assert result.generated_title == "生成的标题"

def test_review_stays_review_without_approval(mock_deps):
    sm = StateMachine(**mock_deps)
    task = Task(
        id=1, topic="美食", status=Status.REVIEW,
        created_at=datetime.now(), updated_at=datetime.now(),
        reference_notes=[]
    )
    result = sm.process(task)
    assert result.status == Status.REVIEW

def test_approved_transitions_to_published(mock_deps):
    sm = StateMachine(**mock_deps)
    task = Task(
        id=1, topic="美食", status=Status.APPROVED,
        created_at=datetime.now(), updated_at=datetime.now(),
        reference_notes=[],
        generated_title="标题",
        generated_content="内容",
        images=["/tmp/img1.jpg"]
    )
    mock_deps["publisher"].publish_to_draft.return_value = True
    result = sm.process(task)
    assert result.status == Status.PUBLISHED
    mock_deps["publisher"].publish_to_draft.assert_called_once()

def test_crawling_on_crawl_error_transitions_to_failed(mock_deps):
    """CRAWLING 状态下爬取失败 -> FAILED"""
    sm = StateMachine(**mock_deps)
    task = Task(
        id=1, topic="美食", status=Status.CRAWLING,
        created_at=datetime.now(), updated_at=datetime.now(),
        reference_notes=[]
    )
    mock_deps["crawler"].crawl.side_effect = Exception("网络错误")
    result = sm.process(task)
    assert result.status == Status.FAILED
    assert "网络错误" in result.error_msg

def test_noop_for_unknown_status(mock_deps):
    sm = StateMachine(**mock_deps)
    task = Task(
        id=1, topic="美食", status=Status.PUBLISHED,
        created_at=datetime.now(), updated_at=datetime.now(),
        reference_notes=[]
    )
    result = sm.process(task)
    assert result.status == Status.PUBLISHED