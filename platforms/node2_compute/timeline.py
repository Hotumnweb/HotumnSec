# -*- coding: utf-8 -*-
"""把 Node1 任务记录整理成时间线与表格数据（只读、无副作用）。"""

from __future__ import annotations

from datetime import datetime

STATUS_TONE = {
    "done": "ok",
    "ok": "ok",
    "completed": "ok",
    "success": "ok",
    "running": "warn",
    "warn": "warn",
    "queued": "info",
    "failed": "danger",
    "error": "danger",
    "fallback": "warn",
    "disabled": "muted",
}


def _tone(status: str) -> str:
    return STATUS_TONE.get(str(status or "").lower(), "muted")


def _parse_time(text: str) -> float:
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M:%S"):
        try:
            return datetime.strptime(str(text), fmt).timestamp()
        except (TypeError, ValueError):
            continue
    return 0.0


def task_events(task: dict, node2_reports: list[dict] | None = None) -> list[dict]:
    """任务时间线：创建 → 开始 → 各阶段 → 结束 → Node2 生成的报告。"""
    events: list[dict] = []
    if not task:
        return events

    events.append(
        {
            "time": task.get("created_at", ""),
            "title": "Node1 任务创建",
            "detail": f"任务号 {task.get('id', '')}；数据源 {task.get('flow_file') or '—'}",
            "tone": "info",
        }
    )
    if task.get("started_at"):
        events.append(
            {
                "time": task.get("started_at"),
                "title": "开始执行",
                "detail": (task.get("instruction") or "")[:160],
                "tone": "info",
            }
        )

    for step in task.get("steps") or []:
        status = step.get("status") or "done"
        detail = f"{step.get('target', '')} · {step.get('service', '')} · 耗时 {step.get('duration_s', '—')} s"
        if step.get("detail"):
            detail += f"\n{step.get('detail')}"
        events.append(
            {
                "time": step.get("finished_at", ""),
                "title": f"阶段完成：{step.get('service') or step.get('node')}",
                "detail": detail,
                "tone": _tone(status),
            }
        )

    if task.get("finished_at"):
        status = task.get("status")
        done = status == "completed"
        events.append(
            {
                "time": task.get("finished_at"),
                "title": "任务完成" if done else "任务失败",
                "detail": (
                    f"总耗时 {task.get('duration_s', '—')} s；"
                    f"解析 {task.get('intermediate', {}).get('parsed_count', '—')} 条；"
                    f"可疑账户 {task.get('suspicious', 0)} 个"
                    + (f"；错误：{task.get('error')}" if task.get("error") else "")
                ),
                "tone": "ok" if done else "danger",
            }
        )

    for report in node2_reports or []:
        events.append(
            {
                "time": report.get("generated_at") or report.get("mtime") or "",
                "title": "Node2 生成报告",
                "detail": (
                    f"{report.get('md_path', '').split(chr(92))[-1].split('/')[-1]} · "
                    f"模型 {report.get('model') or '—'} · 耗时 {report.get('elapsed_s') or '—'} s · "
                    f"{report.get('tokens_per_second') or '—'} tok/s"
                ),
                "tone": "ok",
            }
        )

    events.sort(key=lambda item: _parse_time(item.get("time", "")))
    return events


def stage_rows(task: dict) -> list[dict]:
    """阶段耗时表（Node1 记录 steps）。"""
    rows = []
    for step in task.get("steps") or []:
        rows.append(
            {
                "目标节点": step.get("target", ""),
                "阶段": step.get("service", step.get("node", "")),
                "状态": step.get("status", ""),
                "完成时间": step.get("finished_at", ""),
                "耗时(s)": step.get("duration_s", ""),
                "摘要": (step.get("detail") or "")[:100],
            }
        )
    return rows


def call_rows(task: dict) -> list[dict]:
    """node_calls 表：target / service / status / duration / detail。"""
    rows = []
    for call in task.get("node_calls") or []:
        rows.append(
            {
                "目标节点": call.get("target", ""),
                "调用服务": call.get("service", ""),
                "状态": call.get("status", ""),
                "耗时(s)": call.get("duration_s", ""),
                "完成时间": call.get("finished_at", ""),
                "摘要": (call.get("detail") or "")[:100],
            }
        )
    return rows


def failure_rows(task: dict) -> list[dict]:
    """失败 / 降级信息汇总。"""
    rows = []
    for call in task.get("node_calls") or []:
        status = str(call.get("status") or "").lower()
        if status and status not in {"done", "ok", "success", "completed"}:
            rows.append(
                {
                    "来源": "node_calls",
                    "对象": f"{call.get('target', '')} · {call.get('service', '')}",
                    "状态": call.get("status", ""),
                    "说明": call.get("detail", ""),
                }
            )
    llm_status = str(task.get("llm_status") or "").lower()
    if llm_status and llm_status not in {"ok", "disabled", "none"}:
        rows.append(
            {
                "来源": "任务",
                "对象": "report_agent",
                "状态": task.get("llm_status"),
                "说明": "大模型调用降级（Node1 侧已用规则模板兜底）",
            }
        )
    if task.get("error"):
        rows.append(
            {"来源": "任务", "对象": "task", "状态": "failed", "说明": task.get("error")}
        )
    return rows
