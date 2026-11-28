# -*- coding: utf-8 -*-
"""错误解读：把 HTTP / 连接 / 共享目录 / GPU 的原始错误翻译成人话。

页面只展示 ``{"summary", "cause", "action"}``，原始错误放在 ``raw`` 里折叠显示，
避免操作员面对一串 traceback 无从下手。本模块只做判断，不发请求、不写文件。
"""

from __future__ import annotations

from typing import Any


def _result(summary: str, cause: str, action: str, raw: str = "") -> dict:
    return {"summary": summary, "cause": cause, "action": action, "raw": raw}


def explain_http(status: int, body: str) -> dict:
    """解读 Ollama 返回的非 200 响应。"""
    raw = (body or "").strip()[:1200]
    low = raw.lower()
    if "out of memory" in low or "insufficient memory" in low or "failed to allocate" in low:
        return _result(
            "显存不足，模型无法完成本次推理",
            "Ollama 在分配 GPU 显存时失败（常见于上下文过大或显存被其他程序占用）。",
            "把 num_ctx 降到 4096~8192、max_tokens 降到 800 左右，关闭占用显存的程序；"
            "用 GPU 页确认显存余量后重试。",
            raw,
        )
    if "cuda" in low and ("error" in low or "failed" in low):
        return _result(
            "CUDA 运行错误",
            "驱动 / CUDA 运行时异常，或模型与当前驱动不兼容。",
            "执行 nvidia-smi 确认驱动正常；重启 Ollama 服务；仍失败时更换模型量化版本。",
            raw,
        )
    if status == 404 or "model" in low and "not found" in low:
        return _result(
            "模型不存在",
            "请求的模型名不在本机 Ollama 模型库中。",
            "在算力配置页点“测试连接”查看 ollama list，并用真实模型名保存配置。",
            raw,
        )
    if status == 400:
        return _result(
            "请求参数被 Ollama 拒绝（HTTP 400）",
            "通常是 num_ctx / num_predict / think 等参数不被当前模型支持。",
            "按 qwen3.5 的推荐参数重试：num_ctx=8192、think=false，并适当降低 max_tokens。",
            raw,
        )
    if status in {429, 503}:
        return _result(
            "Ollama 正忙（限流或排队）",
            "服务端并发请求过多，或模型正在加载。",
            "等待几秒后重试；确认没有其他程序在同时调用 11434。",
            raw,
        )
    if status >= 500:
        return _result(
            f"Ollama 服务端错误（HTTP {status}）",
            "模型进程异常退出或推理时崩溃。",
            "查看 Ollama 服务日志；先“预热模型”确认能正常出字，再生成报告。",
            raw,
        )
    return _result(
        f"Ollama 返回 HTTP {status}",
        "接口返回了非预期状态码。",
        "确认地址是本机 Ollama（默认 http://127.0.0.1:11434），不要带 /v1 以外的路径。",
        raw,
    )


def explain_request(exc: Any, base_url: str = "") -> dict:
    """解读 requests 层异常（连接失败、超时等）。"""
    name = type(exc).__name__
    text = str(exc)
    raw = f"{name}: {text}"
    low = text.lower()
    if name in {"ConnectionError", "ConnectTimeout", "NewConnectionError"} or "refused" in low:
        return _result(
            "连不上 Ollama",
            f"目标 {base_url or 'Ollama 地址'} 没有监听，或端口被防火墙拦截。",
            "在本机执行 `ollama list` 确认服务在跑；`Test-NetConnection 127.0.0.1 -Port 11434` "
            "确认端口；若 Ollama 装在别的机器，把配置里的地址改成那台机器的 IP。",
            raw,
        )
    if name == "ReadTimeout" or "timed out" in low:
        return _result(
            "请求超时",
            "模型加载或生成时间超过了配置的超时时间。",
            "首次加载 6.6GB 模型可能超过 1 分钟；先点“预热模型”，或把 request_timeout_s 调大。",
            raw,
        )
    if "ssl" in low:
        return _result(
            "TLS/SSL 错误",
            "地址写成了 https，但本机 Ollama 是 http。",
            "把 ollama_base_url 改成 http://127.0.0.1:11434。",
            raw,
        )
    if "name or service not known" in low or "getaddrinfo" in low or "nodename" in low:
        return _result(
            "地址解析失败",
            "配置里的主机名无法解析。",
            "使用 IP 地址或 127.0.0.1；检查局域网与 DNS。",
            raw,
        )
    if name in {"InvalidURL", "MissingSchema"}:
        return _result(
            "地址格式不合法",
            "ollama_base_url 缺少 http:// 前缀或端口。",
            "改成 http://127.0.0.1:11434 再保存。",
            raw,
        )
    return _result(
        f"请求失败（{name}）",
        "调用 Ollama 时发生未分类异常。",
        "先“测试连接”确认服务可用，再重试；必要时重启 Ollama 服务。",
        raw,
    )


