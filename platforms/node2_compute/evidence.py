# -*- coding: utf-8 -*-
"""证据处理：字段白名单清洗、KPI 归纳、报告 prompt 构造、上传校验。

关键安全约束（对应任务边界“不读取 is_laundering / is_synthetic_mule 标签”）：
1. 清洗阶段直接删除所有标签类字段（is_*、label、laundering_pattern、ring_id 等），
   上传的 evidence 落盘时保存的也是清洗后的版本；
2. prompt 只从白名单字段（account / upstream_count / inflow / amount_cv /
   accounts / length / amount / span_hours / hit_count / outflow）取数，
   模型不可能看到标签，也不会把标签写进报告；
3. 所有计数、金额都来自 evidence 本身，缺字段时如实显示“—”，不猜。
"""

from __future__ import annotations

import json
import re
from typing import Any

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_LIST_ITEMS = 500

# 标签类字段：出现在 evidence / meta 的任何层级都会被删除
BANNED_KEYS = {
    "is_laundering",
    "is_synthetic_mule",
    "is_fraud",
    "is_suspect",
    "fraud_label",
    "label",
    "labels",
    "laundering_pattern",
    "pattern_type",
    "ring_id",
    "ring_type",
    "graph_label",
    "tag",
    "tags",
    "embedding",
}

GATHER_FIELDS = ("account", "window_start", "upstream_count", "inflow", "amount_cv")
CYCLE_FIELDS = ("accounts", "length", "amount", "span_hours")
FAST_IO_FIELDS = ("account", "hit_count", "outflow")

_LABEL_KEY_HINT = re.compile(r"^(is_|label|tag)", re.IGNORECASE)


def _is_banned_key(key: Any) -> bool:
    text = str(key).strip().lower()
    return text in BANNED_KEYS or bool(_LABEL_KEY_HINT.match(text))


def sanitize(value: Any, depth: int = 0, counter: dict | None = None) -> Any:
    """递归删除标签字段，返回干净副本。counter["dropped"] 记录删除数量。"""
    counter = counter if counter is not None else {"dropped": 0}
    if depth > 8:
        return None
    if isinstance(value, dict):
        clean: dict = {}
        for key, item in value.items():
            if _is_banned_key(key):
                counter["dropped"] += 1
                continue
            clean[str(key)] = sanitize(item, depth + 1, counter)
        return clean
    if isinstance(value, (list, tuple)):
        return [sanitize(item, depth + 1, counter) for item in list(value)[:MAX_LIST_ITEMS]]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _num(value, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _int(value) -> int | None:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _money(value: float) -> str:
    if value is None:
        return "—"
    return f"{value:,.2f}"


def _pick(item: dict, fields: tuple[str, ...]) -> dict:
    return {field: item.get(field) for field in fields if field in item}


def summarize(payload: dict, dropped: int = 0) -> dict:
    """把 evidence 归纳成页面 KPI 与 prompt 素材（只使用白名单字段）。"""
    evidence = (payload or {}).get("evidence") or {}
    gather = [item for item in evidence.get("gather") or [] if isinstance(item, dict)]
    cycles = [item for item in evidence.get("cycles") or [] if isinstance(item, dict)]
    fast_io = [item for item in evidence.get("fast_io") or [] if isinstance(item, dict)]

    gather = sorted(
        gather,
        key=lambda item: (_num(item.get("upstream_count")), _num(item.get("inflow"))),
        reverse=True,
    )
    cycles = sorted(cycles, key=lambda item: _num(item.get("amount")), reverse=True)
    fast_io = sorted(
        fast_io,
        key=lambda item: (_num(item.get("hit_count")), _num(item.get("outflow"))),
        reverse=True,
    )

    gather_accounts = {str(item.get("account")) for item in gather if item.get("account")}
    cycle_accounts: set[str] = set()
    for item in cycles:
        for account in item.get("accounts") or []:
            if account:
                cycle_accounts.add(str(account))
    fast_accounts = {str(item.get("account")) for item in fast_io if item.get("account")}

    suspects = sorted(gather_accounts | cycle_accounts | fast_accounts)
    strong = gather_accounts | cycle_accounts
    weak = fast_accounts - strong

    meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}
    summary = {
        "case_id": str(payload.get("case_id") or "").strip(),
        "meta": meta,
        "gather": gather[:8],
        "cycles": cycles[:6],
        "fast_io": fast_io[:8],
        "counts": {
            "gather": len(gather),
            "cycles": len(cycles),
            "fast_io": len(fast_io),
            "fast_overlap": len(fast_accounts & strong),
        },
        "accounts": {
            "gather": len(gather_accounts),
            "cycle": len(cycle_accounts),
            "fast": len(fast_accounts),
            "strong": len(strong),
            "weak": len(weak),
            "suspects": len(suspects),
        },
        "suspect_list": suspects[:20],
        "amounts": {
            "gather_inflow": round(sum(_num(item.get("inflow")) for item in gather), 2),
            "fast_outflow": round(sum(_num(item.get("outflow")) for item in fast_io), 2),
            "cycle_max": round(max((_num(item.get("amount")) for item in cycles), default=0.0), 2),
        },
        "labels_dropped": int(dropped or 0),
        "evidence_strong_count": _int(evidence.get("strong_count")),
        "evidence_weak_count": _int(evidence.get("weak_count")),
        "has_summary": isinstance(evidence.get("summary"), dict),
    }
    return summary


