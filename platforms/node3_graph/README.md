# Node3 · 图分析平台（graph platform）

> 本机双网卡：**内网 `192.168.30.1/24`（练习/演示用）**、外网 WLAN `192.168.0.198`；
> 平台与 Neo4j 都监听 `0.0.0.0`，内外网均可访问；下文地址以 30 网段为准。

> 独立平台，端口 **8503**，只读本机 Neo4j（本机 `bolt://127.0.0.1:7687`；对 Node1/Node2 开放 `bolt://192.168.30.1:7687`）。
> 操作员不用记 Cypher：点六个按钮就能看图谱规模、多层归集、环形链、快进快出、账户逐笔往来、导出证据。

依赖（一次安装即可）：`pip install -r platforms\node3_graph\requirements.txt`（Python 3.10+，实测 3.14）。

## 启动 / 停止 / 清理数据（命令行方式）

**演示前先清理数据**（建议每次上场前执行一次；会清空图谱和导出文件）：

```bat
cd D:\jlzx_node3\platforms\node3_graph
clean.cmd
```

- 需要输入 `y` 确认；`clean.cmd /y` 免确认（脚本化演示用）；
- 清理范围：Neo4j 图谱全部节点/关系 + `exports/` 生成文件；保留代码、配置、凭据、Neo4j 安装；
- 只清理，不起任何服务：Neo4j 没启动时跳过图谱清理（会提示），只清理 `exports/`。

**启动**：打开 cmd，进入平台目录，输入 `run.cmd`：

```bat
d:
cd D:\jlzx_node3\platforms\node3_graph
run.cmd
```

脚本按顺序启动 Neo4j（7687）、Neo4j Browser（7474）、图分析平台（8503），就绪后只打印访问地址，
**不会自动打开浏览器**，需要你自己打开页面：

```text
Node3 Graph Platform
--------------------
 Neo4j ..... 7474 UI / 7475 HTTP / 7687 bolt
 Platform .. 8503

[1/5] Neo4j ......... starting
[2/5] Neo4j Browser .. starting on 7474
[3/5] Waiting for Neo4j (first start takes 10-20 s) ...
[4/5] Platform ....... starting
[5/5] Waiting for platform ...

------------------------------------------------------------
 Platform   : http://127.0.0.1:8503
 Neo4j UI   : http://127.0.0.1:7474   (user: neo4j)
 Bolt       : bolt://127.0.0.1:7687
 LAN        : http://192.168.30.1:8503
------------------------------------------------------------
Ready. Open the pages manually in your browser:
  Platform : http://127.0.0.1:8503
  Neo4j UI : http://127.0.0.1:7474
Keep the Neo4j and Platform windows open.
To stop: press Ctrl+C in the Neo4j window and the Platform window.
```

**停止**：直接按 Ctrl+C 停止，不需要额外脚本：

- Neo4j 窗口（标题 `Neo4j 7687`）按一次 `Ctrl+C`，看到 `Stopped.` 后关掉窗口；
- 平台窗口（标题 `Node3 Platform 8503`）按 `Ctrl+C`；
- `Neo4j Browser 7474` 窗口最小化着，直接关掉或同样 `Ctrl+C`。

全部停止后 8503 / 7474 / 7475 / 7687 四个端口都会释放。

### Neo4j Browser 连接（演示用）

打开 <http://127.0.0.1:7474> 会看到 “Connect to instance” 表单，填写：

| 字段 | 值 |
| --- | --- |
| Protocol | `bolt://` |
| Connection URL | `127.0.0.1:7687` |
| Database user | `neo4j` |
| Password | `config.json` 里的 `neo4j_password`（本机已配置） |

也可以直接用预填链接（Protocol / URL / User 自动填好，只需输入密码）：

<http://127.0.0.1:7474/?connectURL=bolt://127.0.0.1:7687>

连接成功后 Browser 会记住该连接，下次进入点一下即可。

端口约定：

| 端口 | 用途 |
| --- | --- |
| `8503` | 图分析平台（本平台） |
| `7474` | Neo4j Browser 可视化界面（<http://127.0.0.1:7474>，账号 `neo4j`） |
| `7475` | Neo4j HTTP API（内部用，一般不打开） |
| `7687` | Neo4j Bolt 图数据库（Node1 写图库用 `bolt://192.168.30.1:7687`） |

