---
name: meeting-to-todo
version: 1.1.0
description: "会议录音/视频自动转飞书任务流水线。当用户要把会议录音、会议视频、妙记、会议逐字稿转成待办任务、ToDo、行动项时使用本 skill；也适用于「会议转任务」「妙记转任务」「上传录音自动生成任务」「Kimi 解析会议纪要创建子任务」等场景。流程：媒体/妙记 → 飞书妙记文字稿 → Kimi 结构化解析 → 飞书任务（归类 + 子任务）。必须在飞书生态内完成，优先用 lark-cli 与本 skill 自带脚本，不要改用 whisper 等本地 ASR。"
compatibility: "Requires lark-cli (global), Python 3.10+. Read references/lark-cli-essentials.md before running write operations."
---

# 会议转飞书任务（meeting-to-todo）

将**会议录音/视频 → 飞书妙记文字稿 → Kimi 结构化解析 → 飞书任务自动创建**串成一条流水线。任务按**类别**分组，具体行动项的细节以**子任务**呈现。

需求来源：[会议转参会人员 ToDoAI 赋能拆解](https://xcnjends1gwm.feishu.cn/wiki/LgtAwgZnGiGtNYk3WEYcJ7S1nig)

## 前置配置

### 1. 飞书认证

```bash
lark-cli doctor
lark-cli auth status
```

确认 `user` 身份可用。若缺少权限，按 [references/lark-cli-essentials.md](references/lark-cli-essentials.md) 执行 `auth login`。

### 2. AI 模型配置

复制配置模板并填写你的模型信息：

```bash
cp config.example.json config.json
```

编辑 `config.json`：

```json
{
  "model": {
    "url": "https://api.moonshot.cn/v1",
    "name": "moonshot-v1-128k",
    "api_key": "你的 API 密钥"
  },
  "feishu": {
    "tasklist_id": ""
  }
}
```

**配置项说明**：

| 字段 | 必填 | 说明 |
|------|------|------|
| `model.url` | 是 | 模型 API 地址（兼容 OpenAI 格式） |
| `model.name` | 是 | 模型名称 |
| `model.api_key` | 是 | API 密钥 |
| `feishu.tasklist_id` | 否 | 默认任务清单 GUID |

> **兼容性**：支持任何兼容 OpenAI API 格式的模型服务（Moonshot、DeepSeek、OpenAI 等）。

## 触发方式

### 方式一：一键流水线（推荐）

直接告诉 Agent 你想转换的会议来源：

```
# 本地文件
python scripts/run_pipeline.py --file ./meeting.mp4

# 妙记链接
python scripts/run_pipeline.py --minute-url "https://xxx.feishu.cn/minutes/obcnxxx"

# 妙记 Token
python scripts/run_pipeline.py --minute-token obcnxxx

# 已结束的会议 ID
python scripts/run_pipeline.py --meeting-id 69xxxxxxxxxxxxx28
```

### 方式二：自然语言触发

对 Agent 说：
- "帮我把这个会议录音转成飞书任务"
- "把这个妙记链接的任务拆出来"
- "解析这场会议的待办事项"

### 方式三：分步执行（调试用）

```bash
# Step 1: 获取文字稿
python scripts/fetch_transcript.py --file ./meeting.mp4 --output-dir ./runs/demo

# Step 2: Kimi 解析
python scripts/parse_with_kimi.py --transcript ./runs/demo/transcript.txt --output ./runs/demo/parsed_tasks.json

# Step 3: 创建任务（需先确认解析结果）
python scripts/create_feishu_tasks.py --input ./runs/demo/parsed_tasks.json --assignee-me
```

## 常用参数

| 参数 | 说明 |
|------|------|
| `--dry-run` | 只解析、不创建任务 |
| `--assignee-me` | 未识别负责人时默认分配给当前登录用户 |
| `--tasklist-id <guid>` | 写入指定任务清单（覆盖 config.json） |
| `--output-dir ./runs/xxx` | 保存 transcript、Kimi JSON、创建结果 |

## Agent 工作流

当用户给出会议媒体、妙记链接或「帮我把这场会的待办建到飞书」：

1. 读取本 SKILL.md 与 `references/lark-cli-essentials.md`
2. 运行 `run_pipeline.py --dry-run`，把 Kimi 解析出的任务树展示给用户
3. 用户确认后去掉 `--dry-run` 正式创建
4. 汇报：父任务/子任务链接、类别数量、未匹配负责人名单

## 安全与边界

- 写入飞书任务前必须确认用户意图
- 禁止在日志中输出 `api_key`、appSecret、accessToken
- 妙记异步生成时脚本会自动轮询；超时后提示用户稍后重试
- Bot 身份不可用时应使用 `--as user`（脚本默认 user）
- `config.json` 已加入 `.gitignore`，不会被提交到仓库

## bundled 资源

| 路径 | 用途 |
|------|------|
| `config.example.json` | 配置模板（复制为 config.json） |
| `scripts/run_pipeline.py` | 端到端编排 |
| `scripts/fetch_transcript.py` | lark-cli 拉取逐字稿 |
| `scripts/parse_with_kimi.py` | Kimi 结构化解析 |
| `scripts/create_feishu_tasks.py` | 创建归类任务 + 子任务 |
| `references/lark-cli-essentials.md` | 内嵌 lark-shared / minutes / vc / task 要点 |
| `references/kimi-prompt.md` | Kimi 提示词 |
| `references/output-schema.json` | 解析输出 JSON Schema |
