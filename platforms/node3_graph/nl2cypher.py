# -*- coding: utf-8 -*-
"""自然语言 → 只读 Cypher 转换（规则引擎，离线可用、不依赖大模型）。

设计目标：
- 操作员用中文描述目标，自动生成 **只读** Cypher（MATCH / RETURN / WITH ...）；
- 生成结果必须通过 ``neo4j_client.assert_readonly``，写关键字一律不可能产出；
- 参数用 ``$param`` 传递，不拼接用户输入到 Cypher 里（防注入）；
- 复杂图算法（环形链、可疑账户并集）走平台内置算法，不强行拼 Cypher；
- 无法识别时返回 ``ok=False`` + 可用问法示例，而不是乱生成。

支持的问法示例见 ``EXAMPLES``。
"""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timedelta

from neo4j_client import assert_readonly

DEFAULT_LIMIT = 200
MAX_LIMIT = 500

EXAMPLES = [
    "图谱里有多少账户和转账",
    "账户 ACC_01446 的资金往来",
    "ACC_01446 的出账明细",
    "ACC_01446 的上下游账户",
    "金额大于 10000 的转账",
    "2025-03-01 到 2025-03-31 之间的交易",
    "摘要包含 ACH 的交易",
    "转入金额最多的前 10 个账户",
    "转出金额最多的前 10 个账户",
    "交易笔数最多的前 10 个账户",
    "找出多层归集账户",
    "找出快进快出账户",
    "找出环形转账链",
    "有哪些高风险账户",
    "绘制账户图谱",
    "画出 ACC_01446 的关系图",
    "列出所有账户",
]

_CN_AMOUNT = {"千": 1_000, "万": 10_000, "百万": 1_000_000, "亿": 100_000_000}
_INBOUND = ("入账", "收款", "转入", "流入", "汇入", "收到", "进账")
_OUTBOUND = ("出账", "付款", "转出", "流出", "汇出", "支付", "支出")


def _norm(text: str) -> str:
    return unicodedata.normalize("NFKC", str(text or "")).strip()


def _match_any(text: str, words) -> bool:
    return any(word in text for word in words)


def _extract_account(text: str) -> str | None:
    match = re.search(r"ACC[_\-\s]?(\d{1,8})", text, re.IGNORECASE)
    if match:
        return f"ACC_{int(match.group(1)):05d}"
    match = re.search(r"[‘'\"“]([A-Za-z]{1,12}[_-]\d{1,8})[’'\"”]", text)
    if match:
        return match.group(1).upper()
    match = re.search(r"\b([A-Za-z]{2,12}_\d{1,8})\b", text)
    if match:
        return match.group(1).upper()
    return None


def _amount_value(number_text: str, unit: str | None) -> float:
    value = float(number_text.replace(",", ""))
    if unit:
        value *= _CN_AMOUNT.get(unit, 1)
    return round(value, 2)


def _extract_amount_filter(text: str):
    patterns = [
        (r"(?:金额|额度|数额)?\s*(?:大于等于|不小于|不低于|>=|≥)\s*([0-9][0-9,\.]*)\s*(百万|亿|万|千)?", ">="),
        (r"(?:金额|额度|数额)?\s*(?:小于等于|不大于|不高于|<=|≤)\s*([0-9][0-9,\.]*)\s*(百万|亿|万|千)?", "<="),
        (r"(?:金额|额度|数额)?\s*(?:大于|超过|高于|多于|>)\s*([0-9][0-9,\.]*)\s*(百万|亿|万|千)?", ">"),
        (r"(?:金额|额度|数额)?\s*(?:小于|低于|少于|<)\s*([0-9][0-9,\.]*)\s*(百万|亿|万|千)?", "<"),
    ]
    for pattern, operator in patterns:
        match = re.search(pattern, text)
        if match:
            return operator, _amount_value(match.group(1), match.group(2))
    if "大额" in text:
        return ">", 10_000.0
    return None


