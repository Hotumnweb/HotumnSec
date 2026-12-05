# -*- coding: utf-8 -*-
"""Cypher 查询面板：8 条只读查询，复制到 Neo4j Browser 直接出图。

账号不写死：渲染时按当前图谱实时选出
- 归集核心（入账笔数最多）
- 四跳闭环里的真实账户链
- 重点账户（优先闭环起点，否则入账最多）
- 扩散账户（出账笔数最多）
再把选出的 id 填进查询；图谱为空/查询失败时退回不含具体账号的通用写法，仍然能直接画图。
"""

from __future__ import annotations

import time

import streamlit as st

import theme

_CACHE_SECONDS = 300


def _first_row(client, cypher: str) -> dict:
    try:
        rows = client.run(cypher, limit=1)["rows"]
        return rows[0] if rows else {}
    except Exception:  # noqa: BLE001 - 查询失败时退回通用写法
        return {}


def _resolve_accounts(client) -> dict:
    cached = st.session_state.get("cypher_accounts")
    now = time.time()
    if cached and now - float(cached.get("at") or 0) < _CACHE_SECONDS:
        return cached.get("data") or {}

    hub_row = _first_row(
        client,
        "MATCH (a:Account)<-[r:TRANSFER]-() "
        "RETURN a.id AS id, count(r) AS c ORDER BY c DESC LIMIT 1",
    )
    ring_row = _first_row(
        client,
        "MATCH (a:Account)-[:TRANSFER]->(b:Account)-[:TRANSFER]->(c:Account)"
        "-[:TRANSFER]->(d:Account)-[:TRANSFER]->(a) "
        "RETURN a.id AS a, b.id AS b, c.id AS c, d.id AS d LIMIT 1",
    )
    out_row = _first_row(
        client,
        "MATCH (a:Account)-[r:TRANSFER]->() "
        "RETURN a.id AS id, count(r) AS c ORDER BY c DESC LIMIT 1",
    )

    hub = str(hub_row.get("id") or "")
    spread = str(out_row.get("id") or "")
    ring = {
        "a": str(ring_row.get("a") or ""),
        "b": str(ring_row.get("b") or ""),
        "c": str(ring_row.get("c") or ""),
        "d": str(ring_row.get("d") or ""),
    }
    if not all(ring.values()):
        ring = {}
    focus = ring.get("a") or hub

    data = {"hub": hub, "ring": ring, "focus": focus, "spread": spread}
    st.session_state["cypher_accounts"] = {"at": now, "data": data}
    return data


def _account_filter(account_id: str) -> str:
    safe = str(account_id).replace("\\", "\\\\").replace("'", "\\'")
    return f"{{id:'{safe}'}}"


