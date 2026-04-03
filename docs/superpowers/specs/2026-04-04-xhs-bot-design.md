# 小红书自动养号 Agent — 重构设计

## 1. 概述

### 目标
将现有散落的脚本整合为统一的 **话题 → 爬取 → 生成 → 人工审核 → 发布** 管道。

### 核心价值
- 一个入口处理所有话题，不用每次新建 py 文件
- 登录状态统一管理，不丢失
- 全程可追溯每篇稿子的状态
- 人工把关后才发布

---

## 2. 架构概览

```
┌──────────────────────────────────────────────────────────────┐
│                         run.py                               │
│                   （统一入口 CLI）                           │
└──────────────────────────────────────────────────────────────┘
                              │
         ┌────────────────────┼────────────────────┐
         ▼                    ▼                    ▼
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  任务队列   │     │   爬虫模块  │     │  AI 生成器  │
│ (SQLite)    │     │             │     │             │
└─────────────┘     └─────────────┘     └─────────────┘
                              │                    │
                              ▼                    ▼
                    ┌─────────────────┐    ┌─────────────────┐
                    │   参考素材库    │───▶│   状态机引擎   │
                    │  (JSON文件)     │    │                │
                    └─────────────────┘    └─────────────────┘
                                                  │
                              ┌───────────────────┼───────────────────┐
                              ▼                   ▼                   ▼
                    ┌─────────────────┐ ┌───────────────┐ ┌─────────────────┐
                    │  图片处理模块   │ │ 图片识别模块  │ │  XHSBrowser     │
                    │ image_handler   │ │ image_under-  │ │  (统一登录态)  │
                    │                 │ │ stand (MCP)   │ │                 │
                    └─────────────────┘ └───────────────┘ └─────────────────┘
```

---

## 3. 任务状态机

### 状态定义

| 状态 | 说明 |
|------|------|
| `NEW` | 话题已添加，待处理 |
| `CRAWLING` | 正在爬取爆款笔记 |
| `GENERATING` | 正在 AI 生成文案 |
| `REVIEW` | 等待人工审核 |
| `APPROVED` | 已审核通过，待发布 |
| `REJECTED` | 已审核拒绝，存档 |
| `PUBLISHED` | 已发布到小红书 |
| `FAILED` | 某步骤失败，可重试 |

### 状态流转

```
NEW → CRAWLING → GENERATING → REVIEW
                              ↓
                    APPROVED → PUBLISHED
                    REJECTED
                       ↓
                    (存档，不继续)
```

---

## 4. 目录结构（重构后）

```
F:\AI\小红书\
├── run.py                          # 统一入口
├── bot/
│   ├── __init__.py
│   ├── cli.py                      # CLI 命令解析
│   ├── db.py                       # SQLite 任务队列
│   ├── state_machine.py            # 状态流转引擎
│   ├── crawler.py                  # 爆款爬虫（重构）
│   ├── generator.py                # AI 生成器
│   ├── image_handler.py            # 图片处理（下载/AI生成/版权图库）
│   ├── image_understand.py         # 图片识别（MCP MiniMax 视觉理解）
│   ├── browser.py                  # 统一浏览器/XHSBrowser
│   ├── publisher.py                # 发布执行器
│   └── models.py                   # 数据模型
├── config.yaml                     # 配置文件
├── data/
│   ├── tasks.db                    # SQLite 任务库
│   └── reference/                  # 参考素材（爬取缓存）
├── docs/
│   └── superpowers/
│       └── specs/
│           └── 2026-04-04-xhs-bot-design.md
└── [原有脚本保留]                   # 暂时不删，之后逐步迁移
```

---

## 5. 核心模块设计

### 5.1 统一入口 `run.py`

```bash
# 添加话题
python run.py add "美食探店"

# 查看状态
python run.py status

# 审核队列
python run.py review

# 审核操作
python run.py review
python run.py approve <task_id>
python run.py reject <task_id>
python run.py edit <task_id>      # 手动调整文案

# 强制重跑失败任务
python run.py retry <task_id>

# 启动 worker（后台持续运行）
python run.py worker
```

### 5.2 任务队列 `bot/db.py`

使用 SQLite 存储任务，轻量且不需要额外服务。

```python
class TaskDB:
    def add(self, topic: str) -> int: ...
    def get(self, task_id: int) -> Task: ...
    def list_by_status(self, status: Status) -> List[Task]: ...
    def update_status(self, task_id: int, status: Status): ...
    def save_draft(self, task_id: int, title: str, content: str, refs: List[str]): ...
    def get_pending() -> List[Task]: ...
```

