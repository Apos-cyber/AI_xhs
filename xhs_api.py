"""小红书 API 模块 - 直接 API 调用"""
import json
import time
import random
import hashlib
import logging
from typing import Optional, List, Dict, Tuple

try:
    import requests
except ImportError:
    requests = None

logger = logging.getLogger(__name__)


class XHSAPI:
    """小红书 API 调用类"""

    BASE_URL = "https://edith.xiaohongshu.com"

    def __init__(self, config: dict):
        if requests is None:
            raise RuntimeError("请安装 requests: pip install requests")

        self.config = config
        self.cookie = config.get("xhs", {}).get("cookie", "")
        self.user_agent = config.get("xhs", {}).get("user_agent",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": self.user_agent,
            "Cookie": self.cookie,
            "Referer": "https://www.xiaohongshu.com/",
            "Origin": "https://www.xiaohongshu.com"
        })

    def _sign(self, params: str) -> str:
        """小红书 API 签名（简化版）"""
        # 实际签名算法更复杂，需要逆向分析
        key = "DSBSHKSBDHDJSJSKSJDJD"
        return hashlib.md5(f"{params}{key}".encode()).hexdigest()[:16]

    def _request(self, method: str, url: str, **kwargs) -> Optional[dict]:
        """发送 API 请求"""
        try:
            response = self.session.request(method, url, **kwargs)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"API 请求失败: {e}")
            return None

    def get_user_info(self) -> Optional[dict]:
        """获取用户信息"""
        url = f"{self.BASE_URL}/api/sns/web/v1/user/selfinfo"
        data = self._request("GET", url)
        if data and data.get("success"):
            return data.get("data", {})
        return None

    def search_notes(self, keyword: str, page: int = 1, page_size: int = 20) -> List[dict]:
        """搜索笔记"""
        url = f"{self.BASE_URL}/api/sns/web/v1/search/notes"
        params = {
            "keyword": keyword,
            "page": page,
            "page_size": page_size,
            "search_channel": "search"
        }
        data = self._request("GET", url, params=params)
        if data and data.get("success"):
            return data.get("data", {}).get("items", [])
        return []

    def get_trending_topics(self) -> List[dict]:
        """获取热门话题"""
        url = f"{self.BASE_URL}/api/sns/web/v1/search/topic"
        params = {"hot_list": "true"}
        data = self._request("GET", url, params=params)
        if data and data.get("success"):
            return data.get("data", {}).get("topics", [])
        return []

    def get_note_detail(self, note_id: str) -> Optional[dict]:
        """获取笔记详情"""
        url = f"{self.BASE_URL}/api/sns/web/v1/feed"
        params = {"source_note_id": note_id, "image_formats": "jpg,webp,avif"}
        data = self._request("GET", url, params=params)
        if data and data.get("success"):
            return data.get("data", {}).get("items", [{}])[0]
        return None

    def like_note(self, note_id: str) -> Tuple[bool, str]:
        """点赞笔记（API 方式）"""
        url = f"{self.BASE_URL}/api/sns/web/v1/note/like"
        data = self._request("POST", url, json={"target_note_id": note_id})
        if data and data.get("success"):
            logger.info(f"点赞成功: {note_id}")
            return True, "点赞成功"
        return False, data.get("msg", "点赞失败") if data else "请求失败"

    def unlike_note(self, note_id: str) -> Tuple[bool, str]:
        """取消点赞"""
        url = f"{self.BASE_URL}/api/sns/web/v1/note/unlike"
        data = self._request("POST", url, json={"target_note_id": note_id})
        if data and data.get("success"):
            return True, "取消点赞成功"
        return False, data.get("msg", "操作失败") if data else "请求失败"

    def collect_note(self, note_id: str, collection_id: str = None) -> Tuple[bool, str]:
        """收藏笔记"""
        url = f"{self.BASE_URL}/api/sns/web/v1/note/collect"
        payload = {"target_note_id": note_id}
        if collection_id:
            payload["collection_id"] = collection_id
        data = self._request("POST", url, json=payload)
        if data and data.get("success"):
            return True, "收藏成功"
        return False, data.get("msg", "操作失败") if data else "请求失败"

    def get_user_notes(self, user_id: str, page: int = 1, page_size: int = 20) -> List[dict]:
        """获取用户笔记列表"""
        url = f"{self.BASE_URL}/api/sns/web/v1/user_post"
        params = {
            "user_id": user_id,
            "cursor": str((page - 1) * page_size),
            "num": page_size,
            "image_formats": "jpg,webp,avif"
        }
        data = self._request("GET", url, params=params)
        if data and data.get("success"):
            return data.get("data", {}).get("notes", [])
        return []

    def follow_user(self, user_id: str) -> Tuple[bool, str]:
        """关注用户"""
        url = f"{self.BASE_URL}/api/sns/web/v1/user/follow"
        data = self._request("POST", url, json={"user_id": user_id})
        if data and data.get("success"):
            return True, "关注成功"
        return False, data.get("msg", "操作失败") if data else "请求失败"

    def get_interactions(self, note_id: str, type: str = "like") -> List[dict]:
        """获取笔记互动列表（点赞/收藏用户）"""
        url = f"{self.BASE_URL}/api/sns/web/v1/note/interactions"
        params = {"note_id": note_id, "type": type}
        data = self._request("GET", url, params=params)
        if data and data.get("success"):
            return data.get("data", {}).get("list", [])
        return []

    def get_related_notes(self, note_id: str) -> List[dict]:
        """获取相关推荐笔记"""
        url = f"{self.BASE_URL}/api/sns/web/v1/note/related"
        params = {"note_id": note_id}
        data = self._request("GET", url, params=params)
        if data and data.get("success"):
            return data.get("data", {}).get("notes", [])
        return []


def test_api():
    """测试 API 功能"""
    import yaml

    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    api = XHSAPI(config)
    info = api.get_user_info()
    print(f"用户信息: {info}")


if __name__ == "__main__":
    test_api()