# -*- coding: utf-8 -*-
"""报告生成：evidence → prompt → 流式调用 Ollama → 写 artifacts。"""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

import artifacts_store
import cached
import common
import evidence_flow
import node1_reader
import ollama_client
import report_service
import theme

MODES = ["最新任务（自动）", "指定任务", "已上传证据"]
_MODE_KEYS = {MODES[0]: "auto", MODES[1]: "task", MODES[2]: "upload"}


def _gpu_brief() -> dict:
    snapshot = cached.gpu_snapshot()
    if not snapshot.get("available") or not snapshot.get("gpus"):
        return {"available": False, "error": snapshot.get("error", "")}
    first = snapshot["gpus"][0]
    return {
        "available": True,
        "name": first.get("name", ""),
        "memory_total_mib": first.get("memory_total_mib"),
        "memory_used_mib": first.get("memory_used_mib"),
        "utilization_pct": first.get("utilization_pct"),
        "temperature_c": first.get("temperature_c"),
        "checked_at": snapshot.get("checked_at", ""),
    }


def _pick_task(mode_key: str, items: list[dict]) -> dict | None:
    if not items:
        return None
    if mode_key == "auto":
        task = node1_reader.pick_latest(items)
        if task:
            st.caption(f"自动选中最新的任务：{task.get('id')}（{task.get('updated_at') or task.get('created_at')}）")
        return task
    if mode_key == "task":
        return common.select_task(items, key="report_task_select")
    return None


def _pick_upload() -> str:
    uploads = artifacts_store.list_uploads()
    if uploads:
        options = [item["path"] for item in uploads]
        current = st.session_state.get("evidence_upload_path")
        index = options.index(current) if current in options else 0
        chosen = st.selectbox(
            "已上传证据",
            options,
            index=index,
            format_func=lambda path: next(
                (
                    f"{item['name']} · {item['mtime']} · {item['size_kb']} KB"
                    for item in uploads
                    if item["path"] == path
                ),
                path,
            ),
            key="report_upload_select",
        )
        if chosen:
            st.session_state["evidence_upload_path"] = chosen
    else:
        st.caption("还没有上传证据，先在下面选择文件。")
    return common.upload_evidence_widget("upload_report") or ""


def _show_error(ev: dict, mode_key: str, share: dict) -> None:
    info = share.get("info") or {}
    msg = ev.get("error") or "无法取得证据"
    extra = ""
    if mode_key != "upload" and not info.get("readable"):
        extra = "<br>未连接 Node1 数据源：可直接用“已上传证据”，或到「任务与证据」页上传 evidence JSON。"
    st.markdown(theme.note(f"<b>没有可用证据：</b>{theme.esc(msg)}{extra}", "danger"), unsafe_allow_html=True)


def _summary_block(ev: dict) -> None:
    summary = ev["summary"]
    counts = summary["counts"]
    accounts = summary["accounts"]
    cols = st.columns(5)
    cols[0].markdown(
        theme.kpi_card("多层归集", counts["gather"], f"覆盖 {accounts['gather']} 个账户", theme.PURPLE),
        unsafe_allow_html=True,
    )
    cols[1].markdown(
        theme.kpi_card("环形转账链", counts["cycles"], f"覆盖 {accounts['cycle']} 个账户", theme.GOLD),
        unsafe_allow_html=True,
    )
    cols[2].markdown(
        theme.kpi_card("快进快出", counts["fast_io"], f"覆盖 {accounts['fast']} 个账户", theme.ACCENT),
        unsafe_allow_html=True,
    )
    cols[3].markdown(
        theme.kpi_card("去重可疑账户", accounts["suspects"], "强证据优先", theme.RED),
        unsafe_allow_html=True,
    )
    cols[4].markdown(
        theme.kpi_card(
            "标签字段",
            summary.get("labels_dropped", 0),
            "已剔除，不进入 prompt",
            theme.GREEN,
        ),
        unsafe_allow_html=True,
    )
    st.caption(
        f"证据来源：{ev['label']} · 文件：{ev.get('path') or '—'}"
        + (f" · 任务：{ev['task'].get('id')}" if ev.get("task") else "")
    )
    if ev.get("note"):
        st.caption(ev["note"])


