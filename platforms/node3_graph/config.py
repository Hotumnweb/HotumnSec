# -*- coding: utf-8 -*-
"""Node3 图分析平台的连接配置。

配置来源（后面的值只在前面的来源没有给值时才生效）：
1. 环境变量：NEO4J_URI / NEO4J_USER / NEO4J_PASSWORD / NODE1_SHARE；
2. 本平台 ``config.json``；
3. 仓库根目录 ``.env``、本平台目录 ``.env``（存在才会被读入环境变量）。

安全约定：
- 密码只存在内存和配置文件中，页面正文只显示“已配置”；
- ``public_view()`` 返回可安全打印/展示的摘要，绝不包含密码明文；
- 配置文件损坏时回退默认值并返回提示，保证平台始终能打开。
"""

from __future__ import annotations

import json
import os
from pathlib import Path

PLATFORM_DIR = Path(__file__).resolve().parent
REPO_ROOT = PLATFORM_DIR.parent.parent
CONFIG_PATH = PLATFORM_DIR / "config.json"

ENV_URI = "NEO4J_URI"
ENV_USER = "NEO4J_USER"
ENV_PASSWORD = "NEO4J_PASSWORD"
ENV_SHARE = "NODE1_SHARE"

DEFAULT_SHARE = r"\\192.168.0.199\JingLianShare"

DEFAULT_CONFIG: dict = {
    "neo4j_uri": "bolt://127.0.0.1:7687",
    "neo4j_user": "neo4j",
    "neo4j_password": "",
    "neo4j_database": "",
    "node1_share": "",
    "table_rows": 200,
    "query_timeout_s": 60,
    "share_timeout_note": True,
    # 大模型（Ollama，OpenAI 兼容 /api/chat）：自然语言生成 Cypher 的智能兜底
    "llm_enabled": True,
    "llm_base_url": "http://192.168.0.200:11434",
    "llm_model": "qwen3.5-9b-tools:q4km",
    "llm_timeout_s": 120,
}

_TABLE_ROWS_RANGE = (10, 5000)
_QUERY_TIMEOUT_RANGE = (5, 600)


def _load_dotenv_files() -> None:
    """把仓库根目录 / 本平台目录的 .env 读进环境变量（已存在的不覆盖）。"""
    try:
        from dotenv import load_dotenv
    except Exception:  # noqa: BLE001 - 没有 dotenv 也能用 config.json
        return
    for path in (REPO_ROOT / ".env", PLATFORM_DIR / ".env"):
        if path.is_file():
            try:
                load_dotenv(path, override=False)
            except Exception:  # noqa: BLE001 - 坏 .env 不影响启动
                continue


def _as_int(value, default: int, name: str) -> int:
    if value is None or value == "":
        return default
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        return default
    low, high = _TABLE_ROWS_RANGE if name == "table_rows" else _QUERY_TIMEOUT_RANGE
    if not low <= number <= high:
        return default
    return number


def _valid_uri(uri: str) -> bool:
    return uri.startswith(("bolt://", "bolt+s://", "neo4j://", "neo4j+s://"))


def normalize(raw: dict) -> dict:
    """把任意来源的配置整理成已知字段；非法值回退默认值而不是抛异常。"""
    merged = dict(DEFAULT_CONFIG)
    if isinstance(raw, dict):
        merged.update({key: value for key, value in raw.items() if key in DEFAULT_CONFIG})

    uri = str(merged.get("neo4j_uri") or "").strip() or DEFAULT_CONFIG["neo4j_uri"]
    if not _valid_uri(uri):
        uri = DEFAULT_CONFIG["neo4j_uri"]

    user = str(merged.get("neo4j_user") or "").strip() or DEFAULT_CONFIG["neo4j_user"]

    return {
        "neo4j_uri": uri,
        "neo4j_user": user,
        "neo4j_password": str(merged.get("neo4j_password") or ""),
        "neo4j_database": str(merged.get("neo4j_database") or "").strip(),
        "node1_share": str(merged.get("node1_share") or "").strip(),
        "table_rows": _as_int(merged.get("table_rows"), DEFAULT_CONFIG["table_rows"], "table_rows"),
        "query_timeout_s": _as_int(
            merged.get("query_timeout_s"), DEFAULT_CONFIG["query_timeout_s"], "query_timeout_s"
        ),
        "share_timeout_note": bool(merged.get("share_timeout_note", True)),
        "llm_enabled": bool(merged.get("llm_enabled", DEFAULT_CONFIG["llm_enabled"])),
        "llm_base_url": (
            str(merged.get("llm_base_url") or "").strip().rstrip("/")
            or DEFAULT_CONFIG["llm_base_url"]
        ),
        "llm_model": str(merged.get("llm_model") or "").strip() or DEFAULT_CONFIG["llm_model"],
        "llm_timeout_s": _as_int(merged.get("llm_timeout_s"), DEFAULT_CONFIG["llm_timeout_s"], "llm_timeout_s"),
    }


