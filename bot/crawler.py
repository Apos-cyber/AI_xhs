"""爆款爬虫模块 - 使用 Playwright 从 __INITIAL_STATE__ 提取数据"""
import logging
import json
import time
import random
from pathlib import Path
from typing import List, Dict

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent
REFERENCE_DIR = PROJECT_ROOT / "data" / "reference"
REFERENCE_DIR.mkdir(parents=True, exist_ok=True)


class Crawler:
    def __init__(self, config: dict = None, browser_manager=None):
        self.config = config or {}
        self.browser_manager = browser_manager

    def _get_page(self):
        """获取一个新页面（避免复用已损坏的共享页面）"""
        if self.browser_manager is None:
            from .browser import BrowserManager
            self.browser_manager = BrowserManager()
        return self.browser_manager.new_page()

    def _get_initial_state(self, page):
        """从 __INITIAL_STATE__ 提取搜索结果数据"""
        return page.evaluate("""
            () => {
                try {
                    const state = window.__INITIAL_STATE__;
                    if (!state || !state.search || !state.search.feeds) {
                        return { notes: [] };
                    }
                    const feeds = state.search.feeds._rawValue || [];
                    const notes = [];
                    feeds.forEach(item => {
                        if (!item.noteCard) return;
                        const nc = item.noteCard;
                        let imageUrl = '';
                        if (nc.imageList && nc.imageList[0]) {
                            const img = nc.imageList[0];
                            if (img.infoList && img.infoList[0]) {
                                imageUrl = img.infoList[0].url || img.infoList[0].urlDefault || '';
                            }
                            if (!imageUrl) {
                                imageUrl = img.url || img.urlDefault || '';
                            }
                        }
                        notes.push({
                            id: item.id,
                            displayTitle: nc.displayTitle || nc.title || '',
                            type: nc.type || 'normal',
                            user: nc.user?.nickname || '',
                            likedCount: nc.interactInfo?.likedCount || 0,
                            collectedCount: nc.interactInfo?.collectedCount || 0,
                            imageUrl: imageUrl,
                            url: `https://www.xiaohongshu.com/discovery/item/${item.id}`
                        });
                    });
                    return { notes };
                } catch (e) {
                    return { notes: [], error: e.message };
                }
            }
        """)

    def crawl(self, topic: str, limit: int = 10) -> List[str]:
        """使用 Playwright 爬取话题相关的爆款笔记

        Args:
            topic: 搜索话题
            limit: 最多爬取数量

        Returns:
            参考笔记 ID 列表
        """
        logger.info(f"开始爬取话题: {topic}")
        max_attempts = 3
        last_error = None
        search_url = f"https://www.xiaohongshu.com/search_result?keyword={topic}&type=51"

        for attempt in range(1, max_attempts + 1):
            page = None
            try:
                page = self._get_page()
                logger.info(f"访问: {search_url} (尝试 {attempt}/{max_attempts})")
                page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
                time.sleep(random.uniform(2, 4))

                all_notes = []
                seen = set()

                for scroll_round in range(8):
                    self._human_scroll(page)
                    time.sleep(random.uniform(1.5, 2.5))

                    state = self._get_initial_state(page)
                    if state and state.get('notes'):
                        for note in state['notes']:
                            note_id = note.get('id', '')
                            if note_id and note_id not in seen:
                                seen.add(note_id)
                                all_notes.append(note)
                                if note.get('displayTitle'):
                                    logger.debug(f"  找到: {note['displayTitle'][:40]}")

                    logger.info(f"  第{scroll_round + 1}次滚动，累计 {len(all_notes)} 篇笔记")
                    if len(all_notes) >= limit:
                        break

                notes = all_notes[:limit]
                logger.info(f"爬取完成: {topic}，获取 {len(notes)} 篇笔记")
                self._save_reference(topic, notes)
                return [n['id'] for n in notes if n.get('id')]
            except Exception as e:
                last_error = e
                logger.warning(f"爬取尝试 {attempt}/{max_attempts} 失败: {e}")
                time.sleep(1.0 + attempt * 0.5)
            finally:
                try:
                    if page and not page.is_closed():
                        page.close()
                except Exception:
                    pass

        logger.error(f"爬取失败: {last_error}")
        raise last_error

    def _human_scroll(self, page):
        """模拟人类滚动（WheelEvent 触发虚拟列表）"""
        viewport = page.viewport_size
        viewport_height = viewport['height'] if viewport else 720
        delta = int(viewport_height * 0.7) + random.randint(-50, 50)
        delta = max(300, delta)

        page.evaluate(f"""
            (delta) => {{
                const container = document.querySelector('.feeds-page')
                    || document.querySelector('.note-scroller')
                    || document.documentElement;
                const wheelEvent = new WheelEvent('wheel', {{
                    deltaY: delta,
                    deltaMode: 0,
                    bubbles: true,
                    cancelable: true,
                    view: window
                }});
                container.dispatchEvent(wheelEvent);
            }}
        """, delta)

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