def _report_form(ev: dict, task: dict | None, cfg: dict) -> None:
    summary = ev["summary"]
    case_id = summary.get("case_id") or (task or {}).get("case_id") or ""
    task_id = (task or {}).get("id") or case_id
    if not task_id:
        task_id = artifacts_store.safe_id(
            Path(ev.get("path") or "manual").stem, fallback="manual"
        )

    md_path, json_path = artifacts_store.report_paths(task_id)
    exists = md_path.is_file() or json_path.is_file()
    if exists:
        previous: dict = {}
        if json_path.is_file():
            try:
                previous = json.loads(artifacts_store.read_text(json_path))
            except Exception:  # noqa: BLE001
                previous = {}
        st.markdown(
            theme.note(
                f"已存在报告 <code>{theme.esc(md_path.name)}</code>。"
                "点击按钮会重新生成并覆盖本平台 artifacts 里的同名文件；Node1 的报告不受影响。",
                "warn",
            ),
            unsafe_allow_html=True,
        )
        if previous:
            st.caption(
                f"上次生成：{previous.get('generated_at', '—')} · "
                f"{previous.get('model', '—')} · 耗时 {previous.get('elapsed_s', '—')} s · "
                f"{previous.get('eval_count', '—')} tokens · "
                f"{previous.get('tokens_per_second', '—')} tok/s"
            )

    prompt_data = report_service.build_prompt(summary, task)
    stats = prompt_data["stats"]
    num_ctx = int(cfg.get("num_ctx") or 8192)
    with st.expander(
        f"查看报告 prompt（约 {stats['chars']} 字符 / 约 {stats['approx_tokens']} tokens）",
        expanded=False,
    ):
        st.code(prompt_data["prompt"], language="markdown")
        if stats["approx_tokens"] > num_ctx * 0.7:
            st.markdown(
                theme.note(
                    f"prompt 约 {stats['approx_tokens']} tokens，已接近 num_ctx={num_ctx}；"
                    "建议提高 num_ctx 或减少证据条数。",
                    "warn",
                ),
                unsafe_allow_html=True,
            )
        else:
            st.caption(f"prompt 规模安全：约 {stats['approx_tokens']} tokens < num_ctx {num_ctx} 的 70%。")

    label = "重新生成报告" if exists else "生成报告"
    if not st.button(label, type="primary", width="stretch", key="btn_generate_report"):
        return

    state: dict = {}
    st.markdown("##### 模型输出（流式）")
    streamed = st.write_stream(
        ollama_client.iter_chat_stream(cfg, prompt_data["messages"], state)
    )
    body = streamed if isinstance(streamed, str) else "".join(streamed or [])

    if state.get("error") or not body.strip():
        info = state.get("error_info") or {}
        st.markdown(
            theme.note(
                f"<b>生成失败：</b>{theme.esc(state.get('error') or '模型没有返回正文（可能只输出了思考内容）')}"
                + (f"<br>原因：{theme.esc(info.get('cause', ''))}" if info.get("cause") else "")
                + (f"<br>建议：{theme.esc(info.get('action', ''))}" if info.get("action") else ""),
                "danger",
            ),
            unsafe_allow_html=True,
        )
        artifacts_store.record_op(
            "报告生成",
            "error",
            f"task={task_id} model={cfg.get('model')} err={state.get('error') or 'empty content'}",
        )
        return

    gpu = _gpu_brief()
    saved = report_service.save_generated_report(
        cfg=cfg,
        task_id=task_id,
        case_id=case_id or task_id,
        body=body,
        state=state,
        prompt_stats=stats,
        source_label=ev["label"],
        evidence_path=ev.get("path", ""),
        evidence_payload=ev["payload"],
        gpu=gpu,
    )
    metrics = saved["metrics"]

    st.markdown(
        theme.note(
            f"<b>报告已保存</b><br>Markdown：{theme.esc(saved['md_path'])}<br>"
            f"指标 JSON：{theme.esc(saved['json_path'])}",
            "ok",
        ),
        unsafe_allow_html=True,
    )
    cols = st.columns(5)
    cols[0].metric("模型", metrics.get("model", ""))
    cols[1].metric("耗时", f"{metrics.get('elapsed_s', 0)} s")
    cols[2].metric("生成 tokens", metrics.get("eval_count", 0))
    cols[3].metric("生成速度", f"{metrics.get('tokens_per_second', 0)} tok/s")
    cols[4].metric("首 token", f"{metrics.get('first_token_s') or '—'} s")
    st.caption(
        f"prompt tokens≈{metrics.get('prompt_eval_count', 0)} · "
        f"整段墙钟速度 {metrics.get('wall_tokens_per_second', 0)} tok/s · "
        f"GPU：{gpu.get('name', '未检测到')} "
        f"{(gpu.get('memory_used_mib') or 0) / 1024:.2f}/{(gpu.get('memory_total_mib') or 0) / 1024:.2f} GiB · "
        f"{gpu.get('utilization_pct', '—')}% · {gpu.get('temperature_c', '—')} °C"
        if gpu.get("available")
        else "GPU 信息不可用（未检测到 nvidia-smi）"
    )
    if metrics.get("hit_max_tokens"):
        st.markdown(
            theme.note(
                f"输出达到 max_tokens={cfg.get('max_tokens')} 上限，报告可能在中途被截断。"
                "到「算力配置」把 max_tokens 调到 1800~2400 后重新生成即可得到完整报告。",
                "warn",
            ),
            unsafe_allow_html=True,
        )
    common.download_buttons(saved["md_path"], saved["json_path"], "gen_report")


