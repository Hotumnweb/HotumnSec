# -*- coding: utf-8 -*-
"""警链智析 · 算力中心（Node2）平台入口。

职责（与三机架构一致）：
- 观察本机算力：GPU（nvidia-smi）、Ollama（/api/tags、/api/ps）、模型与 tok/s；
- 读取 Node1 共享目录的最新任务 / evidence（只读），或手动上传 evidence 兜底；
- 从 evidence 生成 / 重生成研判报告，产物只写本平台 artifacts/；
- 展示任务时间线、日志、失败与降级解读。

硬性边界：
- 不修改 Node1 主平台（app.py / workbench/pages/ / agents/ / main.py）；
- 不写 Node1 的 reports/、runtime/，不改 Node1 的 .env；
- 不访问 Node3 的 Neo4j 写操作。

启动（端口 8502）：
    cd platforms\\node2_compute
    streamlit run app.py --server.port 8502 --server.address 0.0.0.0
"""

from __future__ import annotations

import socket
import sys
from pathlib import Path

PLATFORM_DIR = Path(__file__).resolve().parent
if str(PLATFORM_DIR) not in sys.path:
    sys.path.insert(0, str(PLATFORM_DIR))

import streamlit as st  # noqa: E402

import cached  # noqa: E402
import common  # noqa: E402
import theme  # noqa: E402
from views import (  # noqa: E402
    config_page,
    logs_page,
    observe_page,
    overview_page,
    report_page,
    task_page,
)

APP_NAME = "警链智析 · 算力中心（Node2）"
APP_SUB = "GPU · Ollama · Node1 任务与证据 · 研判报告生成"

st.set_page_config(
    page_title=APP_NAME,
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)
theme.inject()

PAGES = {
    "算力总览": overview_page.render,
    "算力配置": config_page.render,
    "GPU 与 Ollama": observe_page.render,
    "任务与证据": task_page.render,
    "报告生成": report_page.render,
    "日志与时间线": logs_page.render,
}

# 页面内跳转用独立 key，避免直接改已经实例化的 radio 状态（Streamlit 限制）
_target = st.session_state.pop("nav_target", None)
if _target in PAGES:
    st.session_state["nav_page"] = _target

# 支持 ?page=报告生成 直达（与主平台的页面直达习惯保持一致）
_requested = st.query_params.get("page", "")
if isinstance(_requested, list):
    _requested = _requested[0] if _requested else ""
if _requested in PAGES and "nav_page" not in st.session_state:
    st.session_state["nav_page"] = _requested

cfg, _config_note = common.load_config()
share = common.share_state(cfg)
tags = cached.ollama_tags(cfg["ollama_base_url"])
gpu = cached.gpu_snapshot()

with st.sidebar:
    theme.brand("算力中心", "Node2 · GPU · Ollama")
    page = st.radio("平台导航", list(PAGES), key="nav_page", label_visibility="collapsed")
    st.divider()

    if share["info"].get("readable"):
        st.markdown(theme.pill("Node1 数据源 · 已连接", "ok"), unsafe_allow_html=True)
    else:
        st.markdown(theme.pill("Node1 数据源 · 未连接", "danger"), unsafe_allow_html=True)
    st.markdown(
        theme.pill("Ollama · 在线" if tags.get("ok") else "Ollama · 离线", "ok" if tags.get("ok") else "danger"),
        unsafe_allow_html=True,
    )
    if gpu.get("available"):
        first = gpu["gpus"][0]
        gpu_name = str(first.get("name", ""))
        label = gpu_name[:18] + ("…" if len(gpu_name) > 18 else "")
        st.markdown(theme.pill(f"GPU · {label}", "ok"), unsafe_allow_html=True)
    else:
        st.markdown(theme.pill("GPU · 未检测到", "warn"), unsafe_allow_html=True)

    st.caption(f"端口 8502 · {socket.gethostname()} · {cfg['model']}")
    if st.button("刷新全部状态", width="stretch"):
        cached.clear_all()
        st.rerun()

    st.caption("只读 Node1 · 只写 platforms/node2_compute/artifacts/")

badges = [
    theme.pill(APP_SUB, "info"),
    theme.pill("Node1 只读", "muted"),
    theme.pill("不修改主平台", "muted"),
]
if tags.get("ok"):
    badges.append(theme.pill(f"Ollama {cfg['model']}", "ok"))
if gpu.get("available"):
    badges.append(theme.pill("GPU 就绪", "ok"))
elif not gpu.get("available"):
    badges.append(theme.pill("GPU 不可用", "danger"))

theme.hero(APP_NAME, "算力观察 · 证据读取 · 报告生成 · 日志解读（端口 8502）", badges)

PAGES[page]()
