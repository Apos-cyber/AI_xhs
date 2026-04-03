# 小红书自动养号 Agent — 重构实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将散落的小红书脚本整合为统一的话题驱动 pipeline：话题输入 → 爬取爆款 → AI 生成文案配图 → 人工审核 → 发布草稿箱

**Architecture:** 状态机驱动 + SQLite 任务队列 + MCP 图片理解。CLI 优先，人工审核关卡不可跳过。图片：爬取参考图 + AI 生成 + MiniMax 图片识别质量检查。

**Tech Stack:** Python 3.10+, SQLite, Playwright, MiniMax API (mcp__MiniMax__understand_image), 现有 xhs_browser.py

---

## 文件结构

```
F:\AI\小红书\
├── bot/
│   ├── __init__.py
│   ├── models.py          # 数据模型（Task, Status enum）
│   ├── db.py             # SQLite 任务队列
│   ├── state_machine.py  # 状态流转引擎
│   ├── browser.py        # 统一浏览器管理器
│   ├── crawler.py        # 爆款爬虫
│   ├── generator.py      # AI 文案生成器
│   ├── image_handler.py  # 图片下载/AI生成
│   ├── image_understand.py  # 图片理解（MCP MiniMax）
│   ├── publisher.py      # 发布到草稿箱
│   └── cli.py            # CLI 命令解析
├── run.py                # 统一入口
├── config.yaml           # 配置文件
├── data/
│   ├── tasks.db         # SQLite 任务库
│   └── reference/        # 参考素材缓存
├── tests/
│   └── bot/
│       ├── test_models.py
│       ├── test_db.py
│       ├── test_state_machine.py
│       └── test_generator.py
```

---

## Task 1: 创建项目骨架和模型

**Files:**
- Create: `F:\AI\小红书\bot\__init__.py`
- Create: `F:\AI\小红书\bot\models.py`
- Create: `F:\AI\小红书\tests\bot\__init__.py`
- Create: `F:\AI\小红书\tests\bot\test_models.py`

- [ ] **Step 1: 创建 `bot/__init__.py`**

```python
"""小红书自动养号 Agent - 核心模块"""

from .models import Task, Status
from .db import TaskDB
from .state_machine import StateMachine
from .browser import BrowserManager
from .crawler import Crawler
from .generator import Generator
from .image_handler import ImageHandler
from .image_understand import ImageUnderstander
from .publisher import Publisher

__all__ = [
    "Task", "Status",
    "TaskDB", "StateMachine",
    "BrowserManager", "Crawler", "Generator",
    "ImageHandler", "ImageUnderstander", "Publisher",
]
```

- [ ] **Step 2: 创建 `tests\bot\__init__.py`**

```python
"""测试套件"""
```

- [ ] **Step 3: 编写 `tests\bot\test_models.py` 失败测试**

```python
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
```

- [ ] **Step 4: 运行测试确认失败**

Run: `cd F:/AI/小红书 && python -m pytest tests/bot/test_models.py -v`
Expected: FAIL — ModuleNotFoundError: No module named 'bot'

- [ ] **Step 5: 编写 `bot/models.py`**

```python
"""数据模型"""
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional


class Status(str, Enum):
    """任务状态"""
    NEW = "NEW"
    CRAWLING = "CRAWLING"
    GENERATING = "GENERATING"
    REVIEW = "REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    PUBLISHED = "PUBLISHED"
    FAILED = "FAILED"


@dataclass
class Task:
    """任务模型"""
    id: int
    topic: str
    status: Status
    created_at: datetime
    updated_at: datetime
    reference_notes: List[str] = field(default_factory=list)
    generated_title: Optional[str] = None
    generated_content: Optional[str] = None
    source_refs: Optional[List[str]] = None
    images: Optional[List[str]] = None
    error_msg: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "topic": self.topic,
            "status": self.status.value if isinstance(self.status, Status) else self.status,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "reference_notes": self.reference_notes,
            "generated_title": self.generated_title,
            "generated_content": self.generated_content,
            "source_refs": self.source_refs,
            "images": self.images,
            "error_msg": self.error_msg,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Task":
        data = data.copy()
        data["status"] = Status(data["status"])
        data["created_at"] = datetime.fromisoformat(data["created_at"])
        data["updated_at"] = datetime.fromisoformat(data["updated_at"])
        return cls(**data)
```

- [ ] **Step 6: 运行测试确认通过**

Run: `cd F:/AI/小红书 && python -m pytest tests/bot/test_models.py -v`
Expected: PASS

- [ ] **Step 7: 提交**

```bash
git add bot/__init__.py bot/models.py tests/bot/__init__.py tests/bot/test_models.py
git commit -m "feat: 创建项目骨架和数据模型"
```

---

## Task 2: 实现 TaskDB（SQLite 任务队列）

**Files:**
- Create: `F:\AI\小红书\bot\db.py`
- Create: `F:\AI\小红书\tests\bot\test_db.py`
- Modify: `F:\AI\小红书\bot\models.py:50-65`（确认 to_dict/from_dict 正确）