**Task 模型：**
```python
@dataclass
class Task:
    id: int
    topic: str
    status: Status
    created_at: datetime
    updated_at: datetime
    reference_notes: List[str]   # 爬取到的参考笔记ID列表
    generated_title: str = None
    generated_content: str = None
    source_refs: List[str] = None  # 参考的爆款标题列表
    images: List[str] = None        # 配图路径列表（本地临时文件）
    error_msg: str = None
```

### 5.3 状态机引擎 `bot/state_machine.py`

```python
class StateMachine:
    def process(self, task: Task) -> Task:
        """根据当前状态处理任务，返回更新后的任务"""
        handlers = {
            Status.NEW:        self._handle_new,
            Status.CRAWLING:   self._handle_crawling,
            Status.GENERATING: self._handle_generating,
            Status.APPROVED:   self._handle_publish,
        }
        return handlers.get(task.status, self._noop)(task)
```

### 5.4 爬虫模块 `bot/crawler.py`

- 搜索给定话题的爆款笔记（复用现有 `xhs_api.py` 逻辑）
- 提取标题、内容、标签
- 将结果存入 `data/reference/<topic>.json`
- 返回参考素材路径

### 5.5 AI 生成器 `bot/generator.py`

**输入：** topic + 参考素材路径
**输出：** `{"title": "...", "content": "...", "refs": [...], "images": [...]}`

Prompt 设计：
1. 读取 `personality.md` — 人设（19-23岁深圳大学生，开朗自嘲）
2. 读取 `comment_guidance.md` — 风格（口语化、自然不AI）
3. 读取参考爆款笔记（最多5篇）
4. 生成新标题 + 正文
5. 标注参考了哪些爆款
6. 生成过程中顺便描述需要什么配图（供图生模块使用）

### 5.5.1 图片模块 `bot/image_handler.py`

**图片来源优先级：**
1. **爬取参考笔记的图片** — 从爆款笔记里下载相关图片（需处理版权风险，标记来源）
2. **AI 生成图片** — 调用 MiniMax/即梦等图生图 API，根据文案内容生成配图
3. **版权免费图库** — Unsplash/Pexels 等无版权图库搜索相关图片

**配图数量：** 尽量 4-9 张（小红书推荐 3-9 图）

**图片处理流程：**
```
文案生成完成
    ↓
检查参考笔记图片是否可用（版权合规）
    ├─ 可用 → 下载加入候选
    └─ 不可用 → 跳过
    ↓
AI 根据文案内容描述生成配图（3-6张）
    ↓
合并去重，凑够 4-9 张
    ↓
保存到本地临时目录，供发布使用
```

**注意：** 所有图片在发布前会提示用户确认。

### 5.5.2 图片识别模块 `bot/image_understand.py`

使用 `mcp__MiniMax__understand_image` 调用 MiniMax 视觉理解 API，在两个环节发挥作用：

**环节一：从参考笔记图片中提取信息**
- **OCR 文字提取** — 从参考爆款笔记的图片中提取文字内容，补充到参考素材库
- **风格/主体识别** — 分析参考图片的风格（美食/穿搭/风景）、色调、场景，帮助 AI 生成相似配图
- **构图分析** — 识别图片构图方式（俯拍/仰拍/特写），生成更自然的配图

**环节二：生成的配图质量检查**
- **内容匹配检查** — 生成的配图是否和文案描述的场景/主体一致
- **合规检查** — 图片是否有文字违规、敏感内容
- **质量评分** — 图片清晰度、构图是否适合小红书风格

```python
async def understand_image(image_path: str, prompt: str) -> str:
    """调用 MiniMax 图片理解 API

    Args:
        image_path: 图片路径（本地或 URL）
        prompt: 询问内容，如 "这张图里有什么文字？" 或 "描述这张图的风格和主体"

    Returns:
        AI 对图片的理解描述
    """
    # 通过 MCP 调用 mcp__MiniMax__understand_image
    ...
```

**识别结果用途：**
- OCR 提取的文字 → 加入参考素材，辅助 AI 生成更准确的内容
- 风格分析结果 → 传给图生图 Prompt，让生成的图更符合话题风格
- 配图质量报告 → 审核时展示，辅助你判断是否需要重新生成

将现有的 `XHSBrowser` 封装为一个**单例**，生命周期由 `run.py worker` 管理。

```python
class BrowserManager:
    _instance = None

    def get_browser(self) -> XHSBrowser:
        """获取或创建浏览器实例（复用同一 session）"""
        ...

    def ensure_logged_in(self):
        """确保已登录，使用 xhs_storage_state.json"""
        ...

    def close(self):
        """关闭浏览器"""
        ...
```

**登录态持久化：**
- 启动时检查 `xhs_storage_state.json` 是否有效
- 无效则调用 `login_save_state.py` 流程（弹出浏览器让用户扫码）
- 登录成功后保存 state
- BrowserManager 整个 worker 生命周期复用同一 browser instance

### 5.7 发布执行器 `bot/publisher.py`

