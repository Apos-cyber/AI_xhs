"""小红书爬虫 - 使用 __INITIAL_STATE__ 提取完整数据"""
import os
import sys
import time
import json
import yaml
from datetime import datetime
from pathlib import Path
import random

sys.stdout.reconfigure(encoding='utf-8')

from playwright.sync_api import sync_playwright

print("=" * 60)
print("小红书爬虫 - __INITIAL_STATE__ 版")
print("=" * 60)


def log(msg):
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] {msg}")
    sys.stdout.flush()


def ensure_fresh_login(storage_file: Path, max_age_days: int = 7) -> bool:
    """如果状态文件超过指定天数，删除并重新登录"""
    if storage_file.exists():
        age_days = (time.time() - storage_file.stat().st_mtime) / 86400
        if age_days > max_age_days:
            log(f"状态文件已存在 {age_days:.1f} 天，删除并重新登录")
            storage_file.unlink()
            return True
        else:
            log(f"使用已有的状态文件 ({age_days:.1f} 天前创建)")
            return False
    return True


def login_and_save_state(page, storage_file: Path):
    """引导用户登录并保存完整状态"""
    log("请在浏览器中完成登录...")
    log("登录完成后按 Enter 保存状态...")

    page.goto("https://www.xiaohongshu.com", wait_until="domcontentloaded")

    # 等待用户手动登录并按 Enter
    try:
        input()  # 阻塞等待用户按 Enter
    except EOFError:
        log("非交互模式，请在另一终端运行或手动保存状态")
        # 等待一段时间让用户操作
        log("等待 60 秒...")
        time.sleep(60)

    log("保存登录状态...")
    page.context.storage_state(path=str(storage_file))
    log("状态已保存!")


def get_initial_state(page):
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
                    // 获取图片 URL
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
                        displayTitle: nc.displayTitle || '',
                        type: nc.type || 'normal',
                        user: nc.user?.nickname || '',
                        userId: nc.user?.userId || '',
                        likedCount: nc.interactInfo?.likedCount || 0,
                        collectedCount: nc.interactInfo?.collectedCount || 0,
                        commentCount: nc.interactInfo?.commentCount || 0,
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


