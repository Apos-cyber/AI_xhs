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
        notes = api.search_notes(keyword=topic, page_size=limit)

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
