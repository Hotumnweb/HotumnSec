# -*- coding: utf-8 -*-
"""证据来源解析：共享目录任务 / 共享目录最新 / 本地上传。

所有来源最终都变成同一种结构，报告页和自测脚本只认这个结构：
    {ok, payload, summary, label, path, origin, task, dropped, error, error_info, note}
"""

from __future__ import annotations

from pathlib import Path

import artifacts_store
import evidence as evidence_lib
import node1_reader


def _empty(error: str, error_info: dict | None = None) -> dict:
    return {
        "ok": False,
        "payload": {},
        "summary": {},
        "label": "",
        "path": "",
        "origin": "",
        "task": None,
        "dropped": 0,
        "error": error,
        "error_info": error_info or {},
        "note": "",
    }


def _from_share(raw: dict, task: dict | None, origin: str, label: str) -> dict:
    if not raw.get("ok"):
        return _empty(raw.get("error") or "共享目录没有可用证据", raw.get("error_info"))
    checked = evidence_lib.validate_payload(raw.get("payload") or {})
    if not checked["ok"]:
        return _empty(f"evidence 结构不合法：{checked['error']}")
    clean = checked["payload"]
    summary = evidence_lib.summarize(clean, dropped=checked["dropped"])
    return {
        "ok": True,
        "payload": clean,
        "summary": summary,
        "label": label,
        "path": raw.get("path", ""),
        "origin": origin,
        "task": task,
        "dropped": checked["dropped"],
        "error": "",
        "error_info": {},
        "note": raw.get("note", ""),
    }


def from_task(share_path: str, task: dict) -> dict:
    """任务 → 该任务的 evidence。"""
    raw = node1_reader.load_evidence_for_task(share_path, task)
    return _from_share(raw, task, "share_task", "Node1 最新任务 evidence.json")


def from_latest_evidence(share_path: str, task: dict | None = None) -> dict:
    """没有指定任务时，读取共享目录里最新的一份 evidence。"""
    raw = node1_reader.load_evidence_for_task(share_path, task or {})
    return _from_share(raw, task, "share_latest", "Node1 最新任务 evidence.json")


def from_upload(upload_path: str) -> dict:
    """本地已上传的 evidence 文件。"""
    if not upload_path:
        return _empty("还没有选择上传的 evidence 文件")
    path = Path(upload_path)
    if not path.is_file():
        return _empty(f"上传文件不存在：{upload_path}")
    try:
        payload = artifacts_store.load_upload(path)
    except Exception as exc:  # noqa: BLE001
        return _empty(f"上传文件读取失败：{type(exc).__name__}: {exc}")
    checked = evidence_lib.validate_payload(payload)
    if not checked["ok"]:
        return _empty(f"上传的 evidence 不合法：{checked['error']}")
    clean = checked["payload"]
    summary = evidence_lib.summarize(clean, dropped=checked["dropped"])
    return {
        "ok": True,
        "payload": clean,
        "summary": summary,
        "label": "本地上传 evidence.json",
        "path": str(path),
        "origin": "upload",
        "task": None,
        "dropped": checked["dropped"],
        "error": "",
        "error_info": {},
        "note": "",
    }


def summarize_raw(raw: dict) -> tuple[dict | None, str]:
    """把 node1_reader.load_evidence_for_task 的返回值归纳成 summary。"""
    if not raw or not raw.get("ok"):
        return None, (raw or {}).get("error") or "证据不可用"
    checked = evidence_lib.validate_payload(raw.get("payload") or {})
    if not checked["ok"]:
        return None, f"evidence 结构不合法：{checked['error']}"
    return evidence_lib.summarize(checked["payload"], dropped=checked["dropped"]), ""


def resolve(
    *,
    mode: str,
    share_path: str = "",
    share_readable: bool = True,
    task: dict | None = None,
    upload_path: str = "",
) -> dict:
    """统一入口。mode ∈ {auto, task, upload}。"""
    if mode == "upload":
        return from_upload(upload_path)
    if not share_readable:
        return _empty("未连接 Node1 数据源，无法从共享目录读取 evidence")
    if mode == "task":
        if not task:
            return _empty("请先选择一个任务")
        return from_task(share_path, task)
    # auto：有任务就用任务，否则退到共享目录里最新的 evidence
    if task:
        return from_task(share_path, task)
    return from_latest_evidence(share_path)