def unwrap_vue_reactive(obj):
    """解包 Vue 3 reactive 对象"""
    if isinstance(obj, dict):
        if '_value' in obj and len(obj) == 1:
            return obj['_value']
        if '__v_isRef' in obj:
            return obj['value'] if 'value' in obj else obj['_value']
        return {k: unwrap_vue_reactive(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [unwrap_vue_reactive(item) for item in obj]
    return obj


def extract_note_data_from_state(state):
    """从 __INITIAL_STATE__ 提取笔记完整数据"""
    notes = []

    if not state:
        return notes

    # 尝试从不同位置提取笔记数据
    # 位置1: noteDetailMap
    note_map = state.get('note', {}).get('noteDetailMap', {})
    for note_id, note_data in note_map.items():
        note = unwrap_vue_reactive(note_data)
        if isinstance(note, dict) and note.get('note'):
            notes.append(note['note'])

    # 位置2: user 相关
    if not notes:
        user_map = state.get('user', {})
        for user_id, user_data in user_map.items():
            if isinstance(user_data, dict):
                notes.extend(unwrap_vue_reactive(user_data).get('notes', []))

    return notes


def extract_search_notes_from_state(state):
    """从搜索页 __INITIAL_STATE__ 提取笔记列表"""
    notes = []

    if not state:
        return notes

    # 搜索结果通常在 search 或 note 节点下
    search_data = state.get('search', {})
    if isinstance(search_data, dict):
        # 提取 generalNotes 或 items
        for key in ['generalNotes', 'items', 'notes', 'searchResult']:
            items = search_data.get(key, [])
            if isinstance(items, list) and items:
                notes.extend(unwrap_vue_reactive(items))

    return notes


def detect_risk(page) -> str:
    """检测是否被风控"""
    captcha_selectors = [
        '.captcha-container', '.verify-container', '[class*="captcha"]',
        '#captcha', '.security-verify'
    ]
    for selector in captcha_selectors:
        if page.query_selector(selector):
            return 'captcha'

    content = page.content()
    rate_limit_keywords = ['操作太频繁', '请稍后再试', '访问过于频繁', '账号异常']
    for keyword in rate_limit_keywords:
        if keyword in content:
            return 'rate_limit'

    return 'ok'


def crawl_search_page(page, keyword: str, max_notes: int = 50) -> list:
    """爬取搜索结果页"""
    log(f"搜索: {keyword}")

    search_url = f"https://www.xiaohongshu.com/search_result?keyword={keyword}&type=51"
    page.goto(search_url, wait_until="domcontentloaded")
    time.sleep(random.uniform(2, 4))

    all_notes = []
    seen_ids = set()

    for scroll_round in range(8):
        # 滚动加载
        page.mouse.wheel(0, random.randint(400, 700))
        time.sleep(random.uniform(1.5, 2.5))

        # 从 __INITIAL_STATE__ 获取搜索结果
        state = get_initial_state(page)
        if state and state.get('notes'):
            for note in state['notes']:
                note_id = note.get('id') or ''
                if note_id and note_id not in seen_ids:
                    seen_ids.add(note_id)
                    note['keyword'] = keyword
                    all_notes.append(note)
                    if note.get('displayTitle'):
                        log(f"  找到: {note['displayTitle'][:40]}")

        log(f"  第{scroll_round + 1}次滚动，累计 {len(all_notes)} 篇")

        # 检查风控
        risk = detect_risk(page)
        if risk != 'ok':
            log(f"  检测到风控: {risk}")
            if risk == 'captcha':
                break

        if len(all_notes) >= max_notes:
            break

        time.sleep(random.uniform(1, 2))

    return all_notes[:max_notes]


def crawl_note_detail(page, note_url: str, keyword: str) -> dict:
    """爬取笔记详情页 - 使用 __INITIAL_STATE__"""
    try:
        page.goto(note_url, wait_until="domcontentloaded", timeout=20)
        time.sleep(random.uniform(2, 4))

        # 等待数据加载
        for _ in range(3):
            page.mouse.wheel(0, random.randint(200, 400))
            time.sleep(0.5)

        # 检查风控
        risk = detect_risk(page)
        if risk != 'ok':
            log(f"    风控检测: {risk}")

        # 方法1: 从 __INITIAL_STATE__ 获取完整数据
        state = get_initial_state(page)
        if state:
            notes = extract_note_data_from_state(state)
            if notes:
                note = notes[0]
                return {
                    'noteId': note.get('noteId', ''),
                    'title': note.get('title', ''),
                    'desc': note.get('desc', ''),
                    'content': note.get('content', ''),
                    'author': note.get('user', {}).get('nickname', '') if isinstance(note.get('user'), dict) else '',
                    'authorId': note.get('user', {}).get('userId', '') if isinstance(note.get('user'), dict) else '',
                    'likes': note.get('interactInfo', {}).get('likedCount', 0) if isinstance(note.get('interactInfo'), dict) else 0,
                    'collects': note.get('interactInfo', {}).get('collectedCount', 0) if isinstance(note.get('interactInfo'), dict) else 0,
                    'comments': note.get('interactInfo', {}).get('commentCount', 0) if isinstance(note.get('interactInfo'), dict) else 0,
                    'tags': note.get('tagList', []),
                    'images': [img.get('urlDefault', img.get('url', '')) for img in note.get('imageList', []) if isinstance(img, dict)],
                    'timestamp': note.get('time', note.get('createTime', 0)),
                    'keyword': keyword,
                    'quality': calculate_quality(note),
                    'url': note_url,
                    'source': '__INITIAL_STATE__'
                }

        # 方法2: DOM 兜底
        data = page.evaluate("""
            () => {
                let text = document.body.innerText;

                let likes = 0, collects = 0, comments = 0;
                const likeMatch = text.match(/赞[^\\d]*?([\\d万]+)/);
                if (likeMatch) {
                    likes = likeMatch[1].includes('万') ? parseFloat(likeMatch[1]) * 10000 : parseInt(likeMatch[1]);
                }
                const collectMatch = text.match(/收藏[^\\d]*?([\\d万]+)/);
                if (collectMatch) {
                    collects = collectMatch[1].includes('万') ? parseFloat(collectMatch[1]) * 10000 : parseInt(collectMatch[1]);
                }
                const commentMatch = text.match(/评论[^\\d]*?([\\d万]+)/);
                if (commentMatch) {
                    comments = commentMatch[1].includes('万') ? parseFloat(commentMatch[1]) * 10000 : parseInt(commentMatch[1]);
                }

                const images = [];
                document.querySelectorAll('img').forEach(img => {
                    const src = img.src || img.dataset?.src || '';
                    if (src && !src.includes('avatar') && !src.includes('user') && src.length > 100) {
                        images.push(src);
                    }
                });

                const tags = [];
                document.querySelectorAll('.tag, [class*="tag"]').forEach(t => {
                    const tag = t.innerText?.trim() || '';
                    if (tag && (tag.startsWith('#') || tag.length < 20)) {
                        tags.push(tag);
                    }
                });

                return {
                    title: document.querySelector('meta[property="og:title"]')?.content || '',
                    desc: document.querySelector('meta[property="og:description"]')?.content || '',
                    author: document.querySelector('.author-name, .user-name')?.innerText || '',
                    likes: Math.floor(likes),
                    collects: Math.floor(collects),
                    comments: Math.floor(comments),
                    images,
                    tags,
                    quality: Math.floor(likes + collects * 2 + comments * 3)
                };
            }
        """)

        if data:
            data['keyword'] = keyword
            data['url'] = note_url
            data['source'] = 'DOM'

        return data

    except Exception as e:
        log(f"    详情失败: {e}")
        return None


def calculate_quality(note: dict) -> int:
    """计算笔记质量分数"""
    interact = note.get('interactInfo', {}) if isinstance(note.get('interactInfo'), dict) else {}
    likes = interact.get('likedCount', 0) or 0
    collects = interact.get('collectedCount', 0) or 0
    comments = interact.get('commentCount', 0) or 0
    return likes + collects * 2 + comments * 3


def main():
    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    ua = config.get("xhs", {}).get("user_agent",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36")

    storage_file = Path("xhs_storage_state.json")
    search_keywords = ["穿搭", "美妆", "美食", "健身", "家居", "ootd", "护肤"]

    os.makedirs("crawl_data", exist_ok=True)
    os.makedirs("crawl_data/images", exist_ok=True)

    with sync_playwright() as p:
        # 检查状态文件是否存在
        if not storage_file.exists():
            log("错误: 状态文件不存在!")
            log("请先运行: python login_save_state.py")
            log("完成登录后再运行此脚本")
            return

        # 检查是否需要刷新状态
        need_refresh = ensure_fresh_login(storage_file, max_age_days=7)

        if need_refresh:
            log("状态文件已过期，请先运行: python login_save_state.py 重新登录")
            return

        log("使用已保存的状态文件...")

        # 启动浏览器
        browser = p.chromium.launch(
            headless=False,
            args=['--disable-blink-features=AutomationControlled', '--no-sandbox']
        )

        # 用 new_context 支持 storage_state
        context = browser.new_context(
            user_agent=ua,
            viewport={"width": 1280, "height": 720},
            storage_state=str(storage_file)
        )

        page = context.new_page()

        # 验证登录
        page.goto("https://www.xiaohongshu.com", wait_until="domcontentloaded")
        time.sleep(3)

        page_text = page.inner_text("body")[:200]
        if "手机号" in page_text:
            log("登录失败，请重新运行")
            context.close()
            return

        log("登录成功，开始爬取...")

        all_detailed_notes = []

        for keyword in search_keywords:
            log(f"\n{'=' * 50}")
            log(f"爬取关键词: {keyword}")

            # 搜索
            search_notes = crawl_search_page(page, keyword, max_notes=30)
            log(f"  发现 {len(search_notes)} 篇笔记")

            # 详情
            for i, note in enumerate(search_notes[:20]):
                note_url = note.get('url') or f"https://www.xiaohongshu.com/discovery/item/{note.get('id', '')}"
                log(f"  [{i+1}/{min(20, len(search_notes))}] {note_url[50:]}")

                # 从 __INITIAL_STATE__ 获取的数据已包含基本信息
                basic_data = {
                    'id': note.get('id', ''),
                    'title': note.get('displayTitle', ''),
                    'desc': note.get('desc', ''),
                    'type': note.get('type', ''),
                    'user': note.get('user', ''),
                    'userId': note.get('userId', ''),
                    'likes': note.get('likedCount', 0),
                    'collects': note.get('collectedCount', 0),
                    'comments': note.get('commentCount', 0),
                    'imageUrl': note.get('imageUrl', ''),
                    'images': [note.get('imageUrl', '')] if note.get('imageUrl') else [],
                    'keyword': keyword,
                    'url': note_url,
                    'quality': int(note.get('likedCount', 0) or 0) + int(note.get('collectedCount', 0) or 0) * 2,
                    'source': '__INITIAL_STATE__'
                }

                if basic_data.get('title'):
                    all_detailed_notes.append(basic_data)
                    log(f"    [__INITIAL_STATE__] 赞{basic_data.get('likes')} 藏{basic_data.get('collects')} | {basic_data.get('title', '')[:50]}")

                    # 下载图片
                    if basic_data.get('imageUrl'):
                        try:
                            img_data = page.context.request.get(basic_data['imageUrl'])
                            if img_data.status == 200:
                                ext = basic_data['imageUrl'].split('.')[-1].split('?')[0][:4]
                                if ext not in ['jpg', 'jpeg', 'png', 'webp']:
                                    ext = 'jpg'
                                img_path = f"crawl_data/images/{basic_data['id']}.{ext}"
                                with open(img_path, 'wb') as f:
                                    f.write(img_data.body())
                                basic_data['saved_images'] = [img_path]
                        except Exception as e:
                            pass

                # 每篇笔记处理完就保存一次
                with open("crawl_data/initial_state_latest.json", "w", encoding="utf-8") as f:
                    json.dump({"count": len(all_detailed_notes), "notes": all_detailed_notes}, f, ensure_ascii=False, indent=2)

                time.sleep(random.uniform(1, 2))

            # 定期保存
            if len(all_detailed_notes) % 20 == 0:
                with open(f"crawl_data/initial_state_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", "w", encoding="utf-8") as f:
                    json.dump({"count": len(all_detailed_notes), "notes": all_detailed_notes}, f, ensure_ascii=False, indent=2)

            time.sleep(random.uniform(3, 5))

        # 保存结果
        all_detailed_notes.sort(key=lambda x: x.get('quality', 0), reverse=True)

        log(f"\n保存结果: 共 {len(all_detailed_notes)} 篇")
        with open(f"crawl_data/initial_state_final.json", "w", encoding="utf-8") as f:
            json.dump({"count": len(all_detailed_notes), "notes": all_detailed_notes}, f, ensure_ascii=False, indent=2)

        # 统计来源
        source_counts = {}
        for note in all_detailed_notes:
            src = note.get('source', 'unknown')
            source_counts[src] = source_counts.get(src, 0) + 1
        log(f"数据来源统计: {source_counts}")

        log("\n高质量内容 TOP 20:")
        for i, note in enumerate(all_detailed_notes[:20]):
            title = note.get('title') or note.get('desc', '')[:40]
            src = note.get('source', '?')
            log(f"  {i+1}. [{src}] 赞{note.get('likes')} 藏{note.get('collects')} | {title}")

        context.close()
        log("\n完成!")


if __name__ == "__main__":
    main()
