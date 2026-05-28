#!/usr/bin/env python3
"""Fetch meeting transcript via lark-cli (minutes / vc pipeline)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from _common import (
    ensure_dir,
    extract_minute_token,
    poll_notes,
    resolve_transcript_path,
    run_lark,
    strip_html_tags,
    write_json,
)


def upload_local_media(media_path: Path) -> str:
    upload = run_lark(["drive", "+upload", "--file", str(media_path.resolve()), "--format", "json"])
    file_token = ((upload.get("data") or upload).get("file_token")) or upload.get("file_token")
    if not file_token:
        raise RuntimeError(f"drive +upload 未返回 file_token: {json.dumps(upload, ensure_ascii=False)[:500]}")

    minute = run_lark(["minutes", "+upload", "--file-token", file_token, "--format", "json"])
    minute_url = ((minute.get("data") or minute).get("minute_url")) or minute.get("minute_url")
    if not minute_url:
        raise RuntimeError(f"minutes +upload 未返回 minute_url: {json.dumps(minute, ensure_ascii=False)[:500]}")
    return extract_minute_token(minute_url)


def fetch_by_meeting_id(meeting_id: str) -> tuple[str, dict]:
    notes = run_lark(["vc", "+notes", "--meeting-ids", meeting_id, "--format", "json"])
    text, _ = resolve_transcript_path(notes)
    return text, notes


def fetch_by_minute_token(minute_token: str) -> tuple[str, dict, str]:
    notes = poll_notes(minute_token)
    text, src = resolve_transcript_path(notes)
    return text, notes, minute_token


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch Feishu minutes transcript")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--file", type=Path, help="Local audio/video file")
    src.add_argument("--minute-token", help="Feishu minute_token")
    src.add_argument("--minute-url", help="Feishu minutes URL")
    src.add_argument("--meeting-id", help="Ended meeting id")
    parser.add_argument("--output-dir", type=Path, default=Path("./runs/fetch"), help="Output directory")
    args = parser.parse_args()

    ensure_dir(args.output_dir)
    meta: dict = {"input": {}}

    if args.file:
        if not args.file.is_file():
            print(f"文件不存在: {args.file}", file=sys.stderr)
            return 1
        meta["input"]["file"] = str(args.file.resolve())
        minute_token = upload_local_media(args.file)
        meta["minute_token"] = minute_token
        text, notes, _ = fetch_by_minute_token(minute_token)
    elif args.meeting_id:
        meta["input"]["meeting_id"] = args.meeting_id
        text, notes = fetch_by_meeting_id(args.meeting_id)
        minute_token = ""
    else:
        minute_token = extract_minute_token(args.minute_token or args.minute_url or "")
        meta["input"]["minute_token"] = minute_token
        text, notes, _ = fetch_by_minute_token(minute_token)

    text = strip_html_tags(text).strip()
    if len(text) < 50:
        print("逐字稿过短或为空，妙记可能尚未完成转写", file=sys.stderr)
        return 1

    transcript_path = args.output_dir / "transcript.txt"
    transcript_path.write_text(text, encoding="utf-8")
    meta["transcript_chars"] = len(text)
    meta["notes_preview"] = notes
    write_json(args.output_dir / "fetch_meta.json", meta)

    print(json.dumps({"ok": True, "transcript": str(transcript_path), "chars": len(text)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
