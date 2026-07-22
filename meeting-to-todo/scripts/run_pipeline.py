#!/usr/bin/env python3
"""End-to-end: media/minutes → transcript → AI model → Feishu tasks."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from _common import ensure_dir, load_config, load_dotenv


def run_step(cmd: list[str]) -> dict:
    print(f"[run] {' '.join(cmd)}", file=sys.stderr)
    proc = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr or proc.stdout or f"failed: {cmd}")
    out = proc.stdout.strip()
    if out:
        try:
            return json.loads(out)
        except json.JSONDecodeError:
            return {"raw": out}
    return {"ok": True}


def main() -> int:
    load_dotenv()
    config = load_config()
    feishu_config = config.get("feishu", {})

    parser = argparse.ArgumentParser(description="Meeting to Feishu tasks pipeline")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--file", type=Path)
    src.add_argument("--minute-token")
    src.add_argument("--minute-url")
    src.add_argument("--meeting-id")
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--meeting-title", default="")
    parser.add_argument("--tasklist-id", default=feishu_config.get("tasklist_id", ""))
    parser.add_argument("--assignee-me", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    scripts_dir = Path(__file__).resolve().parent
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = args.output_dir or Path("./runs") / f"pipeline_{stamp}"
    ensure_dir(out_dir)

    fetch_cmd = [sys.executable, str(scripts_dir / "fetch_transcript.py"), "--output-dir", str(out_dir)]
    if args.file:
        fetch_cmd.extend(["--file", str(args.file)])
    elif args.meeting_id:
        fetch_cmd.extend(["--meeting-id", args.meeting_id])
    elif args.minute_url:
        fetch_cmd.extend(["--minute-url", args.minute_url])
    else:
        fetch_cmd.extend(["--minute-token", args.minute_token or ""])

    fetch_result = run_step(fetch_cmd)
    transcript_path = Path(fetch_result.get("transcript") or out_dir / "transcript.txt")

    title = args.meeting_title
    if not title:
        meta_path = out_dir / "fetch_meta.json"
        if meta_path.is_file():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            title = meta.get("meeting_title") or "会议纪要"
        else:
            title = "会议纪要"

    parsed_path = out_dir / "parsed_tasks.json"
    parse_cmd = [
        sys.executable,
        str(scripts_dir / "parse_with_kimi.py"),  # filename kept for backward compat
        "--transcript",
        str(transcript_path),
        "--output",
        str(parsed_path),
        "--meeting-title",
        title,
    ]
    run_step(parse_cmd)

    create_cmd = [
        sys.executable,
        str(scripts_dir / "create_feishu_tasks.py"),
        "--input",
        str(parsed_path),
        "--output",
        str(out_dir / "create_result.json"),
    ]
    if args.tasklist_id:
        create_cmd.extend(["--tasklist-id", args.tasklist_id])
    if args.assignee_me:
        create_cmd.append("--assignee-me")
    if args.dry_run:
        create_cmd.append("--dry-run")

    create_result = run_step(create_cmd)

    summary = {
        "ok": True,
        "output_dir": str(out_dir),
        "transcript": str(transcript_path),
        "parsed": str(parsed_path),
        "create_result": str(out_dir / "create_result.json"),
        "dry_run": args.dry_run,
        "categories": create_result.get("categories"),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
