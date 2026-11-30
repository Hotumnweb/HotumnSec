# -*- coding: utf-8 -*-
"""自然语言查询面板：中文目标 → 只读 Cypher → pandas 表格 / 资金关系图 + CSV。

只读保证：
- Cypher 由 ``nl2cypher.translate()`` 生成，内部再用 ``assert_readonly`` 二次校验；
- 执行走 ``GraphClient.run()``（应用层拦截 + 数据库 READ 事务）；
- 平台自身没有任何写 Cypher，清理数据请用 ``clean.cmd``。

体验约定：
- 页面主代码块展示的是「参数已内联」版本，可直接复制到 Neo4j Browser 运行；
- 参数化版本收进折叠区，供需要复用的场景查看。
"""

from __future__ import annotations

import math
import time

import pandas as pd
import streamlit as st

import graph_service
import nl2cypher
import panels
import theme
from dataframes import csv_bytes, empty_frame
from neo4j_client import QueryError, describe_exception

_LABELS = {
    "account": "账户",
    "src": "付款账户",
    "dst": "收款账户",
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


def _display(df: pd.DataFrame) -> pd.DataFrame:
    view = df.copy()
    for column in view.columns:
        if column in _TIME_COLUMNS:
            view[column] = view[column].apply(
                lambda value: str(value)[:19].replace("T", " ") if value is not None else value
            )
    return view.rename(columns={key: value for key, value in _LABELS.items() if key in view.columns})


def _build_sample_figure(edges: pd.DataFrame):
    """把采样边数据画成资金关系图（优先力导向布局，失败退回环形布局）。"""
    import plotly.graph_objects as go

    if edges is None or edges.empty:
        return None
    records = edges.head(80).to_dict(orient="records")
    node_ids: list[str] = []
    for row in records:
        for key in ("src", "dst"):
            node = str(row.get(key) or "")
            if node and node not in node_ids:
                node_ids.append(node)
    if not node_ids:
        return None

    count = len(node_ids)
    positions: dict[str, tuple[float, float]] = {}
    try:
        import networkx as nx

        graph = nx.DiGraph()
        for row in records:
            src, dst = str(row.get("src") or ""), str(row.get("dst") or "")
            if src and dst:
                graph.add_edge(src, dst)
        layout = nx.spring_layout(graph, seed=42, k=1.6 / math.sqrt(max(len(graph.nodes), 1)))
        positions = {node: (float(x), float(y)) for node, (x, y) in layout.items()}
        if not positions:
            raise ValueError("empty layout")
    except Exception:  # noqa: BLE001 - 没有 networkx 时退回环形布局
        positions = {
            node: (math.cos(2 * math.pi * index / count), math.sin(2 * math.pi * index / count))
            for index, node in enumerate(node_ids)
        }
    xs = [value[0] for value in positions.values()] or [0.0]
    ys = [value[1] for value in positions.values()] or [0.0]
    span = max(max(xs) - min(xs), max(ys) - min(ys), 1e-6)
    center_x, center_y = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    positions = {
        node: ((x - center_x) / span * 2.2, (y - center_y) / span * 2.2) for node, (x, y) in positions.items()
    }

    amounts = [float(row.get("amount") or 0) for row in records] or [1.0]
    max_amount = max(amounts + [1.0])

    figure = go.Figure()
    for row in records:
        src, dst = str(row.get("src") or ""), str(row.get("dst") or "")
        if src not in positions or dst not in positions:
            continue
        amount = float(row.get("amount") or 0)
        width = 1.0 + 3.0 * amount / max_amount
        figure.add_trace(
            go.Scatter(
                x=[positions[src][0], positions[dst][0]],
                y=[positions[src][1], positions[dst][1]],
                mode="lines",
                line={"width": width, "color": "rgba(56,189,248,0.35)"},
                hoverinfo="text",
                text=[f"{src} → {dst}", f"金额 {amount:,.2f}<br>时间 {row.get('time') or '—'}"],
                showlegend=False,
            )
        )
    figure.add_trace(
        go.Scatter(
            x=[positions[node][0] for node in node_ids],
            y=[positions[node][1] for node in node_ids],
            mode="markers+text",
            marker={"size": 11, "color": "#0f172a", "line": {"width": 2, "color": "#38bdf8"}},
            text=[node if len(node) <= 12 else node[:11] + "…" for node in node_ids],
            textposition="middle center",
            textfont={"size": 8, "color": "#cbd5e1"},
            hovertext=[f"账户 {node}" for node in node_ids],
            hoverinfo="text",
            showlegend=False,
        )
    )
    figure.update_layout(
        height=560,
        margin={"l": 10, "r": 10, "t": 20, "b": 10},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis={"visible": False, "range": [-1.3, 1.3]},
        yaxis={"visible": False, "range": [-1.3, 1.3]},
        showlegend=False,
        hoverlabel={"bgcolor": "#0f172a", "font": {"color": "#e2e8f0"}},
    )
    return figure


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
        meta = {
            "top_account": account,
            "top_df": top_df,
            "top_row": top_df.iloc[0].to_dict(),
        }
        return flows["edges"], top_response, panels.build_account_figure(account, flows), meta
    if algorithm == "subgraph":
        if result.get("intent") == "graph_account":
            account = str(result["params"].get("account") or "")
            flows = graph_service.account_flows(client, account, limit=200)
            return flows["edges"], None, panels.build_account_figure(account, flows), {"account": account}
        response = client.run(result["cypher"], result["params"])
        edges = pd.DataFrame(response["rows"]) if response["rows"] else empty_frame(response["columns"] or [])
        return edges, response, _build_sample_figure(edges), {}
    response = client.run(result["cypher"], result["params"])
    if response["rows"]:
        df = pd.DataFrame(response["rows"])
    else:
        df = empty_frame(response["columns"] or [])
    return df, response, None, {}


def _run(goal: str, client, cfg: dict) -> None:
    started = time.perf_counter()
    try:
        result = nl2cypher.translate(goal, limit=int(cfg.get("table_rows", 200)))
    except Exception as exc:  # noqa: BLE001
        st.session_state["nl_result"] = {"ok": False, "explain": f"转换失败：{describe_exception(exc)}"}
        return

    if not result["ok"]:
        st.session_state["nl_result"] = {"ok": False, "explain": result["explain"]}
        return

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
    }
    st.session_state["last_query"] = {
        "label": "自然语言查询",
        "ms": elapsed,
        "at": time.strftime("%H:%M:%S"),
    }


