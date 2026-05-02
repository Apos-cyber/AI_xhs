"""AI 文案生成器."""
import logging
import sys
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


class Generator:
    def __init__(self, config: dict = None, provider=None):
        if config is None:
            import yaml

            config_path = PROJECT_ROOT / "config.yaml"
            if config_path.exists():
                with open(config_path, "r", encoding="utf-8") as f:
                    config = yaml.safe_load(f)
            else:
                config = {}
        self.config = config or {}
        self.provider = provider or self._get_provider()

    def _get_provider(self):
        from .openai_provider import OpenAIProvider

        return OpenAIProvider(self.config)

    def _load_file(self, filename: str) -> str:
        filepath = PROJECT_ROOT / filename
        if filepath.exists():
            with open(filepath, "r", encoding="utf-8") as f:
                return f.read()
        return ""

    def _load_guides(self) -> Dict[str, str]:
        return {
            "personality": self._load_file("personality.md"),
            "comment_guidance": self._load_file("comment_guidance.md"),
            "content_style_guide": self._load_file("content_style_guide.md"),
        }

    def generate(self, topic: str, reference_notes: List) -> Dict:
        logger.info("开始生成文案: %s", topic)
        logger.info(
            "文案生成渠道: provider=%s base_url=%s model=%s",
            getattr(self.provider, "provider", "unknown"),
            getattr(self.provider, "base_url", "unknown"),
            getattr(self.provider, "text_model", "unknown"),
        )
        guides = self._load_guides()
        ref_notes_data = self._resolve_reference_notes(topic, reference_notes)

        ref_summaries = self._build_reference_summaries(ref_notes_data)
        ref_images = self._extract_reference_images(ref_notes_data)

        result = self._generate_post_package(
            topic=topic,
            guides=guides,
            ref_summaries=ref_summaries,
            retry=True,
        )

        logger.info("文案生成完成: %s", result["title"][:30])
        return {
            "title": result["title"],
            "content": result["content"],
            "tags": result["tags"],
            "refs": [n.get("displayTitle") or n.get("title", "") for n in ref_notes_data[:5]],
            "ref_images": ref_images[:6],
            "image_prompts": result["image_prompts"],
            "style_check": result["style_check"],
        }

    def _resolve_reference_notes(self, topic: str, reference_notes: List) -> List[Dict]:
        if reference_notes and isinstance(reference_notes, list):
            first = reference_notes[0]
            if isinstance(first, dict):
                return reference_notes
        from .crawler import Crawler

        crawler = Crawler(self.config)
        return crawler.get_cached_reference(topic)

    def _build_reference_summaries(self, notes: List[Dict]) -> List[str]:
        summaries = []
        for note in notes[:5]:
            title = note.get("displayTitle") or note.get("title", "")
            content = note.get("content", "") or note.get("desc", "")
            user = note.get("user", "")
            liked = note.get("likedCount", 0)
            collected = note.get("collectedCount", 0)
            if title:
                summaries.append(
                    f"标题: {title}\n作者: {user}\n互动: 点赞{liked} 收藏{collected}\n摘要: {content[:160]}"
                )
        return summaries

    def _extract_reference_images(self, notes: List[Dict]) -> List[str]:
        images: List[str] = []
        for note in notes[:5]:
            image_url = note.get("imageUrl")
            if image_url:
                images.append(image_url)
            extra = note.get("image_list") or note.get("images", [])
            if isinstance(extra, list):
                for item in extra[:2]:
                    if isinstance(item, dict):
                        url = item.get("url") or item.get("path")
                        if url:
                            images.append(url)
        return images

    def _generate_post_package(
        self,
        *,
        topic: str,
        guides: Dict[str, str],
        ref_summaries: List[str],
        retry: bool,
    ) -> Dict:
        prompt = self._build_post_prompt(topic, guides, ref_summaries)
        system_prompt = (
            "你是小红书文案生成器。你必须严格遵守用户提供的全部指导文件。"
            "如果指导文件和你的习惯冲突，以指导文件为绝对优先级。"
            "输出必须是合法 JSON，不要输出解释。"
        )
        result = self.provider.generate_json(
            prompt,
            system_prompt=system_prompt,
            max_output_tokens=1800,
            temperature=0.8,
        )

        normalized = {
            "title": self._clean_line(result.get("title", "")),
            "content": (result.get("content", "") or "").strip(),
            "tags": self._normalize_tags(result.get("tags", [])),
            "image_prompts": self._normalize_short_lines(result.get("image_prompts", []), 5),
        }
        issues = self.validate_post(normalized)
        normalized["style_check"] = {"passed": not issues, "issues": issues}

        if issues and retry:
            repair_prompt = self._build_repair_prompt(topic, guides, ref_summaries, normalized, issues)
            repaired = self.provider.generate_json(
                repair_prompt,
                system_prompt=system_prompt,
                max_output_tokens=1800,
                temperature=0.5,
            )
            normalized = {
                "title": self._clean_line(repaired.get("title", "")),
                "content": (repaired.get("content", "") or "").strip(),
                "tags": self._normalize_tags(repaired.get("tags", [])),
                "image_prompts": self._normalize_short_lines(repaired.get("image_prompts", []), 5),
            }
            issues = self.validate_post(normalized)
            normalized["style_check"] = {"passed": not issues, "issues": issues}

        return normalized

    def _build_post_prompt(self, topic: str, guides: Dict[str, str], ref_summaries: List[str]) -> str:
        ref_text = "\n\n".join(ref_summaries) if ref_summaries else "（暂无参考素材）"
        return f"""请基于以下资料生成一篇小红书帖子，严格服从指导文件。

【人格设定 / 必须遵守】
{guides["personality"]}

【评论口语风格 / 必须吸收其自然口吻，但不要把它写成评论】
{guides["comment_guidance"]}

【帖子结构与排版规则 / 必须遵守】
{guides["content_style_guide"]}

【参考爆款摘要】
{ref_text}

【本次话题】
{topic}

请输出 JSON，对象字段固定为：
{{
  "title": "20字以内标题",
  "content": "帖子正文",
  "tags": ["#标签1", "#标签2", "#标签3"],
  "image_prompts": ["配图描述1", "配图描述2", "配图描述3"]
}}

硬性要求：
1. 绝对不能脱离指导文件。
2. 标题必须控制在20字以内。
3. 正文必须像真人发帖，不要客服腔，不要营销腔。
4. 正文分段自然，保留呼吸感。
5. 标签 3 到 5 个，必须以 # 开头。
6. image_prompts 输出 3 到 5 条，适合生成生活化真实配图。
7. 不要输出 markdown，不要输出解释。"""

    def _build_repair_prompt(
        self,
        topic: str,
        guides: Dict[str, str],
        ref_summaries: List[str],
        current: Dict,
        issues: List[str],
    ) -> str:
        ref_text = "\n\n".join(ref_summaries) if ref_summaries else "（暂无参考素材）"
        return f"""下面这份帖子没有通过校验，请只修复问题并重新输出合法 JSON。

【人格设定 / 必须遵守】
{guides["personality"]}

【评论风格指导】
{guides["comment_guidance"]}

【帖子风格与结构指导 / 必须遵守】
{guides["content_style_guide"]}

【参考爆款摘要】
{ref_text}

【话题】
{topic}

【当前输出】
{current}

【必须修复的问题】
{issues}

重新输出 JSON，对象字段仍然只能是 title、content、tags、image_prompts。"""

    def validate_post(self, post: Dict) -> List[str]:
        issues = []
        title = post.get("title", "")
        content = post.get("content", "")
        tags = post.get("tags", [])
        image_prompts = post.get("image_prompts", [])

        if not title:
            issues.append("标题不能为空")
        if len(title) > 20:
            issues.append("标题必须在20字以内")
        if "1." in content or "2." in content:
            issues.append("正文不能写成编号清单")
        paragraphs = [p.strip() for p in content.split("\n\n") if p.strip()]
        if len(paragraphs) < 2:
            issues.append("正文至少需要2段，保持留白感")
        if not content:
            issues.append("正文不能为空")
        if not (3 <= len(tags) <= 5):
            issues.append("标签数量必须是3到5个")
        if any(not tag.startswith("#") for tag in tags):
            issues.append("所有标签必须以 # 开头")
        if not (3 <= len(image_prompts) <= 5):
            issues.append("配图描述必须提供3到5条")
        return issues

    def _normalize_tags(self, value: Optional[List[str]]) -> List[str]:
        if isinstance(value, str):
            value = [item.strip() for item in value.splitlines() if item.strip()]
        value = value or []
        tags = []
        for item in value:
            item = self._clean_line(str(item))
            if not item:
                continue
            if not item.startswith("#"):
                item = f"#{item.lstrip('#')}"
            tags.append(item)
        deduped = []
        for tag in tags:
            if tag not in deduped:
                deduped.append(tag)
        return deduped[:5]

    def _normalize_short_lines(self, value: Optional[List[str]], limit: int) -> List[str]:
        if isinstance(value, str):
            value = [item.strip("- ").strip() for item in value.splitlines() if item.strip()]
        prompts = []
        for item in value or []:
            cleaned = self._clean_line(str(item))
            if cleaned:
                prompts.append(cleaned[:40])
        deduped = []
        for item in prompts:
            if item not in deduped:
                deduped.append(item)
        return deduped[:limit]

    def _clean_line(self, text: str) -> str:
        return text.strip().strip('"').strip("'").strip()