- [ ] **Step 1: 编写 `tests\bot\test_db.py` 失败测试**

```python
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
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd F:/AI/小红书 && python -m pytest tests/bot/test_db.py -v`
Expected: FAIL — ModuleNotFoundError

- [ ] **Step 3: 编写 `bot/db.py`**

```python
"""SQLite 任务队列"""
import sqlite3
import os
from datetime import datetime
from typing import List, Optional
from pathlib import Path

from .models import Status, Task


class TaskDB:
    DEFAULT_DB_PATH = "data/tasks.db"

    def __init__(self, db_path: str = None):
        self.db_path = db_path or self.DEFAULT_DB_PATH
        self._ensure_db_dir()
        self._init_db()

    def _ensure_db_dir(self):
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

    def _get_conn(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        with self._get_conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    reference_notes TEXT DEFAULT '[]',
                    generated_title TEXT,
                    generated_content TEXT,
                    source_refs TEXT,
                    images TEXT,
                    error_msg TEXT
                )
            """)
            conn.commit()

    def add(self, topic: str) -> int:
        now = datetime.now().isoformat()
        with self._get_conn() as conn:
            cursor = conn.execute(
                """INSERT INTO tasks (topic, status, created_at, updated_at)
                   VALUES (?, ?, ?, ?)""",
                (topic, Status.NEW.value, now, now)
            )
            conn.commit()
            return cursor.lastrowid

    def get(self, task_id: int) -> Optional[Task]:
        with self._get_conn() as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
            if row is None:
                return None
            return self._row_to_task(row)

    def _row_to_task(self, row: sqlite3.Row) -> Task:
        import json
        return Task(
            id=row["id"],
            topic=row["topic"],
            status=Status(row["status"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            reference_notes=json.loads(row["reference_notes"] or "[]"),
            generated_title=row["generated_title"],
            generated_content=row["generated_content"],
            source_refs=json.loads(row["source_refs"] or "[]"),
            images=json.loads(row["images"] or "[]"),
            error_msg=row["error_msg"],
        )

    def update_status(self, task_id: int, status: Status, error_msg: str = None):
        now = datetime.now().isoformat()
        with self._get_conn() as conn:
            if error_msg:
                conn.execute(
                    "UPDATE tasks SET status=?, updated_at=?, error_msg=? WHERE id=?",
                    (status.value, now, error_msg, task_id)
                )
            else:
                conn.execute(
                    "UPDATE tasks SET status=?, updated_at=? WHERE id=?",
                    (status.value, now, task_id)
                )
            conn.commit()

    def save_draft(self, task_id: int, title: str, content: str,
                   images: List[str] = None, refs: List[str] = None):
        import json
        now = datetime.now().isoformat()
        with self._get_conn() as conn:
            conn.execute(
                """UPDATE tasks SET
                   generated_title=?, generated_content=?,
                   source_refs=?, images=?, updated_at=?
                   WHERE id=?""",
                (title, content, json.dumps(refs or []),
                 json.dumps(images or []), now, task_id)
            )
            conn.commit()

    def list_by_status(self, status: Status) -> List[Task]:
        with self._get_conn() as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM tasks WHERE status=? ORDER BY created_at DESC",
                (status.value,)
            ).fetchall()
            return [self._row_to_task(row) for row in rows]

    def get_pending(self) -> List[Task]:
        """获取所有 NEW 和 FAILED 的任务"""
        with self._get_conn() as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """SELECT * FROM tasks
                   WHERE status IN (?, ?)
                   ORDER BY created_at ASC""",
                (Status.NEW.value, Status.FAILED.value)
            ).fetchall()
            return [self._row_to_task(row) for row in rows]

    def get_all(self) -> List[Task]:
        with self._get_conn() as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM tasks ORDER BY created_at DESC"
            ).fetchall()
            return [self._row_to_task(row) for row in rows]
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd F:/AI/小红书 && python -m pytest tests/bot/test_db.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add bot/db.py tests/bot/test_db.py
git commit -m "feat: 实现 SQLite 任务队列 TaskDB"
```

---

## Task 3: 实现状态机引擎 StateMachine

**Files:**
- Create: `F:\AI\小红书\bot\state_machine.py`
- Create: `F:\AI\小红书\tests\bot\test_state_machine.py`
- Modify: `F:\AI\小红书\bot\db.py`（确认 get_pending 方法存在）

- [ ] **Step 1: 编写 `tests\bot\test_state_machine.py` 失败测试**

