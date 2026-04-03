"""AI 文案生成器"""
import logging
import sys
from pathlib import Path
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


class Generator:
    def __init__(self, config: dict = None):
        if config is None:
            import yaml
            config_path = PROJECT_ROOT / "config.yaml"
            if config_path.exists():
                with open(config_path, "r", encoding="utf-8") as f:
                    config = yaml.safe_load(f)
            else:
                config = {}
        self.config = config
        self.processor = self._get_processor()

    def _get_processor(self):
        """延迟加载 ContentProcessor"""
        from content_processor import ContentProcessor
        return ContentProcessor(self.config)

    def _load_file(self, filename: str) -> str:
        """加载同目录下的文本文件"""
        filepath = PROJECT_ROOT / filename
        if filepath.exists():
            with open(filepath, "r", encoding="utf-8") as f:
                return f.read()
        return ""

    def generate(self, topic: str, reference_notes: List[str]) -> Dict:
        """根据话题和参考笔记生成文案

        Args:
            topic: 话题
            reference_notes: 参考笔记 ID 列表

        Returns:
            {"title": "...", "content": "...", "refs": [...], "ref_images": [...], "image_prompts": [...]}
        """
        logger.info(f"开始生成文案: {topic}")

        personality = self._load_file("personality.md")
        style_guide = self._load_file("comment_guidance.md")

        # 获取参考笔记内容
        from .crawler import Crawler
        crawler = Crawler(self.config)
        ref_notes_data = crawler.get_cached_reference(topic)

        ref_summaries = []
        ref_images = []
        for note in ref_notes_data[:5]:
            title = note.get("title", "")
            content = note.get("content", "") or note.get("desc", "")
            if title:
                ref_summaries.append(f"标题: {title}\n内容: {content[:200]}")
            imgs = note.get("image_list") or note.get("images", [])
            if isinstance(imgs, list):
                ref_images.extend([img.get("url") or img.get("path") for img in imgs[:2] if isinstance(img, dict)])

        ref_text = "\n\n".join(ref_summaries) if ref_summaries else "（无参考素材）"

        # 分别生成标题和内容
        title = self._generate_title(topic, personality, ref_summaries)
        content = self._generate_content(topic, personality, style_guide, ref_summaries)
        image_prompts = self._generate_image_prompts(topic, content)

        logger.info(f"文案生成完成: {title[:30]}...")

        return {
            "title": title,
            "content": content,
            "refs": [n.get("title", "") for n in ref_notes_data[:5]],
            "ref_images": ref_images[:6],
            "image_prompts": image_prompts,
        }

    def _generate_title(self, topic: str, personality: str, ref_summaries: List[str]) -> str:
        """生成标题"""
        ref_text = "\n".join([f"- {s}" for s in ref_summaries[:3]]) if ref_summaries else "（无参考）"
        prompt = f"""你是一个真实的小红书博主，参考以下爆款标题风格，生成一个新标题。

人格设定：
{personality}

参考爆款标题：
{ref_text}

话题：{topic}

要求：
1. 标题 20 字以内
2. 有吸引力，像真人写的
3. 不要太营销号感
4. 可以带点悬念或情绪

生成标题："""

        try:
            from openai import OpenAI
            ai_config = self.config.get("ai", {})
            client = OpenAI(
                api_key=ai_config.get("api_key", ""),
                base_url=ai_config.get("base_url", "https://api.openai.com/v1")
            )
            model = ai_config.get("model", "MiniMax-M2.7-highspeed")
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=50,
                temperature=0.8
            )
            return response.choices[0].message.content.strip().strip('"')
        except Exception as e:
            logger.warning(f"AI 生成标题失败: {e}，使用默认标题")
            return f"关于{topic}的一些分享"

    def _generate_content(self, topic: str, personality: str, style_guide: str, ref_summaries: List[str]) -> str:
        """生成正文"""
        ref_text = "\n".join([f"- {s}" for s in ref_summaries[:3]]) if ref_summaries else "（无参考）"
        prompt = f"""你是一个真实的小红书博主，参考以下风格和爆款内容，生成一篇新帖子。

人格设定：
{personality}

风格要求：
{style_guide}

参考爆款：
{ref_text}

话题：{topic}

要求：
1. 口语化，像真人聊天
2. 有情绪但不过度
3. 2-4段，每段2-4行
4. 可以加适量 emoji
5. 结尾引导互动
6. 200字以内

生成内容："""

        try:
            from openai import OpenAI
            ai_config = self.config.get("ai", {})
            client = OpenAI(
                api_key=ai_config.get("api_key", ""),
                base_url=ai_config.get("base_url", "https://api.openai.com/v1")
            )
            model = ai_config.get("model", "MiniMax-M2.7-highspeed")
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=500,
                temperature=0.8
            )
            return response.choices[0].message.content.strip().strip('"')
        except Exception as e:
            logger.warning(f"AI 生成内容失败: {e}")
            return f"今天来聊聊{topic}，觉得还不错，分享给大家~"

    def _generate_image_prompts(self, topic: str, content: str) -> List[str]:
        """生成配图提示词（供图生图 API 使用）"""
        prompt = f"""根据以下小红书文案，描述适合用作配图的场景。

文案：{content[:200]}

话题：{topic}

要求：生成 3-5 个简短的图片描述，每个 20 字以内，用于 AI 生成配图。
格式：一行一个描述

描述："""

        try:
            from openai import OpenAI
            ai_config = self.config.get("ai", {})
            client = OpenAI(
                api_key=ai_config.get("api_key", ""),
                base_url=ai_config.get("base_url", "https://api.openai.com/v1")
            )
            model = ai_config.get("model", "MiniMax-M2.7-highspeed")
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=200,
                temperature=0.7
            )
            lines = response.choices[0].message.content.strip().split("\n")
            return [l.strip() for l in lines if l.strip()][:5]
        except Exception as e:
            logger.warning(f"生成图片提示词失败: {e}")
            return []
