# -*- coding: utf-8 -*-
"""本平台产物：报告、上传证据、操作日志。

硬性边界：本模块所有写操作都落在 ``platforms/node2_compute/artifacts/`` 下，
不会写 Node1 的 ``reports/`` 或 ``runtime/``，也不会碰 Node3 的数据库。
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

PLATFORM_DIR = Path(__file__).resolve().parent
REPO_ROOT = PLATFORM_DIR.parent.parent
ARTIFACTS_DIR = PLATFORM_DIR / "artifacts"
UPLOAD_DIR = ARTIFACTS_DIR / "uploads"
OPS_LOG = ARTIFACTS_DIR / "ops_log.jsonl"

MAX_LOG_BYTES = 1_500_000

_SAFE_ID = re.compile(r"[^A-Za-z0-9_.-]+")
_CREDENTIAL = re.compile(
    r"(?i)\b(password|passwd|pwd|token|secret|api[_-]?key|authorization)\b\s*[=:]\s*[^\s,;\"']+"
)


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ensure_dirs() -> None:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def safe_id(value: str, fallback: str = "task") -> str:
    """把任务号/案件号转成安全文件名。"""
    text = _SAFE_ID.sub("_", str(value or "").strip())[:80].strip("._")
    return text or fallback


def redact(text: str) -> str:
    """抹掉可能出现的口令字段，日志里绝不落账号口令。"""
    return _CREDENTIAL.sub(lambda match: f"{match.group(1)}=***", str(text or ""))


def _relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except Exception:  # noqa: BLE001 - 平台目录被移动时退回绝对路径
        return str(path)


def report_paths(task_id: str, output_dir: str | Path | None = None) -> tuple[Path, Path]:
    token = safe_id(task_id)
    target = Path(output_dir) if output_dir else ARTIFACTS_DIR
    return target / f"report_{token}.md", target / f"report_{token}.json"


def build_report_markdown(
    *,
    title: str,
    case_id: str,
    task_id: str,
    model: str,
    elapsed_s: float,
    tokens_per_second: float,
    source_label: str,
    body: str,
) -> str:
    header = [
        f"# {title}",
        "",
        f"> 案件编号：{case_id or '—'}  ",
        f"> 任务编号：{task_id or '—'}  ",
        f"> 生成时间：{_now()}  ",
        f"> 模型：{model or '—'}；生成耗时：{elapsed_s} 秒；生成速度：{tokens_per_second} tok/s  ",
        f"> 证据来源：{source_label}  ",
        "> 说明：本报告由 Node2 算力平台基于 evidence JSON 生成，未读取 is_laundering / is_synthetic_mule 等标签字段。  ",
        "",
        "---",
        "",
        (body or "").strip(),
        "",
    ]
    return "\n".join(header)


def save_report(
    *,
    task_id: str,
    case_id: str,
    body: str,
    metrics: dict,
    source_label: str,
    evidence_path: str = "",
    evidence_sha: str = "",
    gpu: dict | None = None,
    output_dir: str | Path | None = None,
) -> dict:
    """写 report_<task_id>.md 与 report_<task_id>.json，返回落盘信息。

    output_dir 仅用于开发自测，把测试报告写到 artifacts/_selftest，避免混入平台产物。
    """
    ensure_dirs()
    md_path, json_path = report_paths(task_id or case_id or "manual", output_dir)
    if output_dir:
        md_path.parent.mkdir(parents=True, exist_ok=True)
    markdown = build_report_markdown(
        title="涉案资金穿透研判报告（Node2 算力中心）",
        case_id=case_id,
        task_id=task_id,
        model=str(metrics.get("model") or ""),
        elapsed_s=metrics.get("elapsed_s", 0),
        tokens_per_second=metrics.get("tokens_per_second", 0),
        source_label=source_label,
        body=body,
    )
    md_path.write_text(markdown, encoding="utf-8")

    payload = {
        "task_id": task_id,
        "case_id": case_id,
        "model": metrics.get("model", ""),
        "ollama_base_url": metrics.get("ollama_base_url", ""),
        "elapsed_s": metrics.get("elapsed_s", 0),
        "first_token_s": metrics.get("first_token_s"),
        "load_s": metrics.get("load_s", 0),
        "eval_count": metrics.get("eval_count", 0),
        "prompt_eval_count": metrics.get("prompt_eval_count", 0),
        "tokens_per_second": metrics.get("tokens_per_second", 0),
        "wall_tokens_per_second": metrics.get("wall_tokens_per_second", 0),
        "chars": len((body or "").strip()),
        "hit_max_tokens": bool(metrics.get("hit_max_tokens")),
        "num_ctx": metrics.get("num_ctx"),
        "temperature": metrics.get("temperature"),
        "max_tokens": metrics.get("max_tokens"),
        "think": metrics.get("think"),
        "report_path": _relative(md_path),
        "report_abs_path": str(md_path),
        "json_path": _relative(json_path),
        "evidence_source": source_label,
        "evidence_path": evidence_path,
        "evidence_sha256": evidence_sha,
        "generated_at": _now(),
        "gpu": gpu or {},
    }
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"md_path": str(md_path), "json_path": str(json_path), "metrics": payload}


def read_text(path: str | Path, limit_chars: int | None = None) -> str:
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except Exception as exc:  # noqa: BLE001
        return f"（读取失败：{type(exc).__name__}: {exc}）"
    if limit_chars and len(text) > limit_chars:
        return text[:limit_chars] + "\n\n……（已截断）"
    return text


def list_reports(limit: int = 100) -> list[dict]:
    """列出 artifacts 下的报告（优先读同名 JSON 的指标）。"""
    ensure_dirs()
    items: list[dict] = []
    try:
        paths = sorted(
            ARTIFACTS_DIR.glob("report_*.md"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
    except OSError:
        return []
    for path in paths[:limit]:
        token = path.stem[len("report_") :]
        sidecar = ARTIFACTS_DIR / f"{path.stem}.json"
        metrics: dict = {}
        if sidecar.is_file():
            try:
                metrics = json.loads(sidecar.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                metrics = {}
        try:
            stat = path.stat()
        except OSError:
            continue
        items.append(
            {
                "task_id": metrics.get("task_id") or token,
                "case_id": metrics.get("case_id", ""),
                "model": metrics.get("model", ""),
                "elapsed_s": metrics.get("elapsed_s", ""),
                "eval_count": metrics.get("eval_count", ""),
                "tokens_per_second": metrics.get("tokens_per_second", ""),
                "generated_at": metrics.get("generated_at", ""),
                "evidence_source": metrics.get("evidence_source", ""),
                "md_path": str(path),
                "json_path": str(sidecar) if sidecar.is_file() else "",
                "mtime": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                "size_kb": round(stat.st_size / 1024, 1),
            }
        )
    return items


def save_upload(filename: str, clean_payload: dict) -> Path:
    """保存清洗后的上传证据（不含标签字段），返回落盘路径。"""
    ensure_dirs()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = safe_id(Path(filename).stem, fallback="evidence")
    path = UPLOAD_DIR / f"{stamp}_{base}.json"
    path.write_text(json.dumps(clean_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def list_uploads(limit: int = 50) -> list[dict]:
    ensure_dirs()
    try:
        paths = sorted(UPLOAD_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        return []
    items = []
    for path in paths[:limit]:
        try:
            stat = path.stat()
        except OSError:
            continue
        case_id = ""
        try:
            if stat.st_size <= 5 * 1024 * 1024:
                payload = json.loads(path.read_text(encoding="utf-8"))
                case_id = str(payload.get("case_id") or "")
        except Exception:  # noqa: BLE001
            case_id = ""
        items.append(
            {
                "name": path.name,
                "path": str(path),
                "case_id": case_id,
                "mtime": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                "size_kb": round(stat.st_size / 1024, 1),
            }
        )
    return items


def load_upload(path: str | Path) -> dict:
    payload = json.loads(Path(path).read_text(encoding="utf-8-sig", errors="replace"))
    if not isinstance(payload, dict):
        raise ValueError("上传文件不是 JSON 对象")
    return payload


def record_op(
    action: str,
    status: str = "ok",
    detail: str = "",
    duration_ms: float | None = None,
    extra: dict | None = None,
) -> None:
    """追加一条本平台操作日志（连接 / 预热 / 报告生成 / 上传）。"""
    ensure_dirs()
    try:
        if OPS_LOG.exists() and OPS_LOG.stat().st_size > MAX_LOG_BYTES:
            backup = ARTIFACTS_DIR / "ops_log.1.jsonl"
            if backup.exists():
                backup.unlink()
            OPS_LOG.replace(backup)
    except OSError:
        pass
    entry = {
        "ts": _now(),
        "action": action,
        "status": status,
        "detail": redact(detail)[:500],
        "duration_ms": round(duration_ms, 1) if duration_ms is not None else None,
    }
    if extra:
        entry["extra"] = {key: redact(value)[:200] if isinstance(value, str) else value for key, value in extra.items()}
    try:
        with OPS_LOG.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass


def recent_ops(limit: int = 80) -> list[dict]:
    if not OPS_LOG.exists():
        return []
    rows: list[dict] = []
    try:
        with OPS_LOG.open(encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    except OSError:
        return []
    return list(reversed(rows[-limit:]))
