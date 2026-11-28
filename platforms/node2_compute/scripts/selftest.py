# -*- coding: utf-8 -*-
"""Node2 算力平台自测脚本（不依赖浏览器，直接跑服务层）。

覆盖：
1. config.json 读取与校验；
2. Ollama /api/tags、/api/ps 与延迟；
3. nvidia-smi 真实 GPU 数据；
4. Node1 共享目录可达性（真实数据源，优先使用）；
5. 数据读取：Node1 真实任务/证据；未连通时退回本地测试数据（仅开发自测，非平台数据源）；
6. 标签字段剔除测试（is_laundering / is_synthetic_mule 不得进入 prompt）；
7. 模型预热；
8. 真实生成一份报告（写入 artifacts/_selftest，避免混入平台产物）。

用法：
    cd platforms\\node2_compute
    python scripts/selftest.py                 # 完整自测（会真实调用模型）
    python scripts/selftest.py --skip-generate # 只测连接/GPU/数据读取
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
from datetime import datetime
from pathlib import Path

PLATFORM_DIR = Path(__file__).resolve().parent.parent
if str(PLATFORM_DIR) not in sys.path:
    sys.path.insert(0, str(PLATFORM_DIR))

import artifacts_store  # noqa: E402
import config_store  # noqa: E402
import evidence as evidence_lib  # noqa: E402
import evidence_flow  # noqa: E402
import gpu_probe  # noqa: E402
import node1_reader  # noqa: E402
import ollama_client  # noqa: E402
import report_service  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TEST_DATA_DIR = PLATFORM_DIR / "artifacts" / "test_node1"
SELFTEST_DIR = PLATFORM_DIR / "artifacts" / "_selftest"
CHECKS: list[tuple[str, bool, str, bool]] = []


def check(name: str, ok: bool, detail: str = "", critical: bool = True) -> bool:
    CHECKS.append((name, bool(ok), detail, critical))
    mark = "PASS" if ok else ("FAIL" if critical else "WARN")
    print(f"  [{mark}] {name}" + (f" · {detail}" if detail else ""))
    return bool(ok)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_source(share_path: str, label: str, critical: bool) -> dict:
    """读取一个数据源的最新任务与证据，返回 {ok, task, summary, raw, path, label}。"""
    result = {"ok": False, "task": None, "summary": None, "raw": {}, "path": None, "label": label}
    listing = node1_reader.list_tasks(share_path)
    latest = node1_reader.pick_latest(listing.get("items") or [])
    if not check(f"{label}：读到任务", bool(latest), (latest or {}).get("id", ""), critical=critical):
        return result
    result["task"] = latest
    raw = node1_reader.load_evidence_for_task(share_path, latest)
    if not check(f"{label}：读到 evidence", bool(raw.get("ok")), raw.get("path", "") or raw.get("error", ""), critical=critical):
        return result
    summary, error = evidence_flow.summarize_raw(raw)
    if not check(f"{label}：evidence 结构校验", bool(summary), error, critical=critical):
        return result
    print(
        f"      案件 {summary['case_id']} · 归集 {summary['counts']['gather']} · "
        f"环链 {summary['counts']['cycles']} · 快进快出命中 {summary['counts']['fast_io']} · "
        f"强证据 {summary['accounts']['strong']} · 唯一辅助 {summary['accounts']['weak']} · "
        f"可疑 {summary['accounts']['suspects']}"
    )
    result.update(
        {
            "ok": True,
            "summary": summary,
            "raw": raw,
            "path": Path(raw["path"]) if raw.get("path") else None,
        }
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Node2 算力平台自测")
    parser.add_argument("--skip-generate", action="store_true", help="跳过模型预热与报告生成")
    args = parser.parse_args()

    print("=" * 72)
    print("Node2 算力平台自测 · " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print(f"Python {platform.python_version()} · {platform.platform()}")
    print(f"平台目录：{PLATFORM_DIR}")
    print("=" * 72)

    # 1. 配置
    print("\n[1/8] 配置")
    cfg, note = config_store.load_with_note()
    check("config.json 可读取", bool(cfg), note or "使用默认/已保存配置")
    print(
        f"      base_url={cfg['ollama_base_url']} model={cfg['model']} "
        f"num_ctx={cfg['num_ctx']} temperature={cfg['temperature']} "
        f"max_tokens={cfg['max_tokens']} think={cfg['think']}"
    )

    # 2. Ollama
    print("\n[2/8] Ollama 状态")
    tags = ollama_client.list_tags(cfg["ollama_base_url"], timeout=6)
    check("GET /api/tags 可用", tags.get("ok"), f"延迟 {tags.get('latency_ms')} ms", critical=True)
    names = [item.get("name", "") for item in tags.get("models") or []]
    base = cfg["model"].split(":")[0]
    model_ok = any(name == cfg["model"] or name.startswith(base + ":") for name in names)
    check("配置模型存在", model_ok, f"ollama 模型：{', '.join(names) or '无'}")
    for item in tags.get("models") or []:
        print(
            f"      - {item.get('name')} · {item.get('size_gb')} GB · "
            f"{item.get('quantization_level')} · ctx={item.get('context_length')}"
        )
    ps = ollama_client.list_ps(cfg["ollama_base_url"], timeout=6)
    check("GET /api/ps 可用", ps.get("ok"), f"延迟 {ps.get('latency_ms')} ms")
    for item in ps.get("models") or []:
        print(
            f"      已加载 {item.get('name')} · vram {item.get('vram_gb')} GB · "
            f"expires {item.get('expires_at')}"
        )

    # 3. GPU
    print("\n[3/8] GPU（nvidia-smi）")
    gpu = gpu_probe.probe()
    check("GPU 检测可用", gpu.get("available"), gpu.get("error", ""), critical=True)
    for item in gpu.get("gpus") or []:
        print(
            f"      {item.get('name')} · 显存 {item.get('memory_used_mib')}/{item.get('memory_total_mib')} MiB "
            f"({item.get('memory_used_pct')}%) · 利用率 {item.get('utilization_pct')}% · "
            f"温度 {item.get('temperature_c')} °C"
        )
    if not gpu.get("available"):
        print(f"      提示：{gpu.get('hint')}")

    # 4. Node1 真实数据源
    print("\n[4/8] Node1 数据源（默认 UNC）")
    resolved = node1_reader.resolve_share(cfg)
    print(f"      生效路径：{resolved['path']}（来源：{resolved['source']}）")
    share = node1_reader.inspect_share(resolved["path"])
    node1_ok = bool(share.get("readable"))
    if node1_ok:
        check(
            "Node1 数据源已连接",
            True,
            f"任务 {share['task_count']} 个 / 证据 {share['evidence_count']} 份",
        )
    else:
        check(
            "Node1 数据源已连接",
            False,
            f"{share.get('error')}；{share.get('error_info', {}).get('summary', '')}",
            critical=False,
        )
        print(f"      说明：{share.get('error_info', {}).get('cause', '')}")
        print(f"      建议：{share.get('error_info', {}).get('action', '')}")

    # 5. 数据读取：优先 Node1，未连通时用本地测试数据（仅开发自测）
    print("\n[5/8] 数据读取")
    source = {"ok": False}
    if node1_ok:
        print("      使用 Node1 真实任务与 evidence")
        source = load_source(resolved["path"], "Node1", critical=True)
    else:
        print("      Node1 未连接：改用本地测试数据（仅开发自测，不代表 Node1 数据）")
        local = node1_reader.inspect_share(str(TEST_DATA_DIR))
        if check(
            "本地测试数据可读（可选）",
            local.get("readable"),
            str(TEST_DATA_DIR),
            critical=False,
        ):
            source = load_source(str(TEST_DATA_DIR), "本地测试数据", critical=False)
        else:
            print("      可运行 python scripts/gen_test_data.py 生成开发自测数据")

    # 6. 标签剔除
    print("\n[6/8] 标签字段剔除（不读 is_laundering / is_synthetic_mule）")
    evidence_path = source.get("path")
    if evidence_path and evidence_path.is_file():
        payload = json.loads(evidence_path.read_text(encoding="utf-8"))
        payload.setdefault("meta", {})["is_synthetic_mule"] = True
        if payload.get("evidence", {}).get("gather"):
            payload["evidence"]["gather"][0]["is_laundering"] = True
        parsed = evidence_lib.parse_upload(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        clean_text = json.dumps(parsed.get("payload") or {}, ensure_ascii=False)
        dropped = parsed.get("dropped", 0)
        check("上传清洗可用", parsed.get("ok"), parsed.get("error", ""))
        check(
            "标签字段已剔除",
            dropped >= 2 and "is_laundering" not in clean_text and "is_synthetic_mule" not in clean_text,
            f"剔除 {dropped} 个标签字段",
        )
    else:
        check("标签剔除测试", False, "没有可用的 evidence 文件", critical=False)

    # 7. 预热
    warmup: dict = {}
    if not args.skip_generate:
        print("\n[7/8] 模型预热")
        warmup = ollama_client.warmup(cfg)
        check(
            "预热模型成功",
            bool(warmup.get("ok")),
            f"加载 {warmup.get('load_s')}s · 总耗时 {warmup.get('elapsed_s')}s · "
            f"{warmup.get('tokens_per_second')} tok/s",
        )
        print(f"      模型返回：{warmup.get('content')!r}")
        if not warmup.get("ok"):
            print(f"      错误：{warmup.get('error')}")
            print(f"      建议：{(warmup.get('error_info') or {}).get('action', '')}")
    else:
        print("\n[7/8] 模型预热（已跳过）")

    # 8. 生成报告
    if not args.skip_generate and source.get("ok"):
        print("\n[8/8] 生成报告（流式 → artifacts/_selftest）")
        summary = source["summary"]
        task = source["task"]
        evidence_path = source["path"]
        before_hash = sha256_file(evidence_path) if evidence_path else ""
        prompt_data = report_service.build_prompt(summary, task)
        print(f"      prompt：{prompt_data['stats']['chars']} 字符 / 约 {prompt_data['stats']['approx_tokens']} tokens")

        task_id = task.get("id")
        case_id = summary.get("case_id") or task_id
        started = time.perf_counter()
        state: dict = {}
        for _chunk in ollama_client.iter_chat_stream(cfg, prompt_data["messages"], state):
            pass
        wall = round(time.perf_counter() - started, 2)
        body = state.get("content") or ""
        check(
            "报告生成成功",
            bool(body) and not state.get("error"),
            state.get("error") or f"正文 {len(body)} 字 · 墙钟 {wall}s",
        )
        if body:
            saved = report_service.save_generated_report(
                cfg=cfg,
                task_id=task_id,
                case_id=case_id,
                body=body,
                state=state,
                prompt_stats=prompt_data["stats"],
                source_label=(
                    "Node1 最新任务 evidence.json" if node1_ok else "本地测试数据（开发自测）"
                ),
                evidence_path=str(evidence_path or ""),
                evidence_payload=source["raw"].get("payload") or {},
                gpu={"available": gpu.get("available"), **(gpu.get("gpus") or [{}])[0]},
                output_dir=str(SELFTEST_DIR),
            )
            metrics = saved["metrics"]
            print(
                f"      模型 {metrics['model']} · 耗时 {metrics['elapsed_s']}s · "
                f"生成 {metrics['eval_count']} tokens · {metrics['tokens_per_second']} tok/s · "
                f"首 token {metrics['first_token_s']}s"
            )
            if metrics.get("hit_max_tokens"):
                print(
                    f"      注意：输出达到 max_tokens={cfg['max_tokens']} 上限，报告可能被截断；"
                    "把 max_tokens 调到 2400 后重新生成可得到完整报告。"
                )
            print(f"      Markdown：{saved['md_path']}")
            print(f"      JSON：{saved['json_path']}")
            check("报告 Markdown 落盘", Path(saved["md_path"]).is_file())
            check("报告指标 JSON 落盘", Path(saved["json_path"]).is_file())
            report_json = json.loads(Path(saved["json_path"]).read_text(encoding="utf-8"))
            required = ["task_id", "model", "elapsed_s", "eval_count", "tokens_per_second", "report_path"]
            missing = [key for key in required if key not in report_json]
            check("JSON 必填字段完整", not missing, f"缺失 {missing}" if missing else ", ".join(required))
            check(
                "报告数据来源表述正确",
                ("Node1" in body and "evidence JSON" in body and "图数据库对" not in body),
                "正文需说明来自 Node1 evidence JSON，且不得写“图数据库对一批流水……”",
                critical=False,
            )
            if before_hash:
                check("evidence 文件未被修改", before_hash == sha256_file(evidence_path))
            preview = body.strip().splitlines()
            print("      报告开头：" + (preview[0][:60] if preview else ""))
    else:
        print("\n[8/8] 生成报告（已跳过）")

    # 汇总
    total = len(CHECKS)
    failed = [item for item in CHECKS if not item[1] and item[3]]
    warned = [item for item in CHECKS if not item[1] and not item[3]]
    print("\n" + "=" * 72)
    print(f"自测结果：{total - len(failed) - len(warned)}/{total} 通过 · 失败 {len(failed)} · 警告 {len(warned)}")
    for name, ok, detail, critical in CHECKS:
        if not ok:
            print(f"  {'FAIL' if critical else 'WARN'} · {name} · {detail}")
    print("=" * 72)
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
