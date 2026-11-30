# -*- coding: utf-8 -*-
"""大模型生成 Cypher（调用 Node2 的 Ollama，/api/chat 接口）。

定位：规则引擎覆盖不到的自然语言问法，交给大模型（智能体）生成只读 Cypher。
安全边界（三道）：
1. 提示词强制只生成只读查询、禁止参数、必须带 LIMIT；
2. 返回内容先清洗（去 markdown/解释）再做 ``assert_readonly`` 校验，非法直接拒绝；
3. 本模块只生成文本、不执行；执行仍走 ``GraphClient`` 的 READ_ONLY 事务。

配置来自 config.json / 环境变量：
    llm_enabled / llm_base_url / llm_model / llm_timeout_s
"""

from __future__ import annotations

import re
import time

import requests

from neo4j_client import QueryError, assert_readonly

SCHEMA = """图模型（Neo4j）：
节点 (:Account {id, tx_count})
关系 (:Account)-[:TRANSFER {amount, time, summary}]->(:Account)
- id 形如 ACC_00001
- amount 是数字（最小 1，最大约 30 万）
- time 是 ISO 字符串，例如 2025-03-01T12:00:00（数据范围 2025-01 至 2025-06）
- summary 是交易摘要，例如 ACH转账 / P2P Instant转账 / International Swift转账 / Wire Transfer / Cash Deposit

写 Cypher 的要求：
1) 只写一条只读查询，只允许 MATCH / WITH / RETURN / WHERE / ORDER BY / LIMIT / 聚合函数；
2) 禁止 CREATE / MERGE / SET / DELETE / DETACH / DROP / LOAD / CALL / FOREACH；
3) 不要使用 $参数，所有值直接内联（字符串用单引号，日期用 datetime('...')）；
4) 必须带 LIMIT，且不超过 200；
5) 只输出 Cypher 本身，不要解释，不要 markdown 代码块。"""

SYSTEM_PROMPT = "你是警链智析图分析平台的 Cypher 生成器。根据用户中文目标生成一条可直接执行的只读 Cypher。\n" + SCHEMA

FEW_SHOT = [
    {
        "role": "user",
        "content": "金额大于 10000 的转账",
    },
    {
        "role": "assistant",
        "content": (
            "MATCH (a:Account)-[r:TRANSFER]->(b:Account) "
            "WHERE r.amount > 10000 "
            "RETURN a.id AS src, b.id AS dst, r.amount AS amount, r.time AS time, r.summary AS summary "
            "ORDER BY r.amount DESC LIMIT 200"
        ),
    },
    {
        "role": "user",
        "content": "转入金额最多的前 10 个账户",
    },
    {
        "role": "assistant",
        "content": (
            "MATCH (src:Account)-[r:TRANSFER]->(a:Account) "
            "RETURN a.id AS account, count(r) AS txn_count, round(sum(r.amount), 2) AS inflow "
            "ORDER BY inflow DESC LIMIT 10"
        ),
    },
    {
        "role": "user",
        "content": "2025 年 3 月摘要包含 ACH 的转账",
    },
    {
        "role": "assistant",
        "content": (
            "MATCH (a:Account)-[r:TRANSFER]->(b:Account) "
            "WHERE datetime(r.time) >= datetime('2025-03-01T00:00:00') "
            "AND datetime(r.time) < datetime('2025-04-01T00:00:00') "
            "AND r.summary CONTAINS 'ACH' "
            "RETURN a.id AS src, b.id AS dst, r.amount AS amount, r.time AS time, r.summary AS summary "
            "ORDER BY r.time DESC LIMIT 200"
        ),
    },
]


def availability(base_url: str, timeout_s: float = 5.0) -> dict:
    """探测 Ollama 是否可用，返回 {ok, models, error}。"""
    url = f"{(base_url or '').rstrip('/')}/api/tags"
    try:
        response = requests.get(url, timeout=timeout_s)
        response.raise_for_status()
        payload = response.json()
        models = [str(item.get("name")) for item in (payload.get("models") or []) if item.get("name")]
        return {"ok": True, "models": models, "error": ""}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "models": [], "error": f"{type(exc).__name__}: {str(exc)[:160]}"}


def _extract_cypher(text: str) -> str:
    """从模型输出里取出 Cypher：去 markdown、跳过解释行、去掉尾部说明。"""
    raw = (text or "").strip()
    raw = re.sub(r"^```[a-zA-Z]*\s*", "", raw)
    raw = re.sub(r"\s*```\s*$", "", raw)
    lines = raw.splitlines()
    start = None
    for index, line in enumerate(lines):
        if re.match(r"^\s*(MATCH|RETURN|WITH|UNWIND|SHOW|EXPLAIN)\b", line, re.IGNORECASE):
            start = index
            break
    if start is None:
        raise QueryError("大模型没有返回可识别的 Cypher")
    cypher = "\n".join(lines[start:]).strip()
    # 截掉可能跟在语句后面的解释（从最后一个含中文说明的行开始）
    kept: list[str] = []
    for line in cypher.splitlines():
        if kept and re.search(r"(以上|说明|解释|备注|这条|该查询|注意)", line) and not re.search(
            r"^\s*(MATCH|WITH|RETURN|WHERE|ORDER|LIMIT|UNWIND|AND|OR|SKIP)\b", line, re.IGNORECASE
        ):
            break
        kept.append(line)
    return "\n".join(kept).strip()


def _ensure_limit(cypher: str, limit: int = 200) -> str:
    if re.search(r"\blimit\b", cypher, re.IGNORECASE):
        return cypher
    return cypher.rstrip().rstrip(";") + f"\nLIMIT {int(limit)}"


def generate(goal: str, cfg: dict, limit: int = 200) -> dict:
    """让大模型把中文目标转成只读 Cypher；返回 {ok, cypher, model, elapsed_ms, raw, error}。"""
    base_url = str(cfg.get("llm_base_url") or "").rstrip("/")
    model = str(cfg.get("llm_model") or "").strip()
    timeout_s = float(cfg.get("llm_timeout_s") or 120)
    if not cfg.get("llm_enabled", True) or not base_url or not model:
        return {"ok": False, "error": "未启用大模型生成（config.json 的 llm_enabled / llm_model）"}

    started = time.perf_counter()
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}, *FEW_SHOT, {"role": "user", "content": goal}],
        "stream": False,
        "think": False,
        "keep_alive": "30m",
        "options": {"temperature": 0.1, "num_ctx": 8192, "num_predict": 800},
    }
    try:
        response = requests.post(
            f"{base_url}/api/chat",
            json=payload,
            timeout=(5, timeout_s),
        )
        if response.status_code >= 400:
            # 个别模型不支持 think 参数：去掉后重试一次
            payload.pop("think", None)
            response = requests.post(f"{base_url}/api/chat", json=payload, timeout=(5, timeout_s))
        response.raise_for_status()
        data = response.json()
        content = str(((data.get("message") or {}).get("content")) or "")
        if not content.strip():
            return {"ok": False, "error": "大模型返回为空", "elapsed_ms": round((time.perf_counter() - started) * 1000)}
        cypher = _ensure_limit(_extract_cypher(content), limit)
        cypher = assert_readonly(cypher)
        elapsed = round((time.perf_counter() - started) * 1000)
        return {
            "ok": True,
            "cypher": cypher,
            "literal": cypher,
            "model": model,
            "elapsed_ms": elapsed,
            "raw": content,
            "error": "",
        }
    except QueryError as exc:
        return {"ok": False, "error": str(exc), "raw": content if "content" in locals() else ""}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:160]}"}