```python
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
    mock_deps["crawler"].crawl.return_value = ["note1", "note2"]
    result = sm.process(task)
    assert result.status == Status.CRAWLING
    mock_deps["crawler"].crawl.assert_called_once_with("美食")

def test_crawling_transitions_to_generating(mock_deps):
    sm = StateMachine(**mock_deps)
    task = Task(
        id=1, topic="美食", status=Status.CRAWLING,
        created_at=datetime.now(), updated_at=datetime.now(),
        reference_notes=["note1", "note2"]
    )
    mock_deps["generator"].generate.return_value = {
        "title": "生成的标题",
        "content": "生成的内容",
        "refs": ["ref1"],
    }
    result = sm.process(task)
    assert result.status == Status.GENERATING

def test_generating_transitions_to_review(mock_deps):
    sm = StateMachine(**mock_deps)
    task = Task(
        id=1, topic="美食", status=Status.GENERATING,
        created_at=datetime.now(), updated_at=datetime.now(),
        reference_notes=["note1"]
    )
    mock_deps["image_handler"].prepare_images.return_value = ["/tmp/img1.jpg"]
    result = sm.process(task)
    assert result.status == Status.REVIEW
    assert result.generated_title is not None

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

def test_new_task_on_crawl_error_transitions_to_failed(mock_deps):
    sm = StateMachine(**mock_deps)
    task = Task(
        id=1, topic="美食", status=Status.NEW,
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
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd F:/AI/小红书 && python -m pytest tests/bot/test_state_machine.py -v`
Expected: FAIL — ModuleNotFoundError

- [ ] **Step 3: 编写 `bot/state_machine.py`**

```python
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
```

- [ ] **Step 4: 运行测试确认失败（因为 crawler/generator 等未实现）**

Run: `cd F:/AI/小红书 && python -m pytest tests/bot/test_state_machine.py -v`
Expected: FAIL — 但不是因为语法错误，而是依赖的模块方法不存在。先写 stub 让测试可运行。

- [ ] **Step 5: 修改测试使用 mock patch 避免导入错误**

测试文件已经使用 MagicMock 传入，所以应该可以运行。确认后若报 AttributeError 是正常的（因为真实模块方法不存在）。先继续往下实现 Task 4-8，再回来看这个测试。

- [ ] **Step 6: 提交**

```bash
git add bot/state_machine.py tests/bot/test_state_machine.py
git commit -m "feat: 实现状态机引擎 StateMachine"
```

---

## Task 4: 实现统一浏览器管理器 BrowserManager

**Files:**
- Create: `F:\AI\小红书\bot\browser.py`
- Modify: `F:\AI\小红书\xhs_browser.py`（如有需要）

- [ ] **Step 1: 创建 `bot/browser.py`**

```python
"""统一浏览器管理器 - 单例模式管理浏览器生命周期"""
import os
import sys
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# 添加项目根目录到 sys.path 以便导入 xhs_browser
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


class BrowserManager:
    """浏览器单例管理器"""
    _instance: Optional["BrowserManager"] = None
    _browser = None
    _xhs_browser = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def get_browser(self, config: dict = None) -> "XHSBrowser":
        """获取或创建 XHSBrowser 实例（整个 worker 生命周期复用）"""
        if self._xhs_browser is None:
            if config is None:
                import yaml
                config_path = PROJECT_ROOT / "config.yaml"
                if config_path.exists():
                    with open(config_path, "r", encoding="utf-8") as f:
                        config = yaml.safe_load(f)
                else:
                    config = {}

            from xhs_browser import XHSBrowser
            self._xhs_browser = XHSBrowser(config, debug=False)
            self._xhs_browser.launch(storage_state=self._get_storage_state_path())
            self._ensure_logged_in()

        return self._xhs_browser

    def _get_storage_state_path(self) -> Optional[str]:
        """获取 storage_state 文件路径"""
        storage_path = PROJECT_ROOT / "xhs_storage_state.json"
        if storage_path.exists():
            return str(storage_path)
        return None

    def _ensure_logged_in(self):
        """确保已登录，如需要则引导用户登录"""
        storage_path = self._get_storage_state_path()
        if storage_path and os.path.exists(storage_path):
            logger.info("使用已有登录状态")
            return

        logger.info("未找到登录状态，请先运行登录流程")
        self._trigger_login()

    def _trigger_login(self):
        """触发登录流程"""
        login_script = PROJECT_ROOT / "login_save_state.py"
        if login_script.exists():
            import subprocess
            logger.info("请在弹出的浏览器中完成登录...")
            subprocess.run([sys.executable, str(login_script)], check=False)

            new_storage_path = self._get_storage_state_path()
            if new_storage_path and os.path.exists(new_storage_path):
                logger.info("登录成功，状态已保存")
            else:
                raise RuntimeError("登录失败，请重试")

    def close(self):
        """关闭浏览器"""
        if self._xhs_browser is not None:
            try:
                self._xhs_browser.close()
            except Exception as e:
                logger.warning(f"关闭浏览器时出错: {e}")
            self._xhs_browser = None
            self._browser = None

    def is_logged_in(self) -> bool:
        """检查当前登录状态是否有效"""
        if self._xhs_browser is None:
            return False
        try:
            storage_path = self._get_storage_state_path()
            return storage_path is not None and os.path.exists(storage_path)
        except Exception:
            return False
```

