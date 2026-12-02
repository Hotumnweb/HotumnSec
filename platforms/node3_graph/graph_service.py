# -*- coding: utf-8 -*-
"""图分析查询服务：六个预设功能背后的只读查询。

数据模型（与 Node1 保持一致）：
    (:Account {id, tx_count})
    (:Account)-[:TRANSFER {amount, time, summary}]->(:Account)

规则来源：复用 ``tools/graph_query.py`` 的阈值与 Cypher，但本平台独立实现，
不 import Node1 模块、不修改 Node1 代码：
- 多层归集：24 小时内 ≥4 个上游账户汇入，金额离散系数 ≤0.15；
- 环形转账：3~6 跳闭环，时间严格递增，金额逐跳衰减 0~10%；
- 快进快出：收款后 48 小时内转出 ≥95%，且账户总交易笔数 ≤8。

所有函数只返回 DataFrame / dict，空结果返回带列名的空表，不抛异常。
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime

import pandas as pd

from dataframes import add_end_window, coerce, empty_frame, frame

# ---------------------------------------------------------------- 阈值（可在页面调整）

FAN_IN_DEFAULTS = {"window_hours": 24, "min_upstream": 4, "max_cv": 0.15, "limit": 50}
RING_DEFAULTS = {
    "min_length": 3,
    "max_length": 6,
    "span_days": 7,
    "ratio_lo": 0.90,
    "ratio_hi": 1.10,
    "limit": 20,
}
FAST_IO_DEFAULTS = {"window_hours": 48, "ratio": 0.95, "max_account_tx": 8, "limit": 50}

SUMMARY_COLUMNS = ["accounts", "transfers"]
FAN_IN_COLUMNS = ["account", "upstream_count", "inflow", "amount_cv", "window_start", "window_end"]
RING_COLUMNS = [
    "accounts",
    "chain",
    "length",
    "amount",
    "start_time",
    "end_time",
    "amount_gap",
    "span_hours",
    "hop_amounts",
]
FAST_IO_COLUMNS = ["account", "hit_count", "outflow", "total_tx"]
FLOW_COLUMNS = ["time", "counterparty", "amount", "summary"]
SUSPECT_COLUMNS = ["account", "sources"]


# ---------------------------------------------------------------- ① 图谱规模


def graph_summary(client) -> dict:
    """统计图谱规模：通用节点/关系总数 + 账户/转账数量（若存在该模型）。"""
    started = datetime.now()
    try:
        nodes_result = client.run("MATCH (n) RETURN count(n) AS nodes", limit=1)
        rels_result = client.run("MATCH ()-[r]->() RETURN count(r) AS relationships", limit=1)
    except Exception:
        raise
    nodes = int((nodes_result["rows"][0]["nodes"] if nodes_result["rows"] else 0) or 0)
    relationships = int(
        (rels_result["rows"][0]["relationships"] if rels_result["rows"] else 0) or 0
    )

    accounts = 0
    transfers = 0
    try:
        account_rows = client.run("MATCH (n:Account) RETURN count(n) AS c", limit=1)["rows"]
        accounts = int((account_rows[0]["c"] if account_rows else 0) or 0)
    except Exception:  # noqa: BLE001 - 没有 Account 标签时按 0 处理
        accounts = 0
    try:
        transfer_rows = client.run("MATCH ()-[r:TRANSFER]->() RETURN count(r) AS c", limit=1)["rows"]
        transfers = int((transfer_rows[0]["c"] if transfer_rows else 0) or 0)
    except Exception:  # noqa: BLE001
        transfers = 0

    return {
        "nodes": nodes,
        "relationships": relationships,
        "accounts": accounts,
        "transfers": transfers,
        "elapsed_ms": round((datetime.now() - started).total_seconds() * 1000, 1),
        "query_ms": round(
            nodes_result["elapsed_ms"]
            + rels_result["elapsed_ms"],
            1,
        ),
    }


# ---------------------------------------------------------------- ② 多层归集


_FAN_IN_CYPHER = """
MATCH (up:Account)-[r:TRANSFER]->(hub:Account)
WITH hub, collect({sender: up.id, t: datetime(r.time), amount: r.amount}) AS transfers
WHERE size(transfers) >= $min_upstream
UNWIND transfers AS anchor
WITH hub, anchor,
     [x IN transfers
      WHERE x.t >= anchor.t
        AND x.t <= anchor.t + duration({hours: $window_hours})] AS window_rows
