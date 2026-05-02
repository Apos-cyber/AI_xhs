"""小红书热议内容分析 + AI观点发布"""
import os
import sys
import json
import time
import random
from datetime import datetime
from pathlib import Path
import re

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from playwright.sync_api import sync_playwright
import yaml
import requests

# 读取 personality.md
def load_personality():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(base_dir, 'personality.md'), 'r', encoding='utf-8') as f:
        return f.read()

# 读取 comment_guidance.md
def load_style_guide():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(base_dir, 'comment_guidance.md'), 'r', encoding='utf-8') as f:
        return f.read()

def load_config():
    with open("config.yaml", 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


# ====== 爬虫部分 ======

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
                        likedCount: nc.interactInfo?.likedCount || 0,
                        collectedCount: nc.interactInfo?.collectedCount || 0,
                        commentCount: nc.interactInfo?.commentCount || 0,
                        imageUrl: imageUrl,
                    });
                });
                return { notes };
            } catch (e) {
                return { notes: [], error: e.message };
            }
        }
    """)


def crawl_by_keywords(storage_file, keywords, scrolls=5):
    """爬取多个关键词的热门内容"""
    results = []

    pw = sync_playwright().start()
    b = pw.chromium.launch(headless=False, slow_mo=50)
    ctx = b.new_context(viewport={'width': 1280, 'height': 720}, storage_state=storage_file)
    page = ctx.new_page()

    for keyword in keywords:
        print(f"\n搜索关键词: {keyword}")
        search_url = f"https://www.xiaohongshu.com/search_result?keyword={keyword}&type=51"
        page.goto(search_url, wait_until="domcontentloaded")
        time.sleep(random.uniform(2, 3))

        seen_ids = set()
        for scroll_round in range(scrolls):
            page.mouse.wheel(0, random.randint(400, 700))
            time.sleep(random.uniform(1.5, 2.5))

            state = get_initial_state(page)
            if state and state.get('notes'):
                for note in state['notes']:
                    note_id = note.get('id', '')
                    if note_id and note_id not in seen_ids:
                        seen_ids.add(note_id)
                        note['keyword'] = keyword
                        results.append(note)
                        print(f"  找到: {note.get('displayTitle', '')[:40]}")

            print(f"  第{scroll_round + 1}次滚动，累计 {len(results)} 篇")
            time.sleep(random.uniform(1, 2))

        # 间隔
        time.sleep(random.uniform(2, 4))

    b.close()
    pw.stop()
    return results


def analyze_content(notes):
    """分析爬取的内容，发现规律"""
    print("\n" + "=" * 60)
    print("内容分析")
    print("=" * 60)

    # 按评论数排序（热议程度）
    sorted_notes = sorted(notes, key=lambda x: int(x.get('commentCount', 0) or 0), reverse=True)

    print(f"\n总笔记数: {len(notes)}")

    # 统计关键词分布
    keyword_count = {}
    for note in notes:
        kw = note.get('keyword', '')
        keyword_count[kw] = keyword_count.get(kw, 0) + 1
    print(f"\n关键词分布: {keyword_count}")

    # 找出热议笔记
    hot_notes = sorted_notes[:10]
    print(f"\n热议笔记TOP10:")
    for i, note in enumerate(hot_notes):
        print(f"  {i+1}. [{note.get('keyword')}] {note.get('displayTitle', '')[:40]}")
        print(f"     点赞:{note.get('likedCount')} 评论:{note.get('commentCount')} 收藏:{note.get('collectedCount')}")

    # 分析规律
    patterns = []

    # 1. 看哪些关键词的评论/点赞比最高（互动率高）
    keyword_stats = {}
    for note in notes:
        kw = note.get('keyword', '')
        if kw not in keyword_stats:
            keyword_stats[kw] = {'total_comments': 0, 'total_likes': 0, 'count': 0}
        keyword_stats[kw]['total_comments'] += int(note.get('commentCount', 0) or 0)
        keyword_stats[kw]['total_likes'] += int(note.get('likedCount', 0) or 0)
        keyword_stats[kw]['count'] += 1

    print(f"\n关键词互动分析:")
    for kw, stats in sorted(keyword_stats.items(), key=lambda x: x[1]['total_comments']/max(x[1]['count'], 1), reverse=True):
        avg_comments = stats['total_comments'] / max(stats['count'], 1)
        print(f"  {kw}: 平均评论{avg_comments:.1f}条/篇")

    # 2. 分析热议话题的共同特点
    high_engagement = [n for n in notes if int(n.get('commentCount', 0) or 0) > 50]
    print(f"\n高评论(>50)笔记数: {len(high_engagement)}")

    # 提取话题关键词
    topics = {}
    for note in high_engagement:
        title = note.get('displayTitle', '')
        # 简单提取标题中的关键词
        words = re.findall(r'[\u4e00-\u9fa5]{2,}', title)
        for w in words:
            if len(w) > 1:
                topics[w] = topics.get(w, 0) + 1

    hot_topics = sorted(topics.items(), key=lambda x: x[1], reverse=True)[:15]
    print(f"\n热议话题关键词: {[t[0] for t in hot_topics]}")

    return {
        'sorted_notes': sorted_notes,
        'hot_notes': hot_notes,
        'keyword_stats': keyword_stats,
        'hot_topics': hot_topics,
        'total': len(notes)
    }


# ====== AI生成部分 ======

def generate_content_with_ai(analysis, config, personality, style_guide):
    """用AI生成研究报告内容"""
    api_key = config.get('ai', {}).get('api_key', '')
    base_url = config.get('ai', {}).get('base_url', '')

    from openai import OpenAI
    client = OpenAI(api_key=api_key, base_url=base_url)

    hot_topics = analysis.get('hot_topics', [])[:10]
    topics_text = '\n'.join([f"- {t[0]} ({t[1]}次)" for t in hot_topics])

    prompt = f"""你是小红书博主，兼社会科学研究员。

