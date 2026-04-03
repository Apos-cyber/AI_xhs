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
