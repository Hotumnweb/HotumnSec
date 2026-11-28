# -*- coding: utf-8 -*-
"""任务与证据：读取 Node1 最新任务、证据数量、调用记录、日志与时间线。"""

from __future__ import annotations

import streamlit as st

import artifacts_store
import cached
import common
import evidence_flow
import node1_reader
import theme
import timeline


def _upload_fallback(share: dict, info: dict, key_prefix: str) -> None:
    """未连接 Node1 数据源时的兜底入口：上传 evidence 后照样能生成报告。"""
    st.markdown(
        theme.note(
            f"<b>未连接 Node1 数据源</b><br>{theme.esc(info.get('error', '原因未知'))}"
            + (
                f"<br>原因：{theme.esc(info['error_info'].get('cause', ''))}"
                if (info.get("error_info") or {}).get("cause")
                else ""
            )
            + (
                f"<br>建议：{theme.esc(info['error_info'].get('action', ''))}"
                if (info.get("error_info") or {}).get("action")
                else ""
            ),
            "danger",
        ),
        unsafe_allow_html=True,
    )
    with st.expander("共享目录排查命令（只复制到 Node1 执行，本平台不会执行）", expanded=False):
        st.code(node1_reader.share_enable_hint(share["path"]), language="powershell")

    theme.section("手动上传 evidence JSON", "共享不可用时的兜底：上传后同样能生成报告")
    uploads = artifacts_store.list_uploads()
    if uploads:
        options = [item["path"] for item in uploads]
        current = st.session_state.get("evidence_upload_path")
        index = options.index(current) if current in options else 0
        chosen = st.selectbox(
            "选择已上传的证据",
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
            key=f"upload_select_{key_prefix}",
        )
        if chosen:
            st.session_state["evidence_upload_path"] = chosen
    common.upload_evidence_widget(f"upload_task_{key_prefix}")
    selected = st.session_state.get("evidence_upload_path")
    if selected:
        st.caption(f"当前证据：{selected}")
        if st.button("用这份证据生成报告", type="primary", width="stretch"):
            common.goto("报告生成")


def _render_evidence(share_path: str, task: dict) -> None:
    raw = cached.evidence_for_task_file(share_path, task["_file"])
    summary, error = evidence_flow.summarize_raw(raw)
    if not summary:
        st.markdown(
            theme.note(
                f"没有读到该任务的 evidence：{theme.esc(error)}<br>"
                "可以在下方上传 evidence JSON，或在报告页使用“最新证据”。",
                "warn",
            ),
            unsafe_allow_html=True,
        )
        return

    counts = summary["counts"]
    accounts = summary["accounts"]
    amounts = summary["amounts"]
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
        theme.kpi_card(
            "去重可疑账户",
            accounts["suspects"],
            f"强证据 {accounts['strong']} · 辅助 {accounts['weak']}",
            theme.RED,
        ),
        unsafe_allow_html=True,
    )
    cols[4].markdown(
        theme.kpi_card(
            "涉案金额规模",
            f"{amounts['gather_inflow']:,.0f}",
            f"归集汇入 USD；环链最大 {amounts['cycle_max']:,.0f}",
            theme.GREEN,
        ),
        unsafe_allow_html=True,
    )

    note_parts = [f"证据文件：{theme.esc(raw.get('path', ''))}"]
    if raw.get("note"):
        note_parts.append(theme.esc(raw["note"]))
    if summary.get("labels_dropped"):
        note_parts.append(
            f"已剔除标签类字段 {summary['labels_dropped']} 个（is_laundering / is_synthetic_mule 等不会被读取）"
        )
    st.caption("；".join(note_parts))

    if summary["gather"]:
        with st.expander(f"多层归集明细（前 {len(summary['gather'])} 条）", expanded=False):
            st.dataframe(
                [
                    {
                        "账户": item.get("account", ""),
                        "上游账户数": item.get("upstream_count", ""),
                        "汇入(USD)": item.get("inflow", ""),
                        "金额离散系数": item.get("amount_cv", ""),
                        "窗口开始": item.get("window_start", ""),
                    }
                    for item in summary["gather"]
                ],
                width="stretch",
                hide_index=True,
            )
    if summary["cycles"]:
        with st.expander(f"环形转账链（前 {len(summary['cycles'])} 条）", expanded=False):
            st.dataframe(
                [
                    {
                        "资金链": " -> ".join([str(account) for account in item.get("accounts") or []]),
                        "跳数": item.get("length", ""),
                        "金额(USD)": item.get("amount", ""),
                        "跨度(小时)": item.get("span_hours", ""),
                    }
                    for item in summary["cycles"]
                ],
                width="stretch",
                hide_index=True,
            )
    if summary["fast_io"]:
        with st.expander(f"快进快出明细（前 {len(summary['fast_io'])} 条）", expanded=False):
            st.dataframe(
                [
                    {
                        "账户": item.get("account", ""),
                        "命中次数": item.get("hit_count", ""),
                        "转出(USD)": item.get("outflow", ""),
                    }
                    for item in summary["fast_io"]
                ],
                width="stretch",
                hide_index=True,
            )