def load_with_note() -> tuple[dict, str, list[str]]:
    """读取配置，返回 (配置, 提示, 生效来源列表)。"""
    notes: list[str] = []
    _load_dotenv_files()

    file_cfg: dict = {}
    if CONFIG_PATH.is_file():
        try:
            file_cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
            if not isinstance(file_cfg, dict):
                notes.append("config.json 不是 JSON 对象，已忽略")
                file_cfg = {}
        except Exception as exc:  # noqa: BLE001 - 页面需要展示原因而不是崩溃
            notes.append(f"config.json 解析失败，已回退默认配置：{type(exc).__name__}")
            file_cfg = {}
    else:
        notes.append("未找到 config.json，已使用默认配置")
    cfg = normalize(file_cfg)

    sources = ["config.json" if CONFIG_PATH.is_file() else "默认值"]
    env_uri = os.getenv(ENV_URI, "").strip()
    env_user = os.getenv(ENV_USER, "").strip()
    env_password = os.getenv(ENV_PASSWORD)
    env_share = os.getenv(ENV_SHARE, "").strip()

    if env_uri:
        cfg["neo4j_uri"] = env_uri if _valid_uri(env_uri) else cfg["neo4j_uri"]
        sources.append(ENV_URI)
    if env_user:
        cfg["neo4j_user"] = env_user
        sources.append(ENV_USER)
    if env_password is not None and env_password != "":
        cfg["neo4j_password"] = env_password
        sources.append(ENV_PASSWORD)
    if env_share:
        cfg["node1_share"] = env_share

    env_llm_base = os.getenv("LLM_BASE_URL", "").strip()
    env_llm_model = os.getenv("LLM_MODEL", "").strip()
    if env_llm_base:
        cfg["llm_base_url"] = env_llm_base.rstrip("/")
        sources.append("LLM_BASE_URL")
    if env_llm_model:
        cfg["llm_model"] = env_llm_model
        sources.append("LLM_MODEL")

    return cfg, "；".join(notes), sources


def load() -> dict:
    cfg, _note, _sources = load_with_note()
    return cfg


def public_view(cfg: dict) -> dict:
    """可安全展示的配置摘要：不含密码明文。"""
    return {
        "uri": cfg.get("neo4j_uri", ""),
        "user": cfg.get("neo4j_user", ""),
        "database": cfg.get("neo4j_database") or "(默认库)",
        "has_password": bool(cfg.get("neo4j_password")),
        "node1_share": cfg.get("node1_share") or "",
        "table_rows": cfg.get("table_rows", 200),
        "query_timeout_s": cfg.get("query_timeout_s", 60),
        "llm_enabled": bool(cfg.get("llm_enabled")),
        "llm_base_url": cfg.get("llm_base_url", ""),
        "llm_model": cfg.get("llm_model", ""),
        "llm_timeout_s": cfg.get("llm_timeout_s", 120),
    }


def resolve_share(cfg: dict) -> dict:
    """确定 Node1 共享目录：config/环境变量 > 默认 UNC。"""
    configured = str((cfg or {}).get("node1_share") or "").strip()
    if configured:
        return {"path": configured, "source": "config.json / 环境变量"}
    env_value = os.getenv(ENV_SHARE, "").strip()
    if env_value:
        return {"path": env_value, "source": f"环境变量 {ENV_SHARE}"}
    return {"path": DEFAULT_SHARE, "source": "默认值"}
