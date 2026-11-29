# 三平台交接说明

> 版本：主平台已切割图数据 / Neo4j 功能  
> 仓库：https://github.com/Hotumnweb/HotumnSec  
> 目标：三台电脑三个平台，互相辅助完成一次完整研判。

---

## 1. 三个平台

| 平台 | 机器 | 端口 | 职责 |
|---|---|---|---|
| 总控平台 | Node1 | 8501 | 任务下发、队列、调度、报告汇总、节点状态 |
| 算力平台 | Node2 | 8502 | Ollama、GPU、报告生成、日志解读、算力观测 |
| 图分析平台 | Node3 | 8503 | Neo4j 图形化、规则证据、pandas 表格、导出 |
| Neo4j 数据库 | Node3 | 7687 / 7474 | 资金关系图数据 |
| Ollama | Node2 | 11434 | 本地大模型服务 |

### 主平台已切割

Node1 总控平台现在只有 7 页：

```text
调度总览
元智能体调度
元智能体自主分析
任务队列
规则与指标
研判报告
节点与工具
```

已移出：

```text
图数据与工具
Neo4j 操作台
```

这两个页面的原代码仍保留：

- `workbench/pages/graph_page.py`
- `workbench/pages/neo4j_console.py`

作为 Node3 图分析平台的实现参考，主平台不再加载它们。

---

## 2. 三平台协作关系

```text
Node1 总控
  ├─ 下发任务 → 解析流水 → 写 Neo4j（Node3）
  ├─ 调用 Node2 Ollama → 生成报告
  ├─ 任务/证据写入 runtime/tasks、reports
  └─ 汇总报告、任务状态

Node2 算力平台
  ├─ 观察 Ollama / GPU / 模型
  ├─ 读取 Node1 的最新任务和 evidence
  ├─ 生成/重生成报告，写自己的 artifacts
  └─ 展示任务时间线、日志、tok/s

Node3 图分析平台
  ├─ 直接读取 Node3 Neo4j
  ├─ 预设查询：规模/归集/环形/快进快出/账户往来
  ├─ pandas 把查询结果变成表格
  ├─ 画图、导出 CSV/JSON
  └─ 不要求操作员记 Cypher
```

### 数据契约

Node1 现有落盘文件就是三平台的共同数据源：

```text
runtime/tasks/<task_id>.json
reports/<case_id>_evidence.json
reports/<case_id>_report.md
reports/audit/audit.jsonl
```

`runtime/tasks/<task_id>.json` 关键字段：

```text
id, status, flow_file, created_at, updated_at
intermediate { parsed_count, accounts, transfers }
node_calls [{ target, service, duration_s, status, detail }]
logs [string]
evidence_path, report_path
suspicious, duration_s, llm_status
```

`reports/<case_id>_evidence.json` 关键字段：

```text
case_id, meta
evidence {
  gather [{ account, upstream, inflow, cv, ... }]
  cycles [{ accounts, hops, amount, ... }]
  fast_io [{ account, hit_count, outflow, ... }]
}
```

**标签不用、不要读入模型**：`is_laundering`、`is_synthetic_mule` 只用于离线评测。

---

## 3. Node1 共享目录

Node2 需要读取 Node1 的最新任务/证据。推荐在 Node1 把项目目录设为只读共享：

```powershell
# Node1 管理员 PowerShell，路径按实际项目目录
$pw = Read-Host -AsSecureString "jlzx_reader password"
New-LocalUser -Name "jlzx_reader" -Password $pw -PasswordNeverExpires

New-SmbShare -Name "JingLianShare" `
  -Path "E:\JingLianZhiXi_MultiAgent_FundTrace" `
  -ReadAccess "jlzx_reader"

New-NetFirewallRule -DisplayName "JingLianShare SMB from Node2/Node3" `
  -Direction Inbound -Protocol TCP -LocalPort 445 `
  -RemoteAddress 192.168.0.200,192.168.0.198 -Action Allow
```

Node2/Node3 上可访问：

```text
\\192.168.0.199\JingLianShare\runtime\tasks
\\192.168.0.199\JingLianShare\reports
```

比赛环境如不允许 SMB，平台必须提供“手动选择/上传 evidence JSON”的兜底入口。

---

## 4. 验收顺序

1. Node1 主平台启动，7 个页面正常；
2. Node2 算力平台启动，8502 可访问，能检测 Ollama/GPU；
3. Node3 图分析平台启动，8503 可访问，能连接 Neo4j；
4. Node1 跑一次任务；
5. Node2 读取同一任务，生成一份报告并显示耗时；
6. Node3 读取同一图谱，展示规模/归集/环/快进快出；
7. 三台电脑主屏切换，完成一次联合演示。

各平台不得修改其他平台的代码和数据库写权限。

---

## 5. Node2 当前状态（2026-11-28）

**Node2 已通过功能验收与集成验收。**

- 8502 健康检查：`ok`；
- Node1 共享目录：`\\192.168.0.199\JingLianShare`，`Test-Path` True；
- 真实任务：`T20261128_210326_0ef9`；
- 真实证据：`20261128_210337_evidence.json`；
- 报告来源：`Node1 最新任务 evidence.json`；
- 页面无“演示镜像/示例数据”；
- 代码已推送：`e949012`、`9737e2b`。

详细记录见 `handoff/NODE2_ACCEPTANCE.md`。

下一步：Node3（192.168.0.198）按 `handoff/PROMPT_NODE3_GRAPH.md` 开始。

---

## 6. Node3 当前状态（2026-11-29）

Node3 图分析平台已上线：

- `8503/_stcore/health` = `ok`；
- 六个预设查询、pandas、CSV/JSON 导出、只读拦截均已自测；
- 提交：`b3eda01`；
- **但真实数据集成未通过**：
  - Node3 `7687/7474` 从 Node1 不可达；
  - Node3 图谱仍为 0/0；
  - Node1 仍写本地 Neo4j；
  - Node3 尚未连接 Node1 共享目录。

修复提示词：`handoff/PROMPT_NODE3_FIX.md`  
验收记录：`handoff/NODE3_ACCEPTANCE.md`