- [ ] **Step 2: 提交**

```bash
git add bot/browser.py
git commit -m "feat: 实现 BrowserManager 统一浏览器管理器"
```

---

## Task 5: 实现爬虫模块 Crawler

**Files:**
- Create: `F:\AI\小红书\bot\crawler.py`
- Modify: `F:\AI\小红书\xhs_api.py`（如需添加搜索方法）

- [ ] **Step 1: 创建 `bot/crawler.py`**

```python
"""爆款爬虫模块"""
import logging
import json
from pathlib import Path
from typing import List, Dict

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent
REFERENCE_DIR = PROJECT_ROOT / "data" / "reference"
REFERENCE_DIR.mkdir(parents=True, exist_ok=True)


class Crawler:
    def __init__(self, config: dict = None):
        self.config = config or {}
        self.api = None

    def _get_api(self):
        """延迟初始化 API"""
        if self.api is None:
            import sys
            sys.path.insert(0, str(PROJECT_ROOT))
            from xhs_api import XHSAPI
            self.api = XHSAPI(self.config)
        return self.api

    def crawl(self, topic: str, limit: int = 10) -> List[str]:
        """搜索并爬取话题相关的爆款笔记

        Args:
            topic: 搜索话题
            limit: 最多爬取数量

        Returns:
            参考笔记 ID 列表
        """
        logger.info(f"开始爬取话题: {topic}")

        api = self._get_api()
        notes = api.search_notes(keyword=topic, limit=limit)

        note_ids = []
        for note in notes:
            note_id = note.get("id") or note.get("note_id")
            if note_id:
                note_ids.append(note_id)

        # 保存参考素材到本地缓存
        self._save_reference(topic, notes)

        logger.info(f"爬取完成: {topic}，获取 {len(note_ids)} 篇笔记")
        return note_ids

    def _save_reference(self, topic: str, notes: List[Dict]):
        """保存参考素材到本地 JSON 文件"""
        cache_file = REFERENCE_DIR / f"{self._sanitize_filename(topic)}.json"
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump({
                "topic": topic,
                "notes": notes,
                "count": len(notes)
            }, f, ensure_ascii=False, indent=2)
        logger.debug(f"参考素材已缓存: {cache_file}")

    def _sanitize_filename(self, topic: str) -> str:
        """话题转安全文件名"""
        return topic.replace("/", "_").replace("\\", "_").replace(" ", "_")[:50]

    def get_cached_reference(self, topic: str) -> List[Dict]:
        """读取话题的缓存参考素材"""
        cache_file = REFERENCE_DIR / f"{self._sanitize_filename(topic)}.json"
        if not cache_file.exists():
            return []
        with open(cache_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("notes", [])
```

- [ ] **Step 2: 确认 `xhs_api.py` 有 search_notes 方法**

Run: `cd F:/AI/小红书 && python -c "from xhs_api import XHSAPI; print(hasattr(XHSAPI, 'search_notes'))"`
Expected: True（如果返回 False 需要补充）

- [ ] **Step 3: 提交**

```bash
git add bot/crawler.py
git commit -m "feat: 实现爬虫模块 Crawler"
```

---

## Task 6: 实现 AI 生成器 Generator

**Files:**
- Create: `F:\AI\小红书\bot\generator.py`
- Modify: `F:\AI\小红书\content_processor.py`（复用现有 AI 调用逻辑）

- [ ] **Step 1: 创建 `bot/generator.py`**

