"""人类行为模拟器 - 模拟真实用户操作模式"""
import random
import time
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from playwright.sync_api import Page, Locator

import logging
logger = logging.getLogger(__name__)


class HumanSimulator:
    """模拟真人行为的延迟和轨迹"""

    def __init__(self, config: dict, debug: bool = False):
        self.debug = debug
        self.delay_min = config.get("delay", {}).get("min", 1)
        self.delay_max = config.get("delay", {}).get("max", 5)
        self.mouse_speed_min = config.get("mouse_speed", {}).get("min", 200)
        self.mouse_speed_max = config.get("mouse_speed", {}).get("max", 800)
        self.scroll_min = config.get("scroll", {}).get("min_px", 300)
        self.scroll_max = config.get("scroll", {}).get("max_px", 800)
        self.scroll_wait_min = config.get("scroll", {}).get("min_wait", 0.5)
        self.scroll_wait_max = config.get("scroll", {}).get("max_wait", 2)
        self.action_interval_min = config.get("action_interval", {}).get("min", 3)
        self.action_interval_max = config.get("action_interval", {}).get("max", 10)

    def _log(self, msg: str):
        if self.debug:
            print(f"[HumanSimulator] {msg}")

    def random_delay(self, min_delay: Optional[float] = None, max_delay: Optional[float] = None) -> float:
        """随机延迟"""
        if min_delay is None:
            min_delay = self.delay_min
        if max_delay is None:
            max_delay = self.delay_max
        delay = random.uniform(min_delay, max_delay)
        time.sleep(delay)
        return delay

    def natural_delay(self) -> float:
        """自然打字/思考延迟"""
        return self.random_delay(0.5, 2.0)

    def action_delay(self) -> float:
        """操作间延迟"""
        return self.random_delay(self.action_interval_min, self.action_interval_max)

    def simulate_type(self, page: 'Page', locator: 'Locator', text: str, fast: bool = False):
        """模拟自然打字"""
        try:
            locator.click()
            self._log(f"已点击输入框")
        except Exception as e:
            self._log(f"点击失败: {e}")
            return

        try:
            # 尝试清空内容
            try:
                locator.select_all()
                page.keyboard.press("Control+a")
                page.keyboard.press("Delete")
            except Exception:
                pass

            # 如果使用 fill 方法
            if fast:
                locator.fill(text)
                self._log(f"快速输入文本: {text[:20]}...")
            else:
                # 模拟逐字输入
                for char in text:
                    locator.type(char, delay=random.uniform(0.03, 0.12))
                self._log(f"逐字输入文本: {text[:20]}...")
        except Exception as e:
            self._log(f"输入文本失败，尝试 fill 方法: {e}")
            try:
                locator.fill(text)
            except Exception as e2:
                self._log(f"fill 也失败: {e2}")

    def random_scroll(self, page: 'Page', direction: str = "down"):
        """随机滚动页面"""
        px = random.randint(self.scroll_min, self.scroll_max)
        if direction == "up":
            px = -px

        page.mouse.wheel(0, px)
        wait_time = random.uniform(self.scroll_wait_min, self.scroll_wait_max)
        time.sleep(wait_time)
        return px

    def random_mouse_move(self, page: 'Page', target_x: int, target_y: int):
        """随机鼠标移动路径"""
        try:
            current_x, current_y = page.mouse.position()
            steps = random.randint(8, 15)
            speed = random.randint(self.mouse_speed_min, self.mouse_speed_max)

            for i in range(steps):
                progress = (i + 1) / steps
                # 添加随机偏移
                offset_x = random.randint(-30, 30)
                offset_y = random.randint(-20, 20)
                x = int(current_x + (target_x - current_x) * progress + offset_x)
                y = int(current_y + (target_y - current_y) * progress + offset_y)
                page.mouse.move(x, y)
                time.sleep(speed / 1000)
        except Exception as e:
            self._log(f"鼠标移动失败: {e}")

    def random_click_position(self, page: 'Page', locator: 'Locator'):
        """点击元素内的随机位置"""
        try:
            box = locator.bounding_box()
            if box:
                offset_x = random.randint(int(box["width"] * 0.2), int(box["width"] * 0.8))
                offset_y = random.randint(int(box["height"] * 0.2), int(box["height"] * 0.8))
                x = int(box["x"]) + offset_x
                y = int(box["y"]) + offset_y
                page.mouse.click(x, y)
                self._log(f"随机位置点击: ({x}, {y})")
                return (x, y)
            else:
                locator.click()
                self._log("使用默认点击")
                return None
        except Exception as e:
            self._log(f"随机位置点击失败: {e}")
            try:
                locator.click()
            except Exception:
                pass
            return None

    def random_hover(self, page: 'Page', locator: 'Locator'):
        """随机悬停"""
        try:
            box = locator.bounding_box()
            if box:
                x = int(box["x"] + box["width"] / 2) + random.randint(-20, 20)
                y = int(box["y"] + box["height"] / 2) + random.randint(-20, 20)
                page.mouse.move(x, y)
                time.sleep(random.uniform(0.3, 0.8))
                self._log(f"悬停于: ({x}, {y})")
            else:
                self._log("无法获取元素位置")
        except Exception as e:
            self._log(f"悬停失败: {e}")

    def view_page_naturally(self, page: 'Page', min_duration: int = 5, max_duration: int = 15):
        """自然浏览页面"""
        duration = random.randint(min_duration, max_duration)
        scroll_count = random.randint(2, 5)

        self._log(f"开始自然浏览，时长: {duration}秒，滚动次数: {scroll_count}")

        for i in range(scroll_count):
            direction = random.choice(["down", "up", "down", "down"])
            self.random_scroll(page, direction)
            time.sleep(random.uniform(1, 3))

        # 随机在某处停留
        time.sleep(random.uniform(1, 2))

        return duration

    def random_key_press(self, page: 'Page', key: str):
        """随机按键"""
        try:
            page.keyboard.press(key)
            time.sleep(random.uniform(0.1, 0.3))
        except Exception as e:
            self._log(f"按键失败: {e}")