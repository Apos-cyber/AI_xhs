"""内容处理模块 - 统一走 OpenAI provider。"""
import logging
import os
import random
from typing import Dict, List, Optional

from bot.openai_provider import OpenAIProvider

logger = logging.getLogger(__name__)


class ContentProcessor:
    """内容处理类 - AI 优化、评论生成、标签建议。"""

    def __init__(self, config: dict):
        self.config = config or {}
        self.provider = OpenAIProvider(self.config)

    def optimize_title(self, original: str, max_length: int = 30) -> str:
        if not original.strip():
            return ""
        prompt = f"""请在不改变原意的前提下优化这个小红书标题。

要求：
1. 控制在 {max_length} 字以内
2. 自然、有吸引力，不要营销腔
3. 不要输出解释

原标题：{original}"""
        try:
            return self.provider.generate_text(prompt, max_output_tokens=120, temperature=0.6)[:max_length]
        except Exception as e:
            logger.error("标题优化失败: %s", e)
            return original[:max_length]

    def optimize_content(self, original: str, max_length: int = 1000) -> str:
        if not original.strip():
            return ""
        style_guide = self._load_style_guide("content_style_guide.md")
        prompt = f"""请把下面内容优化成更适合小红书发帖的版本。

必须遵守的风格规则：
{style_guide}

要求：
1. 控制在 {max_length} 字以内
2. 真实自然，不要客服腔
3. 保留分段和呼吸感
4. 不要输出解释

原内容：
{original}"""
        try:
            return self.provider.generate_text(prompt, max_output_tokens=700, temperature=0.7)[:max_length]
        except Exception as e:
            logger.error("内容优化失败: %s", e)
            return original[:max_length]

    def _load_style_guide(self, filename: str) -> str:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        filepath = os.path.join(base_dir, filename)
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                return f.read()
        except OSError:
            return ""

    def generate_comment(self, context: Optional[str] = None) -> str:
        style_guide = self._load_style_guide("comment_guidance.md")
        context_hint = f"笔记内容：{context}" if context else "无上下文"
        prompt = f"""请生成一条自然的小红书评论。

必须遵守的评论指导：
{style_guide}

上下文：
{context_hint}

要求：
1. 15-30字左右
2. 像真人，不要客服回复
3. 只输出评论正文"""
        try:
            return self.provider.generate_text(prompt, max_output_tokens=120, temperature=0.8).strip()
        except Exception as e:
            logger.error("评论生成失败: %s", e)
            return "写得真好！"

    def generate_diverse_comments(self, count: int = 5, context: Optional[str] = None) -> List[str]:
        comments = []
        templates = [
            "学习到了！",
            "这个方法真的好用吗？",
            "收藏了！",
            "太棒了！",
            "已关注~",
            "请问还有其他技巧吗？",
            "感觉很实用",
            "终于找到了！",
            "支持一下！",
            "太有帮助了",
        ]
        for _ in range(count):
            try:
                comments.append(self.generate_comment(context))
            except Exception:
                comments.append(random.choice(templates))
        return comments[:count]

    def extract_from_image(self, image_path: str) -> str:
        prompt = "请提取这张图片中的所有可见文字，按原意输出，不要总结。"
        try:
            return self.provider.analyze_image(image_path, prompt, max_output_tokens=400)
        except Exception as e:
            logger.error("图片OCR提取失败: %s", e)
            return "[图片文字提取失败]"

    def extract_from_video(self, video_path: str) -> str:
        logger.info("视频文案提取尚未接入: %s", video_path)
        return "[视频文案提取功能需要单独的语音识别服务]"

    def suggest_tags(self, content: str, count: int = 5) -> List[str]:
        prompt = f"""请为以下小红书内容推荐 {count} 个标签。

要求：
1. 符合内容主题
2. 每个标签必须以 # 开头
3. 只输出 JSON 数组

内容：
{content[:500]}"""
        try:
            tags = self.provider.generate_json(prompt, max_output_tokens=200)
            if isinstance(tags, list):
                raw_tags = tags
            else:
                raw_tags = tags.get("tags", [])
            normalized = []
            for tag in raw_tags:
                tag = str(tag).strip()
                if not tag:
                    continue
                if not tag.startswith("#"):
                    tag = f"#{tag.lstrip('#')}"
                normalized.append(tag)
            return normalized[:count] or ["#小红书"]
        except Exception as e:
            logger.error("标签推荐失败: %s", e)
            return ["#小红书", "#分享", "#记录生活"][:count]

    def batch_optimize(self, items: List[Dict]) -> List[Dict]:
        optimized = []
        for item in items:
            title = self.optimize_title(item.get("title", ""))
            content = self.optimize_content(item.get("content", ""))
            tags = self.suggest_tags(content)
            optimized.append({**item, "title": title, "content": content, "tags": tags})
        return optimized


def test_processor():
    import yaml

    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    processor = ContentProcessor(config)
    title = processor.optimize_title("今日穿搭分享")
    print(f"优化标题: {title}")

    content = processor.optimize_content("今天穿了新衣服，感觉很不错")
    print(f"优化内容: {content}")


if __name__ == "__main__":
    test_processor()
