"""图片处理模块 - 下载/AI生成/版权图库"""
import os
import logging
import random
from pathlib import Path
from typing import List, Optional

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent
IMAGE_CACHE_DIR = PROJECT_ROOT / "data" / "images"
IMAGE_CACHE_DIR.mkdir(parents=True, exist_ok=True)


class ImageHandler:
    def __init__(self, config: dict = None):
        self.config = config or {}
        self.ai_config = self.config.get("ai", {})

    def prepare_images(self, topic: str, content: str,
                       reference_images: List[str] = None) -> List[str]:
        """准备配图

        Args:
            topic: 话题
            content: 文案内容（用于生成 AI 图片描述）
            reference_images: 参考图片 URL 列表

        Returns:
            本地图片路径列表
        """
        images = []

        # 1. 尝试下载参考图片
        if reference_images:
            ref_downloaded = self._download_reference_images(reference_images[:3])
            images.extend(ref_downloaded)

        # 2. AI 生成图片
        ai_images = self._generate_ai_images(topic, content)
        images.extend(ai_images)

        # 3. 去重，凑够 4-9 张
        unique_images = self._dedup_images(images)
        final_images = unique_images[:9] if len(unique_images) >= 4 else unique_images + self._fill_placeholder_images(4 - len(unique_images))

        logger.info(f"配图准备完成: {len(final_images)} 张")
        return final_images

    def _download_reference_images(self, urls: List[str]) -> List[str]:
        """下载参考图片到本地"""
        downloaded = []
        for url in urls:
            if not url or not isinstance(url, str):
                continue
            try:
                local_path = self._download_single(url)
                if local_path:
                    downloaded.append(local_path)
            except Exception as e:
                logger.warning(f"下载图片失败 {url}: {e}")
        return downloaded

    def _download_single(self, url: str) -> Optional[str]:
        """下载单张图片"""
        import hashlib
        import uuid
        ext = self._guess_ext(url)
        filename = f"{uuid.uuid4().hex[:8]}_{hashlib.md5(url.encode()).hexdigest[:8]}{ext}"
        filepath = IMAGE_CACHE_DIR / filename

        if filepath.exists():
            return str(filepath)

        try:
            import requests
            resp = requests.get(url, timeout=10, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }, stream=True)
            resp.raise_for_status()
            with open(filepath, "wb") as f:
                for chunk in resp.iter_content(8192):
                    f.write(chunk)
            logger.debug(f"图片下载成功: {url} -> {filepath}")
            return str(filepath)
        except Exception as e:
            logger.warning(f"下载失败: {url}: {e}")
            return None

    def _guess_ext(self, url: str) -> str:
        """猜测文件扩展名"""
        lower = url.lower()
        for ext in [".jpg", ".jpeg", ".png", ".webp", ".gif"]:
            if ext in lower:
                return ext
        return ".jpg"

    def _generate_ai_images(self, topic: str, content: str) -> List[str]:
        """调用 AI 图生图生成配图"""
        try:
            from openai import OpenAI
            client = OpenAI(
                api_key=self.ai_config.get("api_key", ""),
                base_url=self.ai_config.get("base_url", "")
            )
            model = self.ai_config.get("image_model", "MiniMax-Image-01")

            prompts = self._extract_image_prompts(content)

            images = []
            for prompt in prompts:
                try:
                    response = client.images.generate(
                        model=model,
                        prompt=prompt,
                        n=1,
                        size="3:4"
                    )
                    url = response.data[0].url
                    local = self._download_single(url)
                    if local:
                        images.append(local)
                except Exception as e:
                    logger.warning(f"AI 生成单张图片失败: {e}")
                    continue

            return images
        except Exception as e:
            logger.warning(f"AI 生成图片失败: {e}")
            return []

    def _extract_image_prompts(self, content: str) -> List[str]:
        """从文案中提取适合生成图片的场景描述"""
        scenes = [
            f"{topic}真实场景",
            f"{topic}细节特写",
            f"{topic}氛围感图片",
        ]
        return scenes

    def _dedup_images(self, images: List[str]) -> List[str]:
        """简单去重（基于文件路径）"""
        seen = set()
        result = []
        for img in images:
            if img and img not in seen:
                seen.add(img)
                result.append(img)
        return result

    def _fill_placeholder_images(self, count: int) -> List[str]:
        """填充占位图片路径（当图片不足时）"""
        return []
