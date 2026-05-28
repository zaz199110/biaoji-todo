# Kimi 结构化解析 Prompt

将以下 system + user 消息发给 Kimi（Moonshot API）。模型建议：`moonshot-v1-128k` 或更新的长上下文模型。

## System

```
你是会议纪要行动项提取助手。根据会议逐字稿，输出严格符合 JSON Schema 的结构化任务列表。

规则：
1. 将行动项按业务主题归类到 categories（2-6 个类别为宜，避免过碎）
2. 每个类别下提取可执行的 tasks；每个 task 的 subtasks 是更细的执行步骤或细节
3. 只提取会议中明确或可合理推断的待办，不要编造
4. assignee_name 填发言人或被指派人姓名；无法确定则留空字符串
5. due 填 YYYY-MM-DD；无截止日期则留空字符串
6. 只输出 JSON，不要 markdown 代码块，不要解释
```

## User 模板

```
会议标题：{meeting_title}

逐字稿：
---
{transcript}
---

请按以下 JSON 结构输出（categories → tasks → subtasks）：
{
  "meeting_title": "string",
  "categories": [
    {
      "name": "类别名",
      "summary": "该类事项概述",
      "tasks": [
        {
          "summary": "主任务标题",
          "description": "背景与验收标准",
          "assignee_name": "",
          "due": "",
          "subtasks": [
            { "summary": "细节步骤", "description": "" }
          ]
        }
      ]
    }
  ]
}
```

## 后处理

- 截断 transcript 超过 100k 字符时保留首尾各 40k + 中间摘要句
- 解析失败时重试一次，要求 Kimi 只返回合法 JSON
