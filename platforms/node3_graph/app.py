# -*- coding: utf-8 -*-
"""警链智析 · 图分析平台（Node3）入口。

职责：
- 顶部显示 Neo4j 连接状态（地址 / 在线 / 节点总数 / 关系总数 / 最近查询耗时）；
- 六个预设按钮，操作员不需要记 Cypher：
  ① 图谱规模  ② 多层归集 Top N  ③ 环形转账链  ④ 快进快出
  ⑤ 指定账户资金往来  ⑥ 导出当前证据
- 高级查询放在折叠区，只允许只读 Cypher，检测到写关键字直接拒绝；
- 可选读取 Node1 共享目录（任务号 / 证据数量）做对照，共享不可用不影响图查询。

硬性边界：
- 只读 Neo4j：应用层关键字拦截 + 数据库层 READ 事务，双重保证；
- 不读取 is_laundering / is_synthetic_mule 等标签；
- 导出只写 platforms/node3_graph/exports/；
- 不修改 Node1 主平台、Node2 算力平台。

启动：
    cd platforms\\node3_graph
    streamlit run app.py --server.port 8503 --server.address 0.0.0.0
"""

from __future__ import annotations

import socket
import sys
import time
from pathlib import Path

PLATFORM_DIR = Path(__file__).resolve().parent
if str(PLATFORM_DIR) not in sys.path:
    sys.path.insert(0, str(PLATFORM_DIR))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

import config as platform_config  # noqa: E402
import export_service  # noqa: E402
import graph_service  # noqa: E402
import cypher_panel  # noqa: E402
import node1_share  # noqa: E402
import panels  # noqa: E402
import theme  # noqa: E402
from dataframes import (  # noqa: E402
    csv_bytes,
    display_frame,
    empty_frame,
    fmt_int,
    fmt_ms,
)
from neo4j_client import GraphClient, QueryError, describe_exception  # noqa: E402

APP_NAME = "警链智析 · 图分析平台（Node3）"
APP_SUB = "Neo4j 资金图谱 · 六个预设按钮 · 只读 · 证据导出"

PRESETS = [
    ("summary", "① 图谱规模", "节点总数与关系总数（含账户/转账细分）"),
    ("fan_in", "② 多层归集 Top N", "24h 内多上游汇入、金额接近"),
    ("rings", "③ 环形转账链", "时间递增、金额逐跳衰减的闭环"),
    ("fast_io", "④ 快进快出", "48h 内转出 ≥95% 的过渡账户"),
    ("account", "⑤ 账户资金往来", "选可疑账户，看逐笔入账 / 出账"),
    ("export", "⑥ 导出当前证据", "写 exports/ 下的 CSV / JSON"),
]

PANEL_TITLES = {
    "summary": ("图谱规模", "节点总数 / 关系总数（含账户/转账细分）"),
    "fan_in": ("多层归集 Top N", "24 小时内 ≥4 个上游汇入、金额离散系数 ≤0.15"),
    "rings": ("环形转账链", "3~6 跳闭环，时间递增、金额逐笔衰减"),
    "fast_io": ("快进快出", "48 小时内转出 ≥95%，账户总交易笔数 ≤8"),
    "account": ("指定账户资金往来", "两张明细表 + 简化资金图"),
    "export": ("导出当前证据", "只写 platforms/node3_graph/exports/"),
}

RENDERERS = {
    "summary": panels.render_summary,
    "fan_in": panels.render_fan_in,
    "rings": panels.render_rings,
    "fast_io": panels.render_fast_io,
    "account": panels.render_account,
    "export": panels.render_export,
}

st.set_page_config(
    page_title=APP_NAME,
    page_icon="🕸",
    layout="wide",
    initial_sidebar_state="expanded",
)
theme.inject()

cfg, config_note, config_sources = platform_config.load_with_note()
public_cfg = platform_config.public_view(cfg)


# ---------------------------------------------------------------- 连接与状态


@st.cache_resource(show_spinner=False)
def get_client(uri: str, user: str, password: str, database: str, timeout_s: int) -> GraphClient:
    return GraphClient(uri, user, password, database, timeout_s)


client = get_client(
    cfg["neo4j_uri"],
    cfg["neo4j_user"],
    cfg["neo4j_password"],
    cfg["neo4j_database"],
    cfg["query_timeout_s"],
)