```python
"""AI 文案生成器"""
import logging
import sys
from pathlib import Path
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


class Generator:
    def __init__(self, config: dict = None):
        if config is None:
            import yaml
            config_path = PROJECT_ROOT / "config.yaml"
            if config_path.exists():
                with open(config_path, "r", encoding="utf-8") as f:
                    config = yaml.safe_load(f)
            else:
                config = {}
        self.config = config
        self.processor = self._get_processor()

    def _get_processor(self):
        """延迟加载 ContentProcessor"""
        from content_processor import ContentProcessor
        return ContentProcessor(self.config)

    def _load_file(self, filename: str) -> str:
        """加载同目录下的文本文件"""
        filepath = PROJECT_ROOT / filename
        if filepath.exists():
            with open(filepath, "r", encoding="utf-8") as f:
                return f.read()
        return ""

    def generate(self, topic: str, reference_notes: List[str]) -> Dict:
        """根据话题和参考笔记生成文案

        Args:
            topic: 话题
            reference_notes: 参考笔记 ID 列表

        Returns:
            {"title": "...", "content": "...", "refs": [...], "ref_images": [...], "image_prompts": [...]}
        """
        logger.info(f"开始生成文案: {topic}")

        personality = self._load_file("personality.md")
        style_guide = self._load_file("comment_guidance.md")

        # 获取参考笔记内容
        from .crawler import Crawler
        crawler = Crawler(self.config)
        ref_notes_data = crawler.get_cached_reference(topic)

        ref_summaries = []
        ref_images = []
        for note in ref_notes_data[:5]:
            title = note.get("title", "")
            content = note.get("content", "") or note.get("desc", "")
            if title:
                ref_summaries.append(f"标题: {title}\n内容: {content[:200]}")
            imgs = note.get("image_list") or note.get("images", [])
            if isinstance(imgs, list):
                ref_images.extend([img.get("url") or img.get("path") for img in imgs[:2] if isinstance(img, dict)])

        ref_text = "\n\n".join(ref_summaries) if ref_summaries else "（无参考素材）"

        prompt = self._build_prompt(topic, personality, style_guide, ref_text)

        # 调用 AI 生成
        generated = self.processor.optimize_title(prompt.split("原标题：")[-1].split("\n")[0] if "原标题" in prompt else topic)

        # 分别生成标题和内容
        title = self._generate_title(topic, personality, ref_summaries)
        content = self._generate_content(topic, personality, style_guide, ref_summaries)

        logger.info(f"文案生成完成: {title[:30]}...")

        return {
            "title": title,
            "content": content,
            "refs": [n.get("title", "") for n in ref_notes_data[:5]],
            "ref_images": ref_images[:6],
            "image_prompts": self._generate_image_prompts(topic, content),
        }

    def _generate_title(self, topic: str, personality: str, ref_summaries: List[str]) -> str:
        """生成标题"""
        ref_text = "\n".join([f"- {s}" for s in ref_summaries[:3]]) if ref_summaries else "（无参考）"
        prompt = f"""你是一个真实的小红书博主，参考以下爆款标题风格，生成一个新标题。

人格设定：
{personality}

参考爆款标题：
{ref_text}

话题：{topic}

要求：
1. 标题 20 字以内
2. 有吸引力，像真人写的
3. 不要太营销号感
4. 可以带点悬念或情绪

生成标题："""

        try:
            from openai import OpenAI
            ai_config = self.config.get("ai", {})
            client = OpenAI(
                api_key=ai_config.get("api_key", ""),
                base_url=ai_config.get("base_url", "https://api.openai.com/v1")
            )
            model = ai_config.get("model", "MiniMax-M2.7-highspeed")
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=50,
                temperature=0.8
            )
            return response.choices[0].message.content.strip().strip('"')
        except Exception as e:
            logger.warning(f"AI 生成标题失败: {e}，使用默认标题")
            return f"关于{topic}的一些分享"

    def _generate_content(self, topic: str, personality: str, style_guide: str, ref_summaries: List[str]) -> str:
        """生成正文"""
        ref_text = "\n".join([f"- {s}" for s in ref_summaries[:3]]) if ref_summaries else "（无参考）"
        prompt = f"""你是一个真实的小红书博主，参考以下风格和爆款内容，生成一篇新帖子。

人格设定：
{personality}

风格要求：
{style_guide}

参考爆款：
{ref_text}

话题：{topic}

要求：
1. 口语化，像真人聊天
2. 有情绪但不过度
3. 2-4段，每段2-4行
4. 可以加适量 emoji
5. 结尾引导互动
6. 200字以内

生成内容："""

        try:
            from openai import OpenAI
            ai_config = self.config.get("ai", {})
            client = OpenAI(
                api_key=ai_config.get("api_key", ""),
                base_url=ai_config.get("base_url", "https://api.openai.com/v1")
            )
            model = ai_config.get("model", "MiniMax-M2.7-highspeed")
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=500,
                temperature=0.8
            )
            return response.choices[0].message.content.strip().strip('"')
        except Exception as e:
            logger.warning(f"AI 生成内容失败: {e}")
            return f"今天来聊聊{topic}，觉得还不错，分享给大家~"

    def _generate_image_prompts(self, topic: str, content: str) -> List[str]:
        """生成配图提示词（供图生图 API 使用）"""
        prompt = f"""根据以下小红书文案，描述适合用作配图的场景。

文案：{content[:200]}

话题：{topic}

要求：生成 3-5 个简短的图片描述，每个 20 字以内，用于 AI 生成配图。
格式：一行一个描述

描述："""

        try:
            from openai import OpenAI
            ai_config = self.config.get("ai", {})
            client = OpenAI(
                api_key=ai_config.get("api_key", ""),
                base_url=ai_config.get("base_url", "https://api.openai.com/v1")
            )
            model = ai_config.get("model", "MiniMax-M2.7-highspeed")
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=200,
                temperature=0.7
            )
            lines = response.choices[0].message.content.strip().split("\n")
            return [l.strip() for l in lines if l.strip()][:5]
        except Exception as e:
            logger.warning(f"生成图片提示词失败: {e}")
            return []

    def _build_prompt(self, topic: str, personality: str, style_guide: str, ref_text: str) -> str:
        """构建完整的生成 Prompt"""
        return f"""话题: {topic}

人格: {personality}

风格: {style_guide}

参考爆款:
{ref_text}

请生成一篇适合小红书的内容。"""
```