def _fmt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def _extract_date_range(text: str):
    dates = re.findall(r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})日?", text)
    try:
        if len(dates) >= 2:
            y1, m1, d1 = (int(part) for part in dates[0])
            y2, m2, d2 = (int(part) for part in dates[1])
            start = datetime(y1, m1, d1)
            end = datetime(y2, m2, d2) + timedelta(days=1)
            return _fmt(start), _fmt(end)
        if len(dates) == 1:
            y, m, d = (int(part) for part in dates[0])
            start = datetime(y, m, d)
            return _fmt(start), _fmt(start + timedelta(days=1))
        month = re.search(r"(\d{4})[-/年](\d{1,2})\s*月", text)
        if month:
            y, m = int(month.group(1)), int(month.group(2))
            if 1 <= m <= 12:
                start = datetime(y, m, 1)
                end = datetime(y + (1 if m == 12 else 0), 1 if m == 12 else m + 1, 1)
                return _fmt(start), _fmt(end)
        recent = re.search(r"最近\s*(\d+)\s*(天|日|周|星期|个月|月)", text)
        if recent:
            count = int(recent.group(1))
            unit = recent.group(2)
            days = count if unit in ("天", "日") else count * 7 if unit in ("周", "星期") else count * 30
            now = datetime.now()
            return _fmt(now - timedelta(days=days)), _fmt(now)
    except (TypeError, ValueError):
        return None
    return None


def _extract_summary_keyword(text: str) -> str | None:
    for known in ("ACH", "P2P", "Swift", "Wire", "Cash"):
        if known.lower() in text.lower():
            return known
    match = re.search(
        r"(?:摘要|渠道|类型|方式)\s*(?:包含|含有|带有|为|是)?\s*[“\"'‘]?([^，。；\s”\"'’]{1,20})[”\"'’]?",
        text,
    )
    if match:
        keyword = match.group(1).strip()
        keyword = re.sub(r"^(包含|含有|带有)", "", keyword)
        if keyword and keyword not in ("交易", "转账", "记录", "流水"):
            return keyword
    return None


def _extract_limit(text: str, default: int) -> int:
    match = re.search(r"(?:前|top\s*|最多|最高的?)\s*(\d{1,3})", text, re.IGNORECASE)
    if not match:
        match = re.search(r"(\d{1,3})\s*(?:笔|条|个|名)", text)
    if match:
        return max(1, min(int(match.group(1)), MAX_LIMIT))
    return default


def _direction(text: str) -> str:
    if _match_any(text, _INBOUND):
        return "in"
    if _match_any(text, _OUTBOUND):
        return "out"
    return "all"


def _transfer_where(amount_filter, date_range, summary_keyword) -> tuple[list[str], dict]:
    clauses: list[str] = []
    params: dict = {}
    if amount_filter:
        operator, value = amount_filter
        clauses.append(f"r.amount {operator} $amount")
        params["amount"] = value
    if date_range:
        clauses.append("datetime(r.time) >= datetime($start)")
        clauses.append("datetime(r.time) < datetime($end)")
        params["start"], params["end"] = date_range
    if summary_keyword:
        clauses.append("toLower(r.summary) CONTAINS toLower($keyword)")
        params["keyword"] = summary_keyword
    return clauses, params


def _result(
    intent: str,
    cypher: str,
    params: dict,
    explain: str,
    algorithm: str | None = None,
    dedupe: str | None = None,
) -> dict:
    cypher = assert_readonly(cypher)  # 二次保险：生成物必须只读
    return {
        "ok": True,
        "intent": intent,
        "cypher": cypher,
        "literal": render_literal(cypher, params),
        "params": params,
        "explain": explain,
        "algorithm": algorithm,
        "dedupe": dedupe,
    }


def _fail(explain: str) -> dict:
    return {"ok": False, "intent": "help", "explain": explain, "cypher": "", "params": {}, "algorithm": None}


def render_literal(cypher: str, params: dict) -> str:
    """把 $param 参数内联成字面量，生成可直接粘贴到 Neo4j Browser 执行的 Cypher。

    例：``datetime($start)`` -> ``datetime('2025-03-01T00:00:00')``；
         ``LIMIT $limit`` -> ``LIMIT 200``；``{id: $account}`` -> ``{id: 'ACC_01446'}``。
    """
    text = cypher
    if not params:
        return text

    def _datetime_replacement(match: re.Match) -> str:
        name = match.group(1)
        if name in params:
            return f"datetime('{params[name]}')"
        return match.group(0)

    text = re.sub(r"datetime\(\$([A-Za-z_][A-Za-z0-9_]*)\)", _datetime_replacement, text)

    def _value_replacement(match: re.Match) -> str:
        name = match.group(1)
        if name not in params:
            return match.group(0)
        value = params[name]
        if isinstance(value, bool):
            return "true" if value else "false"
        if value is None:
            return "null"
        if isinstance(value, (int, float)):
            return str(value)
        escaped = str(value).replace("\\", "\\\\").replace("'", "\\'")
        return f"'{escaped}'"

    return re.sub(r"\$([A-Za-z_][A-Za-z0-9_]*)", _value_replacement, text)



