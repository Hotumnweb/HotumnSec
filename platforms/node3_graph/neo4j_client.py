# -*- coding: utf-8 -*-
"""只读 Neo4j 客户端：所有查询都走 READ 事务，写操作在两层被拦截。

第一层（应用层）：``assert_readonly()`` 拒绝写关键字与多语句；
第二层（数据库层）：session 以 ``default_access_mode=READ_ACCESS`` 打开，
即使绕过第一层，Neo4j 服务端也会拒绝任何写事务。

约束：
- 本模块只有查询，没有任何 CREATE / MERGE / SET / DELETE；
- 异常信息脱敏后再交给页面，避免把连接串里的密码带出去；
- 驱动惰性创建，进程内复用。
"""

from __future__ import annotations

import re
import time
from datetime import datetime, date

from neo4j import GraphDatabase, READ_ACCESS

# 允许作为语句开头的只读子句
ALLOWED_START = ("MATCH", "RETURN", "WITH", "UNWIND", "SHOW", "EXPLAIN", "PROFILE")

# 明确禁止的写 / 管理关键字（含 CALL，避免通过过程执行写操作）
FORBIDDEN_KEYWORDS = {
    "CREATE",
    "MERGE",
    "DELETE",
    "DETACH",
    "SET",
    "REMOVE",
    "DROP",
    "LOAD",
    "FOREACH",
    "CALL",
    "ALTER",
    "RENAME",
    "GRANT",
    "DENY",
    "REVOKE",
    "TERMINATE",
    "COMMIT",
    "ROLLBACK",
    "PERIODIC",
}

_STRING_LITERAL = re.compile(
    r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"|`[^`]*`",
    re.DOTALL,
)


class QueryError(RuntimeError):
    """查询被拒绝或执行失败，消息可直接展示给操作员。"""


def assert_readonly(query: str) -> str:
    """校验并返回去掉结尾分号的只读 Cypher；非法直接抛 QueryError。"""
    text = (query or "").strip()
    if not text:
        raise QueryError("Cypher 不能为空")
    if text.endswith(";"):
        text = text[:-1].strip()
    if not text:
        raise QueryError("Cypher 不能为空")
    if ";" in text:
        raise QueryError("一次只能执行一条语句，不支持用分号拆分多条 Cypher")

    upper = text.upper()
    cleaned = _STRING_LITERAL.sub(" ", upper)
    first = re.match(r"^[A-Z]+", cleaned)
    if not first or first.group(0) not in ALLOWED_START:
        raise QueryError(
            "只允许 MATCH / RETURN / WITH / UNWIND / SHOW 开头的只读查询，当前语句不被允许"
        )
    tokens = set(re.findall(r"\b[A-Z_]+\b", cleaned))
    blocked = sorted(tokens & FORBIDDEN_KEYWORDS)
    if blocked:
        raise QueryError(f"检测到写操作关键字：{', '.join(blocked)}；本平台只读，请移除后重试")
    return text


def _safe_value(value):
    """Neo4j 的 Node/Relationship/Temporal 等对象转成页面/CSV 友好的值。"""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(key): _safe_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_safe_value(item) for item in value]
    if isinstance(value, (datetime, date)):
        return value.isoformat(sep=" ") if isinstance(value, datetime) else value.isoformat()
    return str(value)


class GraphClient:
    """线程内复用的只读 Neo4j 客户端。"""

    def __init__(self, uri: str, user: str, password: str, database: str = "", timeout_s: int = 60):
        self.uri = uri
        self.user = user
        self._password = password
        self.database = database or None
        self.timeout_s = timeout_s
        self._driver = None

    def _get_driver(self):
        if self._driver is None:
            self._driver = GraphDatabase.driver(
                self.uri,
                auth=(self.user, self._password),
                connection_timeout=10,
                max_connection_lifetime=300,
                max_connection_pool_size=8,
            )
        return self._driver

    def close(self) -> None:
        if self._driver is not None:
            try:
                self._driver.close()
            finally:
                self._driver = None

    def verify(self) -> dict:
        """连接检查，返回 {online, elapsed_ms, error}；error 已脱敏。"""
        started = time.perf_counter()
        try:
            self._get_driver().verify_connectivity()
            return {
                "online": True,
                "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
                "error": "",
            }
        except Exception as exc:  # noqa: BLE001 - 页面需要结构化结果
            return {
                "online": False,
                "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
                "error": sanitize_error(exc),
            }

    def run(self, query: str, params: dict | None = None, limit: int | None = None) -> dict:
        """执行一条只读 Cypher，返回列名、行数据、耗时与是否截断。

        行数据统一为 ``list[dict]``，可直接交给 pandas.DataFrame。
        """
        text = assert_readonly(query)
        started = time.perf_counter()
        rows: list[dict] = []
        truncated = False
        try:
            session = self._get_driver().session(
                default_access_mode=READ_ACCESS,
                database=self.database,
            )
            with session:
                result = session.run(text, params or {}, timeout=float(self.timeout_s))
                columns = list(result.keys())
                for index, record in enumerate(result):
                    if limit is not None and index >= limit:
                        truncated = True
                        break
                    rows.append({key: _safe_value(value) for key, value in record.items()})
        except QueryError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise QueryError(f"Neo4j 查询失败：{sanitize_error(exc)}") from exc
        return {
            "columns": columns,
            "rows": rows,
            "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
            "truncated": truncated,
        }


def sanitize_error(exc: Exception) -> str:
    """把异常压成一行脱敏文本（不包含密码/完整连接串）。"""
    text = " ".join(str(exc).split())
    text = re.sub(r"(?i)(password|pwd)\s*[=:]\s*\S+", r"\1=***", text)
    text = re.sub(r"bolt(\+s)?://[^@\s]+@", "bolt://***@", text)
    if len(text) > 300:
        text = text[:300] + "…"
    return f"{type(exc).__name__}: {text}" if text else type(exc).__name__


def describe_exception(exc: Exception) -> str:
    """页面展示用的异常说明（QueryError 原样给操作员，其它异常也脱敏）。"""
    if isinstance(exc, QueryError):
        return str(exc)
    return sanitize_error(exc)
