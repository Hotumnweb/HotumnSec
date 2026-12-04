# -*- coding: utf-8 -*-
"""读取 Node1 共享目录（只读）：任务、证据、报告。

数据契约（与主平台 workbench/tasks.py、tools/report_writer.py 一致）：
    runtime/tasks/<task_id>.json
    reports/<case_id>_evidence.json
    reports/<case_id>_report.md

设计约束：
1. 本模块只做“读”，没有任何写文件操作，绝不回写 Node1；
2. 共享目录可由环境变量 NODE1_SHARE 指定，也可在 config.json 里填写（留空则用环境变量/默认值）；
3. 共享不可用时返回结构化错误 + 解读，由页面提示操作员改用“手动上传 evidence”；
4. 文件名一律取 basename，避免通过任务里的路径字段跳出共享目录。
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from diagnose import explain_share

DEFAULT_SHARE = r"\\192.168.10.1\JingLianShare"
LEGACY_SHARE = r"\\192.168.0.199\JingLianShare"
ENV_VAR = "NODE1_SHARE"

MAX_JSON_BYTES = 20 * 1024 * 1024
MAX_REPORT_BYTES = 4 * 1024 * 1024

STATUS_LABELS = {
    "queued": "排队中",
    "running": "执行中",
    "completed": "已完成",
    "failed": "失败",
}

STATUS_TONES = {
    "queued": "info",
    "running": "warn",
    "completed": "ok",
    "failed": "danger",
}


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def resolve_share(cfg: dict | None = None) -> dict:
    """确定生效的共享目录：config.json 显式填写 > 环境变量 > 自动探测 10/0 网段。"""
    cfg = cfg or {}
    configured = str(cfg.get("node1_share") or "").strip()
    if configured:
        return {"path": configured, "source": "config.json"}
    env_value = os.getenv(ENV_VAR, "").strip()
    if env_value:
        return {"path": env_value, "source": f"环境变量 {ENV_VAR}"}

    # 没有显式配置时，优先 10 网段，其次旧 0 网段；两者都不可达则返回默认值供页面报错。
    for candidate, source in (
        (DEFAULT_SHARE, "默认值（192.168.10.1）"),
        (LEGACY_SHARE, "默认值（旧 192.168.0.199）"),
    ):
        try:
            if Path(candidate).exists():
                return {"path": candidate, "source": source}
        except OSError:
            continue
    return {"path": DEFAULT_SHARE, "source": "默认值（未连通）"}


def _read_json(path: Path) -> dict:
    size = path.stat().st_size
    if size > MAX_JSON_BYTES:
        raise ValueError(f"文件过大（{size} 字节），拒绝加载：{path.name}")
    return json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))


def _read_text(path: Path) -> str:
    if path.stat().st_size > MAX_REPORT_BYTES:
        raise ValueError(f"报告过大（{path.stat().st_size} 字节）：{path.name}")
    return path.read_text(encoding="utf-8-sig", errors="replace")


def inspect_share(path_text: str) -> dict:
    """检查共享目录是否可读，并统计任务/证据数量（不解析内容）。"""
    path = Path(path_text)
    result = {
        "path": str(path),
        "exists": False,
        "readable": False,
        "tasks_dir": str(path / "runtime" / "tasks"),
        "reports_dir": str(path / "reports"),
        "task_count": 0,
        "evidence_count": 0,
        "report_count": 0,
        "error": "",
        "error_info": {},
        "checked_at": _now(),
    }
    try:
        result["exists"] = path.exists()
    except OSError as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        result["error_info"] = explain_share(str(path), exc, exists=False)
        return result

    if not result["exists"]:
        result["error"] = f"未连接 Node1 数据源：{path} 不可访问"
        result["error_info"] = explain_share(str(path), exists=False)
        return result
    if not path.is_dir():
        result["error"] = f"目标不是目录：{path}"
        result["error_info"] = explain_share(str(path), exists=False)
        return result

    tasks_dir = path / "runtime" / "tasks"
    reports_dir = path / "reports"
    try:
        if tasks_dir.is_dir():
            with os.scandir(tasks_dir) as entries:
                result["task_count"] = sum(
                    1 for entry in entries if entry.is_file() and entry.name.endswith(".json")
                )
        if reports_dir.is_dir():
            with os.scandir(reports_dir) as entries:
                for entry in entries:
                    if not entry.is_file():
                        continue
                    if entry.name.endswith("_evidence.json"):
                        result["evidence_count"] += 1
                    elif entry.name.endswith("_report.md"):
                        result["report_count"] += 1
        result["readable"] = True
    except OSError as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        result["error_info"] = explain_share(str(path), exc, exists=True)
    return result


def list_tasks(share_text: str, limit: int = 200) -> dict:
    """列出共享目录里的任务，按 updated_at / 文件 mtime 倒序。"""
    tasks_dir = Path(share_text) / "runtime" / "tasks"
    result = {"items": [], "error": "", "error_info": {}, "invalid": 0, "dir": str(tasks_dir)}
    if not tasks_dir.is_dir():
        result["error"] = f"任务目录不存在：{tasks_dir}"
        result["error_info"] = explain_share(str(tasks_dir), exists=False)
        return result

    items: list[dict] = []
    try:
        paths = sorted(tasks_dir.glob("*.json"))
    except OSError as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        result["error_info"] = explain_share(str(tasks_dir), exc, exists=True)
        return result

    for path in paths:
        try:
            task = _read_json(path)
        except Exception:  # noqa: BLE001 - 单个坏文件不影响其他任务
            result["invalid"] += 1
            continue
        if not isinstance(task, dict) or not task.get("id"):
            result["invalid"] += 1
            continue
        try:
            mtime = path.stat().st_mtime
        except OSError:
            mtime = 0.0
        task["_file"] = str(path)
        task["_mtime"] = mtime
        task["_updated"] = str(task.get("updated_at") or task.get("created_at") or "")
        items.append(task)

    items.sort(key=lambda item: (item.get("_updated") or "", item.get("_mtime") or 0), reverse=True)
    result["items"] = items[:limit]
    return result


def pick_latest(items: list[dict]) -> dict | None:
    if not items:
        return None
    return max(
        items,
        key=lambda item: (item.get("_updated") or item.get("updated_at") or "", item.get("_mtime") or 0),
    )


def task_by_id(items: list[dict], task_id: str) -> dict | None:
    for task in items:
        if task.get("id") == task_id:
            return task
    return None


def _candidate_names(task: dict, suffix: str) -> list[str]:
    """按优先级给出候选文件名（全部取 basename，防止路径跳出共享目录）。"""
    names: list[str] = []
    raw = task.get(f"{suffix}_path") or ""
    if raw:
        names.append(Path(str(raw)).name)
    case_id = str(task.get("case_id") or "").strip()
    if case_id:
        names.append(f"{case_id}_{suffix}.json" if suffix == "evidence" else f"{case_id}_{suffix}.md")
    task_id = str(task.get("id") or "").strip()
    if task_id:
        names.append(f"{task_id}_{suffix}.json" if suffix == "evidence" else f"{task_id}_{suffix}.md")
    seen: set[str] = set()
    unique = []
    for name in names:
        if name and name not in seen:
            seen.add(name)
            unique.append(name)
    return unique


def load_evidence_for_task(share_text: str, task: dict) -> dict:
    """读取某个任务对应的 evidence JSON；找不到时按时间兜底最新一份。"""
    reports_dir = Path(share_text) / "reports"
    result = {
        "ok": False,
        "payload": {},
        "path": "",
        "tried": [],
        "error": "",
        "error_info": {},
        "note": "",
    }
    if not reports_dir.is_dir():
        result["error"] = f"证据目录不存在：{reports_dir}"
        result["error_info"] = explain_share(str(reports_dir), exists=False)
        return result

    for name in _candidate_names(task, "evidence"):
        path = reports_dir / name
        result["tried"].append(name)
        if not path.is_file():
            continue
        try:
            payload = _read_json(path)
        except Exception as exc:  # noqa: BLE001
            result["error"] = f"证据文件解析失败：{name}（{type(exc).__name__}: {exc}）"
            continue
        if not isinstance(payload, dict) or not isinstance(payload.get("evidence"), dict):
            result["error"] = f"证据文件缺少 evidence 字段：{name}"
            continue
        result.update({"ok": True, "payload": payload, "path": str(path), "error": ""})
        return result

    # 兜底：共享目录里最新的一份 evidence（任务里的路径可能是 Node1 本机绝对路径）
    try:
        candidates = sorted(
            reports_dir.glob("*_evidence.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
    except OSError as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        result["error_info"] = explain_share(str(reports_dir), exc, exists=True)
        return result

    for path in candidates[:5]:
        try:
            payload = _read_json(path)
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(payload, dict) or not isinstance(payload.get("evidence"), dict):
            continue
        result.update(
            {
                "ok": True,
                "payload": payload,
                "path": str(path),
                "error": "",
                "note": f"未找到任务声明的证据文件，已按时间兜底使用最新证据：{path.name}",
            }
        )
        return result

    if result["error"]:
        return result
    return {
        **result,
        "error": "共享目录里没有该任务的 evidence（reports/*_evidence.json 为空或未匹配）",
    }


def list_evidence(share_text: str, limit: int = 100) -> list[dict]:
    """列出共享目录里的 evidence 文件（只读元信息，不解析内容）。"""
    reports_dir = Path(share_text) / "reports"
    if not reports_dir.is_dir():
        return []
    try:
        paths = sorted(
            reports_dir.glob("*_evidence.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
    except OSError:
        return []
    items = []
    for path in paths[:limit]:
        try:
            stat = path.stat()
        except OSError:
            continue
        items.append(
            {
                "name": path.name,
                "path": str(path),
                "case_id": path.name[: -len("_evidence.json")],
                "mtime": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                "size_kb": round(stat.st_size / 1024, 1),
            }
        )
    return items


def read_node1_report(share_text: str, task: dict) -> dict:
    """读取 Node1 已生成的报告（如果有），仅用于只读对照。"""
    reports_dir = Path(share_text) / "reports"
    result = {"ok": False, "text": "", "path": "", "error": ""}
    if not reports_dir.is_dir():
        result["error"] = "报告目录不存在"
        return result
    for name in _candidate_names(task, "report"):
        path = reports_dir / name
        if not path.is_file():
            continue
        try:
            result.update({"ok": True, "text": _read_text(path), "path": str(path), "error": ""})
            return result
        except Exception as exc:  # noqa: BLE001
            result["error"] = f"{type(exc).__name__}: {exc}"
    if not result["error"]:
        result["error"] = "Node1 未生成该任务的 Markdown 报告"
    return result


def share_enable_hint(share_text: str) -> str:
    """给操作员的只读排查提示（不会执行任何命令）。"""
    host = share_text.strip("\\").split("\\")[0] if share_text.strip("\\") else ""
    return (
        "在 Node1（管理员 PowerShell）确认共享：\n"
        "  Get-SmbShare | Where-Object Name -eq 'JingLianShare'\n"
        "  New-SmbShare -Name 'JingLianShare' -Path '<Node1 项目目录>' -ReadAccess 'Everyone'\n"
        "  Get-NetFirewallRule -DisplayGroup '文件和打印机共享' | Enable-NetFirewallRule\n"
        "在本机确认连通：\n"
        f"  Test-NetConnection {host or '192.168.10.1'} -Port 445\n"
        "  net use \\\\192.168.10.1\\JingLianShare\n"
        "若 SMB 不可用，直接在“任务与证据”页上传 evidence JSON，同样可以生成报告。"
    )