WHERE size(window_rows) >= $min_upstream
UNWIND window_rows AS row
WITH hub,
     anchor.t AS window_start,
     count(DISTINCT row.sender) AS upstream_count,
     sum(row.amount) AS inflow,
     avg(row.amount) AS mean_amount,
     stDev(row.amount) AS sd_amount
WHERE upstream_count >= $min_upstream
  AND mean_amount > 0
  AND sd_amount / mean_amount <= $max_cv
RETURN hub.id AS account,
       window_start,
       upstream_count,
       round(inflow, 2) AS inflow,
       round(sd_amount / mean_amount, 4) AS amount_cv
ORDER BY upstream_count DESC, inflow DESC
LIMIT 1000
"""


def find_fan_in(client, **kwargs) -> pd.DataFrame:
    """多层归集 Top N：同一账户命中多个窗口时取上游最多的那个。"""
    params = dict(FAN_IN_DEFAULTS)
    params.update({key: value for key, value in kwargs.items() if key in params})
    result = client.run(_FAN_IN_CYPHER, params, limit=1000)
    best: dict[str, dict] = {}
    for record in result["rows"]:
        account = str(record.get("account") or "")
        if not account:
            continue
        current = best.get(account)
        if current is None or (record.get("upstream_count") or 0) > (
            current.get("upstream_count") or 0
        ):
            best[account] = record
    ordered = sorted(
        best.values(),
        key=lambda item: (item.get("upstream_count") or 0, item.get("inflow") or 0),
        reverse=True,
    )
    df = frame(FAN_IN_COLUMNS[:-1], ordered)
    df = coerce(df)
    df = add_end_window(df, "window_start", params["window_hours"])
    return df.head(int(params["limit"])) if not df.empty else frame(FAN_IN_COLUMNS, [])


# ---------------------------------------------------------------- ③ 环形转账


def _parse_time(value) -> int | None:
    """把 ``r.time`` 解析为 Unix 秒；兼容 ISO 与 “YYYY-MM-DD HH:MM:SS”，失败返回 None。"""
    text = str(value or "").strip()
    if not text:
        return None
    candidates = [text, text.replace(" ", "T")]
    if text.endswith("Z"):
        candidates.append(text[:-1] + "+00:00")
    for candidate in candidates:
        try:
            return int(datetime.fromisoformat(candidate).timestamp())
        except ValueError:
            continue
    try:
        return int(pd.to_datetime(text, errors="coerce").timestamp())
    except Exception:  # noqa: BLE001
        return None


def load_edges(client) -> list[tuple[str, str, float, str]]:
    """读取全部转账边，供环形链检测使用（一条只读查询）。"""
    result = client.run(
        """
        MATCH (a:Account)-[r:TRANSFER]->(b:Account)
        RETURN a.id AS src, b.id AS dst, r.amount AS amount, r.time AS time
        """
    )
    edges: list[tuple[str, str, float, str]] = []
    for record in result["rows"]:
        try:
            amount = float(record.get("amount") or 0)
        except (TypeError, ValueError):
            amount = 0.0
        src = str(record.get("src") or "")
        dst = str(record.get("dst") or "")
        if not src or not dst:
            continue
        edges.append((src, dst, amount, str(record.get("time") or "")))
    return edges


def _cycle_details(adj: dict, nodes: list[str]) -> dict | None:
    """按时间顺序沿环取每一跳 (时间, 金额)，返回金额、起止时间与金额差。"""
    hops: list[tuple[int, float]] = []
    last_time: int | None = None
    for index, node in enumerate(nodes):
        next_node = nodes[(index + 1) % len(nodes)]
        edge = None
        for timestamp, dst, amount in adj.get(node, ()):
            if dst == next_node and (last_time is None or timestamp > last_time):
                edge = (timestamp, amount)
                break
        if edge is None:
            return None
        hops.append(edge)
        last_time = edge[0]
    amounts = [amount for _timestamp, amount in hops]
    return {
        "amount": round(max(amounts), 2),
        "amount_gap": round(max(amounts) - min(amounts), 2),
        "hop_amounts": [round(amount, 2) for amount in amounts],
        "start_ts": hops[0][0],
        "end_ts": hops[-1][0],
        "span_hours": round((hops[-1][0] - hops[0][0]) / 3600, 2),
    }


def _ts_text(timestamp: int | None) -> str:
    if timestamp is None:
        return "—"
    return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")


def find_circular_loops(client, **kwargs) -> pd.DataFrame:
    """环形转账链：3~6 跳、时间递增、金额逐跳衰减 0~10% 的闭环。"""
    params = dict(RING_DEFAULTS)
    params.update({key: value for key, value in kwargs.items() if key in params})

    adj: dict[str, list[tuple[int, str, float]]] = defaultdict(list)
    for src, dst, amount, time_text in load_edges(client):
        timestamp = _parse_time(time_text)
        if timestamp is None or amount <= 0:
            continue
        adj[src].append((timestamp, dst, amount))
    for edges in adj.values():
        edges.sort()

    span_seconds = int(params["span_days"]) * 24 * 3600
    min_length = int(params["min_length"])
    max_length = int(params["max_length"])
    ratio_lo = float(params["ratio_lo"])
    ratio_hi = float(params["ratio_hi"])
    found: dict[tuple, list[str]] = {}

    def canonical(path: list[str]) -> tuple:
        return min(tuple(path[index:] + path[:index]) for index in range(len(path)))

    for start in list(adj):
        path = [start]
        path_set = {start}

        def dfs(node: str, last_amount: float, last_time: int, first_time: int) -> None:
            for timestamp, nxt, amount in adj.get(node, ()):
                if timestamp <= last_time:
                    continue
                if timestamp - first_time > span_seconds:
                    break
                if not (ratio_lo * last_amount <= amount <= ratio_hi * last_amount):
                    continue
                if nxt == start:
                    if len(path) >= min_length:
                        found.setdefault(canonical(path), list(path))
                    continue
                if nxt in path_set or len(path) >= max_length:
                    continue
                path.append(nxt)
                path_set.add(nxt)
                dfs(nxt, amount, timestamp, first_time)
                path.pop()
                path_set.remove(nxt)

        for timestamp, nxt, amount in adj[start]:
            if nxt == start:
                continue
            path.append(nxt)
            path_set.add(nxt)
            dfs(nxt, amount, timestamp, timestamp)
            path.pop()
            path_set.remove(nxt)

    records: list[dict] = []
    for nodes in found.values():
        detail = _cycle_details(adj, nodes)
        if detail is None:
            continue
        records.append(
            {
                "accounts": nodes,
                "chain": " → ".join(nodes + [nodes[0]]),
                "length": len(nodes),
                "amount": detail["amount"],
                "start_time": _ts_text(detail["start_ts"]),
                "end_time": _ts_text(detail["end_ts"]),
                "amount_gap": detail["amount_gap"],
                "span_hours": detail["span_hours"],
                "hop_amounts": detail["hop_amounts"],
            }
        )
    if not records:
        return frame(RING_COLUMNS, [])
    records.sort(key=lambda item: item["amount"], reverse=True)
    df = frame(RING_COLUMNS, records)
    df = coerce(df)
    return df.head(int(params["limit"])) if not df.empty else frame(RING_COLUMNS, [])


# ---------------------------------------------------------------- ④ 快进快出


_FAST_IO_CYPHER = """
MATCH (a:Account)-[r1:TRANSFER]->(b:Account)-[r2:TRANSFER]->(c:Account)
WHERE a <> c
  AND datetime(r2.time) >= datetime(r1.time)
  AND datetime(r2.time) <= datetime(r1.time) + duration({hours: $window_hours})
  AND r2.amount >= r1.amount * $ratio
  AND coalesce(b.tx_count, 0) <= $max_account_tx
