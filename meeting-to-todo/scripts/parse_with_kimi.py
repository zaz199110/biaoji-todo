#!/usr/bin/env python3
"""Parse meeting transcript into categorized tasks JSON via AI model (OpenAI-compatible API)."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

from _common import load_config, load_dotenv, read_text, write_json


def truncate_transcript(text: str, max_chars: int = 100_000) -> str:
    if len(text) <= max_chars:
        return text
    head = max_chars // 2 - 500
    tail = max_chars // 2 - 500
    return text[:head] + "\n\n[... 中间内容已截断 ...]\n\n" + text[-tail:]


def build_messages(meeting_title: str, transcript: str) -> list[dict]:
    system = (
        "你是会议纪要行动项提取助手。根据会议逐字稿，输出严格 JSON。\n"
        "规则：\n"
        "1. 行动项按主题归类到 categories（2-6 类）\n"
        "2. categories[].tasks[] 是可执行主任务\n"
        "3. tasks[].subtasks[] 是更细步骤\n"
        "4. assignee_name 填被指派人姓名，不确定则留空\n"
        "5. due 格式 YYYY-MM-DD，无则留空\n"
        "6. 只输出 JSON，无 markdown 无解释"
    )
    user = (
        f"会议标题：{meeting_title}\n\n"
        f"逐字稿：\n---\n{transcript}\n---\n\n"
        "输出 JSON：{\"meeting_title\":\"\",\"categories\":[{\"name\":\"\",\"summary\":\"\","
        "\"tasks\":[{\"summary\":\"\",\"description\":\"\",\"assignee_name\":\"\",\"due\":\"\","
        "\"subtasks\":[{\"summary\":\"\",\"description\":\"\"}]}]}]}"
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def call_model(messages: list[dict], *, model: str, api_key: str, base_url: str) -> str:
    url = base_url.rstrip("/") + "/chat/completions"
    payload = json.dumps(
        {"model": model, "messages": messages, "temperature": 0.2},
        ensure_ascii=False,
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"AI 模型 API HTTP {exc.code}: {err[:1000]}") from exc

    choices = body.get("choices") or []
    if not choices:
        raise RuntimeError(f"AI 模型 API 无 choices: {json.dumps(body, ensure_ascii=False)[:500]}")
    return choices[0]["message"]["content"]


def extract_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("响应中未找到 JSON 对象")
    return json.loads(text[start : end + 1])


def validate_parsed(data: dict) -> None:
    if not data.get("categories"):
        raise ValueError("解析结果缺少 categories")
    for cat in data["categories"]:
        if not cat.get("name"):
            raise ValueError("存在无 name 的 category")
        if not cat.get("tasks"):
            raise ValueError(f"类别「{cat.get('name')}」下无 tasks")


def main() -> int:
    load_dotenv()
    config = load_config()
    model_config = config.get("model", {})

    parser = argparse.ArgumentParser(description="Parse transcript with AI model")
    parser.add_argument("--transcript", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("./runs/parsed_tasks.json"))
    parser.add_argument("--meeting-title", default="会议纪要")
    parser.add_argument("--model", default=model_config.get("name") or os.environ.get("KIMI_MODEL", "moonshot-v1-128k"))
    args = parser.parse_args()

    api_key = model_config.get("api_key") or os.environ.get("KIMI_API_KEY") or os.environ.get("MOONSHOT_API_KEY")
    if not api_key:
        print("请在 config.json 中设置 model.api_key，或设置环境变量 KIMI_API_KEY", file=sys.stderr)
        return 1

    base_url = model_config.get("url") or os.environ.get("KIMI_BASE_URL", "https://api.moonshot.cn/v1")
    transcript = truncate_transcript(read_text(args.transcript))
    messages = build_messages(args.meeting_title, transcript)

    content = call_model(messages, model=args.model, api_key=api_key, base_url=base_url)
    try:
        parsed = extract_json(content)
        validate_parsed(parsed)
    except (json.JSONDecodeError, ValueError):
        # retry once
        retry_user = messages[1]["content"] + "\n\n上次输出无效，请只返回合法 JSON。"
        messages[1]["content"] = retry_user
        content = call_model(messages, model=args.model, api_key=api_key, base_url=base_url)
        parsed = extract_json(content)
        validate_parsed(parsed)

    if not parsed.get("meeting_title"):
        parsed["meeting_title"] = args.meeting_title

    write_json(args.output, parsed)
    print(json.dumps({"ok": True, "output": str(args.output), "categories": len(parsed["categories"])}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