注意：

1. `run.cmd` 会打开 3 个窗口：`Neo4j 7687`、`Neo4j Browser 7474`（最小化）、`Node3 Platform 8503`。
   **Neo4j 和 Platform 两个窗口不要关**；关掉即停止对应服务。全部关掉后重新运行 `run.cmd` 即可。
2. 机器重启 / 会话结束后，同样运行 `run.cmd` 重新拉起。
3. Node1 共享目录的只读凭据已持久化在 Windows 凭据管理器（`cmdkey`），正常不需要每次 `net use`；
   若共享显示“未连接”，再执行一次：
   `cmdkey /add:192.168.0.199 /user:192.168.0.199\jlzx_reader /pass:<password>` 后 `net use \\192.168.0.199\JingLianShare /persistent:yes`。
4. 图谱数据由 Node1 任务写入，页面点“刷新连接与图谱状态”即可看到最新数据；平台本身不写库。

手动命令（不用 `run.cmd` 时）：

```bat
:: 1) Neo4j（窗口保持打开）
E:\neo4j\start-neo4j.bat

:: 2) Neo4j Browser 界面（7474，静态服务）
D:\Python314\python.exe -m http.server 7474 --bind 0.0.0.0 --directory E:\neo4j\neo4j-community-5.26.33\web\browser

:: 3) 平台（另开一个窗口）
cd D:\jlzx_node3\platforms\node3_graph
D:\Python314\python.exe -m streamlit run app.py --server.port 8503 --server.address 0.0.0.0

:: 4) 浏览器
start http://127.0.0.1:8503
```

> 说明：本机 Neo4j 5.26 发行版没有把 Browser 前端挂到 `/browser/`（会 404），所以 7474 由静态服务直接提供
> `web/browser` 前端（就是官方 Neo4j Browser 页面，连接 `bolt://127.0.0.1:7687`），Neo4j 自己的 HTTP API 移到 7475。

## 正式数据来源（Node1 任务写入）

正式图谱的数据来源 **只有一个**：Node1 主平台跑真实任务，通过 `bolt://192.168.30.1:7687`
把交易写入本机 Neo4j；本平台只读查询，**不会自动写入任何测试/演示数据**。

- 合规口径：本平台代码中没有任何写 Cypher；`selfcheck.py` 也不会写库；
- 开发期用于验证六个查询的临时 8 节点图已全部删除，正式库当前 `0 账户 / 0 转账`，
  等 Node1 跑完任务后点“刷新连接与图谱状态”即可查到真实图谱；
- 期望量级（以 Node1 任务为准）：约 3,492 账户 / 42,175 转账。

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

## 自然语言查询（NL → Cypher，按真实图结构生成）

平台内置「自然语言查询」区：**中文描述目标 → 按当前数据库真实结构生成只读 Cypher → 执行并展示
表格 / 关系图 / CSV**，操作员不需要会 Cypher。

**不再写死业务模型**：每次查询前用只读查询实时读取标签、关系类型、属性键与样例值（见 `schema.py`），
所以换一套数据（`Person/KNOWS`、`Company/WORKS_AT`……）也能用，页面上的示例问法也会按当前结构动态生成。

支持的问法分三类：

| 类型 | 例子 | 处理方式 |
| --- | --- | --- |
| 通用（任何数据） | 统计图谱里各类节点数量；统计各类关系数量；节点总数和关系总数；画出整张图谱的关系图；列出节点样例 | 离线规则，秒级返回 |
| 账户模型（Node1 数据） | 账户 ACC_01446 的资金往来；金额大于 10000 的转账；转入金额最多的前 10 个账户；找出多层归集/快进快出/环形链；画账户关系图 | 命中 `Account/TRANSFER` 模型时启用账户类高速规则 |
| 任意业务问法 | 列出 Person 的前 10 条记录；画出人物之间的关系图；统计每个公司有多少员工 | 大模型按真实结构生成（自动模式） |

使用与安全：