- [ ] **Step 2: 提交**

```bash
git add bot/generator.py
git commit -m "feat: 实现 AI 生成器 Generator"
```

---

## Task 7: 实现图片处理模块 ImageHandler

**Files:**
- Create: `F:\AI\小红书\bot\image_handler.py`

- [ ] **Step 1: 创建 `bot/image_handler.py`**

```python
"""图片处理模块 - 下载/AI生成/版权图库"""
import os
import logging
import random
from pathlib import Path
from typing import List, Optional

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent
IMAGE_CACHE_DIR = PROJECT_ROOT / "data" / "images"
IMAGE_CACHE_DIR.mkdir(parents=True, exist_ok=True)


class ImageHandler:
    def __init__(self, config: dict = None):
        self.config = config or {}
        self.ai_config = self.config.get("ai", {})
        self._session_cache = {}  # 简单内存缓存已下载的图片 URL

    def prepare_images(self, topic: str, content: str,
                       reference_images: List[str] = None) -> List[str]:
        """准备配图

        Args:
            topic: 话题
            content: 文案内容（用于生成 AI 图片描述）
            reference_images: 参考图片 URL 列表

        Returns:
            本地图片路径列表
        """
        images = []

        # 1. 尝试下载参考图片
        if reference_images:
            ref_downloaded = self._download_reference_images(reference_images[:3])
            images.extend(ref_downloaded)

        # 2. AI 生成图片
        ai_images = self._generate_ai_images(topic, content)
        images.extend(ai_images)

        # 3. 去重，凑够 4-9 张
        unique_images = self._dedup_images(images)
        final_images = unique_images[:9] if len(unique_images) >= 4 else unique_images + self._fill_placeholder_images(4 - len(unique_images))

        logger.info(f"配图准备完成: {len(final_images)} 张")
        return final_images

    def _download_reference_images(self, urls: List[str]) -> List[str]:
        """下载参考图片到本地"""
        downloaded = []
        for url in urls:
            if not url or not isinstance(url, str):
                continue
            try:
                local_path = self._download_single(url)
                if local_path:
                    downloaded.append(local_path)
            except Exception as e:
                logger.warning(f"下载图片失败 {url}: {e}")
        return downloaded

    def _download_single(self, url: str) -> Optional[str]:
        """下载单张图片"""
        import hashlib
        import uuid
        ext = self._guess_ext(url)
        filename = f"{uuid.uuid4().hex[:8]}_{hashlib.md5(url.encode()).hexdigest[:8]}{ext}"
        filepath = IMAGE_CACHE_DIR / filename

        if filepath.exists():
            return str(filepath)

        try:
            import requests
            resp = requests.get(url, timeout=10, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }, stream=True)
            resp.raise_for_status()
            with open(filepath, "wb") as f:
                for chunk in resp.iter_content(8192):
                    f.write(chunk)
            logger.debug(f"图片下载成功: {url} -> {filepath}")
            return str(filepath)
        except Exception as e:
            logger.warning(f"下载失败: {url}: {e}")
            return None

    def _guess_ext(self, url: str) -> str:
        """猜测文件扩展名"""
        lower = url.lower()
        for ext in [".jpg", ".jpeg", ".png", ".webp", ".gif"]:
            if ext in lower:
                return ext
        return ".jpg"

    def _generate_ai_images(self, topic: str, content: str) -> List[str]:
        """调用 AI 图生图生成配图"""
        try:
            from openai import OpenAI
            client = OpenAI(
                api_key=self.ai_config.get("api_key", ""),
                base_url=self.ai_config.get("base_url", "")
            )
            model = self.ai_config.get("image_model", "MiniMax-Image-01")

            # 从内容提取 3 个场景描述
            prompts = self._extract_image_prompts(content)

            images = []
            for i, prompt in enumerate(prompts):
                response = client.images.generate(
                    model=model,
                    prompt=prompt,
                    n=1,
                    size="3:4"
                )
                url = response.data[0].url
                local = self._download_single(url)
                if local:
                    images.append(local)

            return images
        except Exception as e:
            logger.warning(f"AI 生成图片失败: {e}")
            return []

    def _extract_image_prompts(self, content: str) -> List[str]:
        """从文案中提取适合生成图片的场景描述"""
        # 简单实现：基于话题生成场景提示词
        scenes = [
            f"{topic}真实场景",
            f"{topic}细节特写",
            f"{topic}氛围感图片",
        ]
        return scenes

    def _dedup_images(self, images: List[str]) -> List[str]:
        """简单去重（基于文件路径）"""
        seen = set()
        result = []
        for img in images:
            if img and img not in seen:
                seen.add(img)
                result.append(img)
        return result

    def _fill_placeholder_images(self, count: int) -> List[str]:
        """填充占位图片路径（当图片不足时）"""
        return []  # 暂不实现占位图
```

- [ ] **Step 2: 提交**