def render(client, cfg: dict) -> None:
    theme.section("自然语言查询（NL → Cypher）", "用中文描述目标，自动生成只读 Cypher 并执行")

    # 支持 ?nl=账户 ACC_01446 的资金往来 直接带参数打开（演示/分享用）
    requested = st.query_params.get("nl", "")
    if isinstance(requested, list):
        requested = requested[0] if requested else ""
    if requested and st.session_state.get("nl_deeplink") != requested:
        st.session_state["nl_deeplink"] = requested
        st.session_state["nl_goal"] = requested
        _run(requested, client, cfg)

    st.caption("示例：" + " ｜ ".join(nl2cypher.EXAMPLES[:3]) + " …… 更多问法见下方折叠区。")
    st.text_area(
        "用一句话描述查询目标",
        key="nl_goal",
        height=88,
        placeholder="例如：找出转入金额最多的前 10 个账户；绘制账户图谱；画出 ACC_01446 的关系图",
    )
    action_columns = st.columns([1.2, 1, 3.6])
    run_clicked = action_columns[0].button("转换并执行", key="nl_run", type="primary", width="stretch")
    clear_clicked = action_columns[1].button("清空结果", key="nl_clear", width="stretch")
    if clear_clicked:
        st.session_state.pop("nl_result", None)

    with st.expander(
        "可用问法示例（规模 / 账户 / 金额 / 时间 / 归集 / 环链 / 快进快出 / Top N / 绘制图谱）",
        expanded=False,
    ):
        st.code("\n".join(nl2cypher.EXAMPLES), language="text")

    if run_clicked:
        goal = (st.session_state.get("nl_goal") or "").strip()
        if not goal:
            st.warning("请先输入一句中文目标。")
        else:
            with st.spinner("正在把中文转换成 Cypher 并执行……"):
                _run(goal, client, cfg)

    stored = st.session_state.get("nl_result")
    if not stored:
        st.info("输入中文目标后点击“转换并执行”：平台会先生成只读 Cypher，再执行并展示结果。")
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
                st.caption("上面默认展示的是参数已内联版本，复制到 Neo4j Browser 直接运行不会报 ParameterMissing。")

    if response is not None:
        st.caption(
            f"返回 {len(df)} 行 · 查询耗时 {response.get('elapsed_ms')} ms"
            + ("（已截断到上限）" if response.get("truncated") else "")
        )
    else:
        st.caption(f"返回 {len(df)} 行（平台内置算法）")

    if figure is not None:
        st.plotly_chart(figure, width="stretch")
        if result.get("intent") == "graph_sample":
            st.caption(
                "图谱示意：采样展示交易最活跃的账户及其邻居（只读查询）；"
                "要聚焦具体账户，输入“画出 ACC_01446 的关系图”。"
            )
        elif result.get("intent") == "graph_top_account":
            st.caption("自动选中转账总金额最高的账户，绘制其 1 跳资金关系图（中心账户 + 上下游）。")
        else:
            st.caption("账户 1 跳资金图：中心账户 + 上游/下游，边上的数字为累计金额，悬停查看时间。")
        with st.expander(f"查看边数据（{len(df)} 条）与 CSV", expanded=False):
            st.dataframe(_display(df), width="stretch", hide_index=True)
            st.download_button(
                "下载 CSV",
                data=csv_bytes(df),
                file_name="nl_graph_edges.csv",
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
