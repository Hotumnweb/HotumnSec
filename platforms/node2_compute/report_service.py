# -*- coding: utf-8 -*-
"""报告生成流程：prompt → 流式/整段生成 → 指标整理 → 写 artifacts。

页面与自测脚本共用这里的函数，保证“页面上生成”和“脚本自测”走同一条链路。
"""

from __future__ import annotations

import hashlib
import json

import artifacts_store
import evidence as evidence_lib
import ollama_client


def evidence_sha256(payload: dict) -> str:
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_prompt(summary: dict, task: dict | None) -> dict:
    prompt = evidence_lib.build_report_prompt(summary, task)
    stats = evidence_lib.prompt_stats(prompt)
    return {"prompt": prompt, "stats": stats, "messages": ollama_client.build_messages(prompt)}


def metrics_from_state(cfg: dict, state: dict, prompt_stats: dict) -> dict:
    elapsed = float(state.get("elapsed_s") or 0)
    eval_count = int(state.get("eval_count") or 0)
    return {
        "model": state.get("model") or cfg.get("model", ""),
        "ollama_base_url": cfg.get("ollama_base_url", ""),
        "elapsed_s": round(elapsed, 2),
        "first_token_s": state.get("first_token_s"),
        "load_s": state.get("load_s", 0),
        "eval_count": eval_count,
        "prompt_eval_count": int(state.get("prompt_eval_count") or 0),
        "tokens_per_second": state.get("tokens_per_second", 0),
        "wall_tokens_per_second": round(eval_count / elapsed, 2) if elapsed else 0.0,
        "num_ctx": cfg.get("num_ctx"),
        "temperature": cfg.get("temperature"),
        "max_tokens": cfg.get("max_tokens"),
        "think": bool(cfg.get("think")),
        "prompt_chars": prompt_stats.get("chars", 0),
        "prompt_approx_tokens": prompt_stats.get("approx_tokens", 0),
        "hit_max_tokens": bool(state.get("hit_max_tokens")),
    }


def save_generated_report(
    *,
    cfg: dict,
    task_id: str,
    case_id: str,
    body: str,
    state: dict,
    prompt_stats: dict,
    source_label: str,
    evidence_path: str,
    evidence_payload: dict,
    gpu: dict | None = None,
    output_dir: str | None = None,
) -> dict:
    """把生成结果写进 artifacts，并返回 md/json 路径与完整指标。"""
    metrics = metrics_from_state(cfg, state, prompt_stats)
    saved = artifacts_store.save_report(
        task_id=task_id,
        case_id=case_id,
        body=body,
        metrics=metrics,
        source_label=source_label,
        evidence_path=evidence_path,
        evidence_sha=evidence_sha256(evidence_payload),
        gpu=gpu or {},
        output_dir=output_dir,
    )
    artifacts_store.record_op(
        "报告生成",
        status="ok",
        detail=(
            f"task={task_id} model={metrics['model']} elapsed={metrics['elapsed_s']}s "
            f"tokens={metrics['eval_count']} tok/s={metrics['tokens_per_second']} "
            f"→ {saved['md_path']}"
        ),
        duration_ms=float(metrics.get("elapsed_s") or 0) * 1000,
        extra={"evidence": source_label},
    )
    return saved