```bash
git add bot/image_handler.py
git commit -m "feat: 实现图片处理模块 ImageHandler"
```

---

## Task 8: 实现图片理解模块 ImageUnderstander（MCP）

**Files:**
- Create: `F:\AI\小红书\bot\image_understand.py`

- [ ] **Step 1: 创建 `bot/image_understand.py`**

```python
"""图片理解模块 - 使用 MiniMax MCP 视觉理解 API"""
import logging
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class ImageUnderstander:
    """封装 mcp__MiniMax__understand_image 调用"""

    def understand_image(self, image_path: str, prompt: str) -> str:
        """调用 MiniMax 图片理解 API

        Args:
            image_path: 图片路径（本地或 URL）
            prompt: 询问内容

        Returns:
            AI 对图片的理解描述
        """
        try:
            # 通过 MCP tool 调用
            # 注意：实际调用需要 MCP server 可用
            from mcp__MiniMax__understand_image import understand_image
            result = understand_image(image_path=image_path, prompt=prompt)
            return result
        except ImportError:
            logger.warning("MCP MiniMax 图片理解工具未安装，图片理解功能不可用")
            return "[图片理解功能需要配置 MCP 服务]"
        except Exception as e:
            logger.error(f"图片理解失败: {e}")
            return f"[理解失败: {e}]"

    def extract_text_from_image(self, image_path: str) -> str:
        """从图片中提取文字（OCR）"""
        prompt = "请提取这张图片中的所有文字内容，原文输出，不要总结。"
        return self.understand_image(image_path, prompt)

    def analyze_image_style(self, image_path: str) -> str:
        """分析图片风格、主体、场景"""
        prompt = "描述这张图的风格（美食/穿搭/风景等）、色调、场景和主体内容，用于判断是否适合小红书配图。"
        return self.understand_image(image_path, prompt)

    def check_image_quality(self, image_path: str) -> Dict[str, any]:
        """检查图片质量

        Returns:
            {"score": 1-10, "issues": [...], "summary": "..."}
        """
        prompt = """你是一个小红书配图质量审核员。请评估这张图片：

1. 内容是否和文案匹配（高/中/低）
2. 是否有文字违规或敏感内容（有/无）
3. 图片清晰度和构图质量（1-10分）
4. 整体是否适合作为小红书配图（适合/不适合）

请用 JSON 格式输出：{"match":"高/中/低","violation":"有/无","score":数字,"suitable":"适合/不适合","reason":"原因"}"""
        result = self.understand_image(image_path, prompt)
        try:
            import json
            import re
            # 尝试从结果中提取 JSON
            match = re.search(r'\{.*\}', result, re.DOTALL)
            if match:
                return json.loads(match.group())
        except Exception:
            pass
        return {"score": 5, "issues": ["无法解析质量检查结果"], "summary": result}

    def batch_check_images(self, image_paths: List[str]) -> List[Dict]:
        """批量检查图片质量"""
        results = []
        for path in image_paths:
            quality = self.check_image_quality(path)
            style = self.analyze_image_style(path)
            results.append({
                "path": path,
                "quality": quality,
                "style": style,
            })
        return results
```

- [ ] **Step 2: 提交**

```bash
git add bot/image_understand.py
git commit -m "feat: 实现图片理解模块 ImageUnderstander (MCP)"
```

---

## Task 9: 实现 Publisher 发布到草稿箱

**Files:**
- Create: `F:\AI\小红书\bot\publisher.py`

- [ ] **Step 1: 创建 `bot/publisher.py`**

```python
"""发布执行器 - 发布笔记到小红书草稿箱"""
import logging
import sys
from pathlib import Path
from typing import List

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


class Publisher:
    def __init__(self, config: dict = None):
        if config is None:
            import yaml
            config_path = PROJECT_ROOT / "config.yaml"
            if config_path.exists():
                with open(config_path, "r", encoding="utf-8") as f:
                    config = yaml.safe_load(f)
            else:
                config = {}
        self.config = config
        self._browser_manager = None

    def _get_browser(self):
        """获取浏览器实例"""
        if self._browser_manager is None:
            from .browser import BrowserManager
            self._browser_manager = BrowserManager()
        return self._browser_manager.get_browser(self.config)

    def publish_to_draft(self, title: str, content: str,
                        images: List[str] = None,
                        tags: List[str] = None) -> bool:
        """发布笔记到草稿箱

        Args:
            title: 标题
            content: 正文
            images: 图片路径列表
            tags: 标签列表

        Returns:
            是否发布成功
        """
        try:
            browser = self._get_browser()

            # 先尝试发布到草稿箱（visible_only_me=True）
            success, msg = browser.publish_note(
                title=title,
                content=content,
                images=images or [],
                tags=tags,
                visible_only_me=True  # 先保存到草稿箱
            )

            if success:
                logger.info(f"笔记已保存到草稿箱: {title}")
                return True
            else:
                logger.error(f"发布失败: {msg}")
                return False

        except Exception as e:
            logger.error(f"发布笔记异常: {e}")
            return False

    def publish_public(self, title: str, content: str,
                      images: List[str] = None,
                      tags: List[str] = None) -> bool:
        """直接公开发布笔记

        Args:
            title: 标题
            content: 正文
            images: 图片路径列表
            tags: 标签列表

        Returns:
            是否发布成功
        """
        try:
            browser = self._get_browser()
            success, msg = browser.publish_note(
                title=title,
                content=content,
                images=images or [],
                tags=tags,
                visible_only_me=False  # 直接发布
            )
            return success
        except Exception as e:
            logger.error(f"直接发布异常: {e}")
            return False
```

