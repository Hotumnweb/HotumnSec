# -*- coding: utf-8 -*-
"""Node3 图分析平台自检脚本（只读，可选导出）。

用法：
    python selfcheck.py              # 只做只读检查（不写任何文件）
    python selfcheck.py --export     # 额外验证 ⑥ 导出（只写本平台 exports/）

检查项：
1. 配置加载、Neo4j 连接；
2. ① 图谱规模；②①②③④ 四个规则查询在空图谱/有数据时都不抛异常；
3. ⑤ 可疑账户与资金往来（有可疑账户时）；
4. 只读守卫：写关键字必须被拒绝；
5. 可选：⑥ 导出文件清单。

自检脚本本身不写 Neo4j，也不修改 Node1 / Node2。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PLATFORM_DIR = Path(__file__).resolve().parent
if str(PLATFORM_DIR) not in sys.path:
    sys.path.insert(0, str(PLATFORM_DIR))

import config as platform_config  # noqa: E402
import export_service  # noqa: E402
import graph_service  # noqa: E402
import llm_cypher  # noqa: E402
import nl2cypher  # noqa: E402
from neo4j_client import GraphClient, QueryError, assert_readonly  # noqa: E402

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, fn) -> None:
    try:
        ok, detail = fn()
    except Exception as exc:  # noqa: BLE001 - 自检要打印所有失败
        RESULTS.append((name, False, f"{type(exc).__name__}: {exc}"))
        print(f"[FAIL] {name}: {type(exc).__name__}: {exc}")
        return
    RESULTS.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Node3 图分析平台自检")
    parser.add_argument("--export", action="store_true", help="额外验证 ⑥ 导出")
    parser.add_argument("--llm", action="store_true", help="额外验证大模型生成 Cypher（需要 Node2 Ollama）")
    args = parser.parse_args()

    cfg, note, sources = platform_config.load_with_note()
    print(f"配置来源：{'、'.join(sources)}；提示：{note or '无'}")
    print(f"Neo4j：{cfg['neo4j_uri']}（用户 {cfg['neo4j_user']}，密码已隐藏）")

    client = GraphClient(
        cfg["neo4j_uri"],
        cfg["neo4j_user"],
        cfg["neo4j_password"],
        cfg["neo4j_database"],
        cfg["query_timeout_s"],
    )
    try:
        check("Neo4j 连接", lambda: (client.verify()["online"], client.verify()["error"] or "在线"))

        summary: dict = {}

        def _summary():
            nonlocal summary
            summary = graph_service.graph_summary(client)
            return True, (
                f"节点 {summary['nodes']} / 关系 {summary['relationships']}"
                f"（账户 {summary['accounts']} / 转账 {summary['transfers']}）"
                f" / {summary['query_ms']} ms"
            )

        check("① 图谱规模", _summary)

        def _fan_in():
            df = graph_service.find_fan_in(client)
            return True, f"{len(df)} 行，列 {list(df.columns)}"

        check("② 多层归集", _fan_in)

        def _rings():
            df = graph_service.find_circular_loops(client)
            return True, f"{len(df)} 行，列 {list(df.columns)}"

        check("③ 环形转账", _rings)

        def _fast_io():
            df = graph_service.find_fast_in_fast_out(client)
            return True, f"{len(df)} 行，列 {list(df.columns)}"

        check("④ 快进快出", _fast_io)

        fan_in = graph_service.find_fan_in(client)
        rings = graph_service.find_circular_loops(client)
        fast_io = graph_service.find_fast_in_fast_out(client)

        def _suspects():
            df = graph_service.suspect_accounts(client, fan_in, rings, fast_io)
            return True, f"{len(df)} 个可疑账户"

        check("⑤ 可疑账户列表", _suspects)

        suspects = graph_service.suspect_accounts(client, fan_in, rings, fast_io)
        if suspects.empty:
            print("[SKIP] ⑤ 资金往来：当前图谱没有可疑账户，跳过逐账户查询")
        else:
            first = str(suspects.iloc[0]["account"])

            def _flows():
                flows = graph_service.account_flows(client, first)
                return True, (
                    f"{first} 入账 {len(flows['inbound'])} / 出账 {len(flows['outbound'])} / "
                    f"边 {len(flows['edges'])}"
                )

            check("⑤ 账户资金往来", _flows)

        # 自然语言 → Cypher（离线规则引擎）
        def _nl2cypher():
            phrases = [
                "图谱里有多少账户和转账",
                "账户 ACC_00001 的资金往来",
                "金额大于 1000 的转账",
                "摘要包含 ACH 的交易",
                "转入金额最多的前 5 个账户",
                "找出多层归集账户",
            ]
            for phrase in phrases:
                result = nl2cypher.translate(phrase)
                if not result["ok"]:
                    return False, f"未识别：{phrase}"
                assert_readonly(result["cypher"])
            return True, f"{len(phrases)} 条中文问法均生成只读 Cypher"

        check("自然语言 → Cypher", _nl2cypher)

        def _nl2cypher_execute():
            result = nl2cypher.translate("列出所有账户", limit=5)
            response = client.run(result["cypher"], result["params"])
            return True, f"生成并执行成功，返回 {len(response['rows'])} 行"

        check("自然语言查询执行", _nl2cypher_execute)

        def _nl2cypher_reject():
            result = nl2cypher.translate("帮我订个外卖")
            if result["ok"]:
                return False, "无关语句被误识别"
            return True, "无法识别时正确给出提示"

        check("自然语言无法识别时提示", _nl2cypher_reject)

        def _nl2cypher_graph():
            sample = nl2cypher.translate("绘制账户图谱")
            account = nl2cypher.translate("画出 ACC_00001 的关系图")
            top = nl2cypher.translate("找个转账金额最多的账户，绘制金额图谱")
            if not sample["ok"] or sample["intent"] != "graph_sample":
                return False, "未识别“绘制账户图谱”"
            if not account["ok"] or account["intent"] != "graph_account":
                return False, "未识别“画出 ACC_00001 的关系图”"
            if not top["ok"] or top["intent"] != "graph_top_account":
                return False, "未识别“金额最多的账户 + 画图”组合问法"
            for item in (sample, account, top):
                assert_readonly(item["literal"])
                if "$" in item["literal"]:
                    return False, f"内联 Cypher 仍含参数：{item['intent']}"
            return True, "绘制图谱三类问法均生成关系图 + 可直接执行的内联 Cypher"

        check("自然语言 → 绘制图谱", _nl2cypher_graph)

        def _nl2cypher_literal():
            result = nl2cypher.translate("金额大于 1000 的转账")
            literal = result["literal"]
            if "$" in literal:
                return False, f"仍有未内联参数：{literal[:80]}"
            response = client.run(literal, {})
            return True, f"参数已内联并可独立执行，返回 {len(response['rows'])} 行"

        check("Cypher 参数内联（可直接粘贴 Neo4j Browser）", _nl2cypher_literal)

        def _generic_rules():
            labels = nl2cypher.translate("统计各类节点数量")
            rels = nl2cypher.translate("统计各类关系数量")
            graph = nl2cypher.translate("画出整张图谱的关系图")
            if labels.get("intent") != "schema_labels" or rels.get("intent") != "schema_rel_types":
                return False, "通用统计问法未识别"
            if graph.get("intent") != "graph_all":
                return False, "整图问法未识别"
            assert_readonly(graph["cypher"])
            return True, "节点/关系类型统计与整图路径查询均生成成功"

        check("通用问法（不依赖业务模型）", _generic_rules)

        def _schema_snapshot():
            import schema as schema_lib

            snap = schema_lib.snapshot(client)
            if snap.get("error"):
                return False, snap["error"]
            return True, (
                f"读取到 {len(snap['labels'])} 类节点 / {len(snap['rel_types'])} 类关系"
                f"（empty={snap['empty']}）"
            )

        check("图谱结构探测（运行时）", _schema_snapshot)

        def _explain_guard():
            ok_valid, _err1 = client.explain("MATCH (n) RETURN n LIMIT 1")
            ok_invalid, err2 = client.explain("MATCH (n) RETRN n")
            if ok_valid and not ok_invalid:
                return True, "合法语法通过、非法语法被 EXPLAIN 拒绝"
            return False, f"ok_valid={ok_valid} ok_invalid={ok_invalid} err={str(err2)[:80]}"

        check("EXPLAIN 语法校验", _explain_guard)

        def _llm_status():
            if not cfg.get("llm_enabled"):
                return True, "config.json 未启用大模型（跳过）"
            status = llm_cypher.availability(str(cfg.get("llm_base_url") or ""))
            if status.get("ok"):
                models = "、".join(status.get("models", [])[:3]) or "—"
                return True, f"在线 {cfg.get('llm_base_url')}（可用：{models}）"
            return True, f"离线，规则引擎仍可用：{str(status.get('error'))[:80]}"

        check("大模型服务（可选）", _llm_status)

        if args.llm:

            def _llm_generate():
                result = llm_cypher.generate(
                    "金额在 1000 到 5000 之间且摘要包含 P2P 的转账，取前 5 条", cfg, limit=5
                )
                if not result["ok"]:
                    return False, result["error"]
                assert_readonly(result["cypher"])
                response = client.run(result["cypher"], {})
                return True, f"{result['model']} 生成并通过只读校验，返回 {len(response['rows'])} 行"

            check("大模型生成 Cypher（--llm）", _llm_generate)

        # 只读守卫
        def _reject_create():
            try:
                assert_readonly("CREATE (n:Account {id: 'x'}) RETURN n")
            except QueryError as exc:
                return True, f"已拒绝：{str(exc)[:60]}"
            return False, "写语句没有被拒绝"

        def _reject_merge():
            try:
                assert_readonly("MERGE (a:Account {id: 'x'}) RETURN a")
            except QueryError:
                return True, "已拒绝 MERGE"
            return False, "MERGE 没有被拒绝"

        def _reject_multi():
            try:
                assert_readonly("MATCH (n:Account) RETURN n; CREATE (m:Account) RETURN m")
            except QueryError:
                return True, "已拒绝多语句"
            return False, "多语句没有被拒绝"

        def _allow_match():
            try:
                assert_readonly("MATCH (n:Account) RETURN n.id AS id LIMIT 5")
            except QueryError as exc:
                return False, str(exc)
            return True, "只读 MATCH 通过"

        check("只读守卫：拒绝 CREATE", _reject_create)
        check("只读守卫：拒绝 MERGE", _reject_merge)
        check("只读守卫：拒绝多语句", _reject_multi)
        check("只读守卫：放行 MATCH", _allow_match)

        # 只读事务验证：即使绕过关键字守卫，数据库层应拒绝写事务
        def _db_readonly():
            try:
                session = client._get_driver().session(default_access_mode="READ")
                with session:
                    session.run("MERGE (a:Account {id: 'SELFCHECK_WRITE_PROBE'}) RETURN a").consume()
            except Exception as exc:  # noqa: BLE001
                return True, f"数据库层拒绝写事务：{type(exc).__name__}"
            return False, "数据库层允许了写事务（不应发生）"

        check("只读事务（数据库层）", _db_readonly)

        if args.export:
            def _export():
                payload = export_service.export_bundle(client, cfg)
                names = ", ".join(item["name"] for item in payload["files"])
                return not payload["errors"], f"{len(payload['files'])} 个文件：{names}"

            check("⑥ 导出证据", _export)
    finally:
        client.close()

    failed = [name for name, ok, _detail in RESULTS if not ok]
    print()
    if failed:
        print(f"自检失败 {len(failed)} 项：{'、'.join(failed)}")
        return 1
    print(f"自检全部通过（{len(RESULTS)} 项）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
