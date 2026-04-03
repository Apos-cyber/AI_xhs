"""发布社会调研帖子"""
import os
import sys
import yaml
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, '.')

from xhs_browser import XHSBrowser

def main():
    # 读取内容
    with open('crawl_data/social_research_post_content.md', 'r', encoding='utf-8') as f:
        content = f.read()

    lines = content.strip().split('\n')
    title = lines[0].strip()

    # 去掉开头的#符号和空格（AI生成时带了markdown标题格式）
    if title.startswith('#'):
        title = title.lstrip('#').strip()

    # 标题截断到20字以内
    title = title[:20]

    # 去掉markdown标签
    body_lines = []
    for line in lines[1:]:
        if line.startswith('#'):
            continue
        body_lines.append(line)
    body = '\n'.join(body_lines).strip()

    image_path = 'crawl_data/social_research_20260401_134242.jpg'

    print(f"标题: {title}")
    print(f"正文: {body[:100]}...")
    print(f"图片: {image_path}")

    # 加载配置
    with open('config.yaml', 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    # 使用 creator_cookie 登录
    config['xhs']['cookie'] = config['xhs'].get('creator_cookie', '')

    with XHSBrowser(config, debug=True) as browser:
        browser.login_with_cookie()

        print("\n发布中...")
        ok, msg = browser.publish_note(
            title=title,
            content=body,
            images=[image_path]
        )

        if ok:
            print(f"发布成功: {msg}")
        else:
            print(f"发布失败: {msg}")

if __name__ == "__main__":
    main()
