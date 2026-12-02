# -*- coding: utf-8 -*-
"""证据导出：只写 ``platforms/node3_graph/exports/``，不碰 Node1/Node2 目录。

导出清单（与提示词一致）：
    exports/graph_summary.json
    exports/suspects.csv
    exports/transactions_<account>.csv
    exports/rings.csv
    exports/fast_io.csv

可选：装了 Plotly 时额外导出 ``account_<account>_flow.html``（不依赖 kaleido）。
没有网络/没有 kaleido 也能完整导出 CSV/JSON。
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

import pandas as pd

import graph_service
from dataframes import csv_bytes, json_records

PLATFORM_DIR = Path(__file__).resolve().parent
EXPORT_DIR = PLATFORM_DIR / "exports"

MAX_ACCOUNT_EXPORTS = 20


def ensure_dir() -> Path:
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    return EXPORT_DIR


def _safe_name(text: str, fallback: str = "account") -> str:
    """账户号做文件名：去掉路径分隔符与非法字符，防止写出 exports/ 之外。"""
    cleaned = re.sub(r"[^0-9A-Za-z._-]+", "_", str(text or "")).strip("._")
    return (cleaned or fallback)[:80]


def _assert_within(path: Path) -> Path:
    resolved = path.resolve()
    root = EXPORT_DIR.resolve()
    if root not in resolved.parents and resolved != root:
        raise ValueError(f"拒绝导出到 exports/ 之外：{resolved}")
    return resolved


def _write_text(path: Path, text: str) -> dict:
    target = _assert_within(path)
    target.write_text(text, encoding="utf-8")
    return _file_entry(target)


def _write_bytes(path: Path, data: bytes) -> dict:
    target = _assert_within(path)
    target.write_bytes(data)
    return _file_entry(target)


def _file_entry(path: Path) -> dict:
    stat = path.stat()
    return {
        "name": path.name,
        "path": str(path),
        "bytes": stat.st_size,
        "mtime": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
    }


def _transactions_frame(client, account: str) -> list[dict]:
    """把入账/出账合并成一张“方向 + 时间 + 对方账户 + 金额 + 摘要”的表。"""
    flows = graph_service.account_flows(client, account, limit=1000)
    records: list[dict] = []
    for row in flows["inbound"].to_dict(orient="records"):
        records.append(
            {
                "direction": "入账",
                "time": row.get("time"),
                "counterparty": row.get("counterparty"),
                "amount": row.get("amount"),
                "summary": row.get("summary"),
            }
        )
    for row in flows["outbound"].to_dict(orient="records"):
        records.append(
            {
                "direction": "出账",
                "time": row.get("time"),
                "counterparty": row.get("counterparty"),
                "amount": row.get("amount"),
                "summary": row.get("summary"),
            }
        )
    records.sort(key=lambda item: str(item.get("time") or ""), reverse=True)
    return records


def _export_html(client, account: str) -> dict | None:
    """可选 HTML：把中心账户的 1 跳资金图画成 Plotly HTML；失败静默跳过。"""
    try:
        from panels import build_account_figure
    except Exception:  # noqa: BLE001 - 没有 Plotly 时跳过
        return None
    try:
        flows = graph_service.account_flows(client, account, limit=200)
        if flows["edges"].empty:
            return None
        figure = build_account_figure(account, flows)
        path = EXPORT_DIR / f"account_{_safe_name(account)}_flow.html"
        target = _assert_within(path)
        figure.write_html(str(target), include_plotlyjs="cdn")
        return _file_entry(target)
    except Exception:  # noqa: BLE001 - 附加产物失败不影响主流程
        return None


def export_bundle(client, cfg: dict) -> dict:
    """导出当前证据，返回 {files, bundle, generated_at, errors}。

    任何单个文件写失败都记录到 errors，不阻塞其他文件。
    """
    ensure_dir()
    files: list[dict] = []
    errors: list[str] = []

    bundle = graph_service.build_bundle(client, cfg)
    summary = bundle["summary"]
    rings = bundle["rings"]
    fast_io = bundle["fast_io"]
    suspects = bundle["suspects"]

    summary_payload = {
        "generated_at": bundle["generated_at"],
        "platform": "Node3 图分析平台",
        "neo4j_uri": bundle["neo4j_uri"],
        "graph": {
            "nodes": summary.get("nodes", 0),
            "relationships": summary.get("relationships", 0),
            "accounts": summary.get("accounts", 0),
            "transfers": summary.get("transfers", 0),
            "query_ms": summary.get("query_ms"),
        },
        "counts": {
            "fan_in_accounts": int(len(bundle["fan_in"])),
            "rings": int(len(rings)),
            "fast_io_accounts": int(len(fast_io)),
            "suspects": int(len(suspects)),
        },
        "thresholds": bundle["thresholds"],
        "suspects": json_records(suspects),
        "fan_in": json_records(bundle["fan_in"]),
        "rings": json_records(rings),
        "fast_io": json_records(fast_io),
        "note": "所有结果来自 Neo4j 只读查询；未读取任何 is_laundering / is_synthetic_mule 标签。",
    }

    try:
        files.append(_write_text(EXPORT_DIR / "graph_summary.json", json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n"))
    except Exception as exc:  # noqa: BLE001
        errors.append(f"graph_summary.json：{type(exc).__name__}: {exc}")

    try:
        files.append(_write_bytes(EXPORT_DIR / "suspects.csv", csv_bytes(suspects, graph_service.SUSPECT_COLUMNS)))
    except Exception as exc:  # noqa: BLE001
        errors.append(f"suspects.csv：{type(exc).__name__}: {exc}")

    try:
        files.append(
            _write_bytes(
                EXPORT_DIR / "rings.csv",
                csv_bytes(rings, [column for column in graph_service.RING_COLUMNS if column != "hop_amounts"]),
            )
        )
    except Exception as exc:  # noqa: BLE001
        errors.append(f"rings.csv：{type(exc).__name__}: {exc}")

    try:
        files.append(_write_bytes(EXPORT_DIR / "fast_io.csv", csv_bytes(fast_io, graph_service.FAST_IO_COLUMNS)))
    except Exception as exc:  # noqa: BLE001
        errors.append(f"fast_io.csv：{type(exc).__name__}: {exc}")

    accounts = list(suspects["account"]) if not suspects.empty else []
    exported_accounts: list[str] = []
    for account in accounts[:MAX_ACCOUNT_EXPORTS]:
        try:
            records = _transactions_frame(client, str(account))
            name = f"transactions_{_safe_name(str(account))}.csv"
            files.append(
                _write_bytes(
                    EXPORT_DIR / name,
                    csv_bytes(
                        pd.DataFrame.from_records(
                            records,
                            columns=["direction", "time", "counterparty", "amount", "summary"],
                        ),
                        ["direction", "time", "counterparty", "amount", "summary"],
                    ),
                )
            )
            exported_accounts.append(str(account))
        except Exception as exc:  # noqa: BLE001
            errors.append(f"transactions_{account}.csv：{type(exc).__name__}: {exc}")

    if accounts:
        html_entry = _export_html(client, str(accounts[0]))
        if html_entry is not None:
            files.append(html_entry)

    return {
        "generated_at": bundle["generated_at"],
        "files": files,
        "errors": errors,
        "bundle": bundle,
        "transaction_accounts": exported_accounts,
        "export_dir": str(EXPORT_DIR),
        "html_note": "Plotly 可用时额外导出资金图 HTML" if any(f["name"].endswith(".html") for f in files) else "",
    }


def file_bytes(name: str) -> bytes:
    """读取 exports/ 下已生成的文件（供页面下载按钮使用）。"""
    path = _assert_within(EXPORT_DIR / Path(str(name)).name)
    return path.read_bytes()
