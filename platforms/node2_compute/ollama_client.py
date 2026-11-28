# -*- coding: utf-8 -*-
"""Ollama 接入层：连接测试、模型预热、流式生成。

为什么直接用 Ollama 原生 API：
1. 原生 /api/chat 会返回 eval_count、eval_duration、load_duration，
   可以算出真实的 tok/s 与模型加载耗时，而不是前端估算；
2. 只有原生接口能设置 num_ctx / num_predict / think；
3. 所有请求都显式带超时，避免页面在模型加载时无限转圈。

本模块只读 Ollama HTTP 接口，不修改任何 Node1 文件，也不写 Node1 的 .env。
"""

from __future__ import annotations

import json
import time
from typing import Iterator

import requests

from diagnose import explain_http, explain_request, explain_stream_state

SYSTEM_PROMPT = (
    "你是一名资深的公安反诈中心资金研判专家，熟悉电信网络诈骗资金流侦查、"
    "水房归集、卡农过渡账户和环形转账等洗钱手法。"
    "你只能依据用户提供的结构化图查询事实撰写报告，严禁编造账户、金额、时间或案件背景。"
    "不同证据类别（多层归集 / 环形转账 / 快进快出）的账户不得交叉混用。"
    "输出使用简体中文 Markdown，只输出报告正文，不要输出思考过程、寒暄或免责声明。"
)

WARMUP_PROMPT = "只回复四个字：连接正常"


def build_messages(prompt: str, system_prompt: str | None = SYSTEM_PROMPT) -> list[dict]:
    messages: list[dict] = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})
    return messages


def _chat_url(base_url: str) -> str:
    return f"{base_url.rstrip('/')}/api/chat"


def _tags_url(base_url: str) -> str:
    return f"{base_url.rstrip('/')}/api/tags"


def _ps_url(base_url: str) -> str:
    return f"{base_url.rstrip('/')}/api/ps"


def _options(cfg: dict, num_predict: int | None = None, temperature: float | None = None) -> dict:
    return {
        "temperature": cfg.get("temperature", 0.1) if temperature is None else temperature,
        "num_predict": cfg.get("max_tokens", 1400) if num_predict is None else num_predict,
        "num_ctx": cfg.get("num_ctx", 8192),
    }


def _payload(
    cfg: dict,
    messages: list[dict],
    stream: bool,
    num_predict: int | None = None,
    temperature: float | None = None,
) -> dict:
    payload = {
        "model": cfg["model"],
        "messages": messages,
        "stream": stream,
        "keep_alive": cfg.get("keep_alive", "10m"),
        "options": _options(cfg, num_predict=num_predict, temperature=temperature),
    }
    if cfg.get("think") is not None:
        payload["think"] = bool(cfg.get("think"))
    return payload


def _ns_to_s(value) -> float:
    try:
        return round(float(value) / 1e9, 3)
    except (TypeError, ValueError):
        return 0.0


def _tok_per_s(count, duration_ns) -> float:
    try:
        seconds = float(duration_ns) / 1e9
        if seconds <= 0:
            return 0.0
        return round(float(count) / seconds, 2)
    except (TypeError, ValueError, ZeroDivisionError):
        return 0.0


def _normalize_model(item: dict) -> dict:
    details = item.get("details") or {}
    size = item.get("size")
    return {
        "name": item.get("name") or item.get("model") or "",
        "size_gb": round(float(size) / 1024**3, 2) if size else None,
        "modified_at": item.get("modified_at") or "",
        "family": details.get("family") or "",
        "parameter_size": details.get("parameter_size") or "",
        "quantization_level": details.get("quantization_level") or "",
        "context_length": details.get("context_length"),
        "capabilities": item.get("capabilities") or [],
    }


def list_tags(base_url: str, timeout: float = 5.0) -> dict:
    """GET /api/tags：模型列表 + 连接延迟。"""
    started = time.perf_counter()
    try:
        response = requests.get(_tags_url(base_url), timeout=timeout)
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
    except Exception as exc:  # noqa: BLE001 - 网络异常统一转成可展示信息
        return {
            "ok": False,
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
            "models": [],
            "error": f"{type(exc).__name__}: {exc}",
            "error_info": explain_request(exc, base_url),
        }

    if response.status_code != 200:
        return {
            "ok": False,
            "latency_ms": latency_ms,
            "models": [],
            "error": f"HTTP {response.status_code}",
            "error_info": explain_http(response.status_code, response.text),
        }

    try:
        data = response.json()
    except ValueError as exc:
        return {
            "ok": False,
            "latency_ms": latency_ms,
            "models": [],
            "error": f"响应不是 JSON：{exc}",
            "error_info": explain_http(0, response.text[:500]),
        }

    models = [_normalize_model(item) for item in data.get("models") or []]
    return {"ok": True, "latency_ms": latency_ms, "models": models, "error": "", "error_info": {}}


