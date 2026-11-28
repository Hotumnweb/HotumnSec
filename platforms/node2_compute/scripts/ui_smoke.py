# -*- coding: utf-8 -*-
"""页面级冒烟测试：用 Streamlit AppTest 逐页执行 app.py，检查有没有异常。

它真实调用 nvidia-smi、Ollama 和 Node1 共享目录（未连通时应显示明确的“未连接”状态），
因此同时验证“页面能打开 + 连接失败也不崩”。用法：

    cd platforms\\node2_compute
    python scripts/ui_smoke.py
"""

from __future__ import annotations

import sys
from pathlib import Path

PLATFORM_DIR = Path(__file__).resolve().parent.parent
if str(PLATFORM_DIR) not in sys.path:
    sys.path.insert(0, str(PLATFORM_DIR))

from streamlit.testing.v1 import AppTest  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PAGES = [
    "算力总览",
    "算力配置",
    "GPU 与 Ollama",
    "任务与证据",
    "报告生成",
    "日志与时间线",
]


def main() -> int:
    print("=" * 72)
    print("Node2 算力平台页面冒烟测试")
    print(f"app.py：{PLATFORM_DIR / 'app.py'}")
    print("数据源：按 config.json / NODE1_SHARE / 默认 UNC 实际探测")
    print("=" * 72)

    at = AppTest.from_file(str(PLATFORM_DIR / "app.py"), default_timeout=180)
    at.run()
    failures: list[tuple[str, str]] = []

    if at.exception:
        failures.append(("首次渲染", "\n".join(str(item.value) for item in at.exception)))

    for page in PAGES:
        try:
            at.sidebar.radio[0].set_value(page).run()
        except Exception as exc:  # noqa: BLE001
            failures.append((page, f"切换页面失败：{type(exc).__name__}: {exc}"))
            continue
        if at.exception:
            message = "\n".join(str(item.value) for item in at.exception)
            failures.append((page, message))
            print(f"  [FAIL] {page}")
        else:
            errors = [item.value for item in at.error]
            markdown_count = len(at.markdown)
            print(
                f"  [PASS] {page} · markdown {markdown_count} 段"
                + (f" · 页面 error {len(errors)} 条（预期内的共享目录/模型提示不计为异常）" if errors else "")
            )

    print("=" * 72)
    if failures:
        print(f"页面冒烟失败 {len(failures)} 项：")
        for page, message in failures:
            print(f"  FAIL · {page}：{message[:800]}")
        return 1
    print(f"页面冒烟通过：{len(PAGES) + 1}/{len(PAGES) + 1} 次渲染无异常")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