def _render_task(task: dict, share_path: str) -> None:
    intermediate = task.get("intermediate") or {}
    st.markdown(
        f"#### 任务 `{theme.esc(task.get('id'))}` "
        + theme.pill(common.status_label(task.get("status")), common.status_tone(task.get("status"))),
        unsafe_allow_html=True,
    )
    st.markdown(
        theme.note(
            f"<b>指令：</b>{theme.esc(task.get('instruction') or '—')}<br>"
            f"<b>数据源：</b>{theme.esc(task.get('flow_file') or '—')} · "
            f"<b>创建：</b>{theme.esc(task.get('created_at') or '—')} · "
            f"<b>更新：</b>{theme.esc(task.get('updated_at') or '—')}",
        ),
        unsafe_allow_html=True,
    )

    cols = st.columns(6)
    cols[0].metric("解析流水", common.fmt_int(intermediate.get("parsed_count")))
    cols[1].metric("图账户", common.fmt_int(intermediate.get("accounts")))
    cols[2].metric("转账边", common.fmt_int(intermediate.get("transfers")))
    cols[3].metric("可疑账户", common.fmt_int(task.get("suspicious")))
    cols[4].metric("耗时", f"{task.get('duration_s', '—')} s")
    llm_label = {
        "ok": "正常",
        "fallback": "降级兜底",
        "disabled": "未启用",
    }.get(str(task.get("llm_status") or ""), task.get("llm_status") or "—")
    cols[5].metric("AI 报告", llm_label)

    theme.section("证据数量", "reports/<case_id>_evidence.json")
    _render_evidence(share_path, task)

    theme.section("调用记录", "node_calls：Node1 调度 / Node2 推理 / Node3 工具")
    calls = timeline.call_rows(task)
    if calls:
        total = 0.0
        for call in task.get("node_calls") or []:
            try:
                total += float(call.get("duration_s") or 0)
            except (TypeError, ValueError):
                continue
        st.dataframe(calls, width="stretch", hide_index=True)
        st.caption(f"共 {len(calls)} 次调用，累计调用耗时 {total:.2f} s（不含调度开销）。")
    else:
        st.markdown(theme.note("该任务没有记录 node_calls。"), unsafe_allow_html=True)

    theme.section("任务时间线", "创建 → 阶段 → 完成 → Node2 报告")
    task_reports = [item for item in artifacts_store.list_reports(limit=200) if item["task_id"] == task.get("id")]
    st.markdown(
        theme.timeline(timeline.task_events(task, task_reports)),
        unsafe_allow_html=True,
    )

    logs = [str(line) for line in task.get("logs") or []]
    if logs:
        theme.section("调度日志", f"共 {len(logs)} 行，显示最后 N 行（不含账号口令）")
        line_count = st.select_slider(
            "显示行数",
            options=[20, 50, 100, 200],
            value=50,
            key=f"log_lines_{task.get('id')}",
        )
        st.code("\n".join(logs[-line_count:]), language="text")
    else:
        st.caption("该任务没有 logs 记录。")

    action_cols = st.columns(3)
    if action_cols[0].button("生成 / 重生成报告", type="primary", width="stretch"):
        st.session_state["selected_task_id"] = task.get("id")
        common.goto("报告生成")
    if action_cols[1].button("日志与时间线详情", width="stretch"):
        st.session_state["selected_task_id"] = task.get("id")
        common.goto("日志与时间线")
    if action_cols[2].button("刷新共享目录", width="stretch"):
        cached.clear_all()
        st.rerun()


