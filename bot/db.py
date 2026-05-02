"""SQLite 任务队列"""
import sqlite3
import os
import json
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
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.execute("PRAGMA journal_mode=DELETE")  # 避免 Windows 文件锁
        return conn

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
            # 在连接关闭前将数据复制出来
            data = {k: row[k] for k in row.keys()}
        return self._data_to_task(data)

    def _data_to_task(self, data: dict) -> Task:
        """从字典数据构造 Task（在连接关闭后调用）"""
        return Task(
            id=data["id"],
            topic=data["topic"],
            status=Status(data["status"]),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            reference_notes=json.loads(data["reference_notes"] or "[]"),
            generated_title=data["generated_title"],
            generated_content=data["generated_content"],
            source_refs=json.loads(data["source_refs"] or "[]"),
            images=json.loads(data["images"] or "[]"),
            error_msg=data["error_msg"],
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
                    "UPDATE tasks SET status=?, updated_at=?, error_msg=NULL WHERE id=?",
                    (status.value, now, task_id)
                )
            conn.commit()

    def save_draft(self, task_id: int, title: str, content: str,
                   images: List[str] = None, refs: List[str] = None):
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
            # 在连接关闭前将所有行数据复制出来
            data_list = [{k: row[k] for k in row.keys()} for row in rows]
        return [self._data_to_task(data) for data in data_list]

    def get_pending(self) -> List[Task]:
        """获取所有需要继续处理的任务（NEW + CRAWLING + GENERATING + APPROVED）"""
        with self._get_conn() as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """SELECT * FROM tasks
                   WHERE status IN (?, ?, ?, ?)
                   ORDER BY created_at ASC""",
                (Status.NEW.value, Status.CRAWLING.value, Status.GENERATING.value,
                 Status.APPROVED.value)
            ).fetchall()
            data_list = [{k: row[k] for k in row.keys()} for row in rows]
        return [self._data_to_task(data) for data in data_list]

    def get_all(self) -> List[Task]:
        with self._get_conn() as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM tasks ORDER BY created_at DESC"
            ).fetchall()
            data_list = [{k: row[k] for k in row.keys()} for row in rows]
        return [self._data_to_task(data) for data in data_list]
