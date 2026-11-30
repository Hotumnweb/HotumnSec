# -*- coding: utf-8 -*-
"""自然语言查询面板：中文目标 → 只读 Cypher → pandas 表格 + CSV。

只读保证：
- Cypher 由 ``nl2cypher.translate()`` 生成，内部再用 ``assert_readonly`` 二次校验；
- 执行走 ``GraphClient.run()``（应用层拦截 + 数据库 READ 事务）；
- 平台自身没有任何写 Cypher，清理数据请用 ``clean.cmd``。
"""

from __future__ import annotations

import time

import pandas as pd
import streamlit as st

import graph_service
import nl2cypher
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
    "total_amount": "累计金额",
    "accounts": "账户数",
    "transfers": "转账边数",
    "upstream_count": "上游数量",
    "amount_cv": "金额离散系数",
    "window_start": "窗口开始",
    "window_end": "窗口结束",
    "length": "跳数",
    "chain": "环路",
    "accounts_list": "链路账户",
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


def _execute(result: dict, client) -> tuple[pd.DataFrame, dict | None]:
    algorithm = result.get("algorithm")
    if algorithm == "rings":
        return graph_service.find_circular_loops(client), None
    if algorithm == "suspects":
        fan_in = graph_service.find_fan_in(client)
        rings = graph_service.find_circular_loops(client)
        fast_io = graph_service.find_fast_in_fast_out(client)
        return graph_service.suspect_accounts(client, fan_in, rings, fast_io), None
    response = client.run(result["cypher"], result["params"])
    if response["rows"]:
        df = pd.DataFrame(response["rows"])
    else:
        df = empty_frame(response["columns"] or [])
    return df, response


def _run(goal: str, client, cfg: dict) -> None:
    started = time.perf_counter()
    try:
        result = nl2cypher.translate(goal, limit=int(cfg.get("table_rows", 200)))
    except Exception as exc:  # noqa: BLE001
        st.session_state["nl_result"] = {
            "ok": False,
            "explain": f"转换失败：{describe_exception(exc)}",
        }
        return

    if not result["ok"]:
        st.session_state["nl_result"] = {"ok": False, "explain": result["explain"]}
        return

    try:
        df, response = _execute(result, client)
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

    st.caption(
        "示例：" + " ｜ ".join(nl2cypher.EXAMPLES[:3]) + " …… 更多问法见下方折叠区。"
    )
    st.text_area(
        "用一句话描述查询目标",
        key="nl_goal",
        height=88,
        placeholder="例如：找出转入金额最多的前 10 个账户",
    )
    action_columns = st.columns([1.2, 1, 3.6])
    run_clicked = action_columns[0].button("转换并执行", key="nl_run", type="primary", width="stretch")
    clear_clicked = action_columns[1].button("清空结果", key="nl_clear", width="stretch")
    if clear_clicked:
        st.session_state.pop("nl_result", None)

    with st.expander("可用问法示例（覆盖规模 / 账户 / 金额 / 时间 / 归集 / 环链 / 快进快出 / Top N）", expanded=False):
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

    st.success(f"识别意图：{result['intent']} · {result['explain']}")
    if result.get("algorithm"):
        st.caption("说明：该目标由平台内置图算法（环检测 / 规则并集）完成，不是单条 Cypher。")
    else:
        st.markdown("**生成的只读 Cypher**")
        st.code(result["cypher"], language="cypher")
        if result.get("params"):
            st.caption("参数：" + "，".join(f"{key}={value}" for key, value in result["params"].items()))

    if response is not None:
        st.caption(
            f"返回 {len(df)} 行 · 查询耗时 {response.get('elapsed_ms')} ms"
            + ("（已截断到上限）" if response.get("truncated") else "")
        )
    else:
        st.caption(f"返回 {len(df)} 行（平台内置算法）")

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