def _parse_evidence_payload(payload: Any) -> tuple[dict, int]:
    """校验 evidence JSON 结构，返回 (清洗后的 payload, 删除的标签字段数)。"""
    if not isinstance(payload, dict):
        raise ValueError("evidence 必须是 JSON 对象")
    evidence = payload.get("evidence")
    if not isinstance(evidence, dict):
        raise ValueError("缺少 evidence 字段（应为 {gather:[], cycles:[], fast_io:[]} 结构）")
    for key in ("gather", "cycles", "fast_io"):
        value = evidence.get(key)
        if value is not None and not isinstance(value, list):
            raise ValueError(f"evidence.{key} 必须是数组")
    if not any(evidence.get(key) for key in ("gather", "cycles", "fast_io")):
        raise ValueError("evidence.gather / cycles / fast_io 都是空的，没有可生成报告的证据")

    counter = {"dropped": 0}
    clean = sanitize(payload, counter=counter)
    return clean, counter["dropped"]


def parse_upload(raw: bytes, filename: str = "") -> dict:
    """解析并校验上传的 evidence JSON 字节。返回 {ok, payload, dropped, error}。"""
    if not raw:
        return {"ok": False, "payload": {}, "dropped": 0, "error": "上传文件为空"}
    if len(raw) > MAX_UPLOAD_BYTES:
        return {
            "ok": False,
            "payload": {},
            "dropped": 0,
            "error": f"文件过大（{len(raw) / 1024 / 1024:.1f} MB），上限 20 MB",
        }
    try:
        payload = json.loads(raw.decode("utf-8-sig", errors="replace"))
    except json.JSONDecodeError as exc:
        return {
            "ok": False,
            "payload": {},
            "dropped": 0,
            "error": f"不是合法 JSON：{exc}（文件名：{filename or '未命名'}）",
        }
    try:
        clean, dropped = _parse_evidence_payload(payload)
    except ValueError as exc:
        return {"ok": False, "payload": {}, "dropped": 0, "error": str(exc)}
    return {"ok": True, "payload": clean, "dropped": dropped, "error": ""}


def validate_payload(payload: dict) -> dict:
    """校验共享目录读到的 evidence（结构不对时给出明确原因）。"""
    try:
        clean, dropped = _parse_evidence_payload(payload)
    except ValueError as exc:
        return {"ok": False, "payload": {}, "dropped": 0, "error": str(exc)}
    return {"ok": True, "payload": clean, "dropped": dropped, "error": ""}


