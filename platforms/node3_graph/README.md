# Node3 · 图分析平台（graph platform）

> 独立平台，端口 **8503**，只读本机 Neo4j（默认 `bolt://127.0.0.1:7687`）。
> 操作员不用记 Cypher：点六个按钮就能看图谱规模、多层归集、环形链、快进快出、账户逐笔往来、导出证据。

## 启动

```powershell
cd platforms\node3_graph
streamlit run app.py --server.port 8503 --server.address 0.0.0.0
```

打开 <http://127.0.0.1:8503>。

也可以直接跑 `.\run_platform.ps1`（自动用 `D:\Python314\python.exe` 并固定 8503）。

依赖（Python 3.10+，实测 3.14）：

```powershell
pip install -r platforms\node3_graph\requirements.txt
```

## 六个预设功能

| 按钮 | 做什么 | 只读 Cypher / 规则 |
| --- | --- | --- |
| ① 图谱规模 | 账户数、转账边数 | `MATCH (n:Account) RETURN count(n)`；`MATCH ()-[r:TRANSFER]->() RETURN count(r)` |
| ② 多层归集 Top N | 24h 内 ≥4 个上游汇入、金额离散系数 ≤0.15 | 复用 `tools/graph_query.py::find_fan_in` 的阈值与查询 |
| ③ 环形转账链 | 3~6 跳闭环、时间递增、金额逐跳衰减 0~10% | 复用 `find_circular_loops` 的 DFS 逻辑 |
| ④ 快进快出 | 48h 内转出 ≥95%，账户总交易笔数 ≤8 | 复用 `find_fast_in_fast_out` |
| ⑤ 账户资金往来 | 可疑账户下拉选择，入账/出账两张 pandas 表 + 简化资金图 | 入账、出账、1 跳邻居三条只读查询 |
| ⑥ 导出当前证据 | `exports/` 下 CSV / JSON（可选 HTML） | 先算齐三类规则再落盘 |

“可疑账户”是 ②③④ 命中账户的并集，不需要手输账户号。

## 只读保证

1. **应用层**：`neo4j_client.assert_readonly()` 只放行 `MATCH / RETURN / WITH / UNWIND / SHOW / EXPLAIN / PROFILE` 开头的单条语句，
   出现 `CREATE / MERGE / SET / DELETE / DETACH / DROP / LOAD / CALL / FOREACH` 等关键字直接拒绝；
2. **数据库层**：所有查询都在 `default_access_mode=READ` 的 session 里执行，Neo4j 服务端会拒绝任何写事务
   （`selfcheck.py` 里有一条“数据库层拒绝写事务”的自检）；
3. 本平台代码里没有任何写 Cypher；不读取 `is_laundering` / `is_synthetic_mule` 标签；
4. 导出只写 `platforms/node3_graph/exports/`，不写 Node1 `reports/`、`runtime/`，不修改 Node2。

## 配置

优先级：环境变量 → `config.json` → 仓库根 `.env`。

`platforms/node3_graph/config.json`（已带本机默认值）：

```json
{
  "neo4j_uri": "bolt://127.0.0.1:7687",
  "neo4j_user": "neo4j",
  "neo4j_password": "fraud2026",
  "neo4j_database": "",
  "node1_share": "",
  "table_rows": 200,
  "query_timeout_s": 60
}
```

也可用环境变量覆盖（适合临时切换库，不用改文件）：

```powershell
$env:NEO4J_URI="bolt://127.0.0.1:7687"
$env:NEO4J_USER="neo4j"
$env:NEO4J_PASSWORD="fraud2026"
$env:NODE1_SHARE="\\192.168.0.199\JingLianShare"
```

页面只显示“密码已配置”，**不会显示密码明文**。

> 安全提醒：`config.json` 里的密码是本机演示库的口令，团队仓库已有相同口令的部署文档；
> 正式环境请改成环境变量注入，不要提交真实口令。

## 导出内容

```
exports/graph_summary.json          图谱规模 + 三类规则计数 + 可疑账户 + 阈值（不含密码）
exports/suspects.csv                可疑账户与命中规则
exports/rings.csv                   环形转账链明细
exports/fast_io.csv                 快进快出明细
exports/transactions_<account>.csv  每个可疑账户的入账/出账合并明细（最多 20 个账户）
exports/account_<account>_flow.html 可选：Plotly 资金图（不依赖 kaleido）
```

