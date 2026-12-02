# -*- coding: utf-8 -*-
"""算力配置：编辑本机 Ollama 参数、测试连接、预热模型。"""

from __future__ import annotations

import streamlit as st

import artifacts_store
import cached
import common
import config_store
import node1_reader
import ollama_client
import theme


def _diagnosis(info: dict) -> str:
    if not info:
        return ""
    parts = []
    if info.get("summary"):
        parts.append(f"<b>{theme.esc(info['summary'])}</b>")
    if info.get("cause"):
        parts.append(f"原因：{theme.esc(info['cause'])}")
    if info.get("action"):
        parts.append(f"建议：{theme.esc(info['action'])}")
    return "<br>".join(parts)


def _render_connection(result: dict) -> None:
    if not result:
        return
    if result.get("ok"):
        st.markdown(
            theme.pill("连接成功", "ok")
            + f'<span style="font-size:12px;color:#94a3b8"> 延迟 {result.get("latency_ms", "—")} ms · '
            f'模型 {len(result.get("models") or [])} 个</span>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            theme.note(
                f"连接失败：{theme.esc(result.get('error', '未知错误'))}<br>"
                + _diagnosis(result.get("error_info") or {}),
                "danger",
            ),
            unsafe_allow_html=True,
        )


def _render_warmup(result: dict, cfg: dict) -> None:
    if not result:
        return
    if result.get("ok"):
        cols = st.columns(4)
        cols[0].metric("加载耗时", f"{result.get('load_s', 0)} s")
        cols[1].metric("总耗时", f"{result.get('elapsed_s', 0)} s")
        cols[2].metric("生成 tokens", result.get("eval_count", 0))
        cols[3].metric("生成速度", f"{result.get('tokens_per_second', 0)} tok/s")
        st.markdown(
            theme.note(
                f"模型返回：<b>{theme.esc(result.get('content', ''))}</b><br>"
                f"模型 {theme.esc(result.get('model', ''))} 已按 keep_alive={theme.esc(cfg.get('keep_alive'))} 驻留，"
                "后续生成报告不需要再等模型加载。",
                "ok",
            ),
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            theme.note(
                f"预热失败：{theme.esc(result.get('error', '未知错误'))}<br>"
                + _diagnosis(result.get("error_info") or {}),
                "danger",
            ),
            unsafe_allow_html=True,
        )