def render() -> None:
    cfg, note = common.load_config()
    if note:
        st.markdown(theme.note(theme.esc(note), "warn"), unsafe_allow_html=True)

    share = common.share_state(cfg)
    info = share["info"]

    theme.section("任务与证据", "只读 Node1 共享目录：runtime/tasks、reports/*_evidence.json")

    cols = st.columns(4)
    if info.get("readable"):
        share_text, share_tone = "已连接", theme.GREEN
    else:
        share_text, share_tone = "未连接", theme.RED
    cols[0].markdown(
        theme.kpi_card("Node1 数据源", share_text, share["path"], share_tone, small=True),
        unsafe_allow_html=True,
    )
    cols[1].markdown(
        theme.kpi_card("任务文件", info.get("task_count", 0), "runtime/tasks/*.json", theme.ACCENT),
        unsafe_allow_html=True,
    )
    cols[2].markdown(
        theme.kpi_card("证据文件", info.get("evidence_count", 0), "reports/*_evidence.json", theme.PURPLE),
        unsafe_allow_html=True,
    )
    cols[3].markdown(
        theme.kpi_card(
            "探测时间",
            info.get("checked_at", "—"),
            f"来源：{share['source']}",
            theme.MUTED,
            small=True,
        ),
        unsafe_allow_html=True,
    )

    if not info.get("readable"):
        _upload_fallback(share, info, "share_down")
        return

    listing = cached.tasks_snapshot(share["path"])
    if listing.get("error"):
        st.markdown(theme.note(theme.esc(listing["error"]), "danger"), unsafe_allow_html=True)
    items = listing.get("items") or []
    if not items:
        st.markdown(
            theme.note(
                f"共享目录可读，但任务目录为空：{theme.esc(listing.get('dir') or info.get('tasks_dir'))}。"
                "Node1 还没有下发任务，或任务记录被清理过。<br>"
                "也可以直接上传 evidence JSON 生成报告。",
                "warn",
            ),
            unsafe_allow_html=True,
        )
        common.upload_evidence_widget("upload_task_empty")
        selected = st.session_state.get("evidence_upload_path")
        if selected and st.button("用这份证据生成报告", type="primary", width="stretch"):
            common.goto("报告生成")
        return

    st.caption(
        f"共 {len(items)} 个任务（按 updated_at 倒序）"
        + (f"，忽略无法解析的文件 {listing.get('invalid', 0)} 个" if listing.get("invalid") else "")
    )
    task = common.select_task(items, key="task_page_select")
    if not task:
        return
    st.session_state["selected_task_id"] = task.get("id")
    st.divider()
    _render_task(task, share["path"])

    with st.expander("手动上传 evidence JSON（可与共享目录并存）", expanded=False):
        common.upload_evidence_widget("upload_task_extra")
        selected = st.session_state.get("evidence_upload_path")
        if selected:
            st.caption(f"当前上传：{selected}")
            if st.button("用上传的证据生成报告", width="stretch", key="btn_upload_report"):
                common.goto("报告生成")
