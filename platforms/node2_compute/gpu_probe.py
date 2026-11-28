# -*- coding: utf-8 -*-
"""GPU 检测：只调用 nvidia-smi 读取真实数据，检测不到就明确报错。

约定：
- 使用提示词里给出的查询语句，不猜、不造数据；
- nvidia-smi 不存在 / 超时 / 非 0 退出码 / 无 GPU 行，全部返回可展示的错误原因；
- 用参数列表而不是 shell 字符串，避免命令注入，也便于跨环境调试。
"""

from __future__ import annotations

import re
import subprocess
import sys
from datetime import datetime

QUERY_ARGS = [
    "--query-gpu=name,memory.total,memory.used,utilization.gpu,temperature.gpu",
    "--format=csv,noheader",
]
CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

_MIB = re.compile(r"(\d+)\s*MiB", re.IGNORECASE)
_PCT = re.compile(r"(\d+)\s*%")
_NUM = re.compile(r"^\s*(\d+)\s*$")


def command_text() -> str:
    """给页面展示用的完整命令。"""
    return "nvidia-smi " + " ".join(QUERY_ARGS)


def _parse_mib(text: str) -> int | None:
    match = _MIB.search(text or "")
    return int(match.group(1)) if match else None


def _parse_pct(text: str) -> int | None:
    match = _PCT.search(text or "")
    return int(match.group(1)) if match else None


def _parse_number(text: str) -> int | None:
    match = _NUM.match(text or "")
    return int(match.group(1)) if match else None


def _empty(error: str, hint: str = "") -> dict:
    return {
        "available": False,
        "gpus": [],
        "raw": "",
        "error": error,
        "hint": hint,
        "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "command": command_text(),
    }


def probe(timeout: float = 8.0) -> dict:
    """执行一次 nvidia-smi 查询并解析。

    返回：
        {
          "available": bool,
          "gpus": [{"index","name","memory_total_mib","memory_used_mib",
                    "memory_used_pct","utilization_pct","temperature_c"}],
          "raw": str, "error": str, "hint": str, "checked_at": str, "command": str
        }
    """
    try:
        completed = subprocess.run(
            ["nvidia-smi", *QUERY_ARGS],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
        )
    except FileNotFoundError:
        return _empty(
            "未检测到 nvidia-smi（系统中没有这个命令）",
            "确认已安装 NVIDIA 驱动，且 nvidia-smi.exe 在 PATH 中；可在命令行执行 nvidia-smi 验证。",
        )
    except subprocess.TimeoutExpired:
        return _empty(
            f"nvidia-smi 超过 {timeout:.0f} 秒未返回",
            "驱动可能卡死；先单独在命令行执行 nvidia-smi，必要时重启显卡驱动。",
        )
    except OSError as exc:
        return _empty(
            f"无法执行 nvidia-smi：{type(exc).__name__}: {exc}",
            "检查驱动安装与 PATH 环境变量。",
        )

    if completed.returncode != 0:
        stderr = (completed.stderr or "").strip()
        detail = stderr.splitlines()[-1] if stderr else "无错误输出"
        return _empty(
            f"nvidia-smi 退出码 {completed.returncode}：{detail[:300]}",
            "通常表示驱动未正确加载或当前会话无权访问 GPU。",
        )

    gpus: list[dict] = []
    for index, line in enumerate((completed.stdout or "").splitlines()):
        text = line.strip()
        if not text:
            continue
        parts = [part.strip() for part in text.split(",")]
        if len(parts) < 5:
            continue
        # GPU 名称里可能带逗号，前面多出的部分并回名称
        name = ", ".join(parts[:-4]) if len(parts) > 5 else parts[0]
        total_text, used_text, util_text, temp_text = parts[-4:]
        total_mib = _parse_mib(total_text)
        used_mib = _parse_mib(used_text)
        used_pct = round(used_mib / total_mib * 100, 1) if total_mib and used_mib is not None else None
        gpus.append(
            {
                "index": index,
                "name": name or "未知 GPU",
                "memory_total_mib": total_mib,
                "memory_used_mib": used_mib,
                "memory_used_pct": used_pct,
                "utilization_pct": _parse_pct(util_text),
                "temperature_c": _parse_number(temp_text),
            }
        )

    if not gpus:
        return _empty(
            "nvidia-smi 没有返回可解析的 GPU 行",
            f"原始输出：{(completed.stdout or '').strip()[:300]!r}",
        )

    return {
        "available": True,
        "gpus": gpus,
        "raw": (completed.stdout or "").strip(),
        "error": "",
        "hint": "",
        "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "command": command_text(),
    }