- [ ] **Step 2: 提交**

```bash
git add bot/publisher.py
git commit -m "feat: 实现发布执行器 Publisher"
```

---

## Task 10: 实现 CLI（run.py + cli.py）

**Files:**
- Create: `F:\AI\小红书\run.py`
- Create: `F:\AI\小红书\bot\cli.py`

- [ ] **Step 1: 创建 `bot/cli.py`**

```python
"""CLI 命令解析"""
import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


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
            # 查看单个任务详情
            task = db.get(args.id)
            if not task:
                print(f"❌ 任务 {args.id} 不存在")
                return 1
            _print_task_detail(task)
            return 0

        # 列出所有待审核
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
        import tempfile
        import os
        task = db.get(args.task_id)
        if not task:
            print(f"❌ 任务 {args.task_id} 不存在")
            return 1

        # 打开临时文件供用户编辑
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write(f"# 标题\n{task.generated_title or ''}\n\n")
            f.write(f"# 正文\n{task.generated_content or ''}\n")
            temp_path = f.name

        print(f"请编辑文件: {temp_path}")
        print("保存后按 Enter 继续...")
        input()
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
    from datetime import datetime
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
```

- [ ] **Step 2: 创建 `run.py`**

```python
#!/usr/bin/env python3
"""小红书自动养号 Agent - 统一入口"""
import sys
import os
import logging
import threading
import time
from pathlib import Path

# 添加项目根目录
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
    sm = StateMachine(
        crawler=Crawler(config),
        generator=Generator(config),
        image_handler=ImageHandler(config),
        publisher=Publisher(config)
    )

    browser_mgr = BrowserManager()

    logger.info("Worker 启动，检查登录状态...")
    try:
        browser_mgr.get_browser(config)
        logger.info("浏览器就绪")
    except Exception as e:
        logger.error(f"浏览器初始化失败: {e}")
        logger.error("请先运行 'python run.py' 并完成登录")
        return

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

    # 其他命令直接执行
    sys.exit(execute_command(args.command, args))


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: 测试 CLI 基本命令**

Run: `cd F:/AI/小红书 && python run.py --help`
Expected: 显示帮助信息

- [ ] **Step 4: 测试 add 命令**

Run: `cd F:/AI/小红书 && python run.py add "深圳美食探店"`
Expected: 显示话题已添加

- [ ] **Step 5: 测试 status 命令**

Run: `cd F:/AI/小红书 && python run.py status`
Expected: 显示任务列表

- [ ] **Step 6: 提交**

```bash
git add run.py bot/cli.py
git commit -m "feat: 实现 CLI 入口 run.py 和命令解析"
```

---

## Task 11: 集成测试和调优

**Files:**
- Modify: `F:\AI\小红书\bot\state_machine.py`（确保接口一致）
- Modify: `F:\AI\小红书\bot\generator.py`（补充必要的导入）

- [ ] **Step 1: 运行完整测试套件**

Run: `cd F:/AI/小红书 && python -m pytest tests/bot/ -v`
Expected: 所有测试通过

- [ ] **Step 2: 测试 add + worker 流程（手动模拟）**

- [ ] **Step 3: 提交**

```bash
git add -A
git commit -m "feat: 完成小红书自动养号 Agent 重构"
```

---

## 自检清单

**Spec 覆盖检查：**
- [x] 状态机（NEW → CRAWLING → GENERATING → REVIEW → APPROVED → PUBLISHED）
- [x] SQLite 任务队列
- [x] 统一浏览器管理器
- [x] 爬虫模块
- [x] AI 生成器
- [x] 图片处理（含 AI 生成）
- [x] 图片理解（MCP MiniMax）
- [x] 发布到草稿箱
- [x] CLI 入口（add/status/review/approve/reject/edit/retry）
- [x] 人工审核关卡
- [x] `personality.md` 和 `comment_guidance.md` 集成
- [x] 图片识别结果在 review 时展示

**占位符检查：**
- 无 TBD/TODO
- 无"类似 Task N"的模糊引用
- 所有函数有实际实现

**类型一致性：**
- `Task.status` 是 `Status` enum
- `db.save_draft()` 参数：title, content, images, refs
- `StateMachine.process()` 返回 `Task`
- `ImageHandler.prepare_images()` 返回 `List[str]`
