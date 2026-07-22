#!/usr/bin/env python3
"""Test config loading and parse pipeline without real API calls."""

import json
import os
import sys
from pathlib import Path

# Ensure scripts dir is on path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import load_config, load_dotenv


def test_load_config():
    """Test config.json loading."""
    config = load_config(Path(__file__).resolve().parent.parent / "config.example.json")
    assert config.get("model", {}).get("url"), "model.url should exist"
    assert config.get("model", {}).get("name"), "model.name should exist"
    assert config.get("model", {}).get("api_key") == "", "api_key should be empty in example"
    print("[PASS] config.example.json loads correctly")


def test_load_config_missing():
    """Test load_config with nonexistent file returns empty dict."""
    config = load_config(Path("/nonexistent/config.json"))
    assert config == {}, "missing config should return empty dict"
    print("[PASS] missing config returns empty dict")


def test_model_config_priority():
    """Test that config.json values take precedence over env vars."""
    os.environ["KIMI_MODEL"] = "env-model"
    os.environ["KIMI_BASE_URL"] = "https://env.api.com/v1"
    os.environ["KIMI_API_KEY"] = "env-key-123"

    config = load_config(Path(__file__).resolve().parent.parent / "config.example.json")
    model_config = config.get("model", {})

    # config.json model.name should override env
    model_name = model_config.get("name") or os.environ.get("KIMI_MODEL", "moonshot-v1-128k")
    assert model_name == "moonshot-v1-128k", f"expected config name, got {model_name}"

    # config.json empty api_key falls back to env
    api_key = model_config.get("api_key") or os.environ.get("KIMI_API_KEY")
    assert api_key == "env-key-123", f"expected env fallback, got {api_key}"

    # config.json url should override env
    base_url = model_config.get("url") or os.environ.get("KIMI_BASE_URL", "https://api.moonshot.cn/v1")
    assert base_url == "https://api.moonshot.cn/v1", f"expected config url, got {base_url}"

    print("[PASS] config priority: config.json > env vars")


def test_parse_script_imports():
    """Test that parse_with_kimi.py can be imported and has expected functions."""
    from parse_with_kimi import truncate_transcript, extract_json, validate_parsed

    # truncate
    short = "hello"
    assert truncate_transcript(short) == short
    long_text = "x" * 200_000
    truncated = truncate_transcript(long_text)
    assert len(truncated) < len(long_text)
    assert "中间内容已截断" in truncated
    print("[PASS] truncate_transcript works")

    # extract_json
    raw = '{"a": 1}'
    assert extract_json(raw) == {"a": 1}
    raw_md = '```json\n{"b": 2}\n```'
    assert extract_json(raw_md) == {"b": 2}
    print("[PASS] extract_json works")

    # validate_parsed
    valid = {"categories": [{"name": "产品", "tasks": [{"summary": "做PRD"}]}]}
    validate_parsed(valid)  # should not raise
    print("[PASS] validate_parsed works")


if __name__ == "__main__":
    load_dotenv()
    test_load_config()
    test_load_config_missing()
    test_model_config_priority()
    test_parse_script_imports()
    print("\n=== All tests passed ===")
