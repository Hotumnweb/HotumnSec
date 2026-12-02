# -*- coding: utf-8 -*-
"""六个预设功能的渲染面板 + ⑤ 的资金图。

每个面板只负责“把已经算好的结果画出来”，查询在 app.py 里由按钮触发，
因此点击下载按钮、切换下拉框时不会重复跑 Cypher。
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

import export_service
import graph_service
import theme
from dataframes import (
    csv_bytes,
    display_frame,
    empty_frame,
    head,
    json_records,
)

MAX_NODES_PER_SIDE = 12


# ---------------------------------------------------------------- 通用表格块


def _table(
    df: pd.DataFrame,
    columns: list[str],
    file_name: str,
    key: str,
    empty_text: str,
    rows: int = 200,
) -> None:
    """表格 + CSV 下载；空结果给出提示但保留表头，下载按钮仍然可用。"""
    view = head(df, rows)
    st.dataframe(
        display_frame(view, columns),
        width="stretch",
        hide_index=True,
        height=min(38 + 35 * max(len(view), 1), 520),
    )
    st.download_button(
        "下载 CSV",
        data=csv_bytes(df, columns),
        file_name=file_name,
        mime="text/csv",
        key=key,
        width="stretch",
    )
    if df.empty:
        st.info(empty_text)


def _caption(df: pd.DataFrame, elapsed_ms=None, unit: str = "行") -> None:
    text = f"共 {len(df)} {unit}"
    if elapsed_ms is not None:
        text += f" · 查询耗时 {float(elapsed_ms):.0f} ms"
    if len(df) > 200:
        text += "（表格只显示前 200 行，CSV 为全量）"
    st.caption(text)


# ---------------------------------------------------------------- ① 图谱规模


def render_summary(payload: dict) -> None:
    summary = payload.get("summary") or payload
    rows = [
        {"项目": "节点总数（全部标签）", "数值": summary.get("nodes", 0)},
        {"项目": "关系总数（全部类型）", "数值": summary.get("relationships", 0)},
    ]
    if summary.get("accounts"):
        rows.append({"项目": "其中：账户节点 (:Account)", "数值": summary.get("accounts", 0)})
    if summary.get("transfers"):
        rows.append({"项目": "其中：转账关系 [:TRANSFER]", "数值": summary.get("transfers", 0)})
    graph = pd.DataFrame(rows)
    st.dataframe(graph, width="stretch", hide_index=True)
    st.download_button(
        "下载 CSV",
        data=csv_bytes(graph),
        file_name="graph_summary.csv",
        mime="text/csv",
        key="dl_summary",
        width="stretch",
    )
    _caption(graph, summary.get("query_ms"), unit="项")
    if not summary.get("nodes"):
        st.warning(
            "当前图谱为空：请先导入数据（Node1 任务或其它数据源），"
            "再回到本页点击“刷新状态”。空图谱下其余按钮也不会报错，只会给出空结果提示。"
        )


# ---------------------------------------------------------------- ② 多层归集


def render_fan_in(payload: dict) -> None:
    df: pd.DataFrame = payload.get("df", empty_frame(graph_service.FAN_IN_COLUMNS))
    if not df.empty:
        st.caption(
            "规则：24 小时内 ≥4 个不同上游账户汇入，且金额离散系数 ≤0.15（水房归集特征）。"
        )
    _table(
        df,
        graph_service.FAN_IN_COLUMNS,
        "fan_in.csv",
        "dl_fan_in",
        "未命中多层归集账户：当前图谱里没有满足“24 小时内 ≥4 个上游 + 金额接近”的账户。",
    )
    _caption(df, payload.get("elapsed_ms"))


# ---------------------------------------------------------------- ③ 环形转账


def render_rings(payload: dict) -> None:
    df: pd.DataFrame = payload.get("df", empty_frame(graph_service.RING_COLUMNS))
    if not df.empty:
        st.caption(
            "规则：3~6 跳闭环，时间严格递增，金额逐跳衰减 0~10%；"
            "“环路金额差”= 环内最大单跳金额 − 最小单跳金额。"
        )
    columns = [column for column in graph_service.RING_COLUMNS if column != "hop_amounts"]
    _table(
        df,
        columns,
        "rings.csv",
        "dl_rings",
        "未命中环形转账链：当前图谱里没有满足“时间递增 + 金额衰减”的闭环。",
    )
    for index, row in df.head(6).iterrows():
        st.markdown(f"- `{row.get('chain', '')}`（{row.get('length', '—')} 跳）")
    _caption(df, payload.get("elapsed_ms"), unit="条环")


# ---------------------------------------------------------------- ④ 快进快出


def render_fast_io(payload: dict) -> None:
    df: pd.DataFrame = payload.get("df", empty_frame(graph_service.FAST_IO_COLUMNS))
    if not df.empty:
        st.caption(
            "规则：收款后 48 小时内转出 ≥95% 金额，且账户总交易笔数 ≤8（卡农过渡账户特征，辅助证据）。"
        )
    _table(
        df,
        graph_service.FAST_IO_COLUMNS,
        "fast_io.csv",
        "dl_fast_io",
        "未命中快进快出账户：当前图谱里没有满足“48 小时内转出 ≥95% 且交易笔数少”的账户。",
    )
    _caption(df, payload.get("elapsed_ms"))


# ---------------------------------------------------------------- ⑤ 账户资金往来


def _flow_table(df: pd.DataFrame, file_name: str, key: str, empty_text: str) -> None:
    columns = graph_service.FLOW_COLUMNS
    st.dataframe(
        display_frame(head(df, 200), columns),
        width="stretch",
        hide_index=True,
        height=min(38 + 35 * max(len(df), 1), 420),
    )
    st.download_button(
        "下载 CSV",
        data=csv_bytes(df, columns),
        file_name=file_name,
        mime="text/csv",
        key=key,
        width="stretch",
    )
    if df.empty:
        st.info(empty_text)


def build_account_figure(account: str, flows: dict):
    """简化资金图：中心账户 + 上游（左）+ 下游（右），边标注金额、悬停显示时间。"""
    import plotly.graph_objects as go

    edges: pd.DataFrame = flows.get("edges", empty_frame(["src", "dst", "amount", "time"]))
    upstream: list[dict] = []
    downstream: list[dict] = []
    if not edges.empty:
        for row in edges.to_dict(orient="records"):
            src, dst = str(row.get("src")), str(row.get("dst"))
            try:
                amount = float(row.get("amount") or 0)
            except (TypeError, ValueError):
                amount = 0.0
            item = {
                "account": src if dst == account else dst,
                "amount": amount,
                "time": str(row.get("time") or ""),
            }
            if dst == account:
                upstream.append(item)
            elif src == account:
                downstream.append(item)

    def merge(items: list[dict]) -> list[dict]:
        merged: dict[str, dict] = {}
        for item in items:
            entry = merged.setdefault(
                item["account"], {"account": item["account"], "amount": 0.0, "time": ""}
            )
            entry["amount"] += item["amount"]
            entry["time"] = max(entry["time"], item["time"])
        return sorted(merged.values(), key=lambda entry: entry["amount"], reverse=True)

    upstream = merge(upstream)
    downstream = merge(downstream)
    truncated_up = max(0, len(upstream) - MAX_NODES_PER_SIDE)
    truncated_down = max(0, len(downstream) - MAX_NODES_PER_SIDE)
    upstream = upstream[:MAX_NODES_PER_SIDE]
    downstream = downstream[:MAX_NODES_PER_SIDE]

    figure = go.Figure()
    max_amount = max([entry["amount"] for entry in upstream + downstream] + [1.0])

    def positions(items: list[dict], side: str) -> list[tuple[float, float]]:
        count = len(items)
        if count == 0:
            return []
        y_values = [1.0 - 2.0 * index / max(count - 1, 1) for index in range(count)]
        x_value = -1.9 if side == "left" else 1.9
        return [(x_value, y) for y in y_values]

    for side, items in (("left", upstream), ("right", downstream)):
        for (x, y), item in zip(positions(items, side), items):
            width = 1.2 + 4.0 * (item["amount"] / max_amount if max_amount else 0)
            figure.add_trace(
                go.Scatter(
                    x=[0, x] if side == "left" else [0, x],
                    y=[0, y],
                    mode="lines",
                    line={"width": width, "color": "rgba(56,189,248,0.55)" if side == "left" else "rgba(251,191,36,0.60)"},
                    hoverinfo="text",
                    text=[
                        f"{account} → {item['account']}" if side == "right" else f"{item['account']} → {account}",
                        f"金额 {item['amount']:,.2f}<br>时间 {item['time'] or '—'}",
                    ],
                    showlegend=False,
                )
            )
            label = item["account"] if len(item["account"]) <= 18 else item["account"][:17] + "…"
            figure.add_annotation(
                x=(0 + x) / 2,
                y=(0 + y) / 2,
                text=f"{item['amount']:,.0f}",
                showarrow=False,
                font={"size": 10, "color": "#cbd5e1"},
            )
            figure.add_trace(
                go.Scatter(
                    x=[x],
                    y=[y],
                    mode="markers+text",
                    marker={
                        "size": 16,
                        "color": "#0f172a",
                        "line": {"width": 2, "color": "#a78bfa" if side == "left" else "#fbbf24"},
                    },
                    text=[label],
                    textposition="middle left" if side == "left" else "middle right",
                    textfont={"size": 10, "color": "#cbd5e1"},
                    hovertext=[
                        f"{'上游' if side == 'left' else '下游'} {item['account']}<br>"
                        f"累计金额 {item['amount']:,.2f}<br>最近时间 {item['time'] or '—'}"
                    ],
                    hoverinfo="text",
                    showlegend=False,
                )
            )

    figure.add_trace(
        go.Scatter(
            x=[0],
            y=[0],
            mode="markers+text",
            marker={"size": 30, "color": "#38bdf8", "line": {"width": 3, "color": "#e0f2fe"}},
            text=[account],
            textposition="top center",
            textfont={"size": 13, "color": "#e0f2fe"},
            hovertext=[f"中心账户 {account}<br>入账 {len(upstream)} 个上游 · 出账 {len(downstream)} 个下游"],
            hoverinfo="text",
            showlegend=False,
        )
    )

    figure.update_layout(
        height=440,
        margin={"l": 20, "r": 20, "t": 30, "b": 20},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis={"visible": False, "range": [-2.6, 2.6]},
        yaxis={"visible": False, "range": [-1.25, 1.25]},
        showlegend=False,
        hoverlabel={"bgcolor": "#0f172a", "font": {"color": "#e2e8f0"}},
    )
    if truncated_up or truncated_down:
        figure.add_annotation(
            x=0,
            y=-1.18,
            text=f"为可读性最多各显示 {MAX_NODES_PER_SIDE} 个对手账户（另有上游 {truncated_up} / 下游 {truncated_down} 个未画）",
            showarrow=False,
            font={"size": 10, "color": "#94a3b8"},
        )
    return figure


def render_account(payload: dict) -> None:
    suspects: pd.DataFrame = payload.get("suspects", empty_frame(graph_service.SUSPECT_COLUMNS))
    if suspects.empty:
        st.info(
            "当前图谱没有命中规则的可疑账户，无法选择；"
            "请先运行“多层归集 / 环形转账 / 快进快出”确认图谱里是否有可疑结构。"
        )
        return

    st.caption("可疑账户来自三类规则的并集；选择后查看它的一笔笔入账 / 出账。")
    options = [str(item) for item in suspects["account"].tolist()]
    source_map = {
        str(row["account"]): str(row.get("sources") or "")
        for row in suspects.to_dict(orient="records")
    }
    account = st.selectbox(
        "选择可疑账户",
        options,
        format_func=lambda value: f"{value}（{source_map.get(value, '—')}）",
        key="account_choice",
    )

    flows = payload.get("flows", {}).get(account)
    if flows is None:
        with st.spinner(f"正在查询 {account} 的资金往来……"):
            flows = graph_service.account_flows(
                payload["client"], account, limit=int(payload.get("flow_limit", 200))
            )
        payload.setdefault("flows", {})[account] = flows
        payload["elapsed_ms"] = flows.get("elapsed_ms")

    inbound = flows["inbound"]
    outbound = flows["outbound"]
    left, right = st.columns(2)
    with left:
        theme.section("入账明细", "时间 · 付款账号 · 金额 · 摘要")
        _flow_table(
            inbound,
            f"transactions_{account}_inbound.csv",
            "dl_account_in",
            "该账户没有入账记录。",
        )
    with right:
        theme.section("出账明细", "时间 · 收款账号 · 金额 · 摘要")
        _flow_table(
            outbound,
            f"transactions_{account}_outbound.csv",
            "dl_account_out",
            "该账户没有出账记录。",
        )

    st.caption(
        f"入账 {len(inbound)} 笔 · 出账 {len(outbound)} 笔"
        + (f" · 查询耗时 {flows.get('elapsed_ms')} ms" if flows.get("elapsed_ms") is not None else "")
    )

    theme.section("简化资金图", "中心账户 · 上游 · 下游；边上的数字是累计金额，悬停可看时间")
    if flows["edges"].empty:
        st.info("该账户在图谱中没有任何转账关系。")
    else:
        st.plotly_chart(build_account_figure(account, flows), width="stretch")


# ---------------------------------------------------------------- ⑥ 导出证据


def render_export(payload: dict) -> None:
    if payload.get("error"):
        st.error(payload["error"])
        return
    st.success(
        f"已导出 {len(payload.get('files', []))} 个文件到 `platforms/node3_graph/exports/`"
        f"（{payload.get('generated_at', '')}）"
    )
    files = payload.get("files", [])
    if files:
        table = pd.DataFrame(
            [
                {
                    "文件": item["name"],
                    "大小(KB)": round(item["bytes"] / 1024, 1),
                    "生成时间": item.get("mtime", ""),
                }
                for item in files
            ]
        )
        st.dataframe(table, width="stretch", hide_index=True)

        st.caption("也可以直接从页面下载这些证据文件：")
        columns = st.columns(3)
        for index, item in enumerate(files):
            try:
                data = export_service.file_bytes(item["name"])
            except Exception:  # noqa: BLE001
                continue
            mime = "text/csv" if item["name"].endswith(".csv") else (
                "application/json" if item["name"].endswith(".json") else "text/html"
            )
            columns[index % 3].download_button(
                item["name"],
                data=data,
                file_name=item["name"],
                mime=mime,
                key=f"dl_export_{index}",
                width="stretch",
            )

    errors = payload.get("errors") or []
    if errors:
        st.warning("以下文件导出失败（其余文件已正常写出）：\n\n" + "\n".join(f"- {item}" for item in errors))
    if payload.get("html_note"):
        st.caption(payload["html_note"])

    if payload.get("transaction_accounts"):
        st.caption(
            "transactions_*.csv 覆盖账户："
            + "、".join(payload["transaction_accounts"])
            + f"（最多导出入 {export_service.MAX_ACCOUNT_EXPORTS} 个）"
        )

    theme.section("导出内容说明")
    st.markdown(
        "- `graph_summary.json`：图谱规模、三类规则计数、可疑账户与阈值（不含密码）；\n"
        "- `suspects.csv`：可疑账户与命中规则；\n"
        "- `rings.csv` / `fast_io.csv`：环形链与快进快出明细；\n"
        "- `transactions_<account>.csv`：每个可疑账户的入账 / 出账合并明细；\n"
        "- 可选 `account_<account>_flow.html`：Plotly 资金图（不依赖 kaleido）。"
    )