```python
class Publisher:
    def publish(self, title: str, content: str, images: List[str] = None) -> bool:
        """发布笔记到小红书（草稿箱或直接发布）"""
        # 使用 BrowserManager 的 browser instance
        ...
```

---

## 6. 工作流详解

### 6.1 Worker 循环

```python
def worker_loop():
    browser_mgr = BrowserManager()
    browser_mgr.ensure_logged_in()

    while True:
        # 获取所有 NEW 和 FAILED 任务
        pending = db.get_pending()

        for task in pending:
            try:
                task = state_machine.process(task)
                db.update(task)
            except Exception as e:
                task.status = Status.FAILED
                task.error_msg = str(e)
                db.update(task)

        time.sleep(30)  # 每30秒检查一次
```

### 6.2 审核流程

```bash
$ python run.py review

=== 待审核 (2) ===
─────────────────────────────────────
[1] 美食探店
     状态: REVIEW
     时间: 2026-04-04 10:30
─────────────────────────────────────
标题: 深圳人找不到的5家社区小店

正文:
路过十次都不会注意的一家店
藏在城中村里，没有招牌
但吃过一次就忘不了...

配图: 6张（含3张AI生成 + 3张网络图）
  📎 /tmp/xhs_img_xxx1.jpg
  📎 /tmp/xhs_img_xxx2.jpg
  ...

配图识别结果:
  ✓ 图片1: 城中村街景，暖色调，适合美食内容
  ✓ 图片2: 餐厅内景，暖光，无文字合规
  ⚠ 图片3: AI生成，主体是美食但背景略微模糊
  ✓ 质量评分: 8/10

参考爆款: 3篇
  - "深圳人私藏的社区美食地图..."
  - "城中村才是美食荒漠的绿洲"
  - "人均30吃到撑的宝藏小店"

─────────────────────────────────────
[2] 深圳周末去哪玩
     ...

$ python run.py approve 1
$ python run.py reject 2

# 手动调整文案后再审核
$ python run.py edit 1
# 会打开临时文件让你编辑标题和正文，保存后自动进入 APPROVED 状态
```

**审核操作：**
- `approve <id>` — 直接发布
- `reject <id>` — 拒绝并存档
- `edit <id>` — 打开临时文件让你修改文案，保存后自动 APPROVED
- `view <id>` — 查看完整详情

---

## 7. 配置 `config.yaml`

```yaml
xhs:
  user_agent: "..."
  # cookie 可选，主要依赖 storage_state
  # cookie: "..."
  publish_schedule: ["09:00", "12:00", "20:00"]
  daily_limit:
    publish: 3
    like: 20
    comment: 10

browser:
  headless: false
  slow_mo: 50
  viewport:
    width: 1280
    height: 720

ai:
  api_key: "${MINIMAX_API_KEY}"
  base_url: "https://api.minimax.chat/v1"
  model: "MiniMax-M2.7-highspeed"

bot:
  worker_interval: 30        # worker 检查间隔（秒）
  max_ref_notes: 5            # 参考爆款数量
  default_category: "美食"    # 默认分类
```

---

## 8. 重构原则

1. **保留现有可运行模块** — `xhs_browser.py`、`content_processor.py` 等先保留，逐步迁移
2. **一个功能只出现一次** — 登录逻辑只在 `BrowserManager`，爬虫只在 `crawler.py`
3. **数据库是唯一真相源** — 所有任务状态以 SQLite 为准
4. **CLI 优先** — 不做 Web 界面，先跑通核心流程
5. **人工审核不可跳过** — `REVIEW` 状态必须人工介入才能流转到 `APPROVED`

---

## 9. 实施计划（初步）

**Phase 1: 基础设施**
- [ ] 创建 `bot/` 目录结构
- [ ] 实现 `TaskDB`（SQLite）
- [ ] 实现 `StateMachine`
- [ ] 重构 `BrowserManager`

**Phase 2: 核心流程**
- [ ] 实现 `crawler.py`（搜索爆款）
- [ ] 实现 `generator.py`（AI 生成）
- [ ] 实现 `image_handler.py`（图片下载/AI生成）
- [ ] 实现 `image_understand.py`（图片识别/MCP）
- [ ] 实现 `publisher.py`（发布到草稿箱）
- [ ] 实现 `run.py` CLI

**Phase 3: 打磨**
- [ ] `login_save_state.py` 集成到 BrowserManager
- [ ] 错误处理和重试机制
- [ ] `review` 命令美化输出

---

## 10. 待确认

- [x] 发布到草稿箱还是直接发布？→ **草稿箱**，等你最终确认
- [x] 图片怎么处理？→ **配图**，优先网上找（注意版权）+ 自己 AI 生成，尽量多张
- [x] 定时发布的调度逻辑是否保留？→ **以后再说**，当前不做定时