CSV 用 `utf-8-sig` 编码，Excel 直接双击打开不乱码。

## Node1 任务 / 证据对照（可选）

配置 `node1_share` 或 `NODE1_SHARE` 后，页面底部会显示 Node1 最新任务号与 evidence 的强/弱证据数量，
用于和图查询结果对照。共享目录不可用（UNC 不可达、未映射只读账号）时只提示“未连接”，
**不影响图查询与导出**；共享检查带 6 秒超时，不会把页面卡住。

## 自检

```powershell
cd platforms\node3_graph
python selfcheck.py           # 只读检查：连接、四类查询、只读守卫、数据库层只读事务
python selfcheck.py --export  # 额外验证 ⑥ 导出（只写本平台 exports/）
```

空图谱时所有查询返回带列名的空表并给出提示，不抛异常。

## 自测记录（2026-11-29，本机 Node3 192.168.0.198）

环境：Neo4j Community 5.26.33（`bolt://127.0.0.1:7687`）、Python 3.14.10、streamlit 1.67.0、plotly 7.2.0、neo4j-driver 6.4.1。

| 项目 | 结果 |
| --- | --- |
| 8503 可访问 | `GET /_stcore/health` → `ok`；页面 HTTP 200 |
| Neo4j 在线 | 在线，账户 0 / 转账 0（正式图谱为空） |
| 空图谱不报错 | `selfcheck.py` 11 项全通过；页面正常渲染，②③④ 空表 + 提示，⑤ 提示“没有可疑账户” |
| ① 图谱规模 | 临时测试图：账户 8 / 转账 8（查询 8 ms） |
| ② 多层归集 | 1 个账户：`N3TEST_HUB`，上游 4，流入 4005，CV 0.0085，窗口 2026-11-20 08:00 ~ 2026-11-21 08:00 |
| ③ 环形转账 | 1 条 3 跳环 `R1 → R2 → R3 → R1`，金额 950，金额差 100，跨度 50 h |
| ④ 快进快出 | 2 个账户：HUB（命中 4，转出 4000，总笔数 5）、R1（命中 1，转出 950，总笔数 3） |
| ⑤ 账户资金往来 | 4 个可疑账户可选；`N3TEST_HUB` 入账 4 笔 / 出账 1 笔 + Plotly 资金图正常 |
| ⑥ 导出证据 | 9 个文件：`graph_summary.json`、`suspects.csv`、`rings.csv`、`fast_io.csv`、4 个 `transactions_*.csv`、1 个 `account_*_flow.html` |
| 只读（应用层） | `CREATE` / `MERGE` / 多语句均被拒绝；`MATCH` 放行 |
| 只读（数据库层） | 在 READ session 里执行写事务被 Neo4j 拒绝（ClientError） |
| 页面级交互 | Streamlit AppTest 依次点击六个按钮、检查表格内容与 CSV 下载、高级查询写拦截，10/10 通过 |
| 清理 | 临时图 8 个节点全部删除，清理后账户 0 / 转账 0，`db.labels()` 为空 |

说明：正式图谱当前为空（Node1 尚未在本机导入数据），以上 ①~⑥ 的数值来自临时构造的 8 节点测试图，
测试后已清理，没有污染正式图谱；等 Node1 跑完任务后点“刷新连接与图谱状态”即可直接查真实数据。

## 与 Node1 / Node2 的关系

- 数据来自同一个 Neo4j：Node1 跑完任务后，Node3 直接查库即可（点“刷新连接与图谱状态”）；
- 不运行、不 import Node1 的 `app.py` / `workbench/`，只参考了 `graph_page.py`、`neo4j_console.py` 的展示方式
  与 `tools/graph_query.py` 的规则阈值；
- 不修改 Node2 任何文件。

## 页面结构

1. 顶部状态条：Neo4j 地址、在线/离线、账户数、转账边数、最近查询耗时（密码隐藏）；
2. 六个大按钮 + 结果区（pandas 表格 + CSV 下载）；
3. 高级查询折叠区（默认收起，只读 Cypher，写关键字直接拒绝）；
4. Node1 任务/证据对照（可选）。