- 页面会显示**当前图结构**（运行时读取的标签/关系/属性/样例）和按结构生成的示例问法，并提供刷新按钮；
- 页面主代码块是**参数已内联、可直接复制到 Neo4j Browser 执行**的 Cypher；参数化执行版收在折叠区；
- **画图类需求必须返回路径变量（`p` / `path`）**：如 `MATCH p=(a:Person)-[r:KNOWS]->(b:Person) RETURN p LIMIT 50`，
  这样复制到 Neo4j Browser 就能直接出图；平台页面同样会用通用图渲染（节点/关系/属性均可悬停查看）；
- 生成的 Cypher 先经过 `assert_readonly` 只读校验，再通过 `EXPLAIN` 做**语法校验**，
  失败会自动把错误回喂给大模型重试一次，仍失败则拒绝执行（不会把错误语法丢给 Neo4j Browser）；
- 大模型只能使用**真实存在的标签/关系/属性**，不允许臆造；执行始终走 READ_ONLY 事务；
- 大模型离线/超时自动回退规则引擎，页面会提示原因；
- 深链接可直接演示：`http://127.0.0.1:8503/?nl=画出整张图谱的关系图`、
  `http://127.0.0.1:8503/?nl=统计各类节点数量`。

### 大模型生成（智能体，可选）

- 生成方式三选一：`自动（通用规则优先，复杂问法用大模型）`（默认）、`只用规则引擎`、`只用大模型（智能体生成）`；
- 复杂/任意业务问法自动走大模型；已有结果时可点「改用大模型重写此目标」；
- 配置（`config.json` / 环境变量 `LLM_BASE_URL`、`LLM_MODEL`）：

| 键 | 默认 | 说明 |
| --- | --- | --- |
| `llm_enabled` | `true` | 是否启用大模型生成 |
| `llm_base_url` | `http://192.168.0.200:11434` | Node2 的 Ollama 地址 |
| `llm_model` | `qwen3.5-9b-tools:q4km` | 模型名（`ollama list` 为准） |
| `llm_timeout_s` | `120` | 超时秒数 |

- 提示词里会注入当前真实图结构 + 面向结构的少样本示例，并要求画图类查询返回路径；
- 提示词禁止写操作/参数；输出经清洗 → `assert_readonly` → `EXPLAIN` 三重校验；
- 首次生成约 10~30 秒（含模型加载），之后 `keep_alive=30m`、关闭思考模式，通常 1~3 秒返回。

> 说明：六个预设按钮（归集 / 环链 / 快进快出 / 账户往来）面向 Node1 的 `Account/TRANSFER` 模型；
> 其它数据模型请用本「自然语言查询」区（通用规则或大模型），平台不会再去套不存在的 `:Account` 标签。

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

## 内网三机拓扑与 LAN 接入

练习/演示使用三机内网（每台机器一个网段，中间由网关路由）：

| 机器 | 内网地址 | 服务 |
| --- | --- | --- |
| Node1 总控 | `192.168.10.1` | 主平台 8501、共享 `\\192.168.10.1\JingLianShare` |
| Node2 算力 | `192.168.20.1` | 算力平台 8502、Ollama 11434 |
| Node3 图平台 | `192.168.30.1` | 图分析平台 8503、Neo4j 7474/7475/7687 |

网关：Node3 侧为 `192.168.30.254`，它负责 10/20/30 三个网段之间的路由。

### 重启 / 完全断网后的启动顺序（三平台自检）

比赛环境可能“拔掉外网 + 重启电脑”，按下面顺序即可恢复：

1. **Node1（192.168.10.1）**：启动其主平台（8501）；如需出图数据，先跑一条任务写图库。
2. **Node2（192.168.20.1）**：启动算力平台（8502）；大模型需要时确认 Ollama `11434` 在线。
3. **Node3（本机 192.168.30.1）**：双击/运行 `platforms\node3_graph\run.cmd`，它会按顺序完成：
   - 检查/启动 Neo4j（7687，窗口保留）；
   - 检查/启动 Neo4j Browser 静态页（7474）；
   - 启动图分析平台（8503，`--server.address 0.0.0.0`）；
   - **[6/6] 内网自检**：到 Node1/Node2 的路由、Node1 8501、Node2 8502、Node1 共享。

自检全 OK 时输出类似：

