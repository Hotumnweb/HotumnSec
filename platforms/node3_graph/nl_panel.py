# -*- coding: utf-8 -*-
"""自然语言查询面板：中文目标 → 只读 Cypher → pandas 表格 / 通用关系图 + CSV。

通用化设计（不写死业务模型）：
- 运行时用 ``schema.snapshot()`` 读取真实标签/关系/属性，动态生成示例与提示词；
- 与业务模型无关的通用问法（节点类型统计、关系类型统计、整图关系图、节点样例）走离线规则；
- 仅当检测到 Node1 的 ``Account/TRANSFER`` 模型时，才启用账户类高速规则；
- 其他情况交给大模型（带真实结构提示词），生成后用 ``EXPLAIN`` 校验语法，失败自动重试一次；
- 画图类查询要求返回路径 ``p``，页面用通用图渲染；复制到 Neo4j Browser 也能直接出图。
"""

from __future__ import annotations

import math
import re
import time

import pandas as pd
import streamlit as st

import graph_service
import llm_cypher
import nl2cypher
import panels
import schema as schema_lib
import theme
from dataframes import csv_bytes, empty_frame
from neo4j_client import QueryError, describe_exception

_LABELS = {
    "account": "账户",
    "src": "起点",
    "dst": "终点",
    "counterparty": "对方账户",
    "direction": "方向",
    "amount": "金额",
    "time": "时间",
    "summary": "摘要",
    "txn_count": "交易笔数",
    "inflow": "流入金额",
    "outflow": "转出金额",
    "total_amount": "转账总金额",
    "accounts": "账户数",
    "transfers": "转账边数",
    "label": "标签",
    "rel_type": "关系类型",
    "count": "数量",
    "nodes": "节点数",
    "relationships": "关系数",
    "upstream_count": "上游数量",
    "amount_cv": "金额离散系数",
    "window_start": "窗口开始",
    "window_end": "窗口结束",
    "length": "跳数",
    "chain": "环路",
    "start_time": "起始时间",
    "end_time": "结束时间",
    "amount_gap": "环路金额差",
    "span_hours": "时间跨度(小时)",
    "sources": "命中规则",
    "note": "说明",
}

_TIME_COLUMNS = {"time", "window_start", "window_end", "start_time", "end_time"}

MODES = {
    "auto": "自动（通用规则优先，复杂问法用大模型）",
    "rule": "只用规则引擎",
    "llm": "只用大模型（智能体生成）",
}

# 与业务模型无关、任何数据都能跑的通意图
GENERIC_RULE_INTENTS = {
    "schema_labels",
    "schema_rel_types",
    "generic_counts",
    "graph_all",
    "nodes_sample",
}


def _display(df: pd.DataFrame) -> pd.DataFrame:
    view = df.copy()
    for column in view.columns:
        if column in _TIME_COLUMNS:
            view[column] = view[column].apply(
                lambda value: str(value)[:19].replace("T", " ") if value is not None else value
            )
    return view.rename(columns={key: value for key, value in _LABELS.items() if key in view.columns})


@st.cache_data(ttl=30, show_spinner=False)
def _cached_llm_status(base_url: str) -> dict:
    return llm_cypher.availability(base_url, timeout_s=4)


def _get_schema(client, force: bool = False) -> dict:
    """读取并缓存真实图结构（60 秒）。"""
    cached = st.session_state.get("nl_schema")
    now = time.time()
    if not force and cached and now - float(cached.get("at") or 0) < 60:
        return cached.get("snap") or {}
    with st.spinner("正在读取图谱结构（标签 / 关系 / 属性）……"):
        snap = schema_lib.snapshot(client)
    st.session_state["nl_schema"] = {"snap": snap, "at": now}
    return snap


