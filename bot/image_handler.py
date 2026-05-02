"""图片处理模块 - 下载参考图并在不足时补 OpenAI 生图。"""
import logging
from pathlib import Path
from typing import Dict, List, Optional

from .openai_provider import OpenAIProvider

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent
IMAGE_CACHE_DIR = PROJECT_ROOT / "data" / "images"
IMAGE_CACHE_DIR.mkdir(parents=True, exist_ok=True)


class ImageHandler:
    def __init__(self, config: dict = None, provider=None):
        self.config = config or {}
        self.ai_config = self.config.get("ai", {})
        self.provider = provider or OpenAIProvider(self.config)

    def prepare_images(
        self,
        topic: str,
        content: str,
        reference_images: List[str] = None,
        reference_notes: List[Dict] = None,
    ) -> List[str]:
        images = []
        ref_notes = reference_notes or []

        if ref_notes:
            images.extend(self._download_to_topic_folder(topic, ref_notes))
        elif reference_images:
            images.extend(self._download_reference_images(reference_images))

        # 保守混合：优先参考图，不够时再补 AI 图。
        min_images = int(self.ai_config.get("min_images", 3))
        if len(images) < min_images:
            images.extend(self._generate_ai_images(topic, content, needed=min_images - len(images)))

        unique_images = self._dedup_images(images)
        final_images = self._organize_images(topic, unique_images)
        logger.info("配图准备完成: %s 张", len(final_images))
        return final_images

    def _download_reference_images(self, urls: List[str]) -> List[str]:
        downloaded = []
        for url in urls:
            if not url or not isinstance(url, str):
                continue
            try:
                local_path = self._download_single(url)
                if local_path:
                    downloaded.append(local_path)
            except Exception as e:
                logger.warning("下载图片失败 %s: %s", url, e)
        return downloaded

    def _download_to_topic_folder(self, topic: str, ref_notes: List[Dict]) -> List[str]:
        import requests

        topic_dir = PROJECT_ROOT / "data" / topic
        topic_dir.mkdir(parents=True, exist_ok=True)
        unused_dir = topic_dir / "unused"
        unused_dir.mkdir(exist_ok=True)

        downloaded = []
        for i, note in enumerate(ref_notes[:8]):
            img_url = note.get("imageUrl", "")
            if not img_url:
                continue

            title = note.get("displayTitle", "") or f"无标题_{i + 1}"
            safe_title = self._sanitize_filename(title)[:20]
            filename = f"post_{i + 1}_{safe_title}_cover_{i + 1}.webp"
            filepath = topic_dir / filename

            info_filepath = topic_dir / f"post_{i + 1}_info.txt"
            if not info_filepath.exists():
                info_content = f"""标题: {note.get('displayTitle', '无标题')}
用户: {note.get('user', '未知')}
点赞: {note.get('likedCount', 0)}
收藏: {note.get('collectedCount', 0)}
链接: {note.get('url', '')}"""
                with open(info_filepath, "w", encoding="utf-8") as f:
                    f.write(info_content)

            if filepath.exists():
                downloaded.append(str(filepath))
                continue

            try:
                resp = requests.get(
                    img_url,
                    timeout=15,
                    headers={"User-Agent": self.config.get("xhs", {}).get("user_agent", "Mozilla/5.0")},
                    stream=True,
                )
                resp.raise_for_status()
                with open(filepath, "wb") as f:
                    for chunk in resp.iter_content(8192):
                        f.write(chunk)
                downloaded.append(str(filepath))
            except Exception as e:
                logger.warning("下载失败 %s: %s", filename, e)
        return downloaded

    def _sanitize_filename(self, name: str) -> str:
        import re

        name = re.sub(r'[\\/:*?"<>|]', "_", name)
        return name.strip()

    def _organize_images(self, topic: str, images: List[str]) -> List[str]:
        import shutil

        topic_dir = PROJECT_ROOT / "data" / topic
        unused_dir = topic_dir / "unused"
        unused_dir.mkdir(exist_ok=True)

        selected = []
        for img_path in images[:5]:
            path = Path(img_path)
            if path.exists():
                selected.append(img_path)

        for img_path in images[5:]:
            path = Path(img_path)
            if path.exists() and path.parent == topic_dir:
                new_path = unused_dir / path.name
                shutil.move(str(path), str(new_path))
        return selected

    def _download_single(self, url: str) -> Optional[str]:
        import hashlib
        import uuid
        import requests

        ext = self._guess_ext(url)
        filename = f"{uuid.uuid4().hex[:8]}_{hashlib.md5(url.encode()).hexdigest()[:8]}{ext}"
        filepath = IMAGE_CACHE_DIR / filename

        if filepath.exists():
            return str(filepath)

        resp = requests.get(
            url,
            timeout=10,
            headers={"User-Agent": self.config.get("xhs", {}).get("user_agent", "Mozilla/5.0")},
            stream=True,
        )
        resp.raise_for_status()
        with open(filepath, "wb") as f:
            for chunk in resp.iter_content(8192):
                f.write(chunk)
        return str(filepath)

    def _guess_ext(self, url: str) -> str:
        lower = url.lower()
        for ext in [".jpg", ".jpeg", ".png", ".webp", ".gif"]:
            if ext in lower:
                return ext
        return ".png"

    def _generate_ai_images(self, topic: str, content: str, needed: int = 2) -> List[str]:
        if self.ai_config.get("enable_ai_image_generation", True) is False:
            logger.info("已关闭 AI 生图，当前仅使用参考图片")
            return []
        if getattr(self.provider, "provider", "") == "anthropic_compat":
            logger.info("当前 anthropic_compat 渠道不支持项目生图接口，跳过 AI 生图")
            return []
        if not getattr(self.provider, "image_model", ""):
            logger.info("当前渠道未配置图像生成模型，跳过 AI 生图")
            return []
        prompts = self._extract_image_prompts(topic, content)
        desired = min(max(needed, 2), 4)

        topic_dir = PROJECT_ROOT / "data" / topic
        topic_dir.mkdir(parents=True, exist_ok=True)

        images = []
        for idx, prompt in enumerate(prompts[:desired], start=1):
            try:
                image_bytes = self.provider.generate_image(prompt, model=self.provider.image_model)
                filepath = topic_dir / f"ai_generated_{idx}.png"
                with open(filepath, "wb") as f:
                    f.write(image_bytes)
                images.append(str(filepath))
            except Exception as e:
                logger.warning("AI 生成单张图片失败: %s", e)
        return images

    def _extract_image_prompts(self, topic: str, content: str) -> List[str]:
        prompt = f"""根据以下小红书帖子，生成 3 到 5 条适合生活化配图的描述。

话题：{topic}
正文：
{content[:300]}

要求：
1. 真实、自然、生活化
2. 不要插画感，不要海报感
3. 每条一句
4. 只输出 JSON 数组"""
        try:
            payload = self.provider.generate_json(prompt, max_output_tokens=240, temperature=0.7)
            if isinstance(payload, list):
                prompts = payload
            else:
                prompts = payload.get("image_prompts", [])
            return [str(item).strip() for item in prompts if str(item).strip()][:5] or [
                f"{topic}真实生活场景",
                f"{topic}细节特写",
                f"{topic}氛围感街景",
            ]
        except Exception:
            return [
                f"{topic}真实生活场景",
                f"{topic}细节特写",
                f"{topic}氛围感街景",
            ]

    def _dedup_images(self, images: List[str]) -> List[str]:
        seen = set()
        result = []
        for img in images:
            if img and img not in seen:
                seen.add(img)
                result.append(img)
        return result

    def _fill_placeholder_images(self, count: int) -> List[str]:
        return []