def _source_short(source: str) -> str:
    text = str(source or "")
    if "上传" in text:
        return "手动上传"
    if "最新" in text:
        return "最新证据"
    if "任务" in text:
        return "Node1 任务"
    return text[:12] or "—"


def _artifacts_block() -> None:
    theme.section("本平台报告产物", "platforms/node2_compute/artifacts/report_<task_id>.md / .json")
    reports = artifacts_store.list_reports(limit=50)
    if not reports:
        st.markdown(
            theme.note("还没有生成过报告。选择一份证据后点击“生成报告”。", "info"),
            unsafe_allow_html=True,
        )
        return
    st.dataframe(
        [
            {
                "任务号": item["task_id"],
                "案件号": item["case_id"],
                "模型": item["model"],
                "耗时(s)": item["elapsed_s"],
                "tokens": item["eval_count"],
                "tok/s": item["tokens_per_second"],
                "生成时间": item["generated_at"],
                "来源": _source_short(item["evidence_source"]),
                "大小(KB)": item["size_kb"],
            }
            for item in reports
        ],
        width="stretch",
        hide_index=True,
    )
    options = [item["md_path"] for item in reports]
    chosen = st.selectbox(
        "预览报告",
        options,
        format_func=lambda path: Path(path).name,
        key="artifact_preview_select",
    )
    st.markdown(artifacts_store.read_text(chosen, limit_chars=8000))
    selected = next((item for item in reports if item["md_path"] == chosen), None)
    if selected:
        common.download_buttons(selected["md_path"], selected["json_path"], "artifact")


def render() -> None:
    cfg, note = common.load_config()
    if note:
        st.markdown(theme.note(theme.esc(note), "warn"), unsafe_allow_html=True)

    share = common.share_state(cfg)
    info = share["info"]
    listing = cached.tasks_snapshot(share["path"]) if info.get("readable") else {"items": []}
    items = listing.get("items") or []

    theme.section("报告生成", "evidence → prompt → Ollama /api/chat 流式生成 → artifacts")

    source_col, action_col = st.columns([1.25, 0.75], gap="large")
    with source_col:
        mode = st.radio("证据来源", MODES, horizontal=True, key="report_mode")
        mode_key = _MODE_KEYS[mode]
        if mode_key != "upload" and not info.get("readable"):
            st.caption("未连接 Node1 数据源：可切到“已上传证据”，或先上传文件。")
        task = _pick_task(mode_key, items) if mode_key != "upload" else None
        upload_path = _pick_upload() if mode_key == "upload" else ""

    ev = evidence_flow.resolve(
        mode=mode_key,
        share_path=share["path"],
        share_readable=bool(info.get("readable")),
        task=task,
        upload_path=upload_path,
    )
    if not ev["ok"]:
        _show_error(ev, mode_key, share)
        with st.expander("手动上传 evidence JSON", expanded=True):
            common.upload_evidence_widget("upload_report_fallback")
        return

    with action_col:
        if ev.get("task"):
            evidence_value = str(ev["task"].get("id") or "—")
            evidence_hint = f"案件 {ev['summary'].get('case_id') or ev['task'].get('case_id') or '—'}"
        else:
            evidence_value = "手动上传" if ev.get("origin") == "upload" else "最新证据"
            evidence_hint = f"案件 {ev['summary'].get('case_id') or '—'}"
        st.markdown(
            theme.kpi_card(
                "本次证据",
                evidence_value,
                evidence_hint,
                theme.ACCENT,
                small=True,
            ),
            unsafe_allow_html=True,
        )
        if ev.get("task"):
            st.caption(
                f"状态 {common.status_label(ev['task'].get('status'))} · "
                f"更新 {ev['task'].get('updated_at')}"
            )

    _summary_block(ev)
    st.divider()
    _report_form(ev, ev.get("task"), cfg)
    st.divider()
    _artifacts_block()
