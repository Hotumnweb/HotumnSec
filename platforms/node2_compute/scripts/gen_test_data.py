# -*- coding: utf-8 -*-
"""生成本地测试数据：仅供开发自测的任务与证据数据（平台默认不读取）。

为什么需要它：Node2 与 Node1 的 SMB 共享（\\\\192.168.0.199\\JingLianShare）在比赛机房里
不一定放通。为了让开发自测在没有共享时也能验证“任务时间线 → evidence → 报告生成”，
本脚本用仓库自带的合成数据（data/synthetic_aml）复算一遍图规则，写出与 Node1 落盘格式
一致的镜像：

    artifacts/test_node1/runtime/tasks/<task_id>.json
    artifacts/test_node1/reports/<case_id>_evidence.json

**只读取 transaction_id / timestamp / sender_account_id / receiver_account_id / amount_usd，
不读取 is_laundering、is_synthetic_mule、laundering_pattern、ring_id 等标签列。**

用法：
    cd platforms\\node2_compute
    python scripts/gen_test_data.py
"""

from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

PLATFORM_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = PLATFORM_DIR.parent.parent
DATA_CSV = REPO_ROOT / "data" / "synthetic_aml" / "transactions.csv"
TEST_DATA_DIR = PLATFORM_DIR / "artifacts" / "test_node1"
TASK_DIR = TEST_DATA_DIR / "runtime" / "tasks"
REPORT_DIR = TEST_DATA_DIR / "reports"

WINDOW_FAN_IN_HOURS = 24
MIN_UPSTREAM = 4
MAX_CV = 0.15
WINDOW_FAST_IO_HOURS = 48
FAST_IO_RATIO = 0.95
MAX_ACCOUNT_TX = 8
CYCLE_MIN, CYCLE_MAX = 3, 6
CYCLE_SPAN_DAYS = 7
CYCLE_RATIO_LO, CYCLE_RATIO_HI = 0.90, 1.10


def load_transactions(path: Path) -> list[dict]:
    """只读结构性字段，显式排除标签列。"""
    frame = pd.read_csv(
        path,
        usecols=[
            "transaction_id",
            "timestamp",
            "sender_account_id",
            "receiver_account_id",
            "amount_usd",
        ],
    )
    records = []
    for row in frame.itertuples(index=False):
        records.append(
            {
                "tx_id": str(row.transaction_id),
                "ts": int(datetime.fromisoformat(str(row.timestamp)).timestamp()),
                "src": str(row.sender_account_id),
                "dst": str(row.receiver_account_id),
                "amount": float(row.amount_usd),
            }
        )
    return records


def build_indexes(records: list[dict]) -> tuple[dict, dict, dict]:
    incoming: dict[str, list] = defaultdict(list)
    outgoing: dict[str, list] = defaultdict(list)
    tx_count: dict[str, int] = defaultdict(int)
    for record in records:
        incoming[record["dst"]].append((record["ts"], record["amount"], record["src"]))
        outgoing[record["src"]].append((record["ts"], record["amount"], record["dst"]))
        tx_count[record["src"]] += 1
        tx_count[record["dst"]] += 1
    for edges in incoming.values():
        edges.sort()
    for edges in outgoing.values():
        edges.sort()
    return incoming, outgoing, tx_count


def find_fan_in(incoming: dict) -> list[dict]:
    window = WINDOW_FAN_IN_HOURS * 3600
    results = []
    for hub, edges in incoming.items():
        best = None
        count = len(edges)
        for index in range(count):
            start = edges[index][0]
            rows = [edge for edge in edges[index:] if edge[0] <= start + window]
            senders = {edge[2] for edge in rows}
            if len(senders) < MIN_UPSTREAM:
                continue
            amounts = [edge[1] for edge in rows]
            mean = sum(amounts) / len(amounts)
            if mean <= 0:
                continue
            variance = sum((value - mean) ** 2 for value in amounts) / len(amounts)
            cv = (variance ** 0.5) / mean
            if cv > MAX_CV:
                continue
            candidate = {
                "account": hub,
                "window_start": datetime.fromtimestamp(start).strftime("%Y-%m-%d %H:%M:%S"),
                "upstream_count": len(senders),
                "inflow": round(sum(amounts), 2),
                "amount_cv": round(cv, 4),
            }
            if best is None or candidate["upstream_count"] > best["upstream_count"]:
                best = candidate
        if best:
            results.append(best)
    results.sort(key=lambda item: (item["upstream_count"], item["inflow"]), reverse=True)
    return results[:50]


