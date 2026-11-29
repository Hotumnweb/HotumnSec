# -*- coding: utf-8 -*-
"""Node1 共享目录只读适配（可选功能，不阻塞图平台）。

读取：
    runtime/tasks/*.json          -> 当前任务号 / 状态
    reports/*_evidence.json       -> 强/弱证据数量（gather、cycles 为强，fast_io 为辅助）

设计约束：
1. 只读，绝不写 Node1；文件名一律取 basename，防止通过任务里的路径跳出共享目录；
2. 共享不可用时返回结构化状态，页面显示“未连接”，图查询照常可用；
3. 单文件大小上限，避免误读超大日志把页面拖死。
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

DEFAULT_SHARE = r"\\192.168.0.199\JingLianShare"
MAX_JSON_BYTES = 20 * 1024 * 1024
MAX_FILES = 200


def resolve(cfg: dict) -> dict:
    configured = str((cfg or {}).get("node1_share") or "").strip()
    if configured:
        return {"path": configured, "source": "config.json"}
    env_value = os.getenv("NODE1_SHARE", "").strip()
    if env_value:
        return {"path": env_value, "source": "环境变量 NODE1_SHARE"}
    return {"path": DEFAULT_SHARE, "source": "默认值"}


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _read_json(path: Path) -> dict:
    if path.stat().st_size > MAX_JSON_BYTES:
        raise ValueError(f"文件过大：{path.name}")
    return json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))


def _latest(paths: list[Path]) -> Path | None:
    best: Path | None = None
    best_key = -1.0
    for path in paths:
        try:
            key = path.stat().st_mtime
        except OSError:
            continue
        if key > best_key:
            best, best_key = path, key
    return best


def snapshot(cfg: dict) -> dict:
    """共享目录状态 + 最新任务 + 最新证据统计；任何异常都不抛出。"""
    resolved = resolve(cfg)
    path = Path(resolved["path"])
    result = {
        "configured": resolved["path"],
        "source": resolved["source"],
        "exists": False,
        "readable": False,
        "error": "",
        "task": {},
        "evidence": {},
        "service_counts": {"strong": 0, "weak": 0},
        "checked_at": _now(),
    }
    try:
        result["exists"] = path.exists()
        if not result["exists"]:
            result["error"] = f"共享目录不可访问：{resolved['path']}"
            return result
        if not path.is_dir():
            result["error"] = f"目标不是目录：{resolved['path']}"
            return result

        tasks_dir = path / "runtime" / "tasks"
        reports_dir = path / "reports"

        if tasks_dir.is_dir():
            try:
                task_paths = sorted(tasks_dir.glob("*.json"))[:MAX_FILES]
            except OSError:
                task_paths = []
            latest_task_path = _latest(task_paths)
            if latest_task_path is not None:
                try:
                    task = _read_json(latest_task_path)
                    if isinstance(task, dict):
                        result["task"] = {
                            "id": str(task.get("id") or latest_task_path.stem),
                            "case_id": str(task.get("case_id") or ""),
                            "status": str(task.get("status") or ""),
                            "updated_at": str(task.get("updated_at") or task.get("created_at") or ""),
                            "file": latest_task_path.name,
                        }
                except Exception as exc:  # noqa: BLE001
                    result["error"] = f"任务文件解析失败：{type(exc).__name__}"

        if reports_dir.is_dir():
            try:
                evidence_paths = sorted(reports_dir.glob("*_evidence.json"))[:MAX_FILES]
            except OSError:
                evidence_paths = []
            latest_evidence_path = _latest(evidence_paths)
            if latest_evidence_path is not None:
                try:
                    payload = _read_json(latest_evidence_path)
                    evidence = payload.get("evidence") if isinstance(payload, dict) else None
                    meta = payload.get("meta") if isinstance(payload, dict) else None
                    if isinstance(evidence, dict):
                        gather = evidence.get("gather") or []
                        cycles = evidence.get("cycles") or []
                        fast_io = evidence.get("fast_io") or []
                        strong = len(gather) + len(cycles)
                        weak = len(fast_io)
                        if isinstance(meta, dict):
                            strong_meta = meta.get("强证据账户")
                            weak_meta = meta.get("辅助证据账户")
                            if isinstance(strong_meta, (int, float)):
                                strong = int(strong_meta)
                            if isinstance(weak_meta, (int, float)):
                                weak = int(weak_meta)
                        result["evidence"] = {
                            "name": latest_evidence_path.name,
                            "case_id": str((payload or {}).get("case_id") or ""),
                            "strong": int(strong),
                            "weak": int(weak),
                            "gather": len(gather),
                            "cycles": len(cycles),
                            "fast_io": len(fast_io),
                            "mtime": datetime.fromtimestamp(
                                latest_evidence_path.stat().st_mtime
                            ).strftime("%Y-%m-%d %H:%M:%S"),
                        }
                        result["service_counts"] = {"strong": int(strong), "weak": int(weak)}
                except Exception as exc:  # noqa: BLE001
                    result["error"] = f"证据文件解析失败：{type(exc).__name__}"

        result["readable"] = True
    except Exception as exc:  # noqa: BLE001 - 共享不可用不能拖垮图平台
        result["error"] = f"{type(exc).__name__}: {exc}"
    return result


STATUS_LABELS = {
    "queued": "排队中",
    "running": "执行中",
    "completed": "已完成",
    "failed": "失败",
}


def snapshot_nonblocking(cfg: dict, timeout_s: float = 6.0) -> dict:
    """带超时的 snapshot：UNC 不可达时不把页面卡住，超时直接按“未连接”返回。"""
    import threading

    resolved = resolve(cfg)
    box: dict = {}

    def worker() -> None:
        try:
            box["result"] = snapshot(cfg)
        except Exception as exc:  # noqa: BLE001 - 线程内异常也要落成状态
            box["result"] = {
                "configured": resolved["path"],
                "source": resolved["source"],
                "exists": False,
                "readable": False,
                "error": f"{type(exc).__name__}: {exc}",
                "task": {},
                "evidence": {},
                "service_counts": {"strong": 0, "weak": 0},
                "checked_at": _now(),
            }

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    thread.join(timeout_s)
    if "result" in box:
        return box["result"]
    return {
        "configured": resolved["path"],
        "source": resolved["source"],
        "exists": False,
        "readable": False,
        "error": f"共享目录检查超时（>{timeout_s:.0f} 秒），按未连接处理",
        "task": {},
        "evidence": {},
        "service_counts": {"strong": 0, "weak": 0},
        "checked_at": _now(),
    }



def status_label(status: str) -> str:
    return STATUS_LABELS.get(status or "", status or "—")