@st.cache_data(ttl=20, show_spinner=False)
def status_snapshot(uri: str, user: str, password: str, database: str, timeout_s: int) -> dict:
    """连接状态 + 图谱规模；每次最多缓存 20 秒，避免每个交互都打数据库。"""
    probe = GraphClient(uri, user, password, database, timeout_s)
    result = {
        "online": False,
        "error": "",
        "nodes": 0,
        "relationships": 0,
        "accounts": 0,
        "transfers": 0,
        "elapsed_ms": 0.0,
        "checked_at": time.strftime("%H:%M:%S"),
    }
    try:
        check = probe.verify()
        result.update({"online": check["online"], "error": check["error"], "elapsed_ms": check["elapsed_ms"]})
        if check["online"]:
            summary = graph_service.graph_summary(probe)
            result.update(
                {
                    "nodes": summary["nodes"],
                    "relationships": summary["relationships"],
                    "accounts": summary["accounts"],
                    "transfers": summary["transfers"],
                }
            )
    except Exception as exc:  # noqa: BLE001 - 状态检测失败要能显示原因
        result.update({"online": False, "error": describe_exception(exc)})
    finally:
        probe.close()
    return result


@st.cache_data(ttl=60, show_spinner=False)
def share_snapshot(share_path: str) -> dict:
    """Node1 共享目录状态（带 4 秒超时，共享不可用不阻塞页面）。"""
    return node1_share.snapshot_nonblocking({"node1_share": share_path}, timeout_s=4)


status = status_snapshot(
    cfg["neo4j_uri"],
    cfg["neo4j_user"],
    cfg["neo4j_password"],
    cfg["neo4j_database"],
    cfg["query_timeout_s"],
)
share = share_snapshot(cfg.get("node1_share", ""))

st.session_state.setdefault("payloads", {})
st.session_state.setdefault("last_query", {})
st.session_state.setdefault("active", "summary")

# 支持 ?preset=fan_in 直达某个预设（现场演示/联调时好用；只生效一次，不覆盖后续点击）
_requested = st.query_params.get("preset", "")
if isinstance(_requested, list):
    _requested = _requested[0] if _requested else ""
if _requested in PANEL_TITLES and st.session_state.get("_deep_link") != _requested:
    st.session_state["_deep_link"] = _requested
    st.session_state["active"] = _requested


# ---------------------------------------------------------------- 六个预设的计算


def _time_query(label: str, started: float, payload: dict) -> dict:
    elapsed = round((time.perf_counter() - started) * 1000, 1)
    payload["elapsed_ms"] = elapsed
    st.session_state["last_query"] = {
        "label": label,
        "ms": elapsed,
        "at": time.strftime("%H:%M:%S"),
    }
    return payload


def compute_preset(key: str) -> dict:
    """执行某个预设的只读查询，返回给面板渲染的数据；异常转成 error 字段。"""
    label = PANEL_TITLES[key][0]
    started = time.perf_counter()
    try:
        if key == "summary":
            payload = {"summary": graph_service.graph_summary(client)}
        elif key == "fan_in":
            payload = {"df": graph_service.find_fan_in(client)}
        elif key == "rings":
            payload = {"df": graph_service.find_circular_loops(client)}
        elif key == "fast_io":
            payload = {"df": graph_service.find_fast_in_fast_out(client)}
        elif key == "account":
            fan_in = graph_service.find_fan_in(client)
            rings = graph_service.find_circular_loops(client)
            fast_io = graph_service.find_fast_in_fast_out(client)
            suspects = graph_service.suspect_accounts(client, fan_in, rings, fast_io)
            payload = {
                "suspects": suspects,
                "client": client,
                "flows": {},
                "flow_limit": cfg.get("table_rows", 200),
                "fan_in": fan_in,
                "rings": rings,
                "fast_io": fast_io,
            }
        elif key == "export":
            payload = export_service.export_bundle(client, cfg)
        else:
            payload = {"error": f"未知功能：{key}"}
        return _time_query(label, started, payload)
    except QueryError as exc:
        payload = {"error": str(exc)}
        return _time_query(label, started, payload)
    except Exception as exc:  # noqa: BLE001 - 页面需要展示原因而不是崩溃
        payload = {"error": describe_exception(exc)}
        return _time_query(label, started, payload)


def ensure_payload(key: str) -> dict:
    payloads = st.session_state["payloads"]
    if key not in payloads:
        with st.spinner(f"正在执行「{PANEL_TITLES[key][0]}」只读查询……"):
            payloads[key] = compute_preset(key)
    return payloads[key]


# ---------------------------------------------------------------- 侧边栏

