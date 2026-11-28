# 任务：在 Node3 实现“图分析平台”

> 交给 Node3 电脑（`192.168.0.198`）上的 DeepSeek Harness 执行。  
> 先通读仓库：https://github.com/Hotumnweb/HotumnSec  
> 不要修改 Node1 主平台，也不要修改 Node2 算力平台。

## 一、背景

Node1 总控平台已经移出：

- `图数据与工具`
- `Neo4j 操作台`

原代码保留在：

- `workbench/pages/graph_page.py`
- `workbench/pages/neo4j_console.py`

可以在理解后复用查询逻辑，但 **Node3 必须是独立平台**，不要直接运行 Node1 的 `app.py`。

目标：

> 操作员不用记 Cypher，点按钮就能看图谱、看一条条交易、找归集/环/快进快出、导出证据。

## 二、硬性边界

- 新建目录：`platforms/node3_graph/`；
- 入口：`platforms/node3_graph/app.py`；
- 端口：`8503`；
- Neo4j 在本机：`bolt://127.0.0.1:7687`；
- 只读查询，禁止 `CREATE` / `MERGE` / `SET` / `DELETE`；
- 不修改 Node1 `reports/`、`runtime/`；
- 不修改 Node2；
- 不读取标签 `is_laundering` / `is_synthetic_mule`；
- 导出只写 `platforms/node3_graph/exports/`。

## 三、Neo4j 数据模型

```text
(:Account {id, tx_count})
()-[:TRANSFER {amount, time, summary}]->()
```

先检查：

```cypher
MATCH (n:Account) RETURN count(n) AS accounts;
MATCH ()-[r:TRANSFER]->() RETURN count(r) AS transfers;
```

**当前图谱可能为空**，空状态也必须正常显示，不能报错。

## 四、页面设计

### 1. 顶部连接状态

- Neo4j 地址；
- 在线/离线；
- 账户数；
- 转账边数；
- 最近查询耗时。

连接参数从本机 `.env` 或 `platforms/node3_graph/config.json` 读取：

```ini
NEO4J_URI=bolt://127.0.0.1:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=fraud2026
```

不要把密码显示在页面正文。

### 2. 六个预设按钮

操作员只点按钮，不需要记 Cypher。

#### ① 图谱规模

```cypher
MATCH (n:Account) RETURN count(n) AS accounts;
MATCH ()-[r:TRANSFER]->() RETURN count(r) AS transfers;
```

#### ② 多层归集 Top N

参考现有 `tools/graph_query.py` 的 `find_fan_in()`。  
结果转 pandas DataFrame，显示：

- 账户；
- 上游数量；
- 流入金额；
- 金额离散系数；
- 时间窗口。

#### ③ 环形转账链

参考 `find_circular_loops()`。  
显示：

- 链路账户；
- 跳数；
- 金额；
- 起止时间；
- 环路金额差。

#### ④ 快进快出

参考 `find_fast_in_fast_out()`。  
显示：

- 账户；
- 命中次数；
- 转出金额；
- 账户总交易笔数。

#### ⑤ 指定账户资金往来

从可疑账户列表选一个账户，不要手输命令：

显示两张表：

1. **入账**：时间、付款账号、金额、摘要；
2. **出账**：时间、收款账号、金额、摘要。

再画一个简化资金图：

- 中心账户；
- 上游节点；
- 下游节点；
- 边标注金额/时间。

#### ⑥ 导出当前证据

导出：

```text
exports/graph_summary.json
exports/suspects.csv
exports/transactions_<account>.csv
exports/rings.csv
exports/fast_io.csv
```

不要依赖 kaleido 才能导出图片；优先保证 CSV/JSON 导出。  
如果有 Plotly，可额外导出 HTML。

### 3. pandas 的用法

从 Neo4j 读取结果后：

```python
import pandas as pd

records = [dict(record) for record in result]
df = pd.DataFrame(records)
if not df.empty:
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    df = df.sort_values("amount", ascending=False)
```

要求：

- 金额列转数值；
- 时间列保留可排序格式；
- 表格显示前 N 行并提供 CSV 下载；
- 空结果返回空 DataFrame，不抛异常；
- 表格不要显示密码、内部标签。

### 4. 高级查询

放在折叠区，默认关闭。  
高级查询也只允许只读；检测到写关键字直接拒绝。

## 五、与 Node1 的配合

核心数据来自同一个 Neo4j，所以 Node1 跑完任务后，Node3 直接查库即可。

可选读取 Node1 共享目录中的任务/证据：

```text
NODE1_SHARE=\\192.168.0.199\JingLianShare
```

Node3 也使用 Node1 的只读账号 `jlzx_reader`：

```powershell
net use \\192.168.0.199\JingLianShare `
  /user:192.168.0.199\jlzx_reader <password> /persistent:yes

Test-Path \\192.168.0.199\JingLianShare\runtime\tasks
```

平台读取：

```text
runtime/tasks/*.json
reports/*_evidence.json
```

用途：

- 显示当前任务号；
- 显示 evidence 中的强/弱证据数量；
- 与图查询结果对照。

如果共享目录不可用，图平台仍应独立可用，不阻塞。

## 六、启动与自测

```powershell
cd platforms\node3_graph
streamlit run app.py --server.port 8503 --server.address 0.0.0.0
```

自测：

1. 打开 `http://127.0.0.1:8503`；
2. Neo4j 状态为在线；
3. 空图谱不报错；
4. 有数据时六个按钮都能返回结果；
5. 所有结果能下载 CSV；
6. 页面无异常；
7. 不执行写 Cypher。

如果当前图谱为空，可以自己构造一个 5~10 个节点的小测试图验证功能，但测试后必须清理，不能污染正式图谱。

## 七、交付内容

完成后请输出：

- 新增/修改文件清单；
- 启动命令；
- 真实连接结果；
- 六个功能的测试结果；
- 空图谱测试结果；
- 限制与未完成项；
- 不要声称未测试的功能已通过。

## 八、验收标准

- [ ] 8503 可访问；
- [ ] Neo4j 在线；
- [ ] 空图不报错；
- [ ] 六个预设功能可操作；
- [ ] pandas 表格正常；
- [ ] CSV 导出正常；
- [ ] 只读，无写操作；
- [ ] 不修改 Node1/Node2。