def translate(goal: str, limit: int = DEFAULT_LIMIT) -> dict:
    """把一句中文目标转换成只读 Cypher；返回 dict（见 ``_result`` / ``_fail``）。"""
    text = _norm(goal)
    if not text:
        return _fail("请输入要查询的目标，例如：统计图谱里各类节点数量")

    limit = max(1, min(int(limit), MAX_LIMIT))

    # ---------------- 0) 与业务模型无关的通用问法（换任何数据都能用） ----------------
    if re.search(r"各类节点|节点类型|标签统计|有哪些(节点)?类型|节点有哪些种类", text):
        cypher = (
            "MATCH (n) UNWIND labels(n) AS l "
            "RETURN l AS label, count(*) AS count ORDER BY count DESC LIMIT 50"
        )
        return _result("schema_labels", cypher, {}, "统计各类节点（标签）的数量")

    if re.search(r"各类关系|关系类型|关系统计|有哪些关系类型", text):
        cypher = (
            "MATCH ()-[r]->() UNWIND type(r) AS t "
            "RETURN t AS rel_type, count(*) AS count ORDER BY count DESC LIMIT 50"
        )
        return _result("schema_rel_types", cypher, {}, "统计各类关系的数量")

    if re.search(r"节点总数|关系总数|多少(个)?节点|多少条关系|节点和关系", text):
        cypher = (
            "MATCH (n) WITH count(n) AS nodes "
            "MATCH ()-[r]->() RETURN nodes, count(r) AS relationships"
        )
        return _result("generic_counts", cypher, {}, "统计节点总数与关系总数")

    if re.search(r"整张|全部|整个|所有|全图", text) and re.search(
        r"关系图|网络图|图谱|可视化|画", text
    ):
        cypher = "MATCH p=()-[r]->() RETURN p LIMIT $limit"
        return _result(
            "graph_all",
            cypher,
            {"limit": min(limit, 100)},
            "画出整张图谱的关系图（返回路径 p，Neo4j Browser 可直接出图）",
        )

    if re.search(r"节点样例|所有节点|列出.*节点|有哪些节点", text) and "关系" not in text:
        cypher = "MATCH (n) RETURN n LIMIT $limit"
        return _result(
            "nodes_sample",
            cypher,
            {"limit": min(limit, 50)},
            "列出节点样例（返回节点，Neo4j Browser 可直接看图）",
        )

    account = _extract_account(text)
    amount_filter = _extract_amount_filter(text)
    date_range = _extract_date_range(text)
    summary_keyword = _extract_summary_keyword(text)
    direction = _direction(text)
    clauses, params = _transfer_where(amount_filter, date_range, summary_keyword)

    def where_sql(prefix: str = "WHERE") -> str:
        return f" {prefix} " + " AND ".join(clauses) if clauses else ""

    # ---------------- 1) 图谱规模 ----------------
    if re.search(r"规模|有多少(个)?账户|账户(总数|数量|数)|(多少|几)(条|笔)?转账|转账(总数|数量)|数据量|有多大", text):
        cypher = (
            "MATCH (n:Account) WITH count(n) AS accounts "
            "MATCH ()-[r:TRANSFER]->() RETURN accounts, count(r) AS transfers"
        )
        return _result("graph_scale", cypher, {}, "统计图谱账户数与转账边数")

    # ---------------- 2) 环形链 ----------------
    if re.search(r"环形|环状|闭环|环路|成环|回流", text):
        return _result(
            "rings",
            "RETURN '环形转账链由平台内置环检测算法计算' AS note",
            {},
            "调用平台内置环检测算法（3~6 跳、时间递增、金额逐跳衰减）",
            algorithm="rings",
        )

    # ---------------- 3) 多层归集 ----------------
    if re.search(r"归集|多上游|多个上游|水房|汇聚|分散转入", text):
        from graph_service import _FAN_IN_CYPHER, FAN_IN_DEFAULTS

        return _result(
            "fan_in",
            _FAN_IN_CYPHER,
            dict(FAN_IN_DEFAULTS),
            "多层归集：24 小时内 ≥4 个上游汇入且金额离散系数 ≤0.15",
            dedupe="account",
        )

    # ---------------- 4) 快进快出 ----------------
    if re.search(r"快进快出|过渡|过账|即进即出|快出", text):
        from graph_service import _FAST_IO_CYPHER, FAST_IO_DEFAULTS

        params2 = dict(FAST_IO_DEFAULTS)
        return _result(
            "fast_io",
            _FAST_IO_CYPHER,
            params2,
            "快进快出：48 小时内转出 ≥95% 且账户总交易笔数 ≤8",
        )

    # ---------------- 5) 高风险 / 可疑账户 ----------------
    if re.search(r"可疑|高风险|风险账户|异常账户", text):
        return _result(
            "suspects",
            "RETURN '可疑账户由归集 + 环形 + 快进快出三类规则并集计算' AS note",
            {},
            "调用平台内置规则引擎，汇总三类规则命中的可疑账户",
            algorithm="suspects",
        )

    # ---------------- 6) 绘制图谱（可视化） ----------------
    if re.search(r"绘制|画出|画一下|画.{0,2}图|可视化|关系图|网络图|节点图|图谱", text):
        if account:
            cypher = (
                "MATCH (a:Account {id: $account})-[r:TRANSFER]-(b:Account) "
                "RETURN startNode(r).id AS src, endNode(r).id AS dst, r.amount AS amount, r.time AS time "
                "ORDER BY r.time DESC LIMIT $limit"
            )
            return _result(
                "graph_account",
                cypher,
                {"account": account, "limit": 200},
                f"绘制账户 {account} 的 1 跳资金关系图（中心账户 + 上下游）",
                algorithm="subgraph",
            )
        if re.search(r"最多|最大|最高|排名|排行|top|前\s*\d+", text, re.IGNORECASE) and re.search(
            r"金额|转账|交易", text
        ):
            by_count = bool(re.search(r"笔数|次数|交易量|活跃", text))
            order = "txn_count DESC" if by_count else "total_amount DESC"
            cypher = (
                "MATCH (a:Account)-[r:TRANSFER]-() "
                "RETURN a.id AS account, count(r) AS txn_count, round(sum(r.amount), 2) AS total_amount "
                f"ORDER BY {order} LIMIT 1"
            )
            metric = "交易笔数" if by_count else "转账总金额"
            return _result(
                "graph_top_account",
                cypher,
                {},
                f"先找{metric}最高的账户，再绘制它的 1 跳资金关系图",
                algorithm="subgraph_top",
            )
        cypher = (
            "MATCH (a:Account) WITH a, coalesce(a.tx_count, 0) AS tx ORDER BY tx DESC LIMIT $node_limit "
            "MATCH (a)-[r:TRANSFER]-(b:Account) "
            "RETURN startNode(r).id AS src, endNode(r).id AS dst, r.amount AS amount, r.time AS time "
            "LIMIT $edge_limit"
        )
        return _result(
            "graph_sample",
            cypher,
            {"node_limit": 15, "edge_limit": 80},
            "绘制图谱示意：取交易最活跃的 15 个账户及其邻居（最多 80 条边）",
            algorithm="subgraph",
        )

    # ---------------- 7) 指定账户相关 ----------------
    if account:
        if re.search(r"多少笔|几笔|总金额|合计|汇总|统计|总额", text):
            extra = where_sql()
            cypher = (
                "MATCH (a:Account {id: $account})-[r:TRANSFER]-(b:Account)" + extra + " "
                "RETURN count(r) AS txn_count, "
                "round(sum(CASE WHEN startNode(r).id = $account THEN r.amount ELSE 0 END), 2) AS outflow, "
                "round(sum(CASE WHEN startNode(r).id = $account THEN 0 ELSE r.amount END), 2) AS inflow"
            )
            params2 = {"account": account, **params}
            return _result("account_stats", cypher, params2, f"统计账户 {account} 的交易笔数与进出金额")
        if re.search(r"上下游|邻居|关联|对手|往来账户|周边", text):
            cypher = (
                "MATCH (a:Account {id: $account})-[r:TRANSFER]-(b:Account) "
                "RETURN b.id AS counterparty, "
                "CASE WHEN startNode(r).id = $account THEN 'OUT' ELSE 'IN' END AS direction, "
                "count(r) AS txn_count, round(sum(r.amount), 2) AS total_amount "
                "ORDER BY total_amount DESC LIMIT $limit"
            )
            params2 = {"account": account, "limit": limit}
            return _result("neighbors", cypher, params2, f"查询账户 {account} 的上下游对手账户")
        if re.search(r"往来|交易|流水|明细|入账|出账|转账|进出|收入|支出|资金", text):
            extra = where_sql()
            if direction == "in":
                cypher = (
                    "MATCH (src:Account)-[r:TRANSFER]->(a:Account {id: $account})" + extra + " "
                    "RETURN r.time AS time, src.id AS counterparty, r.amount AS amount, r.summary AS summary "
                    "ORDER BY r.time DESC LIMIT $limit"
                )
            elif direction == "out":
                cypher = (
                    "MATCH (a:Account {id: $account})-[r:TRANSFER]->(dst:Account)" + extra + " "
                    "RETURN r.time AS time, dst.id AS counterparty, r.amount AS amount, r.summary AS summary "
                    "ORDER BY r.time DESC LIMIT $limit"
                )
            else:
                cypher = (
                    "MATCH (a:Account {id: $account})-[r:TRANSFER]-(b:Account)" + extra + " "
                    "RETURN r.time AS time, "
                    "CASE WHEN startNode(r).id = $account THEN 'OUT' ELSE 'IN' END AS direction, "
                    "b.id AS counterparty, r.amount AS amount, r.summary AS summary "
                    "ORDER BY r.time DESC LIMIT $limit"
                )
            params2 = {"account": account, **params}
            if "$limit" in cypher:
                params2["limit"] = limit
            label = {"in": "入账", "out": "出账", "all": "全部资金往来"}[direction]
            return _result("account_flows", cypher, params2, f"查询账户 {account} 的{label}")

    # ---------------- 7) Top N 账户 ----------------
    has_top = re.search(r"(前|top)\s*\d+|最多|最高|排名|排行", text, re.IGNORECASE)
    has_metric = re.search(
        r"转入|流入|收款|入账|汇入|转出|流出|付款|出账|支出|笔数|次数|交易量|活跃", text
    )
    if has_top and has_metric:
        top_limit = _extract_limit(text, 10)
        if re.search(r"笔数|次数|交易量|活跃", text):
            cypher = (
                "MATCH (a:Account) RETURN a.id AS account, coalesce(a.tx_count, 0) AS txn_count "
                "ORDER BY txn_count DESC LIMIT $limit"
            )
            return _result("top_tx", cypher, {"limit": top_limit}, f"交易笔数最多的前 {top_limit} 个账户")
        if direction == "out" or re.search(r"转出|流出|付款|出账|支出", text):
            cypher = (
                "MATCH (a:Account)-[r:TRANSFER]->(dst:Account) "
                "RETURN a.id AS account, count(r) AS txn_count, round(sum(r.amount), 2) AS outflow "
                "ORDER BY outflow DESC LIMIT $limit"
            )
            return _result("top_outflow", cypher, {"limit": top_limit}, f"转出金额最多的前 {top_limit} 个账户")
        cypher = (
            "MATCH (src:Account)-[r:TRANSFER]->(a:Account) "
            "RETURN a.id AS account, count(r) AS txn_count, round(sum(r.amount), 2) AS inflow "
            "ORDER BY inflow DESC LIMIT $limit"
        )
        return _result("top_inflow", cypher, {"limit": top_limit}, f"转入金额最多的前 {top_limit} 个账户")

    # ---------------- 8) 交易筛选（金额 / 时间 / 摘要）----------------
    if clauses or re.search(r"交易|转账|流水|记录", text):
        search_limit = _extract_limit(text, limit)
        order = "r.time DESC"
        if re.search(r"最大|最高|金额最高", text):
            order = "r.amount DESC"
        elif re.search(r"最小|最低", text):
            order = "r.amount ASC"
        cypher = (
            "MATCH (a:Account)-[r:TRANSFER]->(b:Account)" + where_sql() + " "
            "RETURN a.id AS src, b.id AS dst, r.amount AS amount, r.time AS time, r.summary AS summary "
            f"ORDER BY {order} LIMIT $limit"
        )
        params2 = {**params, "limit": search_limit}
        desc_parts = []
        if amount_filter:
            desc_parts.append(f"金额 {amount_filter[0]} {amount_filter[1]}")
        if date_range:
            desc_parts.append(f"时间 {date_range[0][:10]} ~ {date_range[1][:10]}")
        if summary_keyword:
            desc_parts.append(f"摘要包含 “{summary_keyword}”")
        desc = "；".join(desc_parts) if desc_parts else "最近的转账记录"
        return _result("transfer_search", cypher, params2, f"筛选交易：{desc}")

    # ---------------- 9) 账户列表 ----------------
    if re.search(r"账户|账号", text):
        cypher = (
            "MATCH (a:Account) RETURN a.id AS account, coalesce(a.tx_count, 0) AS txn_count "
            "ORDER BY account LIMIT $limit"
        )
        return _result("accounts", cypher, {"limit": limit}, f"列出账户（最多 {limit} 个）")

    return _fail(
        "没有识别出查询目标。可以这样问：\n- 账户 ACC_01446 的资金往来\n- 金额大于 10000 的转账\n"
        "- 转入金额最多的前 10 个账户\n- 找出多层归集账户\n- 找出环形转账链\n- 图谱里有多少账户和转账"
    )
