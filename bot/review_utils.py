"""Helpers for storing and reading review artifacts."""
import json
from pathlib import Path
from typing import Dict, List


def topic_dir(topic: str) -> Path:
    path = Path("data") / topic
    path.mkdir(parents=True, exist_ok=True)
    return path


def review_report_path(topic: str) -> Path:
    return topic_dir(topic) / "image_review.json"


def style_check_path(topic: str) -> Path:
    return topic_dir(topic) / "style_check.json"


def save_review_report(topic: str, report: List[Dict]) -> None:
    path = review_report_path(topic)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)


def load_review_report(topic: str) -> List[Dict]:
    path = review_report_path(topic)
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_style_check(topic: str, style_check: Dict) -> None:
    path = style_check_path(topic)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(style_check, f, ensure_ascii=False, indent=2)


def load_style_check(topic: str) -> Dict:
    path = style_check_path(topic)
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)
