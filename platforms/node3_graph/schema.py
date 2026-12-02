# -*- coding: utf-8 -*-
"""运行时读取真实图结构（标签 / 关系类型 / 属性 / 样例值），驱动自然语言→Cypher。

设计原则：
- **不写死任何业务模型**：换一套数据（Person/KNOWS、Company/WORKS_AT ...）也能用；
- 只用只读查询（MATCH / UNWIND / RETURN），不依赖 CALL 过程，保持只读边界；
- 图谱为空时返回 empty=True，页面照常可用；
- 结果用于：给大模型拼提示词、页面展示“当前图谱结构”、生成动态示例问法。
"""

from __future__ import annotations


def _escape(name: str) -> str:
    return "`" + str(name).replace("`", "``") + "`"


def _stringify(value) -> str:
    text = str(value)
    return text if len(text) <= 60 else text[:57] + "…"


def snapshot(client, max_labels: int = 20, max_types: int = 20, sample_rows: int = 2) -> dict:
    """读取图结构快照：标签、关系类型、属性键、样例值、两端标签。"""
    result: dict = {"labels": [], "rel_types": [], "empty": True, "error": ""}
    try:
        label_rows = client.run(
            "MATCH (n) UNWIND labels(n) AS l RETURN l, count(*) AS c ORDER BY c DESC LIMIT $limit",
            {"limit": max_labels},
        )["rows"]
        type_rows = client.run(
            "MATCH ()-[r]->() UNWIND type(r) AS t RETURN t, count(*) AS c ORDER BY c DESC LIMIT $limit",
            {"limit": max_types},
        )["rows"]
    except Exception as exc:  # noqa: BLE001
        result["error"] = f"{type(exc).__name__}: {exc}"
        return result

    for row in label_rows:
        label = str(row.get("l") or "")
        keys: list[str] = []
        samples: list[str] = []
        if label:
            try:
                keys = [
                    str(item["k"])
                    for item in client.run(
                        f"MATCH (n:{_escape(label)}) WITH n LIMIT 300 UNWIND keys(n) AS k RETURN DISTINCT k",
                    )["rows"]
                ]
                samples = [
                    _stringify(item["p"])
                    for item in client.run(
                        f"MATCH (n:{_escape(label)}) WITH n LIMIT {int(sample_rows)} RETURN properties(n) AS p",
                    )["rows"]
                ]
            except Exception:  # noqa: BLE001
                pass
        result["labels"].append(
            {"label": label, "count": int(row.get("c") or 0), "keys": keys, "samples": samples}
        )

    for row in type_rows:
        rel_type = str(row.get("t") or "")
        keys: list[str] = []
        samples: list[str] = []
        ends: list[dict] = []
        if rel_type:
            try:
                keys = [
                    str(item["k"])
                    for item in client.run(
                        f"MATCH ()-[r:{_escape(rel_type)}]->() WITH r LIMIT 300 UNWIND keys(r) AS k RETURN DISTINCT k",
                    )["rows"]
                ]
                samples = [
                    _stringify(item["p"])
                    for item in client.run(
                        f"MATCH ()-[r:{_escape(rel_type)}]->() WITH r LIMIT {int(sample_rows)} RETURN properties(r) AS p",
                    )["rows"]
                ]
                ends = [
                    {"from": item.get("sl"), "to": item.get("dl"), "count": int(item.get("c") or 0)}
                    for item in client.run(
                        f"MATCH (a)-[r:{_escape(rel_type)}]->(b) "
                        "RETURN labels(a) AS sl, labels(b) AS dl, count(*) AS c ORDER BY c DESC LIMIT 5",
                    )["rows"]
                ]
            except Exception:  # noqa: BLE001
                pass
        result["rel_types"].append(
            {
                "type": rel_type,
                "count": int(row.get("c") or 0),
                "keys": keys,
                "samples": samples,
                "ends": ends,
            }
        )

    result["empty"] = not result["labels"] and not result["rel_types"]
    return result


def to_prompt_text(snap: dict) -> str:
    """把快照转成给大模型的“真实结构说明”。"""
    if not snap or snap.get("empty"):
        return (
            "当前数据库是空图（没有任何节点/关系）。只生成通用的只读查询"
            "（例如 MATCH (n) RETURN n LIMIT 10），不要臆造任何标签或关系类型。"
        )
    lines = ["节点标签（label：数量；属性；样例）："]
    for item in snap.get("labels") or []:
        props = "、".join(item.get("keys") or []) or "（无属性）"
        sample = f"；样例={item['samples'][0]}" if item.get("samples") else ""
        lines.append(f"- :{item['label']}  {item['count']} 个；属性：{props}{sample}")
    lines.append("关系类型（type：数量；属性；两端标签；样例）：")
    for item in snap.get("rel_types") or []:
        props = "、".join(item.get("keys") or []) or "（无属性）"
        ends = " / ".join(
            f"{end.get('from')}→{end.get('to')}" for end in (item.get("ends") or [])[:3]
        ) or "未知"
        sample = f"；样例={item['samples'][0]}" if item.get("samples") else ""
        lines.append(f"- [:{item['type']}]  {item['count']} 条；属性：{props}；两端：{ends}{sample}")
    return "\n".join(lines)


def example_goals(snap: dict) -> list[str]:
    """按真实结构生成例子问法（不写死业务词）。"""
    goals = ["统计图谱里各类节点数量", "统计各类关系数量"]
    labels = snap.get("labels") or []
    rel_types = snap.get("rel_types") or []
    if labels:
        label = labels[0]["label"]
        goals.append(f"列出 {label} 的前 10 条记录")
        goals.append(f"画一张 {label} 的关系图")
    if rel_types:
        rel_type = rel_types[0]["type"]
        goals.append(f"画出 {rel_type} 关系图")
        goals.append(f"统计 {rel_type} 关系数量最多的节点")
    goals.append("画出整张图谱的关系图")
    return goals


def is_known_account_model(snap: dict) -> bool:
    """是否为 Node1 的 Account/TRANSFER 模型（命中则可走高速规则引擎）。"""
    labels = {item["label"] for item in (snap or {}).get("labels") or []}
    types = {item["type"] for item in (snap or {}).get("rel_types") or []}
    return "Account" in labels and "TRANSFER" in types
