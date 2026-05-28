# miaoji-todo

会议录音 / 视频 → **飞书妙记逐字稿** → **Kimi 结构化解析** → **飞书任务自动创建**。

在飞书生态内完成全流程，基于 [飞书 CLI（lark-cli）](https://www.feishu.cn/feishu-cli) 与 Moonshot Kimi API，支持任务**按类别归类**、行动项以**子任务**呈现细节。

需求背景见飞书文档：[会议转参会人员 ToDoAI 赋能拆解](https://xcnjends1gwm.feishu.cn/wiki/LgtAwgZnGiGtNYk3WEYcJ7S1nig)。

## 流程概览

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│ 录音/视频    │ ──▶ │ 飞书妙记     │ ──▶ │ Kimi 解析    │ ──▶ │ 飞书任务     │
│ 或妙记链接   │     │ 逐字稿       │     │ JSON 任务树  │     │ 父任务+子任务 │
└──────────────┘     └──────────────┘     └──────────────┘     └──────────────┘
```

| 阶段 | 工具 |
|------|------|
| 上传 / 拉取妙记 | `lark-cli drive +upload`、`minutes +upload`、`vc +notes` |
| 结构化解析 | Kimi API（`scripts/parse_with_kimi.py`） |
| 创建任务 | `lark-cli task +create`、`task subtasks create` |

## 目录结构

```
miaoji-todo/
├── README.md                 # 本文件
├── .gitignore
└── meeting-to-todo/          # 自包含 Skill + 流水线脚本
    ├── SKILL.md              # Cursor / Agent Skill 说明
    ├── config.example.env    # 环境变量模板（勿提交真实 Key）
    ├── scripts/
    │   ├── run_pipeline.py       # 一键端到端
    │   ├── fetch_transcript.py   # 妙记 → 逐字稿
    │   ├── parse_with_kimi.py    # Kimi 解析
    │   └── create_feishu_tasks.py # 创建飞书任务
    ├── references/           # lark-cli 要点、Prompt、JSON Schema
    └── evals/                  # 测试用例描述
```

## 环境要求

- **Node.js**（用于安装 `lark-cli`）
- **Python 3.10+**
- **飞书开放平台应用**（通过 `lark-cli config init` 配置）
- **Kimi API Key**（[Moonshot 开放平台](https://platform.moonshot.cn/)）

## 快速开始

### 1. 安装飞书 CLI

```bash
npx @larksuite/cli@latest install
lark-cli config init
lark-cli auth login --recommend
```

拉取妙记逐字稿还需额外授权（一次性）：

```bash
lark-cli auth login --scope "minutes:minutes:readonly minutes:minutes.artifacts:read minutes:minutes.transcript:export"
```

### 2. 配置 Kimi

```bash
cd meeting-to-todo
cp config.example.env .env
```

编辑 `.env`，填入你的 `KIMI_API_KEY`。**切勿将 `.env` 提交到 Git。**

### 3. 运行流水线

```bash
cd meeting-to-todo

# 妙记链接
python scripts/run_pipeline.py \
  --minute-url "https://your-tenant.feishu.cn/minutes/obcnxxx" \
  --assignee-me

# 本地音视频
python scripts/run_pipeline.py --file ./meeting.mp4 --assignee-me

# 仅解析、不创建任务（预览）
python scripts/run_pipeline.py --minute-url "..." --dry-run
```

| 参数 | 说明 |
|------|------|
| `--assignee-me` | 未识别负责人时，默认分配给当前飞书登录用户 |
| `--tasklist-id <guid>` | 写入指定任务清单 |
| `--output-dir ./runs/xxx` | 保存逐字稿、解析 JSON、创建结果 |
| `--dry-run` | 只拉逐字稿 + Kimi 解析，不写入飞书任务 |

### 4. 分步调试（可选）

```bash
python scripts/fetch_transcript.py --minute-url "..." --output-dir ./runs/demo
python scripts/parse_with_kimi.py --transcript ./runs/demo/transcript.txt --output ./runs/demo/parsed_tasks.json
python scripts/create_feishu_tasks.py --input ./runs/demo/parsed_tasks.json --assignee-me
```

## 任务结构

Kimi 解析输出形如：

- **categories[]** — 业务类别（对应飞书**父任务**）
- **categories[].tasks[]** — 行动项（**子任务**）
- **tasks[].subtasks[]** — 更细步骤（**孙任务**）

详见 [`meeting-to-todo/references/output-schema.json`](meeting-to-todo/references/output-schema.json)。

## 在 Cursor 中使用

`meeting-to-todo` 自带 Agent Skill（`SKILL.md`）。可将本目录链接到 Cursor Skills 路径，或直接在对话中引用项目路径，例如：

> 用 meeting-to-todo，把这个妙记链接转成飞书任务，负责人默认分给我。

安装官方 lark Skills（可选）：

```bash
npx skills add larksuite/cli -y -g
```

## 安全说明

- **不要**在仓库、Issue、PR 中提交 `KIMI_API_KEY`、飞书 `appSecret` 或 `.env`
- 已忽略：` .env`、`runs/`、`minutes/`（见根目录 `.gitignore`）
- 若 Key 曾泄露，请在 Moonshot 控制台**轮换** API Key

## 常见问题

**`missing_scope` 拉不到逐字稿**  
按上文执行 `auth login --scope "minutes:minutes:readonly ..."` 并在浏览器完成授权。

**解析出的任务很少**  
检查妙记是否转写完成；短录音或空内容只会产生少量行动项。可稍后对同一 `minute-url` 重跑流水线。

**Windows 下 `lark-cli` 找不到**  
确保 `%APPDATA%\npm` 在 PATH 中，或使用 `npm install -g @larksuite/cli`。

## 相关链接

- [飞书 CLI 官网](https://www.feishu.cn/feishu-cli)
- [lark-cli GitHub](https://github.com/larksuite/cli)
- [Moonshot 开放平台](https://platform.moonshot.cn/)

## 发布到 GitHub（SSH）

本机需已安装 [GitHub CLI](https://cli.github.com/)，且 SSH 密钥已添加到 GitHub（`ssh -T git@github.com` 成功）。

```powershell
# 1. 登录 gh（浏览器授权，协议选 SSH）
gh auth login --hostname github.com --git-protocol ssh --web --skip-ssh-key

# 2. 一键创建仓库并推送（或在项目根目录）
.\scripts\setup-github.ps1
```

手动推送（仓库已在 GitHub 创建时）：

```bash
git remote add origin git@github.com:zaz199110/miaoji-todo.git
git push -u origin main
```

Cursor Agent 已配置使用 `gh`：见 [`.cursor/rules/github-cli.mdc`](.cursor/rules/github-cli.mdc) 与 [`AGENTS.md`](AGENTS.md)。

## License

本项目示例代码可自由使用；使用 `lark-cli` 与飞书开放平台 API 须遵守飞书相关协议与服务条款。
