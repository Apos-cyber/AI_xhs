import os
import tempfile
import uuid
from pathlib import Path

from bot.image_handler import ImageHandler


class ImageProvider:
    image_model = "gpt-image-1"

    def generate_image(self, prompt, model=None):
        return b"fake-image"

    def generate_json(self, *args, **kwargs):
        return ["门头", "菜品", "室内环境"]


def _make_temp_root():
    path = Path(tempfile.gettempdir()) / f"xhs_test_{os.getpid()}_{uuid.uuid4().hex[:8]}"
    path.mkdir(parents=True, exist_ok=True)
    return path


def test_prepare_images_skips_generation_when_reference_is_enough(monkeypatch):
    handler = ImageHandler(config={"ai": {"min_images": 3}}, provider=ImageProvider())
    generated = []

    monkeypatch.setattr(handler, "_download_to_topic_folder", lambda topic, notes: ["a.png", "b.png", "c.png"])
    monkeypatch.setattr(handler, "_generate_ai_images", lambda topic, content, needed=0: generated.append(needed) or [])
    monkeypatch.setattr(handler, "_organize_images", lambda topic, images: images)

    result = handler.prepare_images("话题", "内容", reference_notes=[{"imageUrl": "x"}])
    assert result == ["a.png", "b.png", "c.png"]
    assert generated == []


def test_prepare_images_generates_when_reference_is_insufficient(monkeypatch):
    handler = ImageHandler(config={"ai": {"min_images": 3}}, provider=ImageProvider())
    tmp_root = _make_temp_root()
    topic_dir = tmp_root / "话题"
    topic_dir.mkdir()

    monkeypatch.setattr("bot.image_handler.PROJECT_ROOT", tmp_root)
    monkeypatch.setattr(handler, "_download_to_topic_folder", lambda topic, notes: ["a.png"])
    monkeypatch.setattr(handler, "_organize_images", lambda topic, images: images)

    result = handler.prepare_images("话题", "内容", reference_notes=[{"imageUrl": "x"}])
    assert len(result) >= 3
    assert any(Path(path).name == "ai_generated_1.png" for path in result)
