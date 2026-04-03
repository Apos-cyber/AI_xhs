"""内容处理模块 - AI 优化、OCR 提取"""
import os
import base64
import logging
from typing import Optional, List, Dict, Tuple

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

try:
    import anthropic
except ImportError:
    anthropic = None

logger = logging.getLogger(__name__)


class ContentProcessor:
    """内容处理类 - AI 优化和 OCR"""

    def __init__(self, config: dict):
        self.config = config
        ai_config = config.get("ai", {})

        self.api_key = ai_config.get("api_key", "")
        self.base_url = ai_config.get("base_url", "https://api.openai.com/v1")
        self.model = ai_config.get("model", "gpt-4o-mini")

        self.client = None
        if self.api_key:
            if "openai" in self.base_url.lower() or "minimax" in self.base_url.lower():
                if OpenAI:
                    self.client = OpenAI(api_key=self.api_key, base_url=self.base_url)
            elif "anthropic" in self.base_url.lower():
                if anthropic:
                    self.client = anthropic.Anthropic(api_key=self.api_key)

    def optimize_title(self, original: str, max_length: int = 30) -> str:
        """AI 优化标题"""
        if not self.client:
            return original[:max_length]

        prompt = f"""请优化以下小红书标题，使其更有吸引力、更适合小红书平台风格。

要求：
1. 标题控制在 {max_length} 字以内
2. 吸引点击，提高互动
3. 可添加emoji（适量）
4. 保留原意

原标题：{original}

优化后标题："""

        try:
            response = self._call_ai(prompt)
            return response.strip()[:max_length]
        except Exception as e:
            logger.error(f"标题优化失败: {e}")
            return original[:max_length]

    def optimize_content(self, original: str, max_length: int = 1000) -> str:
        """AI 优化正文"""
        if not self.client:
            return original[:max_length]

        prompt = f"""请优化以下小红书内容，使其更适合小红书平台风格。

要求：
1. 内容控制在 {max_length} 字以内
2. 语言自然、有感染力
3. 适当分段，增加可读性
4. 可添加适量emoji
5. 提高互动性（引导评论、收藏）

原内容：
{original}

优化后内容："""

        try:
            response = self._call_ai(prompt)
            return response.strip()[:max_length]
        except Exception as e:
            logger.error(f"内容优化失败: {e}")
            return original[:max_length]

    def _load_style_guide(self, filename: str) -> str:
        """加载风格指南文件"""
        base_dir = os.path.dirname(os.path.abspath(__file__))
        filepath = os.path.join(base_dir, filename)
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return f.read()
        except:
            return ""

    def generate_comment(self, context: Optional[str] = None) -> str:
        """AI 生成评论文案"""
        if not self.client:
            return "写得真好！"

        # 加载评论风格指南
        style_guide = self._load_style_guide("comment_guidance.md")
        context_hint = f"笔记内容：{context}" if context else ""

        prompt = f"""请生成一条自然的小红书评论。

# 评论风格指南
{style_guide}

# 要求
1. 真实、自然，像真人评论
2. 15-30字左右
3. 可以是正面评价、提问、或者共情
4. 不要太正式，也不要太夸张

{context_hint}

评论："""

        try:
            response = self._call_ai(prompt)
            return response.strip()
        except Exception as e:
            logger.error(f"评论生成失败: {e}")
            return "写得真好！"

    def generate_diverse_comments(self, count: int = 5,
                                   context: Optional[str] = None) -> List[str]:
        """生成多条多样化评论"""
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
            "太有帮助了"
        ]

        for _ in range(count):
            if self.client:
                comment = self.generate_comment(context)
                comments.append(comment)
            else:
                comments.append(random.choice(templates))

        return comments[:count]

    def extract_from_image(self, image_path: str) -> str:
        """从图片提取文字（OCR）- 需配合 OCR 服务"""
        # 这里需要调用 OCR 服务，如百度OCR、腾讯OCR等
        # 暂时返回占位符
        logger.info(f"图片OCR提取: {image_path}")
        return "[图片文字提取功能需要配置OCR服务]"

    def extract_from_video(self, video_path: str) -> str:
        """从视频提取文案 - 需配合语音识别服务"""
        # 这里需要调用语音识别服务
        logger.info(f"视频文案提取: {video_path}")
        return "[视频文案提取功能需要配置语音识别服务]"

    def suggest_tags(self, content: str, count: int = 5) -> List[str]:
        """AI 推荐标签"""
        if not self.client:
            return ["#小红书", "#种草", "#分享"]

        prompt = f"""请为以下小红书内容推荐标签。

要求：
1. 推荐 {count} 个标签
2. 标签要符合内容主题
3. 使用 # 开头

内容：
{content[:500]}

标签："""

        try:
            response = self._call_ai(prompt)
            tags = []
            for line in response.split("\n"):
                line = line.strip()
                if line.startswith("#"):
                    tags.append(line)
                elif line and not line.startswith("标签"):
                    tags.append(f"#{line}")
            return tags[:count]
        except Exception as e:
            logger.error(f"标签推荐失败: {e}")
            return ["#小红书"]

    def batch_optimize(self, items: List[Dict]) -> List[Dict]:
        """批量优化内容"""
        optimized = []
        for item in items:
            title = self.optimize_title(item.get("title", ""))
            content = self.optimize_content(item.get("content", ""))
            tags = self.suggest_tags(content)
            optimized.append({
                **item,
                "title": title,
                "content": content,
                "tags": tags
            })
        return optimized

    def _call_ai(self, prompt: str) -> str:
        """调用 AI"""
        if not self.client:
            raise RuntimeError("AI 客户端未初始化")

        # OpenAI 格式
        if hasattr(self.client, "chat"):
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=500,
                temperature=0.8
            )
            return response.choices[0].message.content
        # Anthropic 格式
        elif hasattr(self.client, "messages"):
            response = self.client.messages.create(
                model=self.model.replace("claude-", ""),
                max_tokens=500,
                messages=[{"role": "user", "content": prompt}]
            )
            return response.content[0].text
        else:
            raise RuntimeError("不支持的 AI 客户端格式")


import random


def test_processor():
    """测试内容处理"""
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