{personality}

{style_guide}

# 研究背景
我在小红书爬取了{analysis.get('total', 0)}篇热门帖子进行分析。

# 最热议的话题
{topics_text}

# 分析要求
1. 根据以上数据，发现2-3个有趣的社会规律
2. 用简洁有力的方式表达你的观点
3. 语言要像真人，不要AI味
4. 可以带点自嘲或幽默
5. 结尾要能引发讨论

# 输出格式
标题：12-18字，简短有力，能引发好奇（注意：这是微博/帖子标题，不是markdown标题，不要加#号）
正文：（300-500字，分段清晰）

直接输出内容，不要分析过程。
"""

    try:
        response = client.chat.completions.create(
            model="MiniMax-M2.7-highspeed",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.8,
            max_tokens=800
        )
        content = response.choices[0].message.content.strip()
        print(f"\nAI生成内容:\n{content}")
        return content
    except Exception as e:
        print(f"AI生成失败: {e}")
        return None


def generate_image(prompt, output_path, config):
    """用 MiniMax image-01 生成图片"""
    api_key = config.get('ai', {}).get('api_key', '')
    url = f"{config.get('ai', {}).get('base_url', '')}/image_generation"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": "image-01",
        "prompt": prompt,
    }

    try:
        print(f"  生图中...")
        response = requests.post(url, headers=headers, json=payload, timeout=120)
        if response.status_code == 200:
            data = response.json()
            if data.get("data") and data["data"].get("image_urls"):
                image_url = data["data"]["image_urls"][0]
                print(f"  下载图片...")
                resp = requests.get(image_url, timeout=30)
                if resp.status_code == 200:
                    with open(output_path, 'wb') as f:
                        f.write(resp.content)
                    print(f"  图片已保存: {output_path}")
                    return output_path
    except Exception as e:
        print(f"  图片生成失败: {e}")
    return None


# ====== 发布部分 ======

def publish_with_browser(content_text, image_path, storage_file, config):
    """用浏览器发布到小红书"""
    from xhs_browser import XHSBrowser
    import yaml

    with XHSBrowser(config, debug=True) as browser:
        # 使用 storage_state
        browser.close()

        import playwright
        pw = playwright.sync_playwright().start()
        b = pw.chromium.launch(headless=False, slow_mo=50)
        ctx = b.new_context(viewport={'width': 1280, 'height': 720}, storage_state=storage_file)
        page = ctx.new_page()

        # 去创作中心
        page.goto("https://creator.xiaohongshu.com", wait_until="domcontentloaded")
        time.sleep(3)

        # 点击发布笔记
        try:
            publish_btn = page.locator('text=发布笔记, text=创作中心')
            if publish_btn.count() > 0:
                publish_btn.first.click()
                time.sleep(2)
        except:
            pass

        # 切换到图文模式
        page.goto("https://creator.xiaohongshu.com/publish/pc", wait_until="domcontentloaded")
        time.sleep(3)

        print("请手动上传图片和填写内容...")
        print(f"图片路径: {image_path}")
        print(f"内容:\n{content_text}")
        print("\n发布完成后按 Enter 继续...")
        input()

        b.close()
        pw.stop()


def main():
    print("=" * 60)
    print("小红书热议内容分析 + 观点发布")
    print(f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    config = load_config()
    storage_file = "xhs_storage_state.json"
    personality = load_personality()
    style_guide = load_style_guide()

    # 1. 爬取热门话题
    keywords = [
        "职场", "租房", "毕业", "相亲", "恋爱",
        "独居", "搞钱", "存钱", "副业", "内卷",
        "考研", "考公", "gap", "裁员", "中年危机"
    ]

    print(f"\n开始爬取 {len(keywords)} 个关键词...")
    notes = crawl_by_keywords(storage_file, keywords, scrolls=5)

    if not notes:
        print("爬取失败或没有数据")
        return

    # 保存原始数据
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    with open(f"crawl_data/social_research_{timestamp}.json", 'w', encoding='utf-8') as f:
        json.dump(notes, f, ensure_ascii=False, indent=2)
    print(f"\n数据已保存到 social_research_{timestamp}.json")

    # 2. 分析内容
    analysis = analyze_content(notes)

    # 3. AI生成内容
    print("\n" + "=" * 60)
    print("AI生成研究报告")
    print("=" * 60)
    content = generate_content_with_ai(analysis, config, personality, style_guide)

    if not content:
        print("AI生成失败")
        return

    # 提取标题
    title = ""
    if "标题：" in content:
        title = content.split("标题：")[1].split("\n")[0].strip()
    elif "\n" in content:
        title = content.split("\n")[0].strip()[:20]

    # 4. 生成配图
    print("\n生成配图...")
    image_prompt = "一个思考中的年轻人，坐在城市咖啡馆窗边，看向窗外，氛围感，胶片摄影，写实风格"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    image_path = f"crawl_data/social_research_{timestamp}.jpg"
    generated_image = generate_image(image_prompt, image_path, config)

    # 5. 发布
    print("\n" + "=" * 60)
    print("准备发布")
    print("=" * 60)
    print(f"标题: {title}")
    print(f"内容:\n{content[:200]}...")
    if generated_image:
        print(f"图片: {generated_image}")

    # 保存最终内容
    final_content = {
        'title': title,
        'content': content,
        'image': generated_image,
        'analysis': {
            'total_notes': analysis.get('total', 0),
            'hot_topics': analysis.get('hot_topics', [])[:10],
            'keyword_stats': {k: v for k, v in list(analysis.get('keyword_stats', {}).items())[:5]}
        }
    }
    with open(f"crawl_data/social_research_final_{timestamp}.json", 'w', encoding='utf-8') as f:
        json.dump(final_content, f, ensure_ascii=False, indent=2)

    print("\n内容已保存到 social_research_final.json")
    print("\n是否发布？(y/n)")
    if input().lower() == 'y':
        publish_with_browser(content, generated_image, storage_file, config)


if __name__ == "__main__":
    main()
"""LEGACY: 社会调研旧脚本，内部仍有历史 MiniMax 逻辑，已不再作为主链维护。"""