def _looks_complex(goal: str) -> bool:
    """规则引擎覆盖不了/容易理解错的中文问法，自动交给大模型。"""
    text = goal or ""
    if re.search(r"平均|均值|占比|比例|分布|趋势|每月|每周|每天|分组|中位数|去重|环比|同比", text):
        return True
    if re.search(r"且|并且|同时|以及", text) and re.search(r"金额|时间|摘要|账户", text):
        return True
    stripped = re.sub(r"\d{4}[-/年]\d{1,2}[-/月]\d{1,2}日?", " ", text)
    if re.search(r"\d[^，。；]{0,12}(到|至|之间)[^，。；]{0,12}\d", stripped):
        return True
    return False


# ---------------------------------------------------------------- 通用图渲染


def _collect_graph(rows: list[dict]) -> tuple[dict, list[dict]]:
    """从查询结果里收集节点与关系（兼容 Path / Node / Relationship 以及它们的列表）。"""
    nodes: dict[str, dict] = {}
    relationships: list[dict] = []

    def add_node(node) -> None:
        if isinstance(node, dict) and node.get("_kind") == "node":
            node_id = str(node.get("element_id") or id(node))
            nodes.setdefault(node_id, node)

    def add_rel(rel) -> None:
        if isinstance(rel, dict) and rel.get("_kind") == "rel":
            relationships.append(rel)

    def walk(value) -> None:
        if isinstance(value, dict):
            kind = value.get("_kind")
            if kind == "path":
                for node in value.get("nodes") or []:
                    add_node(node)
                for rel in value.get("relationships") or []:
                    add_rel(rel)
            elif kind == "node":
                add_node(value)
            elif kind == "rel":
                add_rel(value)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)

    for row in rows:
        for value in row.values():
            walk(value)
    return nodes, relationships


def _node_label(node: dict) -> str:
    labels = node.get("labels") or []
    props = node.get("properties") or {}
    key_value = ""
    for candidate in ("id", "name", "key", "title", "account", "code"):
        if props.get(candidate) not in (None, ""):
            key_value = str(props.get(candidate))
            break
    if not key_value:
        for value in props.values():
            if isinstance(value, (str, int, float)):
                key_value = str(value)
                break
    label = str(labels[0]) if labels else "节点"
    text = f"{label} {key_value}".strip() if key_value else label
    return text if len(text) <= 24 else text[:23] + "…"


def _build_generic_graph_figure(nodes: dict[str, dict], relationships: list[dict]):
    """把节点/关系画成通用关系图（优先力导向布局，失败退回环形布局）。"""
    import plotly.graph_objects as go

    if not nodes:
        return None
    node_ids = list(nodes.keys())
    edges = [
        (str(rel.get("start")), str(rel.get("end")), rel)
        for rel in relationships
        if str(rel.get("start")) in nodes and str(rel.get("end")) in nodes
    ]
    count = len(node_ids)
    positions: dict[str, tuple[float, float]] = {}
    try:
        import networkx as nx

        graph = nx.DiGraph()
        graph.add_nodes_from(node_ids)
        for start, end, _rel in edges:
            graph.add_edge(start, end)
        layout = nx.spring_layout(graph, seed=42, k=1.5 / math.sqrt(max(count, 1)))
        positions = {node: (float(x), float(y)) for node, (x, y) in layout.items()}
        if not positions:
            raise ValueError("empty layout")
    except Exception:  # noqa: BLE001
        positions = {
            node: (math.cos(2 * math.pi * index / count), math.sin(2 * math.pi * index / count))
            for index, node in enumerate(node_ids)
        }
    xs = [value[0] for value in positions.values()] or [0.0]
    ys = [value[1] for value in positions.values()] or [0.0]
    span = max(max(xs) - min(xs), max(ys) - min(ys), 1e-6)
    center_x, center_y = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    positions = {
        node: ((x - center_x) / span * 2.2, (y - center_y) / span * 2.2)
        for node, (x, y) in positions.items()
    }

    figure = go.Figure()
    for start, end, rel in edges:
        rel_type = str(rel.get("type") or "")
        props = rel.get("properties") or {}
        figure.add_trace(
            go.Scatter(
                x=[positions[start][0], positions[end][0]],
                y=[positions[start][1], positions[end][1]],
                mode="lines",
                line={"width": 1.6, "color": "rgba(56,189,248,0.55)"},
                hoverinfo="text",
                text=[f"{rel_type} {props}", f"{rel_type} {props}"],
                showlegend=False,
            )
        )
        if len(edges) <= 40:
            figure.add_annotation(
                x=(positions[start][0] + positions[end][0]) / 2,
                y=(positions[start][1] + positions[end][1]) / 2,
                text=rel_type,
                showarrow=False,
                font={"size": 8, "color": "#94a3b8"},
            )
    figure.add_trace(
        go.Scatter(
            x=[positions[node][0] for node in node_ids],
            y=[positions[node][1] for node in node_ids],
            mode="markers+text",
            marker={"size": 13, "color": "#0f172a", "line": {"width": 2, "color": "#38bdf8"}},
            text=[_node_label(nodes[node]) for node in node_ids],
            textposition="middle center",
            textfont={"size": 8, "color": "#cbd5e1"},
            hovertext=[f"{_node_label(nodes[node])}<br>{nodes[node].get('properties')}" for node in node_ids],
            hoverinfo="text",
            showlegend=False,
        )
    )
    figure.update_layout(
        height=600,
        margin={"l": 10, "r": 10, "t": 20, "b": 10},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis={"visible": False, "range": [-1.3, 1.3]},
        yaxis={"visible": False, "range": [-1.3, 1.3]},
        showlegend=False,
        hoverlabel={"bgcolor": "#0f172a", "font": {"color": "#e2e8f0"}},
    )
    return figure


