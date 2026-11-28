# -*- coding: utf-8 -*-
"""Streamlit 数据缓存：GPU / Ollama / 共享目录这类外部探针做短 TTL 缓存。

原因：Streamlit 每次交互都会重跑脚本，如果每次都执行 nvidia-smi、访问共享目录，
页面会明显变慢。这里统一缓存 15~20 秒，页面上的“刷新”按钮会清空缓存。
"""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

import gpu_probe
import node1_reader
import ollama_client


@st.cache_data(ttl=15, show_spinner=False)
def gpu_snapshot() -> dict:
    return gpu_probe.probe()


@st.cache_data(ttl=15, show_spinner=False)
def ollama_tags(base_url: str) -> dict:
    return ollama_client.list_tags(base_url)


@st.cache_data(ttl=15, show_spinner=False)
def ollama_ps(base_url: str) -> dict:
    return ollama_client.list_ps(base_url)


@st.cache_data(ttl=20, show_spinner=False)
def share_snapshot(share_path: str) -> dict:
    return node1_reader.inspect_share(share_path)


@st.cache_data(ttl=20, show_spinner=False)
def tasks_snapshot(share_path: str) -> dict:
    return node1_reader.list_tasks(share_path)


@st.cache_data(ttl=20, show_spinner=False)
def evidence_for_task_file(share_path: str, task_file: str) -> dict:
    """按任务 JSON 的绝对路径读取对应 evidence（缓存 20 秒）。"""
    try:
        task = json.loads(Path(task_file).read_text(encoding="utf-8-sig", errors="replace"))
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "payload": {},
            "path": "",
            "tried": [],
            "error": f"任务文件读取失败：{type(exc).__name__}: {exc}",
            "error_info": {},
            "note": "",
        }
    if not isinstance(task, dict):
        return {
            "ok": False,
            "payload": {},
            "path": "",
            "tried": [],
            "error": "任务文件不是 JSON 对象",
            "error_info": {},
            "note": "",
        }
    return node1_reader.load_evidence_for_task(share_path, task)


def clear_all() -> None:
    st.cache_data.clear()