def list_ps(base_url: str, timeout: float = 5.0) -> dict:
    """GET /api/ps：已加载模型、显存占用、过期时间 + 连接延迟。"""
    started = time.perf_counter()
    try:
        response = requests.get(_ps_url(base_url), timeout=timeout)
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
            "models": [],
            "error": f"{type(exc).__name__}: {exc}",
            "error_info": explain_request(exc, base_url),
        }

    if response.status_code != 200:
        return {
            "ok": False,
            "latency_ms": latency_ms,
            "models": [],
            "error": f"HTTP {response.status_code}",
            "error_info": explain_http(response.status_code, response.text),
        }

    try:
        data = response.json()
    except ValueError as exc:
        return {
            "ok": False,
            "latency_ms": latency_ms,
            "models": [],
            "error": f"响应不是 JSON：{exc}",
            "error_info": explain_http(0, response.text[:500]),
        }

    models = []
    for item in data.get("models") or []:
        details = item.get("details") or {}
        size = item.get("size")
        vram = item.get("size_vram")
        models.append(
            {
                "name": item.get("name") or item.get("model") or "",
                "size_gb": round(float(size) / 1024**3, 2) if size else None,
                "vram_gb": round(float(vram) / 1024**3, 2) if vram else None,
                "expires_at": item.get("expires_at") or "",
                "context_length": item.get("context_length"),
                "quantization_level": details.get("quantization_level") or "",
                "family": details.get("family") or "",
            }
        )
    return {"ok": True, "latency_ms": latency_ms, "models": models, "error": "", "error_info": {}}


def warmup(cfg: dict, timeout: float | None = None) -> dict:
    """预热模型：/api/chat 做一次短推理，返回加载耗时与出字速度。

    冷启动偶发 HTTP 500（模型刚卸载/驱动回收显存时的瞬时错误），这里自动重试一次。
    """
    payload = _payload(
        cfg,
        [{"role": "user", "content": WARMUP_PROMPT}],
        stream=False,
        num_predict=24,
        temperature=0.0,
    )
    timeout = timeout or min(float(cfg.get("request_timeout_s", 600)), 300)
    started = time.perf_counter()
    response = None
    for attempt in (1, 2):
        try:
            response = requests.post(_chat_url(cfg["ollama_base_url"]), json=payload, timeout=timeout)
        except Exception as exc:  # noqa: BLE001
            if attempt == 1:
                time.sleep(1.5)
                continue
            return {
                "ok": False,
                "elapsed_s": round(time.perf_counter() - started, 2),
                "error": f"{type(exc).__name__}: {exc}",
                "error_info": explain_request(exc, cfg["ollama_base_url"]),
            }
        if response.status_code < 500 or attempt == 2:
            break
        time.sleep(1.5)

    elapsed = round(time.perf_counter() - started, 2)
    if response is None:
        return {"ok": False, "elapsed_s": elapsed, "error": "预热请求未发出", "error_info": {}}
    if response.status_code != 200:
        return {
            "ok": False,
            "elapsed_s": elapsed,
            "error": f"HTTP {response.status_code}: {response.text[:200]}",
            "error_info": explain_http(response.status_code, response.text),
        }

    try:
        data = response.json()
    except ValueError as exc:
        return {
            "ok": False,
            "elapsed_s": elapsed,
            "error": f"响应不是 JSON：{exc}",
            "error_info": explain_http(0, response.text[:500]),
        }

    message = data.get("message") or {}
    content = (message.get("content") or "").strip()
    eval_count = int(data.get("eval_count") or 0)
    load_s = _ns_to_s(data.get("load_duration"))
    return {
        "ok": bool(content),
        "elapsed_s": elapsed,
        "load_s": load_s,
        "total_s": _ns_to_s(data.get("total_duration")),
        "content": content,
        "thinking": (message.get("thinking") or "").strip(),
        "model": data.get("model") or cfg["model"],
        "prompt_eval_count": int(data.get("prompt_eval_count") or 0),
        "eval_count": eval_count,
        "tokens_per_second": _tok_per_s(eval_count, data.get("eval_duration")),
        "error": "" if content else "模型返回内容为空（think=true 时可能只输出了思考内容）",
        "error_info": {} if content else explain_stream_state({"thinking_chars": len(message.get("thinking") or "")}),
    }