RETURN b.id AS account,
       count(*) AS hit_count,
       round(sum(r2.amount), 2) AS outflow,
       coalesce(b.tx_count, 0) AS total_tx
ORDER BY hit_count DESC, outflow DESC
LIMIT $limit
"""


def find_fast_in_fast_out(client, **kwargs) -> pd.DataFrame:
    """快进快出：收款后 N 小时内转出 ≥ratio，且账户总交易笔数较少。"""
    params = dict(FAST_IO_DEFAULTS)
    params.update({key: value for key, value in kwargs.items() if key in params})
    result = client.run(_FAST_IO_CYPHER, params, limit=int(params["limit"]))
    df = frame(FAST_IO_COLUMNS, result["rows"])
    return coerce(df)


# ---------------------------------------------------------------- ⑤ 账户资金往来


_INBOUND_CYPHER = """
MATCH (src:Account)-[r:TRANSFER]->(a:Account {id: $account})
RETURN r.time AS time, src.id AS counterparty, r.amount AS amount, r.summary AS summary
ORDER BY r.time DESC
LIMIT $limit
"""

_OUTBOUND_CYPHER = """
MATCH (a:Account {id: $account})-[r:TRANSFER]->(dst:Account)
RETURN r.time AS time, dst.id AS counterparty, r.amount AS amount, r.summary AS summary
ORDER BY r.time DESC
LIMIT $limit
"""

_NEIGHBOR_EDGE_CYPHER = """
MATCH (a:Account {id: $account})-[r:TRANSFER]-(b:Account)
RETURN startNode(r).id AS src, endNode(r).id AS dst, r.amount AS amount, r.time AS time
ORDER BY r.time DESC
LIMIT $limit
"""


def account_flows(client, account: str, limit: int = 200) -> dict:
    """指定账户的入账 / 出账两张表 + 1 跳资金图数据。"""
    account = str(account or "").strip()
    if not account:
        return {
            "account": "",
            "inbound": frame(FLOW_COLUMNS, []),
            "outbound": frame(FLOW_COLUMNS, []),
            "edges": pd.DataFrame(columns=["src", "dst", "amount", "time"]),
        }
    inbound = client.run(_INBOUND_CYPHER, {"account": account, "limit": int(limit)})
    outbound = client.run(_OUTBOUND_CYPHER, {"account": account, "limit": int(limit)})
    edges = client.run(_NEIGHBOR_EDGE_CYPHER, {"account": account, "limit": int(limit) * 2})
    return {
        "account": account,
        "inbound": coerce(frame(FLOW_COLUMNS, inbound["rows"])),
        "outbound": coerce(frame(FLOW_COLUMNS, outbound["rows"])),
        "edges": coerce(
            frame(["src", "dst", "amount", "time"], edges["rows"]),
            columns=("amount",),
        ),
        "elapsed_ms": round(inbound["elapsed_ms"] + outbound["elapsed_ms"] + edges["elapsed_ms"], 1),
    }


def suspect_accounts(client, fan_in: pd.DataFrame, rings: pd.DataFrame, fast_io: pd.DataFrame) -> pd.DataFrame:
    """汇总三类规则的命中账户，作为“可疑账户”下拉列表。"""
    sources: dict[str, set[str]] = defaultdict(set)
    if fan_in is not None and not fan_in.empty:
        for account in fan_in["account"].dropna().astype(str):
            sources[account].add("多层归集")
    if rings is not None and not rings.empty:
        for accounts in rings["accounts"]:
            if isinstance(accounts, (list, tuple)):
                for account in accounts:
                    sources[str(account)].add("环形链")
    if fast_io is not None and not fast_io.empty:
        for account in fast_io["account"].dropna().astype(str):
            sources[account].add("快进快出")
    records = [
        {"account": account, "sources": "、".join(sorted(hits))}
        for account, hits in sources.items()
    ]
    records.sort(key=lambda item: (len(item["sources"]), item["account"]), reverse=True)
    if not records:
        return frame(SUSPECT_COLUMNS, [])
    return frame(SUSPECT_COLUMNS, records)


# ---------------------------------------------------------------- ⑥ 导出的计算入口


def build_bundle(client, cfg: dict) -> dict:
    """一次性算齐六个功能需要的数据，供导出与页面复用。"""
    summary = graph_summary(client)
    fan_in = find_fan_in(client)
    rings = find_circular_loops(client)
    fast_io = find_fast_in_fast_out(client)
    suspects = suspect_accounts(client, fan_in, rings, fast_io)
    return {
        "summary": summary,
        "fan_in": fan_in,
        "rings": rings,
        "fast_io": fast_io,
        "suspects": suspects,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "thresholds": {
            "fan_in": dict(FAN_IN_DEFAULTS),
            "rings": dict(RING_DEFAULTS),
            "fast_io": dict(FAST_IO_DEFAULTS),
        },
        "neo4j_uri": cfg.get("neo4j_uri", ""),
    }