def _task_meta(task: dict | None) -> dict:
    task = task or {}
    intermediate = task.get("intermediate") or {}
    return {
        "task_id": str(task.get("id") or ""),
        "flow_file": str(task.get("flow_file") or ""),
        "parsed_count": intermediate.get("parsed_count"),
        "accounts": intermediate.get("accounts"),
        "transfers": intermediate.get("transfers"),
    }


def build_report_prompt(summary: dict, task: dict | None = None) -> str:
    """从证据事实构造报告 prompt；只使用白名单字段。"""
    meta = _task_meta(task)
    evidence_meta = summary.get("meta") or {}
    counts = summary.get("counts") or {}
    accounts = summary.get("accounts") or {}
    amounts = summary.get("amounts") or {}

    parsed = meta.get("parsed_count")
    if parsed in (None, ""):
        parsed = evidence_meta.get("交易笔数", "—")
    graph_accounts = meta.get("accounts")
    graph_transfers = meta.get("transfers")
    if graph_accounts in (None, ""):
        graph_accounts = evidence_meta.get("图账户", "—")
    if graph_transfers in (None, ""):
        graph_transfers = evidence_meta.get("转账边", "—")
    graph_scale = evidence_meta.get("图谱规模") or ""
    flow_file = meta.get("flow_file") or evidence_meta.get("数据源") or "—"
    task_id = meta.get("task_id") or (summary.get("case_id") or "—")

    lines: list[str] = []
    lines.append(
        "以下是 Node1 对一批银行流水做结构化分析后生成的 **evidence JSON 与图规则结果**（事实，不是推测）。"
        "Node2 算力平台只读取这份 evidence 文件并调用本地 Ollama 生成报告，"
        "**没有直接查询 Neo4j / 图数据库**。请据此撰写研判报告。"
    )
    lines.append("")
    lines.append("## 一、任务与数据")
    lines.append(f"- 任务号：{task_id}")
    lines.append(f"- 数据来源：Node1 生成的 evidence JSON（原始流水：{flow_file}）")
    lines.append(f"- 本批流水：{parsed} 条交易")
    if graph_scale:
        lines.append(f"- 图谱规模：{graph_scale}")
    else:
        lines.append(f"- 图谱规模：{graph_accounts} 个账户 / {graph_transfers} 条转账")
    lines.append(
        "- 规则口径：多层归集 = 24 小时窗口、≥4 个不同上游账户、金额离散系数 ≤0.15；"
        "环形转账 = 3~6 跳、时间严格递增、金额逐跳 0.90~1.10 倍、跨度 ≤7 天；"
        "快进快出 = 48 小时窗口、转出 ≥95%、账户交易笔数 ≤8"
    )
    lines.append(
        f"- 命中统计：多层归集 {counts.get('gather', 0)} 个账户；"
        f"环形转账 {counts.get('cycles', 0)} 条链（覆盖 {accounts.get('cycle', 0)} 个账户）；"
        f"快进快出规则命中 {counts.get('fast_io', 0)} 个账户；"
        f"去重可疑账户 {accounts.get('suspects', 0)} 个"
        f"（强证据账户 {accounts.get('strong', 0)} 个）"
    )
    lines.append(
        f"- 辅助证据口径：快进快出规则命中 {counts.get('fast_io', 0)} 个账户，"
        f"其中 {counts.get('fast_overlap', 0)} 个同时命中强证据；"
        f"去掉与强证据重叠后的唯一辅助账户为 {accounts.get('weak', 0)} 个。"
        f"报告若写“辅助证据”，只能指这 {accounts.get('weak', 0)} 个，不能与 {counts.get('fast_io', 0)} 混用。"
    )
    lines.append("")
    lines.append("## 二、图规则命中的证据")

    if summary.get("gather"):
        lines.append("【强证据 · 多层归集】24 小时内 ≥4 个上游账户汇入、金额高度接近：")
        for item in summary["gather"][:4]:
            lines.append(
                f"- 账户 `{item.get('account')}`：上游 {item.get('upstream_count')} 个，"
                f"汇入约 {_money(_num(item.get('inflow')))} USD，"
                f"金额离散系数 {item.get('amount_cv')}"
            )
        if counts.get("gather", 0) > 4:
            lines.append(f"- 其余 {counts['gather'] - 4} 个归集账户未逐条列出。")
    else:
        lines.append("【强证据 · 多层归集】本次未命中。")

    if summary.get("cycles"):
        lines.append("【强证据 · 环形转账】时间递增、金额逐跳递减的闭环资金链：")
        for item in summary["cycles"][:3]:
            accounts_list = [str(account) for account in item.get("accounts") or []]
            chain = " -> ".join(accounts_list + [accounts_list[0]]) if accounts_list else ""
            lines.append(
                f"- {chain}（{item.get('length')} 跳，涉案金额约 "
                f"{_money(_num(item.get('amount')))} USD，跨度约 {item.get('span_hours')} 小时）"
            )
        if counts.get("cycles", 0) > 3:
            lines.append(f"- 其余 {counts['cycles'] - 3} 条环链未逐条列出。")
    else:
        lines.append("【强证据 · 环形转账】本次未命中。")

    if summary.get("fast_io"):
        lines.append("【辅助证据 · 快进快出】48 小时内转出 ≥95% 收款金额且交易笔数较少：")
        for item in summary["fast_io"][:4]:
            lines.append(
                f"- 账户 `{item.get('account')}`：命中 {item.get('hit_count')} 次，"
                f"转出约 {_money(_num(item.get('outflow')))} USD"
            )
        if counts.get("fast_io", 0) > 4:
            lines.append(f"- 其余 {counts['fast_io'] - 4} 个账户未逐条列出。")
    else:
        lines.append("【辅助证据 · 快进快出】本次未命中。")

    lines.append("")
    lines.append("## 三、写作要求")
    lines.append("请撰写《涉案资金穿透研判报告》，必须包含以下四个部分（使用 Markdown 二级标题）：")
    lines.append("## 一、资金网络特征")
    lines.append("## 二、重点账户与规则命中")
    lines.append("## 三、风险判断")
    lines.append("## 四、下一步侦查建议")
    lines.append("")
    lines.append("要求：")
    lines.append(
        "1. 语言严谨、专业，符合公安机关资金研判报告风格；全文控制在 **900~1100 字**（不超过 1100 个汉字），"
        "宁可概括也不要长篇罗列，确保四个部分都能写完；"
    )
    lines.append("2. 所有账户、金额、时间只能引用上面给出的事实，不得编造；")
    lines.append(
        "3. 数据来源表述：报告只能写“基于 Node1 生成的 evidence JSON 与图规则结果”，"
        "禁止写“Node2 查询了图数据库/Neo4j”“本次研判基于图数据库对……”，Node2 没有直连图数据库；"
    )
    lines.append(
        "4. 证据口径：强证据 = 多层归集 + 环形转账账户；辅助证据 = 快进快出规则命中账户中去掉与强证据重叠后的唯一账户"
        f"（本批为 {accounts.get('weak', 0)} 个，而快进快出命中是 {counts.get('fast_io', 0)} 个，两者不能混用）；"
    )
    lines.append("5. 金额单位为 USD，请用 USD 表述，不要写成人民币“元”；")
    lines.append("6. 全文点名账户合计不超过 5 个，其余用“其余 N 个账户”概括，不要逐条复述上面所有条目；")
    lines.append(
        "7. 禁止自行汇总或估算金额，不要写“涉案总额”“超 X 万/超百万”这类上面没有给出的数字，"
        "金额只能逐个引用；"
    )
    lines.append("8. 报告要体现“水房归集”“卡农过渡”“环形流转”的洗钱逻辑；")
    lines.append("9. 只输出报告正文，不要输出思考过程、寒暄或免责声明，也不要重复本提示词。")
    return "\n".join(lines)


def prompt_stats(prompt: str) -> dict:
    """粗略估算 prompt 规模，用于在页面上提示是否接近上下文上限。"""
    return {"chars": len(prompt), "approx_tokens": int(len(prompt) / 1.6)}