# ---------------------------------------------------------------- 执行与渲染


def _execute(result: dict, client) -> tuple[pd.DataFrame, dict | None, object | None, dict]:
    algorithm = result.get("algorithm")
    if algorithm == "rings":
        return graph_service.find_circular_loops(client), None, None, {}
    if algorithm == "suspects":
        fan_in = graph_service.find_fan_in(client)
        rings = graph_service.find_circular_loops(client)
        fast_io = graph_service.find_fast_in_fast_out(client)
        return graph_service.suspect_accounts(client, fan_in, rings, fast_io), None, None, {}
    if algorithm == "subgraph_top":
        top_response = client.run(result["cypher"], result["params"])
        top_df = (
            pd.DataFrame(top_response["rows"])
            if top_response["rows"]
            else empty_frame(top_response["columns"] or [])
        )
        if top_df.empty:
            return top_df, top_response, None, {"top_df": top_df}
        account = str(top_df.iloc[0]["account"])
        flows = graph_service.account_flows(client, account, limit=200)
        meta = {"top_account": account, "top_df": top_df, "top_row": top_df.iloc[0].to_dict()}
        return flows["edges"], top_response, panels.build_account_figure(account, flows), meta
    if algorithm == "subgraph":
        if result.get("intent") == "graph_account":
            account = str(result["params"].get("account") or "")
            flows = graph_service.account_flows(client, account, limit=200)
            return flows["edges"], None, panels.build_account_figure(account, flows), {"account": account}
        response = client.run(result["cypher"], result["params"])
        edges = pd.DataFrame(response["rows"]) if response["rows"] else empty_frame(response["columns"] or [])
        return edges, response, _build_sample_edges_figure(edges), {}

    response = client.run(result["cypher"], result["params"])
    rows = response["rows"]
    df = pd.DataFrame(rows) if rows else empty_frame(response["columns"] or [])
    figure = None
    meta: dict = {}
    if rows:
        nodes, relationships = _collect_graph(rows)
        if nodes:
            figure = _build_generic_graph_figure(nodes, relationships)
            meta["graph"] = True
            meta["node_count"] = len(nodes)
            meta["rel_count"] = len(relationships)
    return df, response, figure, meta


