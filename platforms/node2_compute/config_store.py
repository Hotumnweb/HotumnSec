# -*- coding: utf-8 -*-
"""本平台的本地算力配置（读写 platforms/node2_compute/config.json）。

边界与原则：
1. 只读写本平台目录下的 ``config.json``；
2. 不读取、不修改 Node1 的 ``.env``，也不把配置回写到任何 Node1 目录；
3. 保存前做完整校验，坏值直接拒绝，避免把平台改成“连不上”的状态；
4. 写入用“临时文件 + 原子替换”，页面中途崩溃也不会留下半个 JSON。
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from urllib.parse import urlparse

PLATFORM_DIR = Path(__file__).resolve().parent
CONFIG_PATH = PLATFORM_DIR / "config.json"

# 默认值与提示词中的算力配置保持一致：本机 Ollama、qwen3.5-9b-tools:q4km、8192 上下文。
DEFAULT_CONFIG: dict = {
    "ollama_base_url": "http://127.0.0.1:11434",
    "model": "qwen3.5-9b-tools:q4km",
    "num_ctx": 8192,
    "temperature": 0.1,
    "max_tokens": 1800,
    "think": False,
    "keep_alive": "10m",
    "request_timeout_s": 600,
    "node1_share": "",
}

# 可编辑字段的取值范围（越界直接报错，不静默截断）
LIMITS = {
    "num_ctx": (512, 131072),
    "temperature": (0.0, 2.0),
    "max_tokens": (16, 32768),
    "request_timeout_s": (10, 3600),
}


class ConfigError(ValueError):
    """配置校验失败，消息可直接展示给操作员。"""


def _as_int(name: str, value, default: int) -> int:
    if value is None or value == "":
        return default
    try:
        number = int(float(value))
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"{name} 必须是整数，当前值：{value!r}") from exc
    low, high = LIMITS[name]
    if not low <= number <= high:
        raise ConfigError(f"{name} 需要在 {low} ~ {high} 之间，当前值：{number}")
    return number


def _as_float(name: str, value, default: float) -> float:
    if value is None or value == "":
        return default
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"{name} 必须是数字，当前值：{value!r}") from exc
    low, high = LIMITS[name]
    if not low <= number <= high:
        raise ConfigError(f"{name} 需要在 {low} ~ {high} 之间，当前值：{number}")
    return number


def _as_bool(name: str, value, default: bool) -> bool:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "on"}:
        return True
    if text in {"0", "false", "no", "off"}:
        return False
    raise ConfigError(f"{name} 必须是布尔值（true/false），当前值：{value!r}")


def normalize_base_url(raw: str) -> str:
    """规范化 Ollama 地址：去掉尾部斜杠和 ``/v1`` 后缀，校验 http(s)。"""
    text = (raw or "").strip()
    if not text:
        raise ConfigError("ollama_base_url 不能为空")
    text = text.rstrip("/")
    if text.lower().endswith("/v1"):
        text = text[:-3].rstrip("/")
    parsed = urlparse(text)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ConfigError(
            f"ollama_base_url 需要是 http://主机:端口 的形式，当前值：{raw!r}"
        )
    if parsed.query or parsed.fragment:
        raise ConfigError("ollama_base_url 不能包含查询参数或片段")
    return text


def normalize(config: dict) -> dict:
    """校验并返回只含已知字段的规范配置；非法值抛 ConfigError。"""
    if not isinstance(config, dict):
        raise ConfigError("配置必须是 JSON 对象")
    merged = dict(DEFAULT_CONFIG)
    merged.update({key: value for key, value in config.items() if key in DEFAULT_CONFIG})

    model = str(merged.get("model") or "").strip()
    if not model:
        raise ConfigError("model 不能为空，请填写 ollama list 中的模型名")

    keep_alive = str(merged.get("keep_alive") or "10m").strip() or "10m"

    return {
        "ollama_base_url": normalize_base_url(str(merged.get("ollama_base_url") or "")),
        "model": model,
        "num_ctx": _as_int("num_ctx", merged.get("num_ctx"), DEFAULT_CONFIG["num_ctx"]),
        "temperature": _as_float(
            "temperature", merged.get("temperature"), DEFAULT_CONFIG["temperature"]
        ),
        "max_tokens": _as_int(
            "max_tokens", merged.get("max_tokens"), DEFAULT_CONFIG["max_tokens"]
        ),
        "think": _as_bool("think", merged.get("think"), DEFAULT_CONFIG["think"]),
        "keep_alive": keep_alive,
        "request_timeout_s": _as_int(
            "request_timeout_s",
            merged.get("request_timeout_s"),
            DEFAULT_CONFIG["request_timeout_s"],
        ),
        "node1_share": str(merged.get("node1_share") or "").strip(),
    }


def load_with_note() -> tuple[dict, str]:
    """读取配置并返回 (配置, 提示)。

    文件不存在或损坏时退回默认值，并返回一条可展示的提示，不抛异常，
    保证平台在任何情况下都能打开配置页修复。
    """
    if not CONFIG_PATH.exists():
        return dict(DEFAULT_CONFIG), "首次运行：config.json 不存在，已加载默认配置。"
    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - 页面需要展示原因而不是崩溃
        return dict(DEFAULT_CONFIG), f"config.json 解析失败，已回退默认配置：{exc}"
    try:
        return normalize(raw), ""
    except ConfigError as exc:
        return dict(DEFAULT_CONFIG), f"config.json 内容不合法，已回退默认配置：{exc}"


def load() -> dict:
    """读取配置；文件损坏时静默回退默认值（页面用 load_with_note 展示原因）。"""
    config, _note = load_with_note()
    return config


def save(config: dict) -> dict:
    """校验后原子写入 config.json，返回实际落盘的规范配置。"""
    clean = normalize(config)
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(clean, ensure_ascii=False, indent=2) + "\n"
    handle = tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8",
        dir=CONFIG_PATH.parent,
        prefix=".config-",
        suffix=".tmp",
        delete=False,
    )
    temp_path = Path(handle.name)
    try:
        with handle:
            handle.write(payload)
        os.replace(temp_path, CONFIG_PATH)
    finally:
        if temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass
    return clean
