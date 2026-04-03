"""小红书爬虫 - 升级版（WheelEvent + 停滞检测 + 人类行为模拟）"""
import os
import sys
import time
import json
import yaml
from datetime import datetime
from pathlib import Path
from dataclasses import dataclass, field
import random

sys.stdout.reconfigure(encoding='utf-8')

from playwright.sync_api import sync_playwright

print("=" * 60)
print("小红书爬虫 - WheelEvent + 停滞检测版")
print("=" * 60)


def log(msg):
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] {msg}")
    sys.stdout.flush()


# ==================== 3. 滚动行为模拟 ====================

def smart_scroll(page, delta: int = None, speed: str = "normal"):
    """使用 WheelEvent 触发真实滚动（替代 mouse.wheel）

    原因：小红书评论区使用虚拟列表，监听 wheel 事件而非 scroll 事件
    """
    viewport = page.viewport_size
    viewport_height = viewport['height'] if viewport else 720

    if delta is None:
        # 根据速度计算滚动距离
        ratio = {"slow": 0.5, "normal": 0.7, "fast": 0.9}[speed]
        base_delta = viewport_height * ratio
        delta = max(400, int(base_delta + random.randint(-50, 50)))

    page.evaluate(f'''
        (delta) => {{
            const container = document.querySelector('.feeds-page')
                || document.querySelector('.note-scroller')
                || document.querySelector('.search-container')
                || document.documentElement;

            const wheelEvent = new WheelEvent('wheel', {{
                deltaY: delta,
                deltaMode: 0,  // 像素模式
                bubbles: true,
                cancelable: true,
                view: window
            }});
            container.dispatchEvent(wheelEvent);
        }}
    ''', delta)


def sprint_scroll(page, push_count: int = 5):
    """连续大幅滚动突破懒加载卡顿"""
    for _ in range(push_count):
        viewport = page.viewport_size
        viewport_height = viewport['height'] if viewport else 720
        delta = int(viewport_height * 1.5)  # 150% 视口高度
        smart_scroll(page, delta=delta, speed="fast")
        time.sleep(0.1)


@dataclass
class LoadState:
    """滚动停滞检测状态"""
    last_count: int = 0
    stagnant_checks: int = 0
    max_stagnant: int = 5  # 连续5次无进展就冲刺


def scroll_with_stagnation_detection(page, get_count_func, max_attempts: int = 20):
    """滚动 + 停滞检测 + 冲刺恢复

    Args:
        page: Playwright page
        get_count_func: 获取当前内容数量的函数
        max_attempts: 最大滚动次数
    """
    state = LoadState()

    for attempt in range(max_attempts):
        current_count = get_count_func()

        if current_count > state.last_count:
            # 有进展，重置计数
            state.last_count = current_count
            state.stagnant_checks = 0
        else:
            state.stagnant_checks += 1

        # 连续停滞，触发冲刺
        if state.stagnant_checks >= state.max_stagnant:
            log(f"    检测到停滞，执行冲刺滚动...")
            sprint_scroll(page, push_count=5)
            state.stagnant_checks = 0
        else:
            # 正常滚动
            speeds = ["slow", "normal", "fast"]
            speed = random.choice(speeds)
            smart_scroll(page, speed=speed)

        time.sleep(random.uniform(1.5, 2.5))

        if current_count >= get_count_func():  # 确认有新增
            break

    return get_count_func()


# ==================== 4. 鼠标行为模拟 ====================

async def hover_and_click_human(page, selector: str, timeout: int = 5000):
    """模拟人类点击行为：悬停 → 移动 → 点击"""
    element = page.locator(selector).first
    await element.wait_for(timeout=timeout)

    # 1. 平滑滚动到元素
    await element.evaluate('''() => {
        this.scrollIntoView({behavior: 'smooth', block: 'center'});
    }''')
    await page.wait_for_timeout(random.randint(300, 800))  # 思考时间

    # 2. 获取元素边界，计算随机点击位置（不是中心）
    box = await element.bounding_box()
    if box:
        x = box['x'] + box['width'] * random.uniform(0.3, 0.7)
        y = box['y'] + box['height'] * random.uniform(0.3, 0.7)

        # 3. 多步骤鼠标移动（不是瞬移）
        await page.mouse.move(x, y, steps=random.randint(5, 15))
        await page.wait_for_timeout(random.randint(100, 300))  # 悬停

        # 4. 点击
        await element.click()
        await page.wait_for_timeout(random.randint(500, 1200))  # 阅读时间


# ==================== 其他工具函数 ====================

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


# ==================== 爬取函数 ====================

