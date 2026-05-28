# lark-cli 要点（meeting-to-todo 内嵌版）

本文件浓缩 meeting-to-todo 流水线所需的 lark-shared、lark-minutes、lark-vc、lark-task 规则。

## 认证

```bash
lark-cli auth status
lark-cli auth login --domain minutes,vc,task,drive,contact --recommend
```

- 本流水线仅使用 **user** 身份（`--as user` 可省略）
- 权限不足时按错误里的 `hint` 补 scope，不要对 user 身份执行无范围的 `auth login`

## 输入路由

| 用户给的是 | 做法 |
|-----------|------|
| 本地 mp3/mp4/wav 等 | `drive +upload` → `minutes +upload` → `vc +notes --minute-tokens` |
| 妙记 URL / minute_token | 提取 token → `vc +notes --minute-tokens` |
| 已结束会议 | `vc +search` 定位 → `vc +recording` 取 minute_token → `vc +notes` |
| 会议 ID | `vc +notes --meeting-ids` |

**禁止**：用 ffmpeg/whisper 本地转写替代飞书妙记。

## 获取逐字稿

```bash
lark-cli vc +notes --minute-tokens <token> --format json
```

关注返回：

- `artifacts.transcript_file` — 本地逐字稿路径
- `artifacts.summary` / `artifacts.todos` — 可参考，但以完整 transcript 交给 Kimi 为准
- `verbatim_doc_token` — 若无 transcript_file，用 `docs +fetch` 拉正文

妙记上传后可能异步生成，需轮询（脚本已实现，间隔 15s，最多 20 次）。

## 任务创建

```bash
# 父任务（类别）
lark-cli task +create --summary "产品跟进" --description "来自会议：xxx"

# 子任务
lark-cli task subtasks create \
  --params '{"task_guid":"<parent_guid>","user_id_type":"open_id"}' \
  --data '{"summary":"完成 PRD 评审","description":"..."}'

# 负责人
lark-cli contact +search-user --query "张三"
lark-cli task +create --summary "..." --assignee "ou_xxx"
```

创建任务前确认用户意图。输出时附带任务 `url` 字段。

## 全局参数

- `--format json` — 脚本解析用
- `--dry-run` — 预览 API，不执行
- 高风险写操作不带 `--yes` 时会 exit 10，需用户确认后重试
