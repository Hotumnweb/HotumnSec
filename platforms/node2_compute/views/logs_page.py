# -*- coding: utf-8 -*-
"""日志解读：Node1 阶段耗时、node_calls、失败/降级、本平台操作日志。"""

from __future__ import annotations

import streamlit as st

import artifacts_store
import cached
import common
import diagnose
import node1_reader
import theme
import timeline


def _stage_block(task: dict) -> None:
    rows = timeline.stage_rows(task)
    if not rows:
        st.markdown(theme.note("该任务没有记录阶段耗时（steps 为空）。", "info"), unsafe_allow_html=True)
        return
    st.dataframe(rows, width="stretch", hide_index=True)
    bars: list[tuple[str, float]] = []
    for step in task.get("steps") or []:
        try:
            value = float(step.get("duration_s") or 0)
        except (TypeError, ValueError):
            continue
        if value <= 0:
            continue
        label = str(step.get("service") or step.get("node") or "阶段")
        bars.append((label, value))
    if bars:
        st.caption("阶段耗时对比（数据来自 Node1 任务记录 steps[].duration_s）")
        st.markdown(theme.duration_bars(bars), unsafe_allow_html=True)


def _task_block(task: dict) -> None:
    intermediate = task.get("intermediate") or {}
    calls = task.get("node_calls") or []
    failures = timeline.failure_rows(task)

    cols = st.columns(5)
    cols[0].metric("任务总耗时", f"{task.get('duration_s', '—')} s")
    cols[1].metric("node_calls", len(calls))
    cols[2].metric("失败/降级", len(failures))
    cols[3].metric("日志行数", len(task.get("logs") or []))
    cols[4].metric("解析流水", common.fmt_int(intermediate.get("parsed_count")))

    theme.section("阶段耗时", "Node1 记录的每个阶段（steps）")
    _stage_block(task)

    theme.section("调用记录", "target / service / status / duration")
    call_rows = timeline.call_rows(task)
    if call_rows:
        st.dataframe(call_rows, width="stretch", hide_index=True)
    else:
        st.caption("没有 node_calls 记录。")

    theme.section("失败 / 降级解读", "只看状态，不猜测原因")
    if failures:
        st.dataframe(failures, width="stretch", hide_index=True)
        if task.get("error"):
            st.markdown(
                theme.note(
                    f"<b>任务错误原文：</b>{theme.esc(task.get('error'))}<br>"
                    f"建议：确认 Node1 的流水文件路径、Node3 图数据库是否在线；"
                    "Node2 这边可用「任务与证据」页的上传入口继续出报告。",
                    "danger",
                ),
                unsafe_allow_html=True,
            )
        if str(task.get("llm_status") or "").lower() == "fallback":
            st.markdown(
                theme.note(
                    "Node1 记录大模型调用失败，已用规则模板兜底（llm_status=fallback）。"
                    "可以在这里重生成报告，验证 Node2 侧模型是否恢复正常。",
                    "warn",
                ),
                unsafe_allow_html=True,
            )
    else:
        st.markdown(theme.note("没有失败或降级记录。", "ok"), unsafe_allow_html=True)

    theme.section("任务时间线", "创建 → 阶段 → 完成 → Node2 报告")
    task_reports = [
        item for item in artifacts_store.list_reports(limit=200) if item["task_id"] == task.get("id")
    ]
    st.markdown(theme.timeline(timeline.task_events(task, task_reports)), unsafe_allow_html=True)

    theme.section("原始日志", "最后 N 行；日志里不展示账号口令")
    logs = [str(line) for line in task.get("logs") or []]
    if logs:
        line_count = st.select_slider(
            "显示行数", options=[20, 50, 100, 200], value=100, key=f"logs_page_lines_{task.get('id')}"
        )
        st.code("\n".join(logs[-line_count:]), language="text")
    else:
        st.caption("该任务没有 logs 记录。")


def _ops_block() -> None:
    theme.section("Node2 操作日志", "本平台连接 / 预热 / 报告生成 / 上传（artifacts/ops_log.jsonl）")
    ops = artifacts_store.recent_ops(limit=120)
    if not ops:
        st.markdown(theme.note("还没有本平台操作记录。", "info"), unsafe_allow_html=True)
        return
    st.dataframe(
        [
            {
                "时间": item.get("ts", ""),
                "动作": item.get("action", ""),
                "状态": item.get("status", ""),
                "耗时(ms)": item.get("duration_ms", ""),
                "详情": common.short(item.get("detail", ""), 120),
            }
            for item in ops
        ],
        width="stretch",
        hide_index=True,
    )
    with st.expander("原始 JSONL（已脱敏）", expanded=False):
        st.code(
            "\n".join(
                f"{item.get('ts')} {item.get('action')} {item.get('status')} {item.get('detail')}"
                for item in ops
            ),
            language="text",
        )
    st.caption("密码 / token 等敏感字段在写入日志前已被替换为 ***。")


def render() -> None:
    cfg, note = common.load_config()
    if note:
        st.markdown(theme.note(theme.esc(note), "warn"), unsafe_allow_html=True)

    share = common.share_state(cfg)
    info = share["info"]
    theme.section("日志解读", "Node1 任务日志 · 阶段耗时 · 调用记录 · Node2 操作日志")

    if not info.get("readable"):
        st.markdown(
            theme.note(
                f"未连接 Node1 数据源：{theme.esc(info.get('error', ''))}<br>"
                f"建议：{theme.esc((info.get('error_info') or {}).get('action', ''))}"
                f"<br>共享不可用时仍可在「任务与证据」页上传 evidence 生成报告。",
                "danger",
            ),
            unsafe_allow_html=True,
        )
    else:
        listing = cached.tasks_snapshot(share["path"])
        items = listing.get("items") or []
        if not items:
            st.markdown(
                theme.note(
                    "共享目录里没有可读任务：Node1 还没有下发任务，或任务目录被清理。",
                    "warn",
                ),
                unsafe_allow_html=True,
            )
        else:
            st.caption(
                f"共享目录：{share['path']}（{share['source']}）· "
                f"任务 {len(items)} 个 · 证据 {info.get('evidence_count', 0)} 份"
            )
            task = common.select_task(items, key="logs_task_select")
            if task:
                st.session_state["selected_task_id"] = task.get("id")
                st.divider()
                _task_block(task)

    st.divider()
    _ops_block()

    info_block = diagnose.explain_share(share["path"], exists=info.get("exists"))
    if not info.get("readable"):
        with st.expander("共享目录排查提示", expanded=False):
            st.code(node1_reader.share_enable_hint(share["path"]), language="powershell")
            st.caption(f"诊断：{info_block.get('summary')} · {info_block.get('cause')}")
