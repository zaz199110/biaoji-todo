---
name: meeting-to-todo
version: 1.0.0
description: "会议录音/视频自动转飞书任务流水线。当用户要把会议录音、会议视频、妙记、会议逐字稿转成待办任务、ToDo、行动项时使用本 skill；也适用于「会议转任务」「妙记转任务」「上传录音自动生成任务」「Kimi 解析会议纪要创建子任务」等场景。流程：媒体/妙记 → 飞书妙记文字稿 → Kimi 结构化解析 → 飞书任务（归类 + 子任务）。必须在飞书生态内完成，优先用 lark-cli 与本 skill 自带脚本，不要改用 whisper 等本地 ASR。"
compatibility: "Requires lark-cli (global), Python 3.10+, KIMI_API_KEY. Read references/lark-cli-essentials.md before running write operations."
---

# 会议转飞书任务（meeting-to-todo）

将**会议录音/视频 → 飞书妙记文字稿 → Kimi 结构化解析 → 飞书任务自动创建**串成一条流水线。任务按**类别**分组，具体行动项的细节以**子任务**呈现。

需求来源：[会议转参会人员 ToDoAI 赋能拆解](https://xcnjends1gwm.feishu.cn/wiki/LgtAwgZnGiGtNYk3WEYcJ7S1nig)

## 前置检查

```bash
lark-cli doctor
lark-cli auth status
```

确认 `user` 身份可用。若缺少权限，按 [references/lark-cli-essentials.md](references/lark-cli-essentials.md) 执行 `auth login`。

复制并填写环境变量：

```bash
cp config.example.env .env
# 编辑 .env，至少设置 KIMI_API_KEY
```

## 一键流水线（推荐）

```bash
python scripts/run_pipeline.py --file ./meeting.mp4
python scripts/run_pipeline.py --minute-url "https://xxx.feishu.cn/minutes/obcnxxx"
python scripts/run_pipeline.py --minute-token obcnxxx
python scripts/run_pipeline.py --meeting-id 69xxxxxxxxxxxxx28
```

常用参数：

| 参数 | 说明 |
|------|------|
| `--dry-run` | 只解析、不创建任务 |
| `--assignee-me` | 未识别负责人时默认分配给当前登录用户 |
| `--tasklist-id <guid>` | 写入指定任务清单 |
| `--output-dir ./runs/xxx` | 保存 transcript、Kimi JSON、创建结果 |

## 分步执行（调试 / 人工介入）

### Step 1 — 获取文字稿

**本地音视频**（标准路径，禁止 whisper 本地转写）：

```bash
lark-cli drive +upload --file <media>
lark-cli minutes +upload --file-token <file_token>
# 从 minute_url 提取 minute_token
lark-cli vc +notes --minute-tokens <minute_token>
```

**已有妙记 / 会议**：见 [references/lark-cli-essentials.md](references/lark-cli-essentials.md)。

或使用脚本：

```bash
python scripts/fetch_transcript.py --file ./meeting.mp4 --output-dir ./runs/demo
python scripts/fetch_transcript.py --minute-token obcnxxx --output-dir ./runs/demo
```

输出：`transcript.txt`、元数据 JSON。

### Step 2 — Kimi 结构化解析

```bash
python scripts/parse_with_kimi.py \
  --transcript ./runs/demo/transcript.txt \
  --output ./runs/demo/parsed_tasks.json
```

解析 schema 见 [references/output-schema.json](references/output-schema.json)。Prompt 模板见 [references/kimi-prompt.md](references/kimi-prompt.md)。

**任务结构约定**：

- `categories[]` — 归类（如「产品」「研发」「跟进事项」）
- `categories[].tasks[]` — 该类下的主任务
- `categories[].tasks[].subtasks[]` — 细节子任务

### Step 3 — 创建飞书任务

创建前**必须向用户展示**解析结果并确认（写操作）。

```bash
python scripts/create_feishu_tasks.py \
  --input ./runs/demo/parsed_tasks.json \
  --assignee-me \
  --tasklist-id <optional>
```

映射规则：

1. 每个 **category** → 一条父任务（标题 = 类别名，描述 = 类别摘要）
2. 每个 **task** → 父任务的子任务（`task subtasks create`）
3. 每个 **subtask** → 再挂到对应 task 的子任务下
4. `assignee_name` 会通过 `lark-cli contact +search-user` 解析为 `open_id`；解析失败且传入 `--assignee-me` 时分配给当前用户

## Agent 工作流

当用户给出会议媒体、妙记链接或「帮我把这场会的待办建到飞书」：

1. 读取本 SKILL.md 与 `references/lark-cli-essentials.md`
2. 运行 `run_pipeline.py --dry-run`，把 Kimi 解析出的任务树展示给用户
3. 用户确认后去掉 `--dry-run` 正式创建
4. 汇报：父任务/子任务链接、类别数量、未匹配负责人名单

## 安全与边界

- 写入飞书任务前必须确认用户意图
- 禁止在日志中输出 `KIMI_API_KEY`、appSecret、accessToken
- 妙记异步生成时脚本会自动轮询；超时后提示用户稍后重试
- Bot 身份不可用时应使用 `--as user`（脚本默认 user）

##  bundled 资源

| 路径 | 用途 |
|------|------|
| `scripts/run_pipeline.py` | 端到端编排 |
| `scripts/fetch_transcript.py` | lark-cli 拉取逐字稿 |
| `scripts/parse_with_kimi.py` | Kimi 结构化解析 |
| `scripts/create_feishu_tasks.py` | 创建归类任务 + 子任务 |
| `references/lark-cli-essentials.md` | 内嵌 lark-shared / minutes / vc / task 要点 |
| `references/kimi-prompt.md` | Kimi 提示词 |
| `references/output-schema.json` | 解析输出 JSON Schema |
