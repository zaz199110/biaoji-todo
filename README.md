# biaoji-todo

把会议录音、视频或飞书妙记，自动变成飞书里可执行的待办任务。

**会议媒体 / 妙记链接 → 飞书妙记逐字稿 → Kimi 结构化解析 → 飞书任务（分类 + 子任务）**

全程在飞书生态内完成转写与任务写入，依赖 [飞书 CLI（lark-cli）](https://www.feishu.cn/feishu-cli) 与 AI 模型 API。

## 功能

- 支持**本地音视频**、**飞书妙记 URL**、**会议 ID** 作为输入
- 使用飞书妙记生成带说话人的逐字稿（不依赖本地 Whisper）
- 用 Kimi 从会议内容提取行动项，并按主题**归类**
- 在飞书中创建**父任务（类别）→ 子任务（行动项）→ 孙任务（细节）**
- `--dry-run` 先预览解析结果，确认后再写入任务
- `--assignee-me` 将未识别负责人默认分给当前登录用户
- **可配置模型**：支持任何兼容 OpenAI API 格式的模型服务（Moonshot、DeepSeek、OpenAI 等）

## 环境要求

| 依赖 | 说明 |
|------|------|
| [Node.js](https://nodejs.org/) | 安装 `lark-cli` |
| Python 3.10+ | 运行流水线脚本 |
| 飞书账号 + 开放平台应用 | `lark-cli config init` 配置 |
| AI 模型 API Key | Moonshot / DeepSeek / OpenAI 等 |

## 部署步骤

### 1. 克隆仓库

```bash
git clone https://github.com/zaz199110/biaoji-todo.git
cd biaoji-todo/meeting-to-todo
```

### 2. 安装并登录飞书 CLI

```bash
npx @larksuite/cli@latest install
lark-cli config init
lark-cli auth login --recommend
```

拉取妙记逐字稿需要额外授权（只需一次，按提示在浏览器完成）：

```bash
lark-cli auth login --scope "minutes:minutes:readonly minutes:minutes.artifacts:read minutes:minutes.transcript:export"
```

验证：

```bash
lark-cli doctor
lark-cli auth status
```

### 3. 配置 AI 模型

复制配置模板并填写：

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
| `feishu.tasklist_id` | 否 | 默认任务清单 GUID（留空用默认清单） |

> **兼容性**：支持任何兼容 OpenAI API 格式的模型服务。例如：
> - Moonshot：`https://api.moonshot.cn/v1`
> - DeepSeek：`https://api.deepseek.com/v1`
> - OpenAI：`https://api.openai.com/v1`

**不要将 `config.json` 提交到 Git**（已加入 `.gitignore`）。

### 4. 运行

**推荐：一键流水线**

```bash
# 飞书妙记链接
python scripts/run_pipeline.py \
  --minute-url "https://your-tenant.feishu.cn/minutes/obcnxxx" \
  --assignee-me

# 本地会议录音/视频
python scripts/run_pipeline.py --file ./meeting.mp4 --assignee-me

# 先预览，不创建任务
python scripts/run_pipeline.py --minute-url "..." --dry-run
```

**常用参数**

| 参数 | 说明 |
|------|------|
| `--minute-url` / `--minute-token` | 妙记链接或 token |
| `--file` | 本地 mp3 / mp4 等音视频 |
| `--meeting-id` | 已结束会议的 meeting id |
| `--assignee-me` | 负责人无法识别时，分给当前飞书用户 |
| `--tasklist-id` | 指定飞书任务清单 GUID（覆盖 config.json） |
| `--output-dir` | 保存逐字稿、解析 JSON、创建结果 |
| `--dry-run` | 只拉稿 + Kimi 解析，不写飞书任务 |

运行结果会写入 `--output-dir`（默认 `runs/` 下按时间戳分目录），包括：

- `transcript.txt` — 逐字稿
- `parsed_tasks.json` — Kimi 解析出的任务树
- `create_result.json` — 已创建任务的链接（非 dry-run 时）

### 5. 分步执行（调试）

```bash
python scripts/fetch_transcript.py --minute-url "..." --output-dir ./runs/demo
python scripts/parse_with_kimi.py --transcript ./runs/demo/transcript.txt --output ./runs/demo/parsed_tasks.json
python scripts/create_feishu_tasks.py --input ./runs/demo/parsed_tasks.json --assignee-me
```

## 任务是如何生成的

Kimi 输出 JSON，结构如下：

```
categories（业务类别）
  └── tasks（行动项）        → 飞书：父任务下的子任务
        └── subtasks（细节）  → 飞书：再下一层子任务
```

示例见 [`meeting-to-todo/references/output-schema.json`](meeting-to-todo/references/output-schema.json)。

写入飞书前建议先用 `--dry-run` 检查 `parsed_tasks.json`，避免误创建任务。

## 项目结构

```
biaoji-todo/
├── README.md
└── meeting-to-todo/              # 核心流水线（在此目录执行命令）
    ├── scripts/
    │   ├── run_pipeline.py           # 端到端入口
    │   ├── fetch_transcript.py       # 妙记 → 逐字稿
    │   ├── parse_with_kimi.py        # Kimi 解析
    │   ├── create_feishu_tasks.py    # 创建飞书任务
    │   └── _common.py               # 共享工具（配置加载、lark-cli 封装）
    ├── references/               # Prompt、Schema、lark-cli 要点
    ├── config.example.json       # 配置模板（复制为 config.json）
    └── SKILL.md                  # Cursor Agent 技能说明（可选）
```

## 常见问题

<details>
<summary><strong>报错 missing_scope，拉不到逐字稿</strong></summary>

执行妙记相关授权并重新在浏览器确认：

```bash
lark-cli auth login --scope "minutes:minutes:readonly minutes:minutes.artifacts:read minutes:minutes.transcript:export"
```

</details>

<details>
<summary><strong>解析出的任务很少或为空</strong></summary>

- 确认妙记**转写已完成**（刚上传的录音可能还在处理，稍后再跑）
- 会议内容本身很短时，行动项也会很少，属正常现象
- 可对同一 `--minute-url` 重复执行流水线

</details>

<details>
<summary><strong>Windows 下找不到 lark-cli</strong></summary>

```bash
npm install -g @larksuite/cli
```

确保 `%APPDATA%\npm` 已加入系统 PATH，重新打开终端后再试。

</details>

<details>
<summary><strong>API Key 相关错误</strong></summary>

- 确认 `config.json` 中 `model.api_key` 已填写
- 可在对应平台（Moonshot / DeepSeek / OpenAI）检查余额与 Key 状态
- 也支持环境变量：`KIMI_API_KEY` 或 `MOONSHOT_API_KEY`（优先级低于 config.json）

</details>

## 在 Cursor 中使用（可选）

若使用 [Cursor](https://cursor.com/)，可将 `meeting-to-todo/SKILL.md` 作为 Agent Skill，在对话中说：

> 用 meeting-to-todo，把这个妙记链接转成飞书任务，负责人默认分给我。

也可安装飞书官方 CLI Skills：

```bash
npx skills add larksuite/cli -y -g
```

## 安全提示

- 勿将 `config.json`、飞书应用密钥或 `.env` 提交到仓库
- `.gitignore` 已忽略 `.env`、`config.json`、`runs/`、`minutes/`
- 若密钥曾泄露，请在对应平台轮换

## 参考链接

- [飞书 CLI 官网](https://www.feishu.cn/feishu-cli) · [GitHub](https://github.com/larksuite/cli)
- [Moonshot 开放平台](https://platform.moonshot.cn/)

## License

示例代码可自由使用。使用 `lark-cli` 与飞书开放平台 API 时，须遵守飞书相关协议与服务条款。
