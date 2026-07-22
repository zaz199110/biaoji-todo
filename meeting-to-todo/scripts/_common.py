"""Shared helpers for meeting-to-todo pipeline."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


def load_dotenv(path: Path | None = None) -> None:
    """Load KEY=VALUE pairs from .env into os.environ (no overwrite)."""
    candidates = []
    if path:
        candidates.append(path)
    skill_root = Path(__file__).resolve().parent.parent
    candidates.extend([skill_root / ".env", Path.cwd() / ".env"])

    for candidate in candidates:
        if not candidate.is_file():
            continue
        for line in candidate.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)
        break


def load_config(path: Path | None = None) -> dict[str, Any]:
    """Load config.json from skill root or given path. Returns empty dict if not found."""
    candidates = []
    if path:
        candidates.append(path)
    skill_root = Path(__file__).resolve().parent.parent
    candidates.extend([skill_root / "config.json", Path.cwd() / "config.json"])

    for candidate in candidates:
        if candidate.is_file():
            try:
                return json.loads(candidate.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                print(f"[config] 配置文件格式错误: {candidate}", file=sys.stderr)
                return {}
    return {}


def lark_cli_bin() -> str:
    for name in ("lark-cli", "lark-cli.cmd", "lark-cli.exe"):
        path = shutil.which(name)
        if path:
            return path
    raise RuntimeError("未找到 lark-cli，请先 npm install -g @larksuite/cli")


def run_lark(args: list[str], *, timeout: int = 300) -> dict[str, Any]:
    cmd = [lark_cli_bin(), *args]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    stdout = proc.stdout.strip()
    stderr = proc.stderr.strip()
    if proc.returncode != 0:
        detail = stderr or stdout or f"exit {proc.returncode}"
        raise RuntimeError(f"lark-cli failed: {' '.join(cmd)}\n{detail}")

    if not stdout:
        return {"ok": True}

    payload = stdout
    if "=== Dry Run ===" in payload:
        payload = payload.split("=== Dry Run ===", 1)[1].strip()

    try:
        return json.loads(payload)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"lark-cli returned non-JSON:\n{stdout[:2000]}") from exc


def extract_minute_token(value: str) -> str:
    value = value.strip()
    if value.startswith("http"):
        path = urlparse(value).path.rstrip("/")
        return path.split("/")[-1]
    return value


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_json(path: Path, data: Any) -> None:
    ensure_dir(path.parent)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def poll_notes(minute_token: str, *, attempts: int = 20, interval: int = 15) -> dict[str, Any]:
    last: dict[str, Any] | None = None
    for i in range(attempts):
        result = run_lark(
            ["vc", "+notes", "--minute-tokens", minute_token, "--format", "json"],
            timeout=600,
        )
        last = result
        data = result.get("data") or result
        notes = data.get("notes") or []
        artifacts_list = data.get("artifacts") or []
        if isinstance(artifacts_list, dict):
            artifacts_list = [artifacts_list]

        transcript_file = None
        for item in notes + artifacts_list:
            if not isinstance(item, dict):
                continue
            arts = item.get("artifacts") or item
            if isinstance(arts, dict):
                tf = arts.get("transcript_file")
                if tf and Path(tf).is_file():
                    transcript_file = tf
                    break
                if arts.get("summary") or arts.get("todos"):
                    return result

        if transcript_file:
            return result

        if i < attempts - 1:
            print(f"[poll] 妙记转写进行中，{interval}s 后重试 ({i + 1}/{attempts})...", file=sys.stderr)
            time.sleep(interval)

    return last or {}


def resolve_transcript_path(notes_result: dict[str, Any]) -> tuple[str, Path | None]:
    """Return transcript text and optional source file path."""
    data = notes_result.get("data") or notes_result
    candidates: list[dict[str, Any]] = []
    for key in ("notes", "artifacts"):
        val = data.get(key)
        if isinstance(val, list):
            candidates.extend(val)
        elif isinstance(val, dict):
            candidates.append(val)

    for item in candidates:
        arts = item.get("artifacts") if isinstance(item, dict) else None
        if not isinstance(arts, dict):
            continue
        tf = arts.get("transcript_file")
        if tf:
            p = Path(tf)
            if p.is_file():
                return p.read_text(encoding="utf-8"), p

    verbatim = None
    for item in candidates:
        if isinstance(item, dict) and item.get("verbatim_doc_token"):
            verbatim = item["verbatim_doc_token"]
            break

    if verbatim:
        doc = run_lark(
            [
                "docs",
                "+fetch",
                "--api-version",
                "v2",
                "--doc",
                verbatim,
                "--doc-format",
                "markdown",
            ]
        )
        content = ((doc.get("data") or {}).get("document") or {}).get("content") or ""
        return content, None

    raise RuntimeError("未找到逐字稿：妙记可能仍在生成，请稍后重试")


def get_current_user_open_id() -> str:
    status = run_lark(["auth", "status"])
    user = (status.get("identities") or {}).get("user") or {}
    open_id = user.get("openId") or user.get("open_id")
    if not open_id:
        raise RuntimeError("无法获取当前用户 open_id，请先 lark-cli auth login")
    return open_id


def search_user_open_id(name: str) -> str | None:
    name = name.strip()
    if not name:
        return None
    result = run_lark(["contact", "+search-user", "--query", name, "--format", "json"])
    users = ((result.get("data") or {}).get("users")) or []
    if not users:
        return None
    for user in users:
        localized = user.get("localized_name") or user.get("name") or ""
        if name in localized or localized in name:
            return user.get("open_id")
    return users[0].get("open_id")


def strip_html_tags(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text)
