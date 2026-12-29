"""Resolve opt-in environment references without modifying the stored API key."""

import os
import re


def resolve_api_key(value: str) -> str:
    """Leave literal keys (including empty local keys) compatible with older setups."""
    if not value.startswith("env:"):
        return value
    name = value[4:]
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
        raise ValueError("API Key 环境变量格式有误，请使用 env:MY_KEY")
    key = os.environ.get(name, "").strip()
    if not key:
        raise ValueError(f"环境变量 {name} 未设置或为空，请在配置后重新启动应用")
    return key