def iter_chat_stream(
    cfg: dict,
    messages: list[dict],
    state: dict,
    timeout: float | None = None,
) -> Iterator[str]:
    """流式调用 /api/chat，逐段 yield 文本，结束后把指标写进 state。

    state 会被写入：elapsed_s、first_token_s、load_s、eval_count、prompt_eval_count、
    tokens_per_second、thinking_chars、content、error、error_info、model。

    设计说明：本生成器不向上抛异常，错误写进 state 并结束迭代，
    这样 Streamlit 的 st.write_stream 不会把 traceback 直接甩给操作员。
    """
    state.clear()
    state.update(
        {
            "ok": False,
            "content": "",
            "thinking_chars": 0,
            "eval_count": 0,
            "prompt_eval_count": 0,
            "tokens_per_second": 0.0,
            "load_s": 0.0,
            "first_token_s": None,
            "elapsed_s": 0.0,
            "model": cfg.get("model", ""),
            "error": "",
            "error_info": {},
        }
    )
    payload = _payload(cfg, messages, stream=True)
    timeout = timeout or float(cfg.get("request_timeout_s", 600))
    started = time.perf_counter()
    parts: list[str] = []
    done_data: dict = {}

    try:
        with requests.post(
            _chat_url(cfg["ollama_base_url"]),
            json=payload,
            timeout=(10, timeout),
            stream=True,
        ) as response:
            if response.status_code != 200:
                body = response.text[:2000]
                state["error"] = f"HTTP {response.status_code}"
                state["error_body"] = body
                state["error_info"] = explain_http(response.status_code, body)
                return

            response.encoding = "utf-8"
            for raw_line in response.iter_lines():
                if not raw_line:
                    continue
                line = raw_line.decode("utf-8", errors="replace") if isinstance(raw_line, bytes) else raw_line
                try:
                    chunk = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if chunk.get("error"):
                    state["error"] = str(chunk.get("error"))
                    state["error_info"] = explain_http(500, str(chunk.get("error")))
                    return

                message = chunk.get("message") or {}
                thinking = message.get("thinking") or ""
                if thinking:
                    state["thinking_chars"] = int(state.get("thinking_chars") or 0) + len(thinking)
                text = message.get("content") or ""
                if text:
                    if state["first_token_s"] is None:
                        state["first_token_s"] = round(time.perf_counter() - started, 3)
                    parts.append(text)
                    yield text
                if chunk.get("done"):
                    done_data = chunk

    except Exception as exc:  # noqa: BLE001 - 网络中断统一转成页面提示
        state["error"] = f"{type(exc).__name__}: {exc}"
        state["error_info"] = explain_request(exc, cfg["ollama_base_url"])
        return

    elapsed = round(time.perf_counter() - started, 2)
    content = "".join(parts).strip()
    eval_count = int(done_data.get("eval_count") or 0)
    max_tokens = int(cfg.get("max_tokens") or 0)
    state.update(
        {
            "ok": bool(content) and not state.get("error"),
            "content": content,
            "elapsed_s": elapsed,
            "load_s": _ns_to_s(done_data.get("load_duration")),
            "prompt_eval_count": int(done_data.get("prompt_eval_count") or 0),
            "eval_count": eval_count,
            "tokens_per_second": _tok_per_s(eval_count, done_data.get("eval_duration")),
            "model": done_data.get("model") or cfg.get("model", ""),
            "chars": len(content),
            "hit_max_tokens": bool(max_tokens and eval_count >= max_tokens),
        }
    )
    if not content and not state.get("error"):
        state["error"] = "模型没有输出正文内容"
        state["error_info"] = explain_stream_state(state)


def chat_stream_collect(cfg: dict, messages: list[dict], timeout: float | None = None) -> dict:
    """非页面场景（自测脚本）用：把流式结果收成完整文本 + 指标。"""
    state: dict = {}
    for _chunk in iter_chat_stream(cfg, messages, state, timeout=timeout):
        pass
    return dict(state)
