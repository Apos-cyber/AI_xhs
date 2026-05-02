"""图片理解模块 - 使用 OpenAI 视觉能力。"""
import json
import logging
from typing import Dict, List, Optional

from .openai_provider import OpenAIProvider

logger = logging.getLogger(__name__)


class ImageUnderstander:
    def __init__(self, config: Optional[dict] = None, provider=None):
        self.config = config or {}
        self.provider = provider or OpenAIProvider(self.config)

    def understand_image(self, image_path: str, prompt: str) -> Dict[str, object]:
        """返回结构化图片理解结果。"""
        try:
            structured_prompt = (
                f"{prompt}\n\n"
                "请只输出 JSON，不要输出解释。字段固定为："
                "summary、ocr_text、style、match_score、quality_score、risk_flags、suitable。"
            )
            raw_text = self.provider.analyze_image(
                image_path,
                structured_prompt,
                model=self.provider.vision_model,
                max_output_tokens=800,
            )
            raw = self._parse_result(raw_text)
            return self._normalize_result(raw)
        except Exception as e:
            logger.error("图片理解失败: %s", e)
            return self._fallback_result(f"[理解失败: {e}]")

    def extract_text_from_image(self, image_path: str) -> str:
        result = self.understand_image(
            image_path,
            "请提取这张图片中的所有文字，并同时给出简短场景说明，输出 JSON。",
        )
        return str(result.get("ocr_text", ""))

    def analyze_image_style(self, image_path: str) -> str:
        result = self.understand_image(
            image_path,
            "请分析这张图的主体、风格、色调和场景，适合不适合作为小红书配图，输出 JSON。",
        )
        return str(result.get("style", ""))

    def check_image_quality(self, image_path: str, content_hint: str = "") -> Dict[str, object]:
        prompt = f"""请审核这张图片是否适合作为小红书配图，严格输出 JSON。

文案上下文：
{content_hint or "无"}

要求：
1. summary: 一句话总结
2. ocr_text: 图片中能看到的文字，没有则空字符串
3. style: 主体、风格、色调、场景描述
4. match_score: 0-10，图片与文案匹配度
5. quality_score: 0-10，清晰度和构图质量
6. risk_flags: 数组，写出任何违规、低俗、水印、广告、模糊、错位等风险；没有则空数组
7. suitable: true 或 false"""
        return self.understand_image(image_path, prompt)

    def batch_check_images(self, image_paths: List[str], content_hint: str = "") -> List[Dict[str, object]]:
        return [
            {
                "path": path,
                "analysis": self.check_image_quality(path, content_hint=content_hint),
            }
            for path in image_paths
        ]

    def _normalize_result(self, raw: Dict[str, object]) -> Dict[str, object]:
        result = {
            "summary": str(raw.get("summary", "")).strip(),
            "ocr_text": str(raw.get("ocr_text", "")).strip(),
            "style": str(raw.get("style", "")).strip(),
            "match_score": self._coerce_score(raw.get("match_score")),
            "quality_score": self._coerce_score(raw.get("quality_score")),
            "risk_flags": self._coerce_flags(raw.get("risk_flags")),
            "suitable": bool(raw.get("suitable", False)),
        }
        if not result["summary"]:
            result["summary"] = "未提供图片总结"
        return result

    def _fallback_result(self, summary: str) -> Dict[str, object]:
        return {
            "summary": summary,
            "ocr_text": "",
            "style": "",
            "match_score": 0,
            "quality_score": 0,
            "risk_flags": ["analysis_failed"],
            "suitable": False,
        }

    def _coerce_score(self, value) -> int:
        try:
            score = int(float(value))
        except (TypeError, ValueError):
            score = 0
        return max(0, min(score, 10))

    def _coerce_flags(self, value) -> List[str]:
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, str) and value.strip():
            return [value.strip()]
        return []

    def _parse_result(self, text: str) -> Dict[str, object]:
        if isinstance(text, dict):
            return text
        text = str(text or "").strip()
        if not text:
            raise ValueError("empty vision response")
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            start = text.find("{")
            end = text.rfind("}")
            if start != -1 and end != -1 and end > start:
                return json.loads(text[start:end + 1])
            raise
