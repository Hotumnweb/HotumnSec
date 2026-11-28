# -*- coding: utf-8 -*-
"""页面共用的小工具：状态标签、格式化、任务选择器。"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

import artifacts_store
import config_store
import node1_reader


def load_config() -> tuple[dict, str]:
    return config_store.load_with_note()


def goto(page_name: str) -> None:
    """切换侧边栏页面（app.py 在 radio 实例化前消费 nav_target）。"""
    st.session_state["nav_target"] = page_name
    st.rerun()


def share_state(cfg: dict) -> dict:
    """返回 {path, source, info}：生效路径、来源、可读性探测结果。"""
    from cached import share_snapshot

    resolved = node1_reader.resolve_share(cfg)
    info = share_snapshot(resolved["path"])
    return {"path": resolved["path"], "source": resolved["source"], "info": info}


def status_label(status: str) -> str:
    return node1_reader.STATUS_LABELS.get(status or "", status or "—")


def status_tone(status: str) -> str:
    return node1_reader.STATUS_TONES.get(status or "", "muted")


def fmt_int(value) -> str:
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return "—"


def fmt_seconds(value, digits: int = 1) -> str:
    try:
        return f"{float(value):.{digits}f} s"
    except (TypeError, ValueError):
        return "—"


def fmt_mib(mib) -> str:
    try:
        return f"{int(mib) / 1024:.2f} GiB"
    except (TypeError, ValueError):
        return "—"


def short(text, length: int = 60) -> str:
    text = str(text or "").strip()
    return text if len(text) <= length else text[: length - 1] + "…"


def task_options(items: list[dict]) -> tuple[list[str], dict[str, dict]]:
    ids: list[str] = []
    mapping: dict[str, dict] = {}
    for task in items:
        task_id = str(task.get("id") or "")
        if not task_id or task_id in mapping:
            continue
        ids.append(task_id)
        mapping[task_id] = task
    return ids, mapping


def select_task(items: list[dict], key: str, preferred: str | None = None) -> dict | None:
    """任务下拉框；preferred / session_state 里的选择优先。"""
    ids, mapping = task_options(items)
    if not ids:
        return None
    default = preferred or st.session_state.get("selected_task_id")
    if default not in mapping:
        default = ids[0]

    def _format(task_id: str) -> str:
        task = mapping[task_id]
        return (
            f"{task_id} · {status_label(task.get('status'))} · "
            f"{task.get('updated_at') or task.get('created_at') or '—'} · "
            f"{short(task.get('flow_file') or '—', 40)}"
        )

    chosen = st.selectbox("选择任务", ids, index=ids.index(default), format_func=_format, key=key)
    return mapping.get(chosen)


def latest_report_for(task_id: str) -> dict | None:
    for report in artifacts_store.list_reports(limit=200):
        if str(report.get("task_id")) == str(task_id):
            return report
    return None


def report_exists(task_id: str) -> bool:
    md_path, json_path = artifacts_store.report_paths(task_id)
    return md_path.is_file() or json_path.is_file()


def evidence_counts_text(summary: dict) -> str:
    counts = (summary or {}).get("counts") or {}
    return (
        f"归集 {counts.get('gather', 0)} · 环链 {counts.get('cycles', 0)} · "
        f"快进快出 {counts.get('fast_io', 0)}"
    )


def resolve_share_label(share: dict) -> str:
    info = share.get("info") or {}
    if not info.get("readable"):
        return f"未连接 Node1 数据源（{share.get('source')}）"
    return f"已连接（{share.get('source')}）"


def upload_index() -> list[dict]:
    return artifacts_store.list_uploads()


def download_buttons(md_path: str, json_path: str, key_prefix: str) -> None:
    """并排提供 Markdown / JSON 下载。"""
    cols = st.columns(2)
    md = Path(md_path)
    if md.is_file():
        cols[0].download_button(
            "下载报告 Markdown",
            data=artifacts_store.read_text(md),
            file_name=md.name,
            mime="text/markdown",
            key=f"{key_prefix}_md",
            width="stretch",
        )
    json_file = Path(json_path) if json_path else None
    if json_file and json_file.is_file():
        cols[1].download_button(
            "下载指标 JSON",
            data=artifacts_store.read_text(json_file),
            file_name=json_file.name,
            mime="application/json",
            key=f"{key_prefix}_json",
            width="stretch",
        )


def upload_evidence_widget(key: str, help_text: str = "") -> str | None:
    """手动上传 evidence JSON（未连接 Node1 数据源时的兜底）。

    只保存清洗后的数据（标签字段已删除）；同一文件重复上传不会重复落盘。
    返回当前选中的上传文件路径（来自 session_state）。
    """
    import evidence as evidence_lib

    uploaded = st.file_uploader(
        "上传 evidence JSON",
        type=["json"],
        key=key,
        help=help_text
        or "支持 Node1 生成的 reports/<case_id>_evidence.json；上传后同样可以生成报告。",
    )
    if uploaded is not None:
        raw = uploaded.getvalue()
        signature = f"{uploaded.name}:{len(raw)}"
        if st.session_state.get(f"{key}_saved") != signature:
            parsed = evidence_lib.parse_upload(raw, uploaded.name)
            if not parsed["ok"]:
                st.error(f"上传失败：{parsed['error']}")
                return st.session_state.get("evidence_upload_path")
            path = artifacts_store.save_upload(uploaded.name, parsed["payload"])
            st.session_state[f"{key}_saved"] = signature
            st.session_state["evidence_upload_path"] = str(path)
            artifacts_store.record_op(
                "上传证据",
                "ok",
                f"{uploaded.name} → {path.name}；已剔除标签字段 {parsed['dropped']} 个",
            )
            st.success(
                f"已保存清洗后的证据：{path.name}（剔除标签字段 {parsed['dropped']} 个）"
            )
    return st.session_state.get("evidence_upload_path")