def find_fast_io(incoming: dict, outgoing: dict, tx_count: dict) -> list[dict]:
    window = WINDOW_FAST_IO_HOURS * 3600
    results = []
    for account, ins in incoming.items():
        if tx_count.get(account, 0) > MAX_ACCOUNT_TX:
            continue
        outs = outgoing.get(account) or []
        if not outs:
            continue
        hits = 0
        outflow = 0.0
        for ts_in, amount_in, _src in ins:
            for ts_out, amount_out, _dst in outs:
                if ts_in <= ts_out <= ts_in + window and amount_out >= amount_in * FAST_IO_RATIO:
                    hits += 1
                    outflow += amount_out
        if hits:
            results.append(
                {"account": account, "hit_count": hits, "outflow": round(outflow, 2)}
            )
    results.sort(key=lambda item: (item["hit_count"], item["outflow"]), reverse=True)
    return results[:50]


def find_cycles(
    outgoing: dict,
    time_budget_s: float = 120.0,
    expansion_cap: int = 400_000,
) -> tuple[list[dict], dict]:
    """时间递增、金额逐跳 0.90~1.10 倍的闭环；带时间/展开次数上限。"""
    span_seconds = CYCLE_SPAN_DAYS * 24 * 3600
    found: dict[tuple, list[str]] = {}
    stats = {"expansions": 0, "truncated": False, "seconds": 0.0}
    deadline = time.monotonic() + time_budget_s

    def canonical(path: list[str]) -> tuple:
        return min(tuple(path[i:] + path[:i]) for i in range(len(path)))

    def dfs(start, path, path_set, last_amount, last_time, first_time) -> None:
        if stats["truncated"]:
            return
        for timestamp, amount, dst in outgoing.get(path[-1], ()):
            stats["expansions"] += 1
            if stats["expansions"] > expansion_cap or time.monotonic() > deadline:
                stats["truncated"] = True
                return
            if timestamp <= last_time:
                continue
            if timestamp - first_time > span_seconds:
                break
            if not (CYCLE_RATIO_LO * last_amount <= amount <= CYCLE_RATIO_HI * last_amount):
                continue
            if dst == start:
                if len(path) >= CYCLE_MIN:
                    found.setdefault(canonical(path), list(path))
                continue
            if dst in path_set or len(path) >= CYCLE_MAX:
                continue
            path.append(dst)
            path_set.add(dst)
            dfs(start, path, path_set, amount, timestamp, first_time)
            path.pop()
            path_set.remove(dst)

    started = time.monotonic()
    for start in list(outgoing):
        if stats["truncated"]:
            break
        for timestamp, amount, dst in outgoing[start]:
            if dst == start:
                continue
            dfs(start, [start, dst], {start, dst}, amount, timestamp, timestamp)
    stats["seconds"] = round(time.monotonic() - started, 2)

    cycles = []
    for nodes in found.values():
        hops = []
        last_time = None
        ok = True
        for index, node in enumerate(nodes):
            nxt = nodes[(index + 1) % len(nodes)]
            edge = None
            for timestamp, amount, dst in outgoing.get(node, ()):
                if dst == nxt and (last_time is None or timestamp > last_time):
                    edge = (timestamp, amount)
                    break
            if edge is None:
                ok = False
                break
            hops.append(edge)
            last_time = edge[0]
        if not ok:
            continue
        cycles.append(
            {
                "accounts": nodes,
                "length": len(nodes),
                "amount": round(max(amount for _, amount in hops), 2),
                "span_hours": round((hops[-1][0] - hops[0][0]) / 3600, 2),
            }
        )
    cycles.sort(key=lambda item: item["amount"], reverse=True)
    stats["found"] = len(cycles)
    stats["kept"] = min(len(cycles), 20)
    return cycles[:20], stats