```text
[6/6] Internal LAN check (routes / Node1 / Node2 / share)
  route 192.168.10.0/24      OK    via 192.168.30.254
  route 192.168.20.0/24      OK    via 192.168.30.254
  Node1 8501 (192.168.10.1)  OK
  Node2 8502 (192.168.20.1)  OK
  Node1 share                OK
  Internal LAN: all OK
```

断网不影响本机启动：Neo4j/平台/Browser 都只监听本机/内网；Node3 的 LAN 地址由 `lan_ip.ps1` 自动探测（优先 `192.168.30.*`）。
到 10/20 网段的两条路由和 Node1 共享凭据都已**持久化**（`route -p` + `cmdkey` + `/persistent:yes`），正常重启不丢。

若 `[6/6]` 出现 FAIL：

| 现象 | 处理 |
| --- | --- |
| `route 192.168.10.0/24` / `20.0/24` 缺失 | 管理员运行 `setup_internal.ps1` 重新加永久路由 |
| `Node1 8501` FAIL | Node1 机器上启动主平台（`start_platform.bat`），确认监听 `192.168.10.1:8501` |
| `Node2 8502` FAIL | Node2 机器上启动算力平台 |
| `Node1 share` FAIL | `net use \\192.168.10.1\JingLianShare /persistent:yes`（凭据已保存） |


### 0. Node3 到 10/20 网段的路由（必须！重启后要仍在）

Node3 默认只有 `192.168.30.0/24` 直连；不配路由时去 Node1/Node2 的包会走默认路由（外网）而超时。
用管理员 PowerShell 执行（`-p` 是永久路由，重启不丢）：

```powershell
route -p add 192.168.10.0 mask 255.255.255.0 192.168.30.254 metric 10
route -p add 192.168.20.0 mask 255.255.255.0 192.168.30.254 metric 10
```

或在本目录运行（会弹 UAC）：`powershell -ExecutionPolicy Bypass -File .\setup_internal.ps1`

验证：

```powershell
Test-NetConnection 192.168.10.1 -Port 8501   # True
Test-NetConnection 192.168.20.1 -Port 8502   # True
```

### 1. Neo4j 监听 LAN（已在本机完成）

`E:\neo4j\neo4j-community-5.26.33\conf\neo4j.conf`（备份为 `neo4j.conf.bak_lan_*`）：

```ini
server.default_listen_address=0.0.0.0
server.bolt.listen_address=:7687
server.http.listen_address=:7475
```

日志应出现 `Bolt enabled on 0.0.0.0:7687.`；本机 `bolt://192.168.30.1:7687` 用
`neo4j/fraud2026` 可连接（7474 由 Browser 界面占用，Neo4j HTTP API 在 7475）。

### 2. 防火墙只放行内网三机（已添加，管理员权限）

```powershell
New-NetFirewallRule -DisplayName "Neo4j Bolt from LAN" -Direction Inbound -Protocol TCP `
  -LocalPort 7687 -RemoteAddress 192.168.30.0/24,192.168.10.0/24,192.168.20.0/24 -Action Allow

New-NetFirewallRule -DisplayName "Neo4j HTTP from LAN" -Direction Inbound -Protocol TCP `
  -LocalPort 7474 -RemoteAddress 192.168.30.0/24,192.168.10.0/24,192.168.20.0/24 -Action Allow

New-NetFirewallRule -DisplayName "Node3 Platform 8503 from LAN" -Direction Inbound -Protocol TCP `
  -LocalPort 8503 -RemoteAddress 192.168.30.0/24,192.168.10.0/24,192.168.20.0/24 -Action Allow