with st.sidebar:
    theme.brand("图分析平台", "Node3 · Neo4j · 只读")
    st.markdown(
        theme.pill(
            f"Neo4j {'在线' if status['online'] else '离线'}",
            "ok" if status["online"] else "danger",
        ),
        unsafe_allow_html=True,
    )
    st.markdown(theme.pill(f"地址 {cfg['neo4j_uri']}", "muted"), unsafe_allow_html=True)
    st.markdown(
        theme.pill(
            f"节点 {fmt_int(status['nodes'])} · 关系 {fmt_int(status['relationships'])}", "info"
        ),
        unsafe_allow_html=True,
    )
    if share.get("readable"):
        st.markdown(theme.pill("Node1 共享 · 已连接", "ok"), unsafe_allow_html=True)
    else:
        st.markdown(theme.pill("Node1 共享 · 未连接（不影响图查询）", "warn"), unsafe_allow_html=True)
    st.divider()
    if st.button("刷新连接与图谱状态", width="stretch", key="refresh_all"):
        st.cache_data.clear()
        st.session_state["payloads"] = {}
        st.session_state["last_query"] = {}
        st.rerun()
    st.caption(f"端口 8503 · {socket.gethostname()}")
    st.caption("只读：允许 MATCH / RETURN / WITH / UNWIND / SHOW")
    st.caption("导出只写 platforms/node3_graph/exports/")

# ---------------------------------------------------------------- 顶部

badges = [
    theme.pill("六个预设按钮 · 不用记 Cypher", "info"),
    theme.pill("只读查询 · 无写操作", "ok"),
    theme.pill("不修改 Node1 / Node2", "muted"),
]
if config_note:
    badges.append(theme.pill(config_note, "warn"))
theme.hero(APP_NAME, f"{APP_SUB} · 端口 8503", badges)

# 先算出当前预设结果，保证顶部“最近查询耗时”在首次加载时就有值
active = st.session_state.get("active", "summary")
payload = ensure_payload(active)


def kpi_row() -> None:
    columns = st.columns(5)
    cards = [
        ("Neo4j 地址", cfg["neo4j_uri"], f"用户 {cfg['neo4j_user']} · 密码已隐藏", theme.ACCENT, True),
        ("连接状态", "在线" if status["online"] else "离线", status["error"] or f"检测耗时 {fmt_ms(status['elapsed_ms'])}", theme.GREEN if status["online"] else theme.RED, False),
        ("节点总数", fmt_int(status["nodes"]), f"其中账户 {fmt_int(status['accounts'])}", theme.PURPLE, False),
        ("关系总数", fmt_int(status["relationships"]), f"其中转账 {fmt_int(status['transfers'])}", theme.GOLD, False),
        ("最近查询耗时", fmt_ms(st.session_state["last_query"].get("ms")) if st.session_state["last_query"] else "—", (f"{st.session_state['last_query'].get('label')} · {st.session_state['last_query'].get('at')}" if st.session_state["last_query"] else "点击任意预设按钮后显示"), theme.MUTED, False),
    ]
    for column, (label, value, hint, accent, small) in zip(columns, cards):
        with column:
            st.markdown(theme.kpi_card(label, value, hint, accent, small), unsafe_allow_html=True)


kpi_row()

# 在线状态异常时给出可操作的提示
if not status["online"]:
    st.error(
        f"Neo4j 连接失败：{status['error'] or '未知原因'}。"
        "请确认本机 Neo4j 已启动（bolt://127.0.0.1:7687），或在 config.json / .env 中修正连接参数。"
    )

# ---------------------------------------------------------------- 六个预设按钮

theme.section("六个预设功能", "只点按钮，不需要写 Cypher；结果统一用 pandas 表格展示并可下载 CSV")

with st.container(key="preset-grid"):
    button_columns = st.columns(6)
    for column, (key, title, hint) in zip(button_columns, PRESETS):
        with column:
            if st.button(title, key=f"btn_{key}", help=hint, width="stretch"):
                st.session_state["active"] = key
                with st.spinner(f"正在执行「{title}」只读查询……"):
                    st.session_state["payloads"][key] = compute_preset(key)
                # 重新跑一遍，让顶部“最近查询耗时”和结果区同时是新数据
                st.rerun()

active = st.session_state.get("active", "summary")
payload = ensure_payload(active)

title, subtitle = PANEL_TITLES.get(active, ("结果", ""))
theme.section(title, subtitle)

if payload.get("error"):
    st.error(f"「{title}」执行失败：{payload['error']}")
    if active == "summary":
        st.caption("空图谱/连接失败时，其余按钮会显示空结果或错误提示，页面本身不会崩溃。")
else:
    RENDERERS[active](payload)

# ---------------------------------------------------------------- Cypher 查询

cypher_panel.render(client)

# ---------------------------------------------------------------- 高级查询（折叠）