def main() -> int:
    parser = argparse.ArgumentParser(description="生成本地测试数据（无标签，仅供开发自测）")
    parser.add_argument("--cycle-budget", type=float, default=120.0)
    args = parser.parse_args()

    if not DATA_CSV.is_file():
        print(f"[ERROR] 找不到合成数据：{DATA_CSV}")
        return 1

    print(f"[1/5] 读取流水（只取结构性列，不读标签）：{DATA_CSV}")
    records = load_transactions(DATA_CSV)
    incoming, outgoing, tx_count = build_indexes(records)
    print(f"      交易 {len(records):,} 条，账户 {len(tx_count):,} 个")

    print("[2/5] 复算多层归集（24h / ≥4 上游 / CV≤0.15）……")
    gather = find_fan_in(incoming)
    print(f"      命中 {len(gather)} 个归集账户")

    print("[3/5] 复算快进快出（48h / ≥95% / 账户笔数≤8）……")
    fast_io = find_fast_io(incoming, outgoing, tx_count)
    print(f"      命中 {len(fast_io)} 个账户")

    print(f"[4/5] 复算环形转账（3~6 跳 / 时间递增 / 金额 0.9~1.1）预算 {args.cycle_budget:.0f}s ……")
    cycles, cycle_stats = find_cycles(outgoing, time_budget_s=args.cycle_budget)
    print(
        f"      命中 {cycle_stats['found']} 条，保留 {cycle_stats['kept']} 条；"
        f"展开 {cycle_stats['expansions']:,} 次，用时 {cycle_stats['seconds']}s"
        + ("（达到上限，结果可能不完整）" if cycle_stats["truncated"] else "")
    )

    now = datetime.now().replace(microsecond=0)
    created = now - timedelta(minutes=9)
    started = now - timedelta(minutes=8, seconds=50)
    finished = now - timedelta(minutes=8)
    task_id = "T" + created.strftime("%Y%m%d_%H%M%S") + "_test"
    case_id = created.strftime("%Y%m%d_%H%M%S")

    gather_accounts = {item["account"] for item in gather}
    cycle_accounts = {account for item in cycles for account in item["accounts"]}
    fast_accounts = {item["account"] for item in fast_io}
    strong = gather_accounts | cycle_accounts
    weak = fast_accounts - strong
    suspects = strong | fast_accounts

    evidence = {
        "case_id": case_id,
        "meta": {
            "数据源": "data/synthetic_aml/transactions.csv",
            "交易笔数": len(records),
            "图谱规模": f"{len(tx_count):,} 个账户 / {len(records):,} 条转账",
            "强证据账户": len(strong),
            "辅助证据账户": len(weak),
            "可疑账户": len(suspects),
            "金额单位": "USD（合成数据）",
            "规则口径": "归集 24h≥4 上游 CV≤0.15；环链 3~6 跳金额 0.9~1.1 倍跨度≤7 天；快进快出 48h≥95% 且笔数≤8",
            "镜像说明": "由 Node2 本地脚本依据合成数据复算，不是 Node1 的真实任务",
        },
        "evidence": {
            "gather": gather,
            "cycles": cycles,
            "fast_io": fast_io,
            "strong_count": len(strong),
            "weak_count": len(weak),
            "summary": {"accounts": len(tx_count), "transfers": len(records)},
        },
    }

    steps = [
        ("Node1", "Supervisor 调度决策", 0.4, "任务拆解：解析 → 建图 → 规则 → 报告"),
        ("Node3", "流水解析与建图", 12.6, f"写入 {len(records):,} 条转账"),
        ("Node3", "图规则查询", 9.8, f"归集 {len(gather)} / 环链 {len(cycles)} / 快进快出 {len(fast_io)}"),
    ]
    step_records = []
    cursor = started
    for target, service, duration, detail in steps:
        cursor = cursor + timedelta(seconds=duration)
        step_records.append(
            {
                "node": service,
                "target": target,
                "service": service,
                "status": "done",
                "finished_at": cursor.strftime("%Y-%m-%d %H:%M:%S"),
                "duration_s": duration,
                "detail": detail,
            }
        )

    task = {
        "id": task_id,
        "created_at": created.strftime("%Y-%m-%d %H:%M:%S"),
        "updated_at": finished.strftime("%Y-%m-%d %H:%M:%S"),
        "instruction": "对 data/synthetic_aml 全量流水做资金穿透研判",
        "flow_file": "data/synthetic_aml/transactions.csv",
        "preset": "全量研判",
        "enable_report": False,
        "status": "completed",
        "progress": 1.0,
        "started_at": started.strftime("%Y-%m-%d %H:%M:%S"),
        "finished_at": finished.strftime("%Y-%m-%d %H:%M:%S"),
        "duration_s": round((finished - started).total_seconds(), 1),
        "steps": step_records,
        "node_calls": [
            {
                "target": item["target"],
                "service": item["service"],
                "duration_s": item["duration_s"],
                "finished_at": item["finished_at"],
                "status": "done",
                "detail": item["detail"][:160],
            }
            for item in step_records
            if item["target"] != "Node1"
        ],
        "intermediate": {
            "parsed_count": len(records),
            "accounts": len(tx_count),
            "transfers": len(records),
            "gather": len(gather),
            "cycles": len(cycles),
            "fast_io": len(fast_io),
            "strong": len(strong),
            "weak": len(weak),
            "suspects": len(suspects),
        },
        "logs": [
            f"[TASK] 接收任务 {task_id}",
            "[Supervisor] 任务拆解：解析流水 → 建图 → 规则查询 → 研判报告",
            f"[ParsingAgent] 解析 data/synthetic_aml/transactions.csv：{len(records):,} 条交易",
            f"[ParsingAgent] 写入 Neo4j：{len(tx_count):,} 个账户 / {len(records):,} 条转账",
            f"[GraphAgent] 多层归集命中 {len(gather)} 个账户；环形转账 {len(cycles)} 条；快进快出 {len(fast_io)} 个账户",
            "[ReportAgent] AI 报告未启用（ENABLE_REPORT_AGENT=0），报告交由 Node2 算力平台生成",
            "[TASK] 任务完成，证据已落盘 reports/" + case_id + "_evidence.json",
        ],
        "suspicious": len(suspects),
        "report_path": "",
        "evidence_path": f"reports/{case_id}_evidence.json",
        "llm_status": "disabled",
        "case_id": case_id,
        "conclusion": "",
        "error": "",
        "follow_ups": [],
    }

    TASK_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (TASK_DIR / f"{task_id}.json").write_text(
        json.dumps(task, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (REPORT_DIR / f"{case_id}_evidence.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (TEST_DATA_DIR / "README.md").write_text(
        "# 本地测试数据（只读，仅供开发自测）\n\n"
        "数据来自 `data/synthetic_aml/transactions.csv` 的结构性列（发送/接收/时间/金额），\n"
        "由 `scripts/gen_test_data.py` 按 Node1 的三条图规则口径复算生成。\n\n"
        "- `runtime/tasks/<task_id>.json`：与 Node1 任务记录同结构；\n"
        "- `reports/<case_id>_evidence.json`：与 Node1 证据同结构；\n"
        "- 不含 `is_laundering` / `is_synthetic_mule` 等标签字段；\n"
        "- 用途：开发自测任务时间线、日志与报告生成链路；平台默认数据源仍是 Node1 共享目录。\n",
        encoding="utf-8",
    )

    print("[5/5] 写入本地测试数据：")
    print(f"      任务：{TASK_DIR / (task_id + '.json')}")
    print(f"      证据：{REPORT_DIR / (case_id + '_evidence.json')}")
    print(
        f"      归集 {len(gather)} / 环链 {len(cycles)} / 快进快出 {len(fast_io)} / "
        f"强证据 {len(strong)} / 辅助 {len(weak)} / 可疑 {len(suspects)}"
    )
    print(f"      自测方式：$env:NODE1_SHARE = '{TEST_DATA_DIR}'")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
