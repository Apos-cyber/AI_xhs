# 小红书自动养号 Agent

自动化小红书账号运营工具，支持发布笔记、自动点赞、评论等操作。

## 功能特性

- **自动发布笔记** - 使用 Playwright 模拟真实用户发布图文笔记
- **智能内容优化** - AI 驱动的标题和正文优化
- **自动互动** - 搜索关键词，自动点赞/评论
- **真人行为模拟** - 随机延迟、鼠标轨迹、滚动等
- **定时任务** - 支持每日发布计划和互动任务调度

## 项目结构

```
F:/AI/小红书/
├── xhs_browser.py      # Playwright 浏览器操作
├── xhs_api.py          # 直接 API 调用
├── content_processor.py  # AI 内容处理
├── human_simulator.py  # 真人行为模拟
├── scheduler.py        # 定时任务调度
├── config.yaml         # 配置文件
├── main.py             # 主入口
└── 素材/
    ├── 文字/
    ├── 图片/
    └── 视频/
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
playwright install chromium
```

### 2. 配置

编辑 `config.yaml`：
- 设置 Cookie（从浏览器开发者工具获取）
- 配置 AI API（可选，用于内容优化）
- 调整每日操作限额

### 3. 使用

```bash
# 获取用户信息
python main.py info

# 发布笔记（使用素材目录内容）
python main.py publish

# 自动点赞
python main.py like -k 穿搭 美妆

# 自动评论
python main.py comment -k 穿搭 美妆 -n 5

# 运行定时任务
python main.py schedule
```

## 配置说明

### Cookie 获取

1. 打开小红书网页版并登录
2. 按 F12 打开开发者工具
3. 切换到 Network 标签
4. 刷新页面，找到任意请求
5. 在 Headers 中复制 Cookie 值

### 每日限制

| 操作 | 默认限额 |
|------|----------|
| 发布笔记 | 3 篇/天 |
| 点赞 | 20 次/天 |
| 评论 | 10 次/天 |

## 注意事项

- Cookie 有效期有限，建议定期更新
- 遵守平台规则，模拟真人操作
- 每日操作不要超过限额，避免被检测