def render() -> None:
    cfg, note = common.load_config()
    flash = st.session_state.pop("config_flash", None)
    if flash:
        st.success(flash)
    if note:
        st.markdown(theme.note(theme.esc(note), "warn"), unsafe_allow_html=True)

    theme.section("算力配置", "只写本平台 config.json；不读取、不修改 Node1 的 .env")

    tags = cached.ollama_tags(cfg["ollama_base_url"])
    left, right = st.columns([1.05, 0.95], gap="large")

    with left:
        with st.form("compute_config_form"):
            st.markdown("##### 模型服务")
            url = st.text_input(
                "ollama_base_url",
                value=cfg["ollama_base_url"],
                help="本机为 http://127.0.0.1:11434；Node1 调用本机时用内网 http://192.168.20.1:11434（旧 0 网段为 192.168.0.200）。",
            )
            model = st.text_input(
                "model",
                value=cfg["model"],
                help="以 `ollama list` 为准；模型名不一致时先保存再点“测试连接”核对。",
            )
            col_a, col_b = st.columns(2)
            num_ctx = col_a.number_input(
                "num_ctx（上下文窗口）",
                min_value=512,
                max_value=131072,
                value=int(cfg["num_ctx"]),
                step=512,
                help="Qwen3.5 支持 262144；8GB 显存建议 8192。",
            )
            max_tokens = col_b.number_input(
                "max_tokens（生成上限）",
                min_value=16,
                max_value=32768,
                value=int(cfg["max_tokens"]),
                step=64,
            )
            col_c, col_d = st.columns(2)
            temperature = col_c.number_input(
                "temperature",
                min_value=0.0,
                max_value=2.0,
                value=float(cfg["temperature"]),
                step=0.05,
                format="%.2f",
            )
            think = col_d.checkbox(
                "think（思考模式）",
                value=bool(cfg["think"]),
                help="Qwen3.5 默认开启 thinking；num_predict 小时可能只输出思考内容，报告生成建议关闭。",
            )
            col_e, col_f = st.columns(2)
            keep_alive = col_e.text_input(
                "keep_alive",
                value=cfg["keep_alive"],
                help="模型驻留时间：10m / 1h / 24h。",
            )
            timeout = col_f.number_input(
                "request_timeout_s",
                min_value=10,
                max_value=3600,
                value=int(cfg["request_timeout_s"]),
                step=30,
            )
            node1_share = st.text_input(
                "NODE1_SHARE 覆盖（可留空）",
                value=cfg["node1_share"],
                help="留空时依次使用环境变量 NODE1_SHARE、默认 \\\\192.168.0.199\\JingLianShare。",
            )
            submitted = st.form_submit_button(
                "保存配置到 config.json", type="primary", width="stretch"
            )

        if submitted:
            candidate = {
                "ollama_base_url": url,
                "model": model,
                "num_ctx": num_ctx,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "think": think,
                "keep_alive": keep_alive,
                "request_timeout_s": timeout,
                "node1_share": node1_share,
            }
            try:
                saved = config_store.save(candidate)
            except config_store.ConfigError as exc:
                st.error(f"保存失败：{exc}")
            else:
                artifacts_store.record_op(
                    "保存配置",
                    "ok",
                    f"model={saved['model']} base={saved['ollama_base_url']} "
                    f"ctx={saved['num_ctx']} temp={saved['temperature']} think={saved['think']}",
                )
                st.session_state["config_flash"] = (
                    f"配置已保存：{saved['model']}（platforms/node2_compute/config.json）"
                )
                cached.clear_all()
                st.rerun()

    with right:
        theme.section("连接测试", "GET /api/tags")
        if st.button("测试连接", width="stretch", key="btn_test_connection"):
            with st.spinner("正在请求 /api/tags ……"):
                result = ollama_client.list_tags(cfg["ollama_base_url"], timeout=6)
            st.session_state["conn_result"] = result
            artifacts_store.record_op(
                "连接测试",
                "ok" if result.get("ok") else "error",
                f"{cfg['ollama_base_url']} latency={result.get('latency_ms')}ms "
                f"models={len(result.get('models') or [])} err={result.get('error', '')}",
                duration_ms=result.get("latency_ms"),
            )
            cached.clear_all()
        _render_connection(st.session_state.get("conn_result") or {})

        st.divider()
        theme.section("模型预热", "POST /api/chat · 一次短推理")
        if st.button("预热模型", type="primary", width="stretch", key="btn_warmup"):
            with st.spinner("正在加载模型并做一次短推理（首次可能 30~90 秒）……"):
                result = ollama_client.warmup(cfg)
            st.session_state["warmup_result"] = result
            artifacts_store.record_op(
                "模型预热",
                "ok" if result.get("ok") else "error",
                f"load={result.get('load_s')}s elapsed={result.get('elapsed_s')}s "
                f"tokens={result.get('eval_count')} tok/s={result.get('tokens_per_second')} "
                f"err={result.get('error', '')}",
                duration_ms=float(result.get("elapsed_s") or 0) * 1000,
            )
            cached.clear_all()
        _render_warmup(st.session_state.get("warmup_result") or {}, cfg)

        st.divider()
        theme.section("实际模型列表", "ollama list（/api/tags 实时结果）")
        if tags.get("ok") and tags.get("models"):
            st.dataframe(
                [
                    {
                        "模型": item.get("name", ""),
                        "大小(GB)": item.get("size_gb", ""),
                        "量化": item.get("quantization_level", ""),
                        "参数": item.get("parameter_size", ""),
                        "上下文": item.get("context_length", ""),
                        "修改时间": (item.get("modified_at") or "")[:19].replace("T", " "),
                    }
                    for item in tags["models"]
                ],
                width="stretch",
                hide_index=True,
            )
            names = [item.get("name", "") for item in tags["models"]]
            if cfg["model"] not in names:
                st.markdown(
                    theme.note(
                        f"配置的模型 <code>{theme.esc(cfg['model'])}</code> 不在实际列表中，"
                        "请把 model 改成上面表格里的名字后保存。",
                        "warn",
                    ),
                    unsafe_allow_html=True,
                )
        else:
            st.markdown(
                theme.note(
                    "暂时读不到模型列表："
                    + theme.esc(tags.get("error") or "Ollama 未连接"),
                    "danger",
                ),
                unsafe_allow_html=True,
            )
            if (tags.get("error_info") or {}).get("action"):
                st.caption(tags["error_info"]["action"])

        st.divider()
        share = node1_reader.resolve_share(cfg)
        st.caption(
            f"配置文件：{config_store.CONFIG_PATH}\n\n"
            f"生效共享目录：{share['path']}（来源：{share['source']}）"
        )
        st.markdown(
            theme.note(
                "本平台不会把配置写回 Node1 的 .env，也不会改 Node1 的任何文件；"
                "Node1 要调用本机模型时，用它自己的 .env 指向内网 http://192.168.20.1:11434"
                "（旧 0 网段为 http://192.168.0.200:11434）。",
                "ok",
            ),
            unsafe_allow_html=True,
        )