```

本机三个防火墙 profile 当前都是 `OFF`；规则已建好，以后开启防火墙时只允许内网三机访问上述端口。

### 3. Node1 侧切换图数据库（由 Node1 执行，Node3 不改 Node1）

```ini
# Node1 .env
NEO4J_URI=bolt://192.168.30.1:7687
```

Node1 重启主平台后跑一条真实任务，即把图谱写入 Node3；Node3 点“刷新连接与图谱状态”即可验收。

### 4. Node1 共享目录（任务号 / 证据对照）

在 Node3 建立只读 SMB 会话（内网地址 + 凭据存 Windows 凭据管理器，`/persistent:yes`）：

```powershell
cmdkey /add:192.168.10.1 /user:192.168.10.1\jlzx_reader /pass:<password>
net use \\192.168.10.1\JingLianShare /persistent:yes
Test-Path \\192.168.10.1\JingLianShare\runtime\tasks   # True
Test-Path \\192.168.10.1\JingLianShare\reports         # True
```

也可直接运行本目录的 `setup_internal.ps1 -ReaderPassword <password>` 一次完成“加路由 + 映射共享”。

平台读取 `runtime/tasks/*.json` 与 `reports/*_evidence.json`，页面底部显示最新任务号与强/弱证据数量。
共享不可用时只提示“未连接”，不影响图查询与导出。

> 密码不写入仓库、不显示在页面正文；仓库里只有占位符 `<password>`。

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
**不影响图查询与导出**；共享检查带 4 秒超时，不会把页面卡住。

## 自检

```powershell
cd platforms\node3_graph
python selfcheck.py           # 只读检查：连接、四类查询、只读守卫、数据库层只读事务
python selfcheck.py --export  # 额外验证 ⑥ 导出（只写本平台 exports/）
```

空图谱时所有查询返回带列名的空表并给出提示，不抛异常。

## 自测记录（2026-11-29，本机 Node3 192.168.30.1）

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

说明：以上 ①~⑥ 的数值来自临时构造的 8 节点测试图（仅开发自测用，已清理）；正式图谱由 Node1 任务写入，
当前 Node1 尚未写入本机库，所以正式图谱仍是 0/0；Node1 跑完任务后点“刷新连接与图谱状态”即可查真实数据。

补充：LAN 接入环境验证（2026-11-29 15:3x，Node3 本机实测）

| 项目 | 结果 |
| --- | --- |
| Neo4j 监听 | 日志 `Bolt enabled on 0.0.0.0:7687.` / `HTTP enabled on 0.0.0.0:7474.`，`netstat` 为 `::`（全接口双栈） |
| 本机 LAN IP 可达 | `Test-NetConnection 192.168.30.1 -Port 7687` = `True`，`-Port 7474` = `True` |
| LAN bolt 查询 | `bolt://192.168.30.1:7687` 用 `neo4j/fraud2026` 连接并 `count(Account)` 成功 |
| 防火墙规则 | 已建 `Neo4j Bolt/HTTP from Node1/Node2`（仅 192.168.0.199、192.168.0.200，端口 7687/7474）；三个防火墙 profile 当前为 `OFF` |
| Node1 共享 | `net use` 成功；`Test-Path ...\runtime\tasks` = `True`、`...\reports` = `True` |
| 最新任务号 | `T20261128_210326_0ef9`（completed，2026-11-28 21:04:21） |
| 证据统计 | `20261128_210337_evidence.json`：强 61 / 辅 37（归集 10、环形 12、快进快出 37） |
| 真实图谱 | 0 账户 / 0 转账（等 Node1 切换 `NEO4J_URI` 后跑真实任务写入） |

说明：Node1 侧 `Test-NetConnection 192.168.30.1 -Port 7687/7474` 需在 Node1 上执行；本表只能给出
Node3 本机对 LAN IP 的连通性证明。Node1 尚未切换 URI，因此真实图谱暂未接入，六个按钮仍查空图谱。

## 与 Node1 / Node2 的关系

- 数据来自同一个 Neo4j：Node1 跑完任务后，Node3 直接查库即可（点“刷新连接与图谱状态”）；
- 不运行、不 import Node1 的 `app.py` / `workbench/`，只参考了 `graph_page.py`、`neo4j_console.py` 的展示方式
  与 `tools/graph_query.py` 的规则阈值；
- 不修改 Node2 任何文件。

## 页面结构

1. 顶部状态条：Neo4j 地址、在线/离线、账户数、转账边数、最近查询耗时（密码隐藏）；
2. 六个大按钮 + 结果区（pandas 表格 + CSV 下载）；
3. 自然语言查询（中文目标 → 只读 Cypher → 表格/CSV，支持 `?nl=` 深链接）；
4. 高级查询折叠区（默认收起，只读 Cypher，写关键字直接拒绝）；
5. Node1 任务/证据对照（可选）。
