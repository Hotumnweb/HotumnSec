# -*- coding: utf-8 -*-
"""算力总览：顶部状态、本机算力、最新任务、最近报告与操作日志。"""

from __future__ import annotations

import streamlit as st

import artifacts_store
import cached
import common
import evidence_flow
import node1_reader
import theme


def _goto(page_name: str) -> None:
    common.goto(page_name)


def render() -> None:
    cfg, config_note = common.load_config()
    share = common.share_state(cfg)
    info = share["info"]
    tags = cached.ollama_tags(cfg["ollama_base_url"])
    gpu = cached.gpu_snapshot()
    listing = (
        cached.tasks_snapshot(share["path"])
        if info.get("readable")
        else {"items": [], "error": "", "invalid": 0, "dir": ""}
    )
    latest = node1_reader.pick_latest(listing["items"])
    summary: dict = {}
    evidence_error = ""
    if latest:
        raw = cached.evidence_for_task_file(share["path"], latest["_file"])
        summary, evidence_error = evidence_flow.summarize_raw(raw)

    if config_note:
        st.markdown(theme.note(theme.esc(config_note), "warn"), unsafe_allow_html=True)

    # ---- 顶部状态 -----------------------------------------------------
    theme.section("顶部状态", "Node1 共享目录 · Ollama · 模型 · GPU · 最新任务")

    model_names = [item.get("name", "") for item in tags.get("models") or []]
    base = cfg["model"].split(":")[0]
    model_available = any(
        name == cfg["model"] or name.startswith(base + ":") for name in model_names
    )

    if info.get("readable"):
        share_value, share_tone = "已连接", theme.GREEN
    else:
        share_value, share_tone = "未连接", theme.RED

    if not info.get("readable"):
        st.markdown(
            theme.note(
                "<b>未连接 Node1 数据源</b>："
                + theme.esc((info.get("error_info") or {}).get("cause") or info.get("error", ""))
                + "<br>平台不会使用本地镜像冒充实时数据；可先到「任务与证据」页手动上传 evidence JSON，"
                "或在 Node1 开启共享后点侧边栏“刷新全部状态”。",
                "danger",
            ),
            unsafe_allow_html=True,
        )

    ollama_value = "在线" if tags.get("ok") else "离线"
    ollama_tone = theme.GREEN if tags.get("ok") else theme.RED
    gpu_value = gpu["gpus"][0]["name"] if gpu.get("available") else "未检测到"
    gpu_tone = theme.GREEN if gpu.get("available") else theme.RED
    task_value = (latest or {}).get("id") or "—"
    task_tone = common.status_tone((latest or {}).get("status")) if latest else theme.MUTED

    cols = st.columns(5)
    cards = [
        ("Node1 共享目录", share_value, share["path"], share_tone, True),
        (
            "本机 Ollama",
            ollama_value,
            f"{cfg['ollama_base_url']} · {tags.get('latency_ms', '—')} ms",
            ollama_tone,
            False,
        ),
        (
            "当前模型",
            cfg["model"],
            "模型已就绪" if model_available else ("不在 ollama list 中" if tags.get("ok") else "无法确认"),
            theme.ACCENT if model_available else theme.GOLD,
            True,
        ),
        ("GPU", gpu_value, gpu.get("checked_at", ""), gpu_tone, True),
        (
            "最新任务",
            task_value,
            f"{common.status_label((latest or {}).get('status'))} · {(latest or {}).get('updated_at', '—')}",
            task_tone,
            True,
        ),
    ]
    for col, (label, value, hint, accent, small) in zip(cols, cards):
        col.markdown(theme.kpi_card(label, value, hint, accent, small=small), unsafe_allow_html=True)

    # ---- 本机算力 KPI --------------------------------------------------
    theme.section("本机算力", "GPU 实时占用与模型服务延迟")
    kpi_cols = st.columns(5)
    if gpu.get("available"):
        first = gpu["gpus"][0]
        kpi_cols[0].markdown(
            theme.kpi_card(
                "GPU 利用率",
                f"{first.get('utilization_pct') if first.get('utilization_pct') is not None else '—'} %",
                first.get("name", "")[:28],
                theme.ACCENT,
            ),
            unsafe_allow_html=True,
        )
        kpi_cols[1].markdown(
            theme.kpi_card(
                "显存占用",
                f"{common.fmt_mib(first.get('memory_used_mib'))} / {common.fmt_mib(first.get('memory_total_mib'))}",
                f"已用 {first.get('memory_used_pct', '—')}% · {first.get('temperature_c', '—')} °C",
                theme.PURPLE,
            ),
            unsafe_allow_html=True,
        )
    else:
        kpi_cols[0].markdown(
            theme.kpi_card("GPU 利用率", "—", "未检测到 nvidia-smi", theme.RED), unsafe_allow_html=True
        )
        kpi_cols[1].markdown(
            theme.kpi_card("显存占用", "—", gpu.get("error", "")[:40], theme.RED), unsafe_allow_html=True
        )
    kpi_cols[2].markdown(
        theme.kpi_card(
            "Ollama 延迟",
            f"{tags.get('latency_ms', '—')} ms" if tags.get("ok") else "—",
            "/api/tags 往返",
            theme.GREEN if tags.get("ok") else theme.RED,
        ),
        unsafe_allow_html=True,
    )
    intermediate = (latest or {}).get("intermediate") or {}
    kpi_cols[3].markdown(
        theme.kpi_card(
            "最近任务耗时",
            f"{(latest or {}).get('duration_s') if (latest or {}).get('duration_s') is not None else '—'} s",
            f"解析 {common.fmt_int(intermediate.get('parsed_count'))} 条",
            theme.GOLD,
        ),
        unsafe_allow_html=True,
    )
    counts = summary.get("counts") or {}
    kpi_cols[4].markdown(
        theme.kpi_card(
            "证据命中",
            f"{counts.get('gather', 0)} / {counts.get('cycles', 0)} / {counts.get('fast_io', 0)}",
            "归集 / 环链 / 快进快出",
            theme.ACCENT,
        ),
        unsafe_allow_html=True,
    )

    # ---- 最新任务 ------------------------------------------------------
    theme.section("最新任务", "按 updated_at 选取 Node1 最新任务")
    if not latest:
        reasons = []
        if not info.get("readable"):
            reasons.append(info.get("error") or "未连接 Node1 数据源")
        elif not listing["items"]:
            reasons.append(f"任务目录为空：{listing.get('dir') or info.get('tasks_dir')}")
        st.markdown(
            theme.note(
                "没有读到 Node1 任务：" + "；".join(reasons) + "。<br>"
                "可到「任务与证据」页手动上传 evidence JSON，同样能生成报告。",
                "warn",
            ),
            unsafe_allow_html=True,
        )
    else:
        cols = st.columns([2.2, 1, 1, 1, 1])
        cols[0].markdown(
            f"**{latest.get('id')}** " + theme.pill(common.status_label(latest.get("status")), common.status_tone(latest.get("status"))),
            unsafe_allow_html=True,
        )
        cols[1].metric("解析流水", common.fmt_int(intermediate.get("parsed_count")))
        cols[2].metric("图账户", common.fmt_int(intermediate.get("accounts")))
        cols[3].metric("转账边", common.fmt_int(intermediate.get("transfers")))
        cols[4].metric("可疑账户", common.fmt_int(latest.get("suspicious")))
        st.caption(
            f"指令：{latest.get('instruction') or '—'} · 数据源：{latest.get('flow_file') or '—'} · "
            f"更新：{latest.get('updated_at') or '—'}"
        )
        if evidence_error:
            st.markdown(theme.note(f"该任务的 evidence 暂不可用：{theme.esc(evidence_error)}", "warn"), unsafe_allow_html=True)
        if st.button("查看任务详情与时间线", width="stretch"):
            st.session_state["selected_task_id"] = latest.get("id")
            _goto("任务与证据")

    # ---- 最近报告 / 最近操作 -------------------------------------------
    left, right = st.columns([1.15, 0.85])
    with left:
        theme.section("最近生成的报告", "本平台 artifacts（不影响 Node1 reports/）")
        reports = artifacts_store.list_reports(limit=5)
        if reports:
            st.dataframe(
                [
                    {
                        "任务号": item["task_id"],
                        "模型": item["model"],
                        "耗时(s)": item["elapsed_s"],
                        "tok/s": item["tokens_per_second"],
                        "生成时间": item["generated_at"],
                        "大小(KB)": item["size_kb"],
                    }
                    for item in reports
                ],
                width="stretch",
                hide_index=True,
            )
        else:
            st.markdown(theme.note("还没有报告。到「报告生成」页选一份证据即可生成。"), unsafe_allow_html=True)

    with right:
        theme.section("本平台最近操作", "连接 / 预热 / 报告 / 上传")
        ops = artifacts_store.recent_ops(limit=6)
        if ops:
            for op in ops:
                tone = "ok" if op.get("status") == "ok" else "danger"
                st.markdown(
                    f'{theme.pill(op.get("status", ""), tone)} <span style="font-size:12px;color:#cbd5e1">'
                    f'{theme.esc(op.get("ts", ""))} · {theme.esc(op.get("action", ""))}</span>'
                    f'<div style="font-size:11px;color:#7c8ba1;margin:2px 0 8px 2px">'
                    f'{theme.esc(common.short(op.get("detail", ""), 110))}</div>',
                    unsafe_allow_html=True,
                )
        else:
            st.markdown(theme.note("暂无本平台操作记录。"), unsafe_allow_html=True)

    st.markdown(
        theme.note(
            "边界说明：本平台只读 Node1 共享目录，只写 "
            "<code>platforms/node2_compute/artifacts/</code>；不修改 Node1 主平台、"
            "不写 Node1 的 reports/runtime、不访问 Node3 的 Neo4j 写操作。",
            "ok",
        ),
        unsafe_allow_html=True,
    )