def _build_sample_edges_figure(edges: pd.DataFrame):
    """账户模型“采样图谱”沿用原来的边数据画图。"""
    if edges is None or edges.empty:
        return None
    fake_nodes: dict[str, dict] = {}
    relationships: list[dict] = []
    for index, row in enumerate(edges.head(80).to_dict(orient="records")):
        src, dst = str(row.get("src") or ""), str(row.get("dst") or "")
        for node_id in (src, dst):
            if node_id and node_id not in fake_nodes:
                fake_nodes[node_id] = {
                    "_kind": "node",
                    "element_id": node_id,
                    "labels": ["Account"],
                    "properties": {"id": node_id},
                }
        if src and dst:
            relationships.append(
                {
                    "_kind": "rel",
                    "type": "TRANSFER",
                    "start": src,
                    "end": dst,
                    "properties": {"amount": row.get("amount"), "time": row.get("time")},
                }
            )
    return _build_generic_graph_figure(fake_nodes, relationships)


def _rule_result(goal: str, snap: dict, limit: int) -> dict | None:
    """规则引擎结果；未知业务模型时只接受通用问法。"""
    try:
        result = nl2cypher.translate(goal, limit=limit)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "explain": f"规则转换失败：{describe_exception(exc)}"}
    if not result.get("ok"):
        return result
    known = schema_lib.is_known_account_model(snap)
    if not known and result.get("intent") not in GENERIC_RULE_INTENTS:
        # 数据不是 Account/TRANSFER 模型，规则生成的业务查询不可信 → 交给大模型
        return {"ok": False, "explain": "当前数据模型不是账户转账模型，规则不适用"}
    result["engine"] = "rule"
    return result


def _llm_result(goal: str, cfg: dict, snap: dict, client, limit: int) -> dict:
    """大模型生成 + EXPLAIN 语法校验 + 失败重试一次。"""
    llm = llm_cypher.generate(goal, cfg, limit=limit, schema_snap=snap)
    if llm.get("ok"):
        ok, error = client.explain(llm["cypher"])
        if not ok:
            retry = llm_cypher.generate(
                goal, cfg, limit=limit, schema_snap=snap, previous_error=error
            )
            if retry.get("ok"):
                ok2, error2 = client.explain(retry["cypher"])
                if ok2:
                    llm = retry
                else:
                    return {
                        "ok": False,
                        "explain": f"大模型生成的 Cypher 语法校验失败：{error2}",
                        "raw": retry.get("raw", ""),
                    }
            else:
                return {
                    "ok": False,
                    "explain": f"大模型语法校验失败（{error}），重试也未成功：{retry.get('error')}",
                    "raw": llm.get("raw", ""),
                }
    if not llm.get("ok"):
        return {"ok": False, "explain": llm.get("error") or "大模型生成失败", "raw": llm.get("raw", "")}
    return {
        "ok": True,
        "intent": "llm",
        "cypher": llm["cypher"],
        "literal": llm["literal"],
        "params": {},
        "explain": "大模型按真实图结构生成只读 Cypher（已通过语法校验）",
        "algorithm": None,
        "dedupe": None,
        "engine": "llm",
        "model": llm.get("model"),
        "elapsed_ms": llm.get("elapsed_ms"),
        "raw": llm.get("raw", ""),
    }