theme.section("高级查询", "仅限只读 Cypher；检测到写关键字直接拒绝")
with st.expander("展开高级查询（默认收起）", expanded=False):
    st.caption(
        "允许的语句开头：MATCH / RETURN / WITH / UNWIND / SHOW。"
        "禁止 CREATE / MERGE / SET / DELETE / DETACH / DROP / LOAD / CALL 等写操作；"
        "所有查询仍在数据库层的 READ 事务中执行。"
    )
    query = st.text_area(
        "只读 Cypher",
        value="MATCH (n:Account) RETURN n.id AS account, n.tx_count AS tx_count LIMIT 10",
        height=150,
        key="advanced_query",
    )
    action_columns = st.columns([1.1, 1, 2.4])
    run_clicked = action_columns[0].button("执行只读查询", key="advanced_run", type="primary", width="stretch")
    clear_clicked = action_columns[1].button("清除结果", key="advanced_clear", width="stretch")
    if clear_clicked:
        st.session_state.pop("advanced_result", None)
    if run_clicked:
        started = time.perf_counter()
        try:
            result = client.run(query, limit=cfg.get("table_rows", 200) * 2)
            st.session_state["advanced_result"] = {"query": query, "result": result, "error": ""}
            st.session_state["last_query"] = {
                "label": "高级查询",
                "ms": round((time.perf_counter() - started) * 1000, 1),
                "at": time.strftime("%H:%M:%S"),
            }
        except Exception as exc:  # noqa: BLE001
            st.session_state["advanced_result"] = {"query": query, "result": None, "error": describe_exception(exc)}

    stored = st.session_state.get("advanced_result")
    if stored:
        if stored.get("error"):
            st.error(f"查询被拒绝或执行失败：{stored['error']}")
        elif stored.get("result") is not None:
            result = stored["result"]
            frame_df = pd.DataFrame(result["rows"]) if result["rows"] else empty_frame(result["columns"] or [])
            st.caption(
                f"返回 {len(result['rows'])} 行"
                + ("（已截断）" if result.get("truncated") else "")
                + f" · 耗时 {result['elapsed_ms']} ms"
            )
            if not frame_df.empty:
                st.dataframe(frame_df, width="stretch", hide_index=True)
                st.download_button(
                    "下载查询结果 CSV",
                    data=csv_bytes(frame_df),
                    file_name="advanced_query.csv",
                    mime="text/csv",
                    key="dl_advanced",
                )
            else:
                st.info("查询没有返回数据行（空图谱或条件过严），但查询本身执行成功。")
    else:
        st.caption("输入只读查询后点击“执行只读查询”。")

# ---------------------------------------------------------------- Node1 对照（可选）

theme.section("Node1 任务 / 证据对照（可选）", "共享目录不可用时图平台独立可用")
if not share.get("readable"):
    st.warning(
        f"Node1 共享目录未连接：{share.get('configured', '')}"
        f"（{share.get('error') or '不可访问'}）。这不影响本平台的图查询与导出。"
    )
    st.caption("如需对照：在 Node1 侧开启共享并映射 jlzx_reader 只读账号，或在 config.json 里修改 node1_share。")
else:
    task = share.get("task") or {}
    evidence = share.get("evidence") or {}
    columns = st.columns(4)
    with columns[0]:
        st.markdown(
            theme.kpi_card("当前任务号", task.get("id") or "—", task.get("status") or "无", theme.ACCENT, True),
            unsafe_allow_html=True,
        )
    with columns[1]:
        st.markdown(
            theme.kpi_card("强证据账户", fmt_int(evidence.get("strong", 0)), "归集 + 环形", theme.RED, False),
            unsafe_allow_html=True,
        )
    with columns[2]:
        st.markdown(
            theme.kpi_card("辅助证据账户", fmt_int(evidence.get("weak", 0)), "快进快出", theme.GOLD, False),
            unsafe_allow_html=True,
        )
    with columns[3]:
        st.markdown(
            theme.kpi_card("图平台节点数", fmt_int(status["nodes"]), f"关系 {fmt_int(status['relationships'])}", theme.PURPLE, False),
            unsafe_allow_html=True,
        )
    if evidence.get("name"):
        st.caption(
            f"对照证据：{evidence['name']}（{evidence.get('mtime', '')}）· "
            f"归集 {evidence.get('gather', 0)} / 环形 {evidence.get('cycles', 0)} / 快进快出 {evidence.get('fast_io', 0)}"
        )
    st.caption(
        "对照口径：图平台的三类规则结果应与上面的证据数量同一量级；"
        "若图平台为空而证据非空，请在 Node1 重跑导入并点击“刷新连接与图谱状态”。"
    )

st.divider()
st.caption(
    f"配置来源：{'、'.join(config_sources)} · 表内不显示密码 · "
    f"数据只读，绝不回写 Node1/Node2"
)
