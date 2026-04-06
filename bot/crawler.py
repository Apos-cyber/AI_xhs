"""爆款爬虫模块 - 使用 Playwright 爬取网页版搜索结果"""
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
        self.api = None  # 保留，旧方法未删除

    def _get_page(self):
        """从 BrowserManager 获取 Playwright Page"""
        if self.browser_manager is None:
            from .browser import BrowserManager
            self.browser_manager = BrowserManager()
        return self.browser_manager.get_page()

    def crawl(self, topic: str, limit: int = 10) -> List[str]:
        """使用 Playwright 爬取话题相关的爆款笔记

        Args:
            topic: 搜索话题
            limit: 最多爬取数量

        Returns:
            参考笔记 ID 列表
        """
        logger.info(f"开始爬取话题: {topic}")

        try:
            page = self._get_page()

            # 访问搜索结果页
            search_url = f"https://www.xiaohongshu.com/search_result?keyword={topic}"
            logger.info(f"访问: {search_url}")
            page.goto(search_url, wait_until="domcontentloaded", timeout=30000)

            # 等待页面加载
            time.sleep(3)

            # 滚动页面加载更多内容（通常需要滚动触发懒加载）
            for _ in range(3):
                self._human_scroll(page)
                time.sleep(2)

            # 提取笔记数据
            notes = self._extract_notes(page, limit)
            logger.info(f"爬取完成: {topic}，获取 {len(notes)} 篇笔记")

            # 保存到缓存
            self._save_reference(topic, notes)

            # 返回笔记 ID 列表
            note_ids = []
            for note in notes:
                note_id = note.get("id") or note.get("note_id")
                if note_id:
                    note_ids.append(note_id)

            return note_ids

        except Exception as e:
            logger.error(f"爬取失败: {e}")
            raise

    def _human_scroll(self, page):
        """模拟人类滚动"""
        scroll_amount = random.randint(300, 800)
        page.mouse.wheel(0, scroll_amount)
        time.sleep(random.uniform(0.5, 1.5))

    def _extract_notes(self, page, limit: int = 10) -> List[Dict]:
        """从页面提取笔记数据"""
        notes = []

        # 小红书搜索结果页的笔记卡片选择器
        # 尝试多种可能的选择器
        selectors = [
            '.feeds-page .note-item',
            '.search-result .note-card',
            '[class*="note-item"]',
            '[class*="feeds"] > div',
            '.container .item',
        ]

        for selector in selectors:
            try:
                items = page.locator(selector)
                count = items.count()
                if count > 0:
                    logger.info(f"使用选择器 '{selector}' 找到 {count} 个元素")
                    for i in range(min(count, limit)):
                        try:
                            item = items.nth(i)
                            note = self._extract_single_note(item)
                            if note:
                                notes.append(note)
                        except Exception as e:
                            logger.debug(f"提取笔记 {i} 失败: {e}")
                            continue
                    if notes:
                        break
            except Exception:
                continue

        # 如果上述选择器都没找到，尝试通用方法
        if not notes:
            notes = self._extract_notes_fallback(page, limit)

        return notes

    def _extract_single_note(self, item) -> Dict:
        """从单个卡片元素提取笔记信息"""
        try:
            # 提取标题
            title = ""
            for sel in ['[class*="title"]', '.title', '[class*="name"]']:
                try:
                    el = item.locator(sel).first
                    if el.count() > 0:
                        title = el.text_content() or ""
                        if title.strip():
                            break
                except Exception:
                    continue

            # 提取笔记链接
            link = ""
            for sel in ['a[href*="/discovery/item/"]', 'a[href*="/user/profile/"]', 'a']:
                try:
                    el = item.locator(sel).first
                    if el.count() > 0:
                        href = el.get_attribute("href") or ""
                        if "/discovery/item/" in href:
                            link = href if href.startswith("http") else f"https://www.xiaohongshu.com{href}"
                            break
                        elif "/user/profile/" in href and "xsec_source" in href:
                            # 格式: /user/profile/{userId}/{noteId}?xsec_token=xxx
                            parts = href.split("/")
                            # noteId 在 userId 之后
                            idx = -1
                            for j, p in enumerate(parts):
                                if p and not p.startswith("?"):
                                    idx = j
                            if idx >= 0 and idx + 1 < len(parts):
                                note_id_part = parts[idx + 1].split("?")[0]
                                link = f"https://www.xiaohongshu.com/explore/{note_id_part}"
                                break
                except Exception:
                    continue

            # 提取 ID 从链接
            note_id = ""
            if link:
                if "/discovery/item/" in link:
                    import re
                    m = re.search(r'/discovery/item/([a-zA-Z0-9]+)', link)
                    if m:
                        note_id = m.group(1)

            # 提取描述/正文
            desc = ""
            for sel in ['[class*="desc"]', '[class*="content"]', '[class*="text"]', '.desc']:
                try:
                    el = item.locator(sel).first
                    if el.count() > 0:
                        desc = el.text_content() or ""
                        if desc.strip():
                            break
                except Exception:
                    continue

            if title or note_id:
                return {
                    "id": note_id,
                    "title": title.strip() if title else "",
                    "content": desc.strip() if desc else "",
                    "link": link,
                }
        except Exception as e:
            logger.debug(f"提取单条笔记失败: {e}")
        return None

    def _extract_notes_fallback(self, page, limit: int) -> List[Dict]:
        """备用提取方法：直接在页面 HTML 里搜索笔记 ID 模式"""
        notes = []
        try:
            import re
            html = page.content()

            # 匹配 /discovery/item/xxxxx 模式
            pattern = r'/discovery/item/([a-zA-Z0-9]+)'
            matches = re.findall(pattern, html)
            seen = set()
            for m in matches[:limit]:
                if m not in seen:
                    seen.add(m)
                    notes.append({
                        "id": m,
                        "title": "",
                        "content": "",
                        "link": f"https://www.xiaohongshu.com/explore/{m}"
                    })
            logger.info(f"备用提取方法找到 {len(notes)} 篇笔记")
        except Exception as e:
            logger.debug(f"备用提取失败: {e}")
        return notes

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
