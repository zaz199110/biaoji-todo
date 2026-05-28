#!/usr/bin/env python3
"""Create categorized Feishu tasks with subtasks from parsed JSON."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from datetime import datetime, timezone

from _common import get_current_user_open_id, read_text, run_lark, search_user_open_id, write_json


def date_to_ms(date_str: str) -> str | None:
    date_str = (date_str or "").strip()
    if not date_str:
        return None
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        return str(int(dt.timestamp() * 1000))
    except ValueError:
        return None


def create_task(
    summary: str,
    *,
    description: str = "",
    assignee: str | None = None,
    due: str = "",
    tasklist_id: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    args = ["task", "+create", "--summary", summary, "--format", "json"]
    if description:
        args.extend(["--description", description])
    if assignee:
        args.extend(["--assignee", assignee])
    if due:
        args.extend(["--due", due])
    if tasklist_id:
        args.extend(["--tasklist-id", tasklist_id])
    if dry_run:
        args.append("--dry-run")

    return run_lark(args)


def create_subtask(
    parent_guid: str,
    summary: str,
    *,
    description: str = "",
    assignee: str | None = None,
    due: str = "",
    dry_run: bool = False,
) -> dict[str, Any]:
    data: dict[str, Any] = {"summary": summary}
    if description:
        data["description"] = description
    if assignee:
        data["members"] = [{"id": assignee, "role": "assignee", "type": "user"}]
    due_ms = date_to_ms(due)
    if due_ms:
        data["due"] = {"timestamp": due_ms, "is_all_day": True}

    params = json.dumps({"task_guid": parent_guid, "user_id_type": "open_id"})
    data_json = json.dumps(data, ensure_ascii=False)

    args = [
        "task",
        "subtasks",
        "create",
        "--params",
        params,
        "--data",
        data_json,
        "--format",
        "json",
    ]
    if dry_run:
        args.append("--dry-run")

    return run_lark(args)


def extract_task_guid(result: dict[str, Any]) -> str:
    if result.get("dry_run") or (result.get("api") and not result.get("data")):
        return "dry-run"
    data = result.get("data") or result
    for key in ("task", "subtask"):
        entity = data.get(key)
        if isinstance(entity, dict) and entity.get("guid"):
            return entity["guid"]
    guid = data.get("guid") or data.get("task_guid")
    if not guid:
        raise RuntimeError(f"创建任务未返回 guid: {json.dumps(result, ensure_ascii=False)[:800]}")
    return guid


def extract_task_url(result: dict[str, Any]) -> str:
    data = result.get("data") or result
    for key in ("task", "subtask"):
        entity = data.get(key)
        if isinstance(entity, dict) and entity.get("url"):
            return entity["url"]
    return data.get("url") or ""


def resolve_assignee(name: str, *, fallback_open_id: str | None) -> tuple[str | None, str | None]:
    if not name or not name.strip():
        return fallback_open_id, None
    open_id = search_user_open_id(name.strip())
    if open_id:
        return open_id, None
    return fallback_open_id, name.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Create Feishu tasks from parsed JSON")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("./runs/create_result.json"))
    parser.add_argument("--tasklist-id", default="")
    parser.add_argument("--assignee-me", action="store_true", help="Default assignee to current user")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    parsed = json.loads(read_text(args.input))
    fallback_oid = get_current_user_open_id() if args.assignee_me else None
    tasklist_id = args.tasklist_id or None

    meeting_title = parsed.get("meeting_title") or "会议纪要"
    report: dict[str, Any] = {
        "meeting_title": meeting_title,
        "dry_run": args.dry_run,
        "categories": [],
        "unresolved_assignees": [],
    }

    for category in parsed.get("categories") or []:
        cat_name = category.get("name") or "未分类"
        cat_summary = category.get("summary") or ""
        cat_desc = f"来源会议：{meeting_title}\n\n{cat_summary}".strip()

        parent_result = create_task(
            cat_name,
            description=cat_desc,
            tasklist_id=tasklist_id,
            dry_run=args.dry_run,
        )
        parent_guid = extract_task_guid(parent_result) if not args.dry_run else "dry-run-parent"
        cat_report: dict[str, Any] = {
            "name": cat_name,
            "parent_guid": parent_guid,
            "parent_url": extract_task_url(parent_result),
            "tasks": [],
        }

        for task in category.get("tasks") or []:
            t_summary = task.get("summary") or "未命名任务"
            t_desc = task.get("description") or ""
            assignee_name = task.get("assignee_name") or ""
            due = task.get("due") or ""
            assignee_oid, unresolved = resolve_assignee(assignee_name, fallback_open_id=fallback_oid)
            if unresolved:
                report["unresolved_assignees"].append(unresolved)

            task_result = create_subtask(
                parent_guid,
                t_summary,
                description=t_desc,
                assignee=assignee_oid,
                due=due,
                dry_run=args.dry_run,
            )
            task_guid = extract_task_guid(task_result) if not args.dry_run else "dry-run-task"
            task_report: dict[str, Any] = {
                "summary": t_summary,
                "guid": task_guid,
                "url": extract_task_url(task_result),
                "subtasks": [],
            }

            for sub in task.get("subtasks") or []:
                s_summary = sub.get("summary") or "子步骤"
                s_desc = sub.get("description") or ""
                sub_result = create_subtask(
                    task_guid,
                    s_summary,
                    description=s_desc,
                    dry_run=args.dry_run,
                )
                task_report["subtasks"].append(
                    {
                        "summary": s_summary,
                        "guid": extract_task_guid(sub_result) if not args.dry_run else "dry-run-sub",
                        "url": extract_task_url(sub_result),
                    }
                )

            cat_report["tasks"].append(task_report)

        report["categories"].append(cat_report)

    write_json(args.output, report)
    print(
        json.dumps(
            {
                "ok": True,
                "output": str(args.output),
                "categories": len(report["categories"]),
                "dry_run": args.dry_run,
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
