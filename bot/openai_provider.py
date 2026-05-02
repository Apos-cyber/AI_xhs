"""Unified AI provider for OpenAI and anthropic-compatible channels."""
import base64
import json
import logging
import mimetypes
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

try:
    from openai import OpenAI
except ImportError:  # pragma: no cover - exercised in runtime env
    OpenAI = None

logger = logging.getLogger(__name__)


class OpenAIProvider:
    """Single integration point for project runtime features."""

    def __init__(self, config: Optional[dict] = None):
        self.config = config or {}
        self.ai_config = self.config.get("ai", {})
        self.provider = self.ai_config.get("provider", "openai")
        self.api_key = self._load_api_key()
        self.base_url = self.ai_config.get("base_url", "https://api.openai.com/v1").rstrip("/")
        self.text_model = self.ai_config.get("text_model", self.ai_config.get("model", "gpt-5.4"))
        self.vision_model = self.ai_config.get("vision_model", self.text_model)
        self.image_model = self.ai_config.get("image_model", "gpt-image-1")
        self.use_responses_api = self.ai_config.get("use_responses_api", True)
        self.client = self._build_client()

    def _load_api_key(self) -> str:
        env_name = self.ai_config.get("api_key_env", "OPENAI_API_KEY")
        return os.getenv(env_name) or self.ai_config.get("api_key", "")

    def _build_client(self):
        if not self.api_key:
            return None
        if self.provider == "anthropic_compat":
            return None
        if OpenAI is None:
            raise RuntimeError("缺少 openai 依赖，请先安装 requirements.txt")
        return OpenAI(api_key=self.api_key, base_url=self.base_url)

    def ensure_available(self):
        env_name = self.ai_config.get("api_key_env", "OPENAI_API_KEY")
        if not self.api_key:
            raise RuntimeError(f"未配置 API Key，请设置环境变量 {env_name}")
        if self.provider != "anthropic_compat" and self.client is None:
            raise RuntimeError("AI 客户端未初始化")

    def generate_text(
        self,
        prompt: str,
        *,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        max_output_tokens: int = 1200,
        temperature: Optional[float] = None,
    ) -> str:
        self.ensure_available()
        if self.provider == "anthropic_compat":
            return self._anthropic_messages_text(
                prompt,
                system_prompt=system_prompt,
                model=model or self.text_model,
                max_output_tokens=max_output_tokens,
                temperature=temperature,
            )
        return self._openai_text(
            prompt,
            system_prompt=system_prompt,
            model=model or self.text_model,
            max_output_tokens=max_output_tokens,
            temperature=temperature,
        )

    def analyze_image(
        self,
        image_path: str,
        prompt: str,
        *,
        model: Optional[str] = None,
        max_output_tokens: int = 900,
    ) -> str:
        self.ensure_available()
        target_model = model or self.vision_model
        if self.provider == "anthropic_compat":
            return self._anthropic_messages_text(
                prompt,
                model=target_model,
                max_output_tokens=max_output_tokens,
                image_path=image_path,
            )
        return self._openai_image_analysis(
            image_path,
            prompt,
            model=target_model,
            max_output_tokens=max_output_tokens,
        )

    def generate_image(
        self,
        prompt: str,
        *,
        model: Optional[str] = None,
        size: str = "1024x1024",
    ) -> bytes:
        self.ensure_available()
        if self.provider == "anthropic_compat":
            raise RuntimeError("当前 Claude 兼容渠道不支持项目里的图像生成接口")
        target_model = model or self.image_model
        response = self.client.images.generate(
            model=target_model,
            prompt=prompt,
            size=size,
        )
        data_item = response.data[0]
        b64_data = getattr(data_item, "b64_json", None) or data_item.get("b64_json")
        if b64_data:
            return base64.b64decode(b64_data)

        url = getattr(data_item, "url", None) or data_item.get("url")
        if url:
            resp = requests.get(url, timeout=60)
            resp.raise_for_status()
            return resp.content
        raise RuntimeError("图像生成返回了未知格式")

    def generate_json(
        self,
        prompt: str,
        *,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        max_output_tokens: int = 1200,
        temperature: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Generate text and parse the first JSON object from it."""
        raw = self.generate_text(
            prompt,
            system_prompt=system_prompt,
            model=model,
            max_output_tokens=max_output_tokens,
            temperature=temperature,
        )
        return self._parse_json(raw)

    def _image_input_value(self, image_path: str) -> str:
        if image_path.startswith(("http://", "https://", "data:")):
            return image_path
        path = Path(image_path)
        if not path.exists():
            raise FileNotFoundError(f"图片不存在: {image_path}")
        mime_type = mimetypes.guess_type(path.name)[0] or "image/png"
        encoded = base64.b64encode(path.read_bytes()).decode("utf-8")
        return f"data:{mime_type};base64,{encoded}"

    def _image_source(self, image_path: str):
        path = Path(image_path)
        if not path.exists():
            raise FileNotFoundError(f"图片不存在: {image_path}")
        media_type = mimetypes.guess_type(path.name)[0] or "image/png"
        data = base64.b64encode(path.read_bytes()).decode("utf-8")
        return media_type, data

    def _openai_text(
        self,
        prompt: str,
        *,
        system_prompt: Optional[str],
        model: str,
        max_output_tokens: int,
        temperature: Optional[float],
    ) -> str:
        if self.use_responses_api and hasattr(self.client, "responses"):
            try:
                input_payload: List[Dict[str, Any]] = []
                if system_prompt:
                    input_payload.append(
                        {"role": "system", "content": [{"type": "input_text", "text": system_prompt}]}
                    )
                input_payload.append({"role": "user", "content": [{"type": "input_text", "text": prompt}]})
                kwargs: Dict[str, Any] = {
                    "model": model,
                    "input": input_payload,
                    "max_output_tokens": max_output_tokens,
                }
                if temperature is not None:
                    kwargs["temperature"] = temperature
                response = self.client.responses.create(**kwargs)
                text = getattr(response, "output_text", "") or ""
                if text.strip():
                    return text.strip()
            except Exception as exc:
                logger.warning("Responses API 文本生成失败，回退 chat.completions: %s", exc)

        messages: List[Dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        kwargs = {"model": model, "messages": messages, "max_tokens": max_output_tokens}
        if temperature is not None:
            kwargs["temperature"] = temperature
        response = self.client.chat.completions.create(**kwargs)
        return (response.choices[0].message.content or "").strip()

    def _openai_image_analysis(
        self,
        image_path: str,
        prompt: str,
        *,
        model: str,
        max_output_tokens: int,
    ) -> str:
        image_url = self._image_input_value(image_path)
        if self.use_responses_api and hasattr(self.client, "responses"):
            response = self.client.responses.create(
                model=model,
                input=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "input_text", "text": prompt},
                            {"type": "input_image", "image_url": image_url},
                        ],
                    }
                ],
                max_output_tokens=max_output_tokens,
            )
            return (getattr(response, "output_text", "") or "").strip()

        response = self.client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": image_url}},
                    ],
                }
            ],
            max_tokens=max_output_tokens,
        )
        return (response.choices[0].message.content or "").strip()

    def _anthropic_messages_text(
        self,
        prompt: str,
        *,
        model: str,
        system_prompt: Optional[str] = None,
        max_output_tokens: int = 1200,
        temperature: Optional[float] = None,
        image_path: Optional[str] = None,
    ) -> str:
        url = f"{self.base_url}/messages"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": self.ai_config.get("anthropic_version", "2023-06-01"),
            "content-type": "application/json",
        }
        content: List[Dict[str, Any]] = []
        if image_path:
            media_type, data = self._image_source(image_path)
            content.append(
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": media_type,
                        "data": data,
                    },
                }
            )
        content.append({"type": "text", "text": prompt})
        payload: Dict[str, Any] = {
            "model": model,
            "max_tokens": max_output_tokens,
            "messages": [{"role": "user", "content": content}],
        }
        if system_prompt:
            payload["system"] = system_prompt
        if temperature is not None:
            payload["temperature"] = temperature

        response = requests.post(url, headers=headers, json=payload, timeout=120)
        response.raise_for_status()
        data = response.json()
        blocks = data.get("content", [])
        texts = [block.get("text", "") for block in blocks if block.get("type") == "text"]
        return "\n".join(texts).strip()

    def _parse_json(self, text: str) -> Dict[str, Any]:
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            start = text.find("{")
            end = text.rfind("}")
            if start != -1 and end != -1 and end > start:
                return json.loads(text[start:end + 1])
            raise