def explain_share(path: str, exc: Any = None, exists: bool | None = None) -> dict:
    """解读共享目录读取失败（SMB / 权限 / 路径）。"""
    raw = ""
    code = None
    if exc is not None:
        raw = f"{type(exc).__name__}: {exc}"
        winerror = getattr(exc, "winerror", None)
        if isinstance(winerror, int):
            code = winerror
    if code == 53:
        return _result(
            "网络路径不可达（WinError 53）",
            "Node1 的 SMB 服务端口（445）没有放通，或共享服务未启动。",
            "在 Node1 上确认 JingLianShare 已创建、防火墙放通 TCP 445 与文件共享；"
            "本机可用 `Test-NetConnection 192.168.0.199 -Port 445` 验证；"
            "不通时先用“手动上传 evidence JSON”完成研判。",
            raw,
        )
    if code == 67:
        return _result(
            "共享名不存在（WinError 67）",
            "服务器可达，但没有名为 JingLianShare 的共享。",
            "在 Node1 执行 `Get-SmbShare` 核对共享名，或把 NODE1_SHARE 改成实际共享路径。",
            raw,
        )
    if code in {5, 1326}:
        return _result(
            "没有权限访问共享（Windows 错误 %s）" % code,
            "共享权限或 NTFS 权限未授予本机账号。",
            "在 Node1 给 Everyone 或指定账号只读权限，或先用“手动上传 evidence JSON”兜底。",
            raw,
        )
    if code in {1219, 1231, 1232}:
        return _result(
            "网络连接冲突（Windows 错误 %s）" % code,
            "同一目标已有不同凭据的连接，或网络地址不可达。",
            "执行 `net use \\\\192.168.0.199\\JingLianShare /delete` 后重试，检查网络连通性。",
            raw,
        )
    if exists is False:
        return _result(
            "共享目录不存在或不可访问",
            f"路径 `{path}` 在当前网络/权限下打不开。",
            "确认 Node1 已开启共享、本机与 Node1 在同一网段，并使用“手动上传 evidence JSON”兜底。",
            raw,
        )
    return _result(
        "共享目录读取失败",
        "访问 Node1 共享目录时发生异常。",
        "检查网络、共享名与权限；无法修复时使用“手动上传 evidence JSON”。",
        raw,
    )


def explain_gpu(result: dict) -> dict:
    """解读 GPU 检测失败。"""
    error = (result or {}).get("error") or ""
    hint = (result or {}).get("hint") or ""
    if "未检测到 nvidia-smi" in error:
        return _result(
            "未检测到 nvidia-smi",
            "本机没有可用的 NVIDIA 驱动工具，或命令不在 PATH 中。",
            hint or "安装 NVIDIA 驱动后重试。",
            error,
        )
    return _result(
        "GPU 信息不可用",
        error or "nvidia-smi 未能返回数据。",
        hint or "单独在命令行执行 nvidia-smi 查看原因。",
        error,
    )


def explain_stream_state(state: dict) -> dict:
    """解读流式生成结束但没有内容 / 出错的情况。"""
    if not state:
        return _result(
            "没有收到模型输出",
            "请求尚未产生任何 token。",
            "先“预热模型”，确认模型能正常出字；再检查 think 是否为 false。",
        )
    if state.get("error"):
        return _result(
            "生成中断",
            state.get("error", ""),
            "查看 Ollama 服务状态与 GPU 显存，降低 num_ctx / max_tokens 后重试。",
            state.get("error_body", ""),
        )
    if not state.get("content"):
        if state.get("thinking_chars"):
            return _result(
                "模型只输出了思考内容，正文为空",
                "Qwen3.5 默认开启 thinking，num_predict 较小时可能全部被思考占满。",
                "在算力配置里把 think 设为 false，并适当提高 max_tokens。",
            )
        return _result(
            "模型返回空内容",
            "生成结束但没有收到 message.content。",
            "确认 think=false、max_tokens≥800，再点“重生成”。",
        )
    return _result("正常完成", "", "")
