# -*- coding: utf-8 -*-
"""大模型生成 Cypher（调用 Node2 的 Ollama，/api/chat 接口）。

与旧版的区别：**提示词按运行时读到的真实图结构动态生成**，不写死 Account/TRANSFER；
换一套标签/关系（Person/KNOWS 等）也能生成正确 Cypher。

安全边界（三道）：
1. 提示词强制只读、禁止参数、必须带 LIMIT；画图类需求必须返回路径变量 p；
2. 返回内容先清洗（去 markdown/解释）再做 ``assert_readonly`` 校验；
3. 只生成文本、不执行；执行前还会用 EXPLAIN 校验语法（见 nl_panel）并走 READ_ONLY 事务。

配置：llm_enabled / llm_base_url / llm_model / llm_timeout_s
"""

from __future__ import annotations

import re
import time

import requests

import schema as schema_lib
from neo4j_client import QueryError, assert_readonly

GRAPH_WORDS = ("画", "关系图", "可视化", "图谱", "网络图", "节点图")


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


def _system_prompt(snap: dict) -> str:
    structure = schema_lib.to_prompt_text(snap)
    return f"""你是警链智析图分析平台的 Cypher 生成器。根据用户中文目标生成一条可直接执行的只读 Cypher。

当前数据库的真实结构（运行时读取，只能使用这里出现的标签/关系/属性，禁止臆造）：
{structure}

硬性要求：
1) 只写一条只读查询，只允许 MATCH / WITH / RETURN / WHERE / ORDER BY / LIMIT / 聚合函数；
2) 禁止 CREATE / MERGE / SET / DELETE / DETACH / DROP / LOAD / CALL / FOREACH；
3) 不要使用 $参数，所有值直接内联（字符串用单引号，日期用 datetime('...')）；
4) 如果用户要“画图 / 关系图 / 可视化 / 图谱”，**必须返回路径**，且只能用简单写法：
   - MATCH p=(a:`标签`)-[r:`关系`]->(b:`标签`) RETURN p LIMIT 50
   - 或 MATCH p=()-[r]->() RETURN p LIMIT 50
   不要使用列表推导、UNWIND、CALL、子查询、WHERE all(...) 等复杂写法；
5) 普通查询返回有意义的字段，必须带 LIMIT，且不超过 200；
6) 只输出 Cypher 本身，不要解释，不要 markdown 代码块。"""


def _few_shot(snap: dict) -> list[dict]:
    """按真实结构生成少样本示例，避免把模型带偏到写死的业务模型。"""
    examples: list[dict] = [
        {
            "role": "user",
            "content": "统计图谱里各类节点数量",
        },
        {
            "role": "assistant",
            "content": (
                "MATCH (n) UNWIND labels(n) AS l "
                "RETURN l AS label, count(*) AS count ORDER BY count DESC LIMIT 50"
            ),
        },
        {
            "role": "user",
            "content": "画出整张图谱的关系图",
        },
        {
            "role": "assistant",
            "content": "MATCH p=()-[r]->() RETURN p LIMIT 50",
        },
    ]
    labels = (snap or {}).get("labels") or []
    rel_types = (snap or {}).get("rel_types") or []
    if labels:
        label = labels[0]["label"]
        examples.extend(
            [
                {"role": "user", "content": f"列出 {label} 的前 10 条记录"},
                {
                    "role": "assistant",
                    "content": f"MATCH (n:`{label}`) RETURN n LIMIT 10",
                },
            ]
        )
    if labels and rel_types:
        label = labels[0]["label"]
        rel_type = rel_types[0]["type"]
        examples.extend(
            [
                {"role": "user", "content": f"画一张 {label} 的关系图"},
                {
                    "role": "assistant",
                    "content": f"MATCH p=(a:`{label}`)-[r:`{rel_type}`]-(b) RETURN p LIMIT 50",
                },
            ]
        )
    return examples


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


def _wants_graph(goal: str) -> bool:
    return any(word in (goal or "") for word in GRAPH_WORDS)


def generate(
    goal: str,
    cfg: dict,
    limit: int = 200,
    schema_snap: dict | None = None,
    previous_error: str = "",
) -> dict:
    """把中文目标转成只读 Cypher。

    返回 {ok, cypher, model, elapsed_ms, raw, error, wants_graph}
    """
    base_url = str(cfg.get("llm_base_url") or "").rstrip("/")
    model = str(cfg.get("llm_model") or "").strip()
    timeout_s = float(cfg.get("llm_timeout_s") or 120)
    if not cfg.get("llm_enabled", True) or not base_url or not model:
        return {"ok": False, "error": "未启用大模型生成（config.json 的 llm_enabled / llm_model）"}

    started = time.perf_counter()
    messages = [{"role": "system", "content": _system_prompt(schema_snap or {"empty": True})}]
    messages.extend(_few_shot(schema_snap or {}))
    messages.append({"role": "user", "content": goal})
    if previous_error:
        messages.append(
            {
                "role": "user",
                "content": (
                    f"上一次生成的 Cypher 校验失败：{previous_error}。"
                    "请修正语法/标签/属性，只输出修正后的 Cypher。"
                ),
            }
        )

    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "think": False,
        "keep_alive": "30m",
        "options": {"temperature": 0.1, "num_ctx": 8192, "num_predict": 800},
    }
    content = ""
    try:
        response = requests.post(f"{base_url}/api/chat", json=payload, timeout=(5, timeout_s))
        if response.status_code >= 400:
            payload.pop("think", None)
            response = requests.post(f"{base_url}/api/chat", json=payload, timeout=(5, timeout_s))
        response.raise_for_status()
        data = response.json()
        content = str(((data.get("message") or {}).get("content")) or "")
        if not content.strip():
            return {
                "ok": False,
                "error": "大模型返回为空（可检查模型是否支持 think 参数）",
                "elapsed_ms": round((time.perf_counter() - started) * 1000),
            }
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
            "wants_graph": _wants_graph(goal),
        }
    except QueryError as exc:
        return {"ok": False, "error": str(exc), "raw": content}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:160]}"}