def _run(goal: str, client, cfg: dict, mode: str, snap: dict) -> None:
    started = time.perf_counter()
    limit = int(cfg.get("table_rows", 200))
    rule_result = None
    llm_error = ""
    llm_meta: dict = {}

    if mode in ("auto", "rule"):
        rule_result = _rule_result(goal, snap, limit)

    use_llm = False
    if mode == "llm":
        use_llm = True
    elif mode == "auto":
        llm_ok = bool(cfg.get("llm_enabled", True)) and bool(
            _cached_llm_status(str(cfg.get("llm_base_url") or "")).get("ok")
        )
        if rule_result is None or not rule_result.get("ok"):
            use_llm = llm_ok
        elif rule_result.get("intent") in GENERIC_RULE_INTENTS:
            # 通用问法（节点类型/关系类型/整图/节点样例）走离线规则，秒级且不依赖模型
            use_llm = False
        elif _looks_complex(goal) or not schema_lib.is_known_account_model(snap):
            # 复杂问法，或数据结构与规则不匹配时，优先让大模型按真实结构生成
            use_llm = llm_ok

    result = None
    engine = "rule"
    if use_llm:
        llm_result = _llm_result(goal, cfg, snap, client, limit)
        if llm_result.get("ok"):
            result = llm_result
            engine = "llm"
            llm_meta = {
                "model": llm_result.get("model"),
                "ms": llm_result.get("elapsed_ms"),
                "raw": llm_result.get("raw", ""),
            }
        else:
            llm_error = llm_result.get("explain", "")
            if rule_result and rule_result.get("ok"):
                result = rule_result
                engine = "rule"
            else:
                rule_explain = (rule_result or {}).get("explain") or "规则未识别"
                st.session_state["nl_result"] = {
                    "ok": False,
                    "explain": f"规则引擎与大模型都没有生成成功。\n- 规则：{rule_explain}\n- 大模型：{llm_error}",
                }
                return
    else:
        if not rule_result or not rule_result.get("ok"):
            explain = (rule_result or {}).get("explain") or "没有识别出查询目标。"
            if mode == "rule" and cfg.get("llm_enabled"):
                explain += "\n（当前为“只用规则引擎”模式；换成“自动”或“只用大模型”可让智能体生成）"
            st.session_state["nl_result"] = {"ok": False, "explain": explain}
            return
        result = rule_result
        engine = "rule"

    result.setdefault("engine", engine)
    try:
        df, response, figure, meta = _execute(result, client)
    except QueryError as exc:
        st.session_state["nl_result"] = {"ok": False, "explain": f"执行失败：{exc}"}
        return
    except Exception as exc:  # noqa: BLE001
        st.session_state["nl_result"] = {"ok": False, "explain": f"执行失败：{describe_exception(exc)}"}
        return

    elapsed = round((time.perf_counter() - started) * 1000, 1)
    dedupe = result.get("dedupe")
    if dedupe and dedupe in df.columns and not df.empty:
        sort_columns = [column for column in ("upstream_count", "inflow", "txn_count") if column in df.columns]
        if sort_columns:
            df = df.sort_values(sort_columns, ascending=False)
        df = df.drop_duplicates(subset=[dedupe], keep="first").reset_index(drop=True)

    st.session_state["nl_result"] = {
        "ok": True,
        "result": result,
        "df": df,
        "response": response,
        "figure": figure,
        "meta": meta,
        "engine": engine,
        "llm_meta": llm_meta,
        "llm_error": llm_error,
        "schema_empty": bool(snap.get("empty")),
    }
    st.session_state["last_query"] = {
        "label": "自然语言查询",
        "ms": elapsed,
        "at": time.strftime("%H:%M:%S"),
    }


# ---------------------------------------------------------------- 页面