def crawl_search_page(page, keyword: str, max_notes: int = 50) -> list:
    """爬取搜索结果页 - 使用 WheelEvent + 停滞检测"""
    log(f"搜索: {keyword}")

    search_url = f"https://www.xiaohongshu.com/search_result?keyword={keyword}&type=51"
    page.goto(search_url, wait_until="domcontentloaded")
    time.sleep(random.uniform(2, 4))

    all_notes = []
    seen_ids = set()

    # 初始化状态
    state = LoadState(max_stagnant=5)

    for scroll_round in range(20):  # 增加到20次
        # 获取当前笔记数量
        current_count = len(all_notes)

        # 使用 WheelEvent 滚动
        if state.stagnant_checks >= state.max_stagnant:
            log(f"  第{scroll_round + 1}次滚动，检测到停滞，执行冲刺...")
            sprint_scroll(page, push_count=5)
            state.stagnant_checks = 0
        else:
            speeds = ["slow", "normal", "fast"]
            speed = random.choice(speeds)
            smart_scroll(page, speed=speed)

        time.sleep(random.uniform(1.5, 2.5))

        # 从 __INITIAL_STATE__ 获取数据
        state_data = get_initial_state(page)
        if state_data and state_data.get('notes'):
            for note in state_data['notes']:
                note_id = note.get('id') or ''
                if note_id and note_id not in seen_ids:
                    seen_ids.add(note_id)
                    note['keyword'] = keyword
                    all_notes.append(note)
                    if note.get('displayTitle'):
                        log(f"  找到: {note['displayTitle'][:40]}")

        new_count = len(all_notes)

        # 停滞检测
        if new_count > state.last_count:
            state.last_count = new_count
            state.stagnant_checks = 0
        else:
            state.stagnant_checks += 1

        log(f"  第{scroll_round + 1}次滚动，累计 {new_count} 篇")

        # 检查风控
        risk = detect_risk(page)
        if risk != 'ok':
            log(f"  检测到风控: {risk}")
            if risk == 'captcha':
                break

        if new_count >= max_notes:
            break

        time.sleep(random.uniform(1, 2))

    return all_notes[:max_notes]


def main():
    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    ua = config.get("xhs", {}).get("user_agent",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36")

    storage_file = Path("xhs_storage_state.json")
    search_keywords = ["穿搭", "美妆", "美食"]

    os.makedirs("crawl_data", exist_ok=True)
    os.makedirs("crawl_data/images", exist_ok=True)

    with sync_playwright() as p:
        if not storage_file.exists():
            log("错误: 状态文件不存在! 请先运行 login_save_state.py")
            return

        need_refresh = ensure_fresh_login(storage_file, max_age_days=7)
        if need_refresh:
            log("状态文件已过期，请先运行 login_save_state.py")
            return

        log("使用已保存的状态文件...")

        browser = p.chromium.launch(
            headless=False,
            args=['--disable-blink-features=AutomationControlled', '--no-sandbox']
        )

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

            search_notes = crawl_search_page(page, keyword, max_notes=30)
            log(f"  发现 {len(search_notes)} 篇笔记")

            for i, note in enumerate(search_notes[:20]):
                note_url = note.get('url') or f"https://www.xiaohongshu.com/discovery/item/{note.get('id', '')}"
                log(f"  [{i+1}/{min(20, len(search_notes))}] {note_url[50:]}")

                basic_data = {
                    'id': note.get('id', ''),
                    'title': note.get('displayTitle', ''),
                    'type': note.get('type', ''),
                    'user': note.get('user', ''),
                    'userId': note.get('userId', ''),
                    'likes': note.get('likedCount', 0),
                    'collects': note.get('collectedCount', 0),
                    'comments': note.get('commentCount', 0),
                    'imageUrl': note.get('imageUrl', ''),
                    'keyword': keyword,
                    'url': note_url,
                    'quality': int(note.get('likedCount', 0) or 0) + int(note.get('collectedCount', 0) or 0) * 2,
                    'source': '__INITIAL_STATE__'
                }

                if basic_data.get('title'):
                    all_detailed_notes.append(basic_data)
                    log(f"    赞{basic_data.get('likes')} 藏{basic_data.get('collects')} | {basic_data.get('title', '')[:50]}")

                # 每篇保存一次
                with open("crawl_data/stealth_v2_latest.json", "w", encoding="utf-8") as f:
                    json.dump({"count": len(all_detailed_notes), "notes": all_detailed_notes}, f, ensure_ascii=False, indent=2)

                time.sleep(random.uniform(1, 2))

            time.sleep(random.uniform(3, 5))

        # 保存最终结果
        all_detailed_notes.sort(key=lambda x: x.get('quality', 0), reverse=True)

        log(f"\n保存结果: 共 {len(all_detailed_notes)} 篇")
        with open("crawl_data/stealth_v2_final.json", "w", encoding="utf-8") as f:
            json.dump({"count": len(all_detailed_notes), "notes": all_detailed_notes}, f, ensure_ascii=False, indent=2)

        log("\n高质量内容 TOP 20:")
        for i, note in enumerate(all_detailed_notes[:20]):
            log(f"  {i+1}. 赞{note.get('likes')} 藏{note.get('collects')} | {note.get('title', '')[:40]}")

        context.close()
        log("\n完成!")


if __name__ == "__main__":
    main()
