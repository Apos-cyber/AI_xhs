"""图片理解模块 - 使用 MiniMax MCP 视觉理解 API"""
import logging
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class ImageUnderstander:
    """封装 mcp__MiniMax__understand_image 调用"""

    def understand_image(self, image_path: str, prompt: str) -> str:
        """调用 MiniMax 图片理解 API

        Args:
            image_path: 图片路径（本地或 URL）
            prompt: 询问内容

        Returns:
            AI 对图片的理解描述
        """
        try:
            # 通过 MCP tool 调用
            from mcp__MiniMax__understand_image import understand_image
            result = understand_image(image_path=image_path, prompt=prompt)
            return result
        except ImportError:
            logger.warning("MCP MiniMax 图片理解工具未安装，图片理解功能不可用")
            return "[图片理解功能需要配置 MCP 服务]"
        except Exception as e:
            logger.error(f"图片理解失败: {e}")
            return f"[理解失败: {e}]"

    def extract_text_from_image(self, image_path: str) -> str:
        """从图片中提取文字（OCR）"""
        prompt = "请提取这张图片中的所有文字内容，原文输出，不要总结。"
        return self.understand_image(image_path, prompt)

    def analyze_image_style(self, image_path: str) -> str:
        """分析图片风格、主体、场景"""
        prompt = "描述这张图的风格（美食/穿搭/风景等）、色调、场景和主体内容，用于判断是否适合小红书配图。"
        return self.understand_image(image_path, prompt)

    def check_image_quality(self, image_path: str) -> Dict[str, any]:
        """检查图片质量

        Returns:
            {"score": 1-10, "issues": [...], "summary": "..."}
        """
        prompt = """你是一个小红书配图质量审核员。请评估这张图片：

1. 内容是否和文案匹配（高/中/低）
2. 是否有文字违规或敏感内容（有/无）
3. 图片清晰度和构图质量（1-10分）
4. 整体是否适合作为小红书配图（适合/不适合）

请用 JSON 格式输出：{"match":"高/中/低","violation":"有/无","score":数字,"suitable":"适合/不适合","reason":"原因"}"""
        result = self.understand_image(image_path, prompt)
        try:
            import json
            import re
            match = re.search(r'\{.*\}', result, re.DOTALL)
            if match:
                return json.loads(match.group())
        except Exception:
            pass
        return {"score": 5, "issues": ["无法解析质量检查结果"], "summary": result}

    def batch_check_images(self, image_paths: List[str]) -> List[Dict]:
        """批量检查图片质量"""
        results = []
        for path in image_paths:
            quality = self.check_image_quality(path)
            style = self.analyze_image_style(path)
            results.append({
                "path": path,
                "quality": quality,
                "style": style,
            })
        return results
