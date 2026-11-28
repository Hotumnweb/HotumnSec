# -*- coding: utf-8 -*-
"""GPU / Ollama 观察：nvidia-smi 真实数据、模型列表、已加载模型与延迟。"""

from __future__ import annotations

import streamlit as st

import cached
import common
import diagnose
import gpu_probe
import theme


def _render_gpu(gpu: dict) -> None:
    theme.section("GPU 检测", "nvidia-smi 实时查询")
    if not gpu.get("available"):
        st.markdown(
            theme.note(
                "<b>未检测到可用的 nvidia-smi 输出</b><br>"
                + theme.esc(gpu.get("error", "原因未知")),
                "danger",
            ),
            unsafe_allow_html=True,
        )
        info = diagnose.explain_gpu(gpu)
        if info.get("action"):
            st.markdown(theme.note(f"建议：{theme.esc(info['action'])}", "warn"), unsafe_allow_html=True)
        st.caption(f"命令：{gpu_probe.command_text()} · 检测时间：{gpu.get('checked_at', '—')}")
        return

    for item in gpu["gpus"]:
        used_gib = (item.get("memory_used_mib") or 0) / 1024
        total_gib = (item.get("memory_total_mib") or 0) / 1024
        free_gib = max(total_gib - used_gib, 0)
        cols = st.columns([2.6, 1.1, 0.9, 0.9, 1.0])
        cols[0].markdown(
            f"**{theme.esc(item.get('name'))}**<br>"
            f'<span style="font-size:11px;color:#7c8ba1">GPU {item.get("index")} · '
            f"{theme.esc(gpu.get('checked_at', ''))}</span>",
            unsafe_allow_html=True,
        )
        cols[1].metric(
            "显存已用",
            f"{used_gib:.2f} GiB",
            help=f"总量 {total_gib:.2f} GiB",
        )
        cols[2].metric("利用率", f"{item.get('utilization_pct', '—')} %")
        cols[3].metric("温度", f"{item.get('temperature_c', '—')} °C")
        cols[4].metric("显存占用", f"{item.get('memory_used_pct', '—')} %")
        if item.get("memory_used_pct") is not None:
            st.progress(
                min(1.0, float(item["memory_used_pct"]) / 100),
                text=(
                    f"已用 {used_gib:.2f} / {total_gib:.2f} GiB"
                    f"（{item.get('memory_used_pct')}%）· 空闲 {free_gib:.2f} GiB"
                ),
            )

    with st.expander("nvidia-smi 原始输出", expanded=False):
        st.code(gpu.get("raw", ""), language="text")
        st.caption(f"命令：{gpu_probe.command_text()}")


def _render_ollama(cfg: dict, tags: dict, ps: dict, gpu: dict) -> None:
    theme.section("Ollama 状态", "GET /api/tags · GET /api/ps · 连接延迟")

    cols = st.columns(4)
    cols[0].markdown(
        theme.kpi_card(
            "服务状态",
            "在线" if tags.get("ok") else "离线",
            cfg["ollama_base_url"],
            theme.GREEN if tags.get("ok") else theme.RED,
        ),
        unsafe_allow_html=True,
    )
    cols[1].markdown(
        theme.kpi_card(
            "/api/tags 延迟",
            f"{tags.get('latency_ms', '—')} ms",
            f"模型 {len(tags.get('models') or [])} 个",
            theme.ACCENT,
        ),
        unsafe_allow_html=True,
    )
    cols[2].markdown(
        theme.kpi_card(
            "/api/ps 延迟",
            f"{ps.get('latency_ms', '—')} ms" if ps.get("ok") else "—",
            f"已加载 {len(ps.get('models') or [])} 个",
            theme.PURPLE,
        ),
        unsafe_allow_html=True,
    )
    vram = sum(float(item.get("vram_gb") or 0) for item in ps.get("models") or [])
    cols[3].markdown(
        theme.kpi_card(
            "Ollama 显存",
            f"{vram:.2f} GiB" if ps.get("ok") else "—",
            "来自 /api/ps 的 size_vram",
            theme.GOLD,
        ),
        unsafe_allow_html=True,
    )

    if not tags.get("ok"):
        st.markdown(
            theme.note(
                f"读取 /api/tags 失败：{theme.esc(tags.get('error', '未知错误'))}<br>"
                + "；".join(
                    part
                    for part in [
                        theme.esc((tags.get("error_info") or {}).get("cause", "")),
                        "建议：" + theme.esc((tags.get("error_info") or {}).get("action", "")),
                    ]
                    if part
                ),
                "danger",
            ),
            unsafe_allow_html=True,
        )
    else:
        st.markdown("##### 模型列表（/api/tags）")
        st.dataframe(
            [
                {
                    "模型": item.get("name", ""),
                    "大小(GB)": item.get("size_gb", ""),
                    "量化": item.get("quantization_level", ""),
                    "参数": item.get("parameter_size", ""),
                    "上下文": item.get("context_length", ""),
                    "能力": ", ".join(item.get("capabilities") or []) or "—",
                    "修改时间": (item.get("modified_at") or "")[:19].replace("T", " "),
                }
                for item in tags.get("models") or []
            ],
            width="stretch",
            hide_index=True,
        )

    if ps.get("ok"):
        st.markdown("##### 已加载模型（/api/ps）")
        if ps.get("models"):
            st.dataframe(
                [
                    {
                        "模型": item.get("name", ""),
                        "大小(GB)": item.get("size_gb", ""),
                        "显存(GB)": item.get("vram_gb", ""),
                        "上下文": item.get("context_length", ""),
                        "过期时间": (item.get("expires_at") or "")[:19].replace("T", " "),
                    }
                    for item in ps["models"]
                ],
                width="stretch",
                hide_index=True,
            )
            if gpu.get("available") and gpu.get("gpus"):
                used = (gpu["gpus"][0].get("memory_used_mib") or 0) / 1024
                st.caption(
                    f"交叉核对：Ollama 已加载模型占用约 {vram:.2f} GiB，"
                    f"GPU 显存总已用约 {used:.2f} GiB（差额为其他进程或驱动缓存）。"
                )
        else:
            st.markdown(
                theme.note("当前没有已加载的模型（/api/ps 为空）。到「算力配置」点“预热模型”即可加载。"),
                unsafe_allow_html=True,
            )
    else:
        st.markdown(
            theme.note(
                f"读取 /api/ps 失败：{theme.esc(ps.get('error', '未知错误'))}",
                "warn",
            ),
            unsafe_allow_html=True,
        )


def render() -> None:
    cfg, note = common.load_config()
    if note:
        st.markdown(theme.note(theme.esc(note), "warn"), unsafe_allow_html=True)

    action_cols = st.columns([1, 4])
    if action_cols[0].button("刷新状态", width="stretch"):
        cached.clear_all()
        st.rerun()
    action_cols[1].caption("缓存 15 秒；nvidia-smi 与 Ollama 均为实时调用，不是模拟数据。")

    gpu = cached.gpu_snapshot()
    tags = cached.ollama_tags(cfg["ollama_base_url"])
    ps = cached.ollama_ps(cfg["ollama_base_url"])

    _render_gpu(gpu)
    st.divider()
    _render_ollama(cfg, tags, ps, gpu)

    st.markdown(
        theme.note(
            "口径：GPU 数据来自本机 nvidia-smi；Ollama 数据来自本机 11434 的 /api/tags 与 /api/ps。"
            "两者都取实时值，检测不到时显示“不可用”，不做任何模拟。",
            "ok",
        ),
        unsafe_allow_html=True,
    )