def _items(client) -> list[dict]:
    accounts = _resolve_accounts(client)
    hub = accounts.get("hub") or ""
    ring = accounts.get("ring") or {}
    focus = accounts.get("focus") or ""
    spread = accounts.get("spread") or ""

    items: list[dict] = []

    items.append(
        {
            "tab": "全局规模",
            "code": (
                "MATCH (a:Account)\n"
                "WITH count(a) AS accounts\n"
                "MATCH ()-[r:TRANSFER]->()\n"
                "RETURN accounts, count(r) AS transfers;"
            ),
            "note": "当前图谱的总体规模。每个节点是账户，每条边是一笔转账。",
        }
    )

    items.append(
        {
            "tab": "资金网络",
            "code": (
                "MATCH p=(a:Account)-[:TRANSFER]->(b:Account)\n"
                "RETURN p\n"
                "LIMIT 100;"
            ),
            "note": "先看整体资金网络的连边形态；限制 100 条，避免浏览器卡顿。",
        }
    )

    if hub:
        items.append(
            {
                "tab": "多层归集",
                "code": (
                    f"MATCH p=(up:Account)-[r:TRANSFER]->(hub:Account {_account_filter(hub)})\n"
                    "RETURN p, r.amount AS amount, r.time AS time\n"
                    "ORDER BY time\n"
                    "LIMIT 30;"
                ),
                "note": f"归集核心 {hub}：多个上游账户向它汇入、金额接近，典型的归集结构。",
            }
        )
    else:
        items.append(
            {
                "tab": "多层归集",
                "code": (
                    "MATCH p=(up:Account)-[r:TRANSFER]->(hub:Account)\n"
                    "RETURN p, r.amount AS amount, r.time AS time\n"
                    "ORDER BY time\n"
                    "LIMIT 30;"
                ),
                "note": "多个上游账户向核心账户汇入、金额接近，典型的归集结构。",
            }
        )

    if ring:
        a, b, c, d = ring["a"], ring["b"], ring["c"], ring["d"]
        items.append(
            {
                "tab": "环形转账",
                "code": (
                    f"MATCH p=(a:Account {_account_filter(a)})\n"
                    "        -[:TRANSFER]->(b:Account)\n"
                    "        -[:TRANSFER]->(c:Account)\n"
                    "        -[:TRANSFER]->(d:Account)\n"
                    "        -[:TRANSFER]->(a)\n"
                    "RETURN p\n"
                    "LIMIT 10;"
                ),
                "note": (
                    f"四跳闭环：{a} → {b} → {c} → {d} → {a}。"
                    "资金绕一圈回到起点，时间递增、金额递减。"
                ),
            }
        )
    else:
        items.append(
            {
                "tab": "环形转账",
                "code": (
                    "MATCH p=(a:Account)-[:TRANSFER]->(b:Account)\n"
                    "        -[:TRANSFER]->(c:Account)\n"
                    "        -[:TRANSFER]->(d:Account)\n"
                    "        -[:TRANSFER]->(a)\n"
                    "RETURN p\n"
                    "LIMIT 10;"
                ),
                "note": "资金绕一圈回到起点，时间递增、金额递减，是强规则证据。",
            }
        )

    items.append(
        {
            "tab": "快进快出",
            "code": (
                "MATCH p=(up:Account)-[r1:TRANSFER]->(m:Account)-[r2:TRANSFER]->(down:Account)\n"
                "WHERE m.id <> up.id\n"
                "  AND m.id <> down.id\n"
                "  AND datetime(r2.time) >= datetime(r1.time)\n"
                "  AND datetime(r2.time) <= datetime(r1.time) + duration({hours: 48})\n"
                "  AND r2.amount >= r1.amount * 0.95\n"
                "  AND coalesce(m.tx_count, 0) <= 8\n"
                "RETURN p,\n"
                "       m.id AS account,\n"
                "       r1.amount AS in_amount,\n"
                "       r2.amount AS out_amount,\n"
                "       r1.time AS in_time,\n"
                "       r2.time AS out_time\n"
                "ORDER BY out_amount DESC\n"
                "LIMIT 20;"
            ),
            "note": "中间账户收到钱后 48 小时内转出 95% 以上，而且账户本身交易笔数少，属于过渡账户。",
        }
    )

    if focus:
        items.append(
            {
                "tab": "二跳展开",
                "code": (
                    f"MATCH p=(a:Account {_account_filter(focus)})-[r:TRANSFER*1..2]-(b:Account)\n"
                    "RETURN p\n"
                    "LIMIT 40;"
                ),
                "note": f"从重点账户 {focus} 向外展开两跳，核对它和哪些账户有直接或间接往来。",
            }
        )
    else:
        items.append(
            {
                "tab": "二跳展开",
                "code": (
                    "MATCH p=(a:Account)-[r:TRANSFER*1..2]-(b:Account)\n"
                    "RETURN p\n"
                    "LIMIT 40;"
                ),
                "note": "从一个重点账户向外展开两跳，核对它和哪些账户有直接或间接往来。",
            }
        )

    if spread:
        items.append(
            {
                "tab": "扩散账户",
                "code": (
                    f"MATCH p=(src:Account {_account_filter(spread)})-[:TRANSFER]->(b:Account)\n"
                    "RETURN p, b.id AS receiver\n"
                    "LIMIT 30;"
                ),
                "note": f"账户 {spread} 向下游多个账户拆账，属于扩散型结构。",
            }
        )
    else:
        items.append(
            {
                "tab": "扩散账户",
                "code": (
                    "MATCH p=(src:Account)-[:TRANSFER]->(b:Account)\n"
                    "RETURN p, b.id AS receiver\n"
                    "LIMIT 30;"
                ),
                "note": "账户向下游多个账户拆账，属于扩散型结构。",
            }
        )

    items.append(
        {
            "tab": "入账 Top",
            "code": (
                "MATCH (a:Account)<-[r:TRANSFER]-()\n"
                "RETURN a.id AS account, count(r) AS inflow_count\n"
                "ORDER BY inflow_count DESC\n"
                "LIMIT 10;"
            ),
            "note": "按入账笔数排序，快速找到可能的归集核心。",
        }
    )

    return items


def render(client) -> None:
    theme.section("Cypher 查询", "复制语句到 Neo4j Browser 执行，可直接查看关系图")

    items = _items(client)
    tabs = st.tabs([item["tab"] for item in items])
    for tab, item in zip(tabs, items):
        with tab:
            st.code(item["code"], language="cypher")
            st.caption(item["note"])