def render(client, cfg: dict) -> None:
    theme.section("自然语言查询（NL → Cypher）", "按真实图结构生成只读 Cypher，支持表格与关系图")

    snap = _get_schema(client)
    known_model = schema_lib.is_known_account_model(snap)
    examples = schema_lib.example_goals(snap)

    requested = st.query_params.get("nl", "")
    if isinstance(requested, list):
        requested = requested[0] if requested else ""
    if requested and st.session_state.get("nl_deeplink") != requested:
        st.session_state["nl_deeplink"] = requested
        st.session_state["nl_goal"] = requested
        _run(requested, client, cfg, "auto", snap)

    if snap.get("empty"):
        st.info(
            "当前图谱为空：自然语言查询仍可用（会生成通用只读 Cypher），"
            "等 Node1 导入数据后这里会自动按真实标签/关系生成。"
        )
    else:
        labels_text = "、".join(
            f"{item['label']}({item['count']})" for item in snap.get("labels", [])[:6]
        ) or "—"
        types_text = "、".join(
            f"{item['type']}({item['count']})" for item in snap.get("rel_types", [])[:6]
        ) or "—"
        st.caption(f"当前图结构（运行时读取）：节点 {labels_text}；关系 {types_text}")
        if not known_model:
            st.caption("检测到非账户转账模型：规则引擎仅处理通用问法，业务问法由大模型按真实结构生成。")

    with st.expander("查看/刷新当前图谱结构（标签 · 关系 · 属性 · 样例）", expanded=False):
        if snap.get("empty"):
            st.info("当前图谱没有任何节点/关系。")
        else:
            for item in snap.get("labels") or []:
                st.markdown(
                    f"- 节点 `:{item['label']}` 共 **{item['count']}** 个；"
                    f"属性：{('、'.join(item['keys']) or '无')}；样例：{item['samples'][0] if item['samples'] else '—'}"
                )
            for item in snap.get("rel_types") or []:
                ends = " / ".join(
                    f"{end.get('from')}→{end.get('to')}" for end in (item.get("ends") or [])[:3]
                ) or "未知"
                st.markdown(
                    f"- 关系 `[:{item['type']}]` 共 **{item['count']}** 条；属性："
                    f"{('、'.join(item['keys']) or '无')}；两端：{ends}"
                )
        if st.button("刷新图谱结构", key="nl_schema_refresh"):
            _get_schema(client, force=True)
            st.rerun()

    st.caption("动态示例（按当前结构生成）：" + " ｜ ".join(examples[:3]) + " …… 更多见下方折叠区。")
    st.text_area(
        "用一句话描述查询目标",
        key="nl_goal",
        height=88,
        placeholder="例如：统计图谱里各类节点数量；画出整张图谱的关系图；列出 Person 的前 10 条记录",
    )

    mode_labels = list(MODES.values())
    mode_label = st.radio("生成方式", mode_labels, index=0, horizontal=True, key="nl_mode_label")
    mode = next((key for key, label in MODES.items() if label == mode_label), "auto")
    llm_status = _cached_llm_status(str(cfg.get("llm_base_url") or ""))
    if cfg.get("llm_enabled") and llm_status.get("ok"):
        model_list = "、".join(llm_status.get("models", [])[:4]) or "—"
        st.caption(
            f"大模型：{cfg.get('llm_model')} @ {cfg.get('llm_base_url')}（在线，可用：{model_list}）；"
            "复杂/未识别问法会自动按真实图结构生成"
        )
    elif cfg.get("llm_enabled"):
        st.caption(f"大模型：离线（{str(llm_status.get('error'))[:90]}），当前只用规则引擎")
    else:
        st.caption("大模型：未启用（config.json 的 llm_enabled=false）")

    action_columns = st.columns([1.2, 1, 3.6])
    run_clicked = action_columns[0].button("转换并执行", key="nl_run", type="primary", width="stretch")
    clear_clicked = action_columns[1].button("清空结果", key="nl_clear", width="stretch")
    if clear_clicked:
        st.session_state.pop("nl_result", None)

    if (
        st.session_state.get("nl_result", {}).get("engine") == "rule"
        and cfg.get("llm_enabled")
        and llm_status.get("ok")
    ):
        if st.button("改用大模型重写此目标", key="nl_llm_rewrite"):
            rewrite_goal = (st.session_state.get("nl_goal") or "").strip()
            if rewrite_goal:
                with st.spinner("大模型按真实结构生成中（首次约 10-30 秒）……"):
                    _run(rewrite_goal, client, cfg, "llm", snap)

    with st.expander("可用问法示例（按当前图结构动态生成）", expanded=False):
        st.code("\n".join(examples), language="text")
        st.caption(
            "规则引擎只处理通用问法；业务问法（具体标签/属性/条件）建议用“自动”或“只用大模型”，"
            "由大模型按上面读到的真实结构生成。"
        )

    if run_clicked:
        goal = (st.session_state.get("nl_goal") or "").strip()
        if not goal:
            st.warning("请先输入一句中文目标。")
        else:
            with st.spinner("正在生成只读 Cypher 并执行（复杂问法会调用大模型）……"):
                _run(goal, client, cfg, mode, snap)

    stored = st.session_state.get("nl_result")
    if not stored:
        st.info("输入中文目标后点击“转换并执行”：先生成只读 Cypher，再执行并展示表格/关系图。")
        return

    if not stored.get("ok"):
        st.warning(stored.get("explain") or "没有识别出查询目标。")
        return

    result = stored["result"]
    df: pd.DataFrame = stored["df"]
    response = stored.get("response")
    figure = stored.get("figure")
    meta = stored.get("meta") or {}

    st.success(f"识别意图：{result['intent']} · {result['explain']}")
    engine = stored.get("engine") or result.get("engine") or "rule"
    if engine == "llm":
        llm_meta = stored.get("llm_meta") or {}
        st.caption(
            f"生成方式：大模型 {llm_meta.get('model') or cfg.get('llm_model')}"
            f"（{float(llm_meta.get('ms') or 0):.0f} ms，已通过语法校验与只读校验）"
        )
    else:
        st.caption("生成方式：本地规则引擎（离线）")
    if stored.get("llm_error") and engine == "rule":
        st.warning(f"大模型生成失败，已回退规则引擎：{stored['llm_error']}")

    if meta.get("top_account"):
        top_row = meta.get("top_row") or {}
        st.info(
            f"已自动选中账户 **{meta['top_account']}**"
            f"（转账总金额 {float(top_row.get('total_amount') or 0):,.2f}，"
            f"交易 {int(top_row.get('txn_count') or 0)} 笔），下面绘制它的资金关系图。"
        )

    if result.get("algorithm") in ("rings", "suspects"):
        st.caption("说明：该目标由平台内置图算法（环检测 / 规则并集）完成，不是单条 Cypher。")
    else:
        st.markdown("**生成的只读 Cypher（可直接复制到 Neo4j Browser 执行）**")
        st.code(result.get("literal") or result["cypher"], language="cypher")
        if result.get("params"):
            with st.expander("查看平台执行版（参数化，$limit 等）", expanded=False):
                st.code(result["cypher"], language="cypher")
                st.caption("参数：" + "，".join(f"{key}={value}" for key, value in result["params"].items()))
        if meta.get("graph") or " RETURN p" in str(result.get("cypher") or "").upper():
            st.caption("画图提示：这条 Cypher 返回路径（p/path 变量），直接粘贴到 Neo4j Browser 运行即可看到关系图。")

    if response is not None:
        st.caption(
            f"返回 {len(df)} 行 · 查询耗时 {response.get('elapsed_ms')} ms"
            + ("（已截断到上限）" if response.get("truncated") else "")
        )
    else:
        st.caption(f"返回 {len(df)} 行（平台内置算法）")

    if figure is not None:
        st.plotly_chart(figure, width="stretch")
        if meta.get("graph"):
            st.caption(
                f"关系图：{meta.get('node_count', 0)} 个节点 / {meta.get('rel_count', 0)} 条关系"
                "（按查询返回的路径绘制；同一份 Cypher 在 Neo4j Browser 里也能出图）。"
            )
        elif result.get("intent") == "graph_sample":
            st.caption("图谱示意：采样展示活跃账户及其邻居。")
        elif result.get("intent") == "graph_top_account":
            st.caption("自动选中转账总金额最高的账户，绘制其 1 跳资金关系图。")
        elif result.get("intent") == "graph_account":
            st.caption("账户 1 跳资金图：中心账户 + 上游/下游。")
        with st.expander(f"查看数据明细（{len(df)} 行）与 CSV", expanded=False):
            st.dataframe(_display(df), width="stretch", hide_index=True)
            st.download_button(
                "下载 CSV",
                data=csv_bytes(df),
                file_name="nl_graph_data.csv",
                mime="text/csv",
                key="nl_graph_download",
                width="stretch",
            )
        return

    if df.empty:
        st.info("查询执行成功，但没有符合条件的数据。")
    else:
        st.dataframe(_display(df), width="stretch", hide_index=True)
    st.download_button(
        "下载 CSV",
        data=csv_bytes(df),
        file_name="nl_query_result.csv",
        mime="text/csv",
        key="nl_download",
        width="stretch",
    )
