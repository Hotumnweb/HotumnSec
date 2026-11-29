# 三平台启动、自检、演示与收尾手册

> 适用：Node1 总控 / Node2 算力 / Node3 图分析  
> 当前 Node1 `.env` 已切到 Node3 图数据库：`bolt://192.168.0.198:7687`

---

## 一、启动顺序

必须按：

```text
Node3 Neo4j → Node3 图平台 → Node2 算力平台 → Node1 总控平台
```

原因：Node1 的 `.env` 已指向 Node3 的 Neo4j，Node3 的库没起来时，Node1 任务会在建图阶段失败。

### 1. Node3：先启动 Neo4j

Node3 的 Neo4j 是控制台进程，不是 Windows 服务。

```powershell
E:\neo4j\start-neo4j.bat
```

等控制台出现类似：

```text
Bolt enabled on 0.0.0.0:7687
HTTP enabled on 0.0.0.0:7474
```

再启动图平台：

```powershell
cd /d <Node3仓库>\platforms\node3_graph
.\run_platform.ps1
```

打开：

```text
http://127.0.0.1:8503
```

### 2. Node2：启动算力平台

```powershell
cd /d D:\jlzx_node2\repo\platforms\node2_compute
.\run_platform.ps1
```

打开：

```text
http://127.0.0.1:8502
```

### 3. Node1：启动总控平台

推荐用守护启动，不要直接裸开一个 Streamlit 窗口：

```text
E:\JingLianZhiXi_MultiAgent_FundTrace\start_platform.bat
```

或者手动：

```powershell
conda activate fraud_agent
cd /d E:\JingLianZhiXi_MultiAgent_FundTrace
streamlit run app.py --server.port 8501 --server.address 0.0.0.0
```

打开：

```text
http://127.0.0.1:8501
http://192.168.0.199:8501
```

局域网访问使用 `192.168.0.199:8501`；本机两个地址都可以。

### 3. 赛场数据已预置

本次赛场数据已经放在：

```text
data/imports/transactions.csv
42,175 条
```

Node1 页面按 F5 后，在 `元智能体调度` 的“流水数据源”里选择它，点击“加载目标数据”。

**赛前不要再执行 `reset_demo_data.py --all`**，否则会清掉这份导入数据。  
如果已经清过，恢复一行：

```powershell
Copy-Item data\prepared\transactions_42175.csv data\imports\transactions.csv -Force
```

---

## 二、启动自检（可直接作为赛场演示）

### 1. 三平台健康检查

在 Node1 PowerShell 执行：

```powershell
Invoke-WebRequest http://127.0.0.1:8501/_stcore/health -UseBasicParsing
Invoke-WebRequest http://192.168.0.199:8501/_stcore/health -UseBasicParsing
Invoke-WebRequest http://192.168.0.200:8502/_stcore/health -UseBasicParsing
Invoke-WebRequest http://192.168.0.198:8503/_stcore/health -UseBasicParsing
```

三个都返回：

```text
ok
```

### 2. 网络与图数据库连通性

```powershell
Test-NetConnection 192.168.0.200 -Port 8502
Test-NetConnection 192.168.0.200 -Port 11434
Test-NetConnection 192.168.0.198 -Port 8503
Test-NetConnection 192.168.0.198 -Port 7687
Test-NetConnection 192.168.0.198 -Port 7474
```

应全部为 `True`。

### 3. Node1 到 Node3 的 Neo4j

```powershell
cd /d E:\JingLianZhiXi_MultiAgent_FundTrace
conda activate fraud_agent
python -c "from tools.graph_query import graph_summary; print(graph_summary())"
```

空库应返回：

```text
{'accounts': 0, 'transfers': 0}
```

跑完任务后应变为约：

```text
{'accounts': 3492, 'transfers': 42175}
```

### 4. 页面自检

- **Node1**：`节点与工具` 页，三个节点状态正常；
- **Node2**：`算力总览`，Node1 共享目录、Ollama、GPU 为已连接/在线；
- **Node3**：顶部 `Neo4j 在线`，`Node1 共享·已连接`。

---

## 三、作为赛场演示的 3 分钟开场

### A 主讲

> 我们不是一台电脑包办，而是三台电脑、三个平台协同。  
> 现在依次启动，并做连接自检。

### D（Node3）

> Node3 先启动图数据库，再启动图分析平台。  
> Neo4j 监听 7687/7474，图平台 8503，Node1 共享目录已连接。

操作：点 Node3 顶部“刷新连接与图谱状态”。

### B（Node2）

> Node2 启动算力中心平台。  
> Ollama 在线、GPU 就绪，Node1 最新任务和证据可读。

操作：点 Node2 “刷新全部状态”。

### C（Node1）

> Node1 最后启动总控平台。  
> 它只负责任务下发、队列、报告和节点状态，不重复做图数据库界面。

操作：打开 `节点与工具`，展示节点在线。

### A

> 三平台各自启动、互相读取，下面开始真实任务。

---

## 四、一次完整练完后的清理

### 第 1 步：确认 Node3 Neo4j 还在运行

必须先开 Node3 Neo4j，否则 Node1 无法清空远程图谱。

### 第 2 步：Node1 清空运行数据

```powershell
conda activate fraud_agent
cd /d E:\JingLianZhiXi_MultiAgent_FundTrace
python scripts/reset_demo_data.py --all
```

它会清空：

- Node3 的 Neo4j 图谱（因为 `.env` 指向 Node3）；
- Node1 `reports/`；
- Node1 `runtime/tasks/`；
- Node1 `data/imports/`；
- Python 缓存。

不会删除：

- `data/prepared/` 赛前数据；
- `.env`；
- 三个平台的代码。

如果清理后马上要进入下一场演示，恢复赛场数据：

```powershell
Copy-Item data\prepared\transactions_42175.csv data\imports\transactions.csv -Force
```

清完后验证：

```powershell
python -c "from tools.graph_query import graph_summary; print(graph_summary())"
```

应是：

```text
{'accounts': 0, 'transfers': 0}
```

### 第 3 步：清 Node2 产物

Node2 上执行：

```powershell
$art = 'D:\jlzx_node2\repo\platforms\node2_compute\artifacts'
Get-ChildItem $art -Force -ErrorAction SilentlyContinue |
  Where-Object { $_.Name -notin @('.gitignore','.gitkeep') } |
  Remove-Item -Recurse -Force
```

清掉：

- Node2 生成的报告；
- 上传的 evidence；
- `ops_log.jsonl`；
- 本地测试镜像。

不删 Node2 代码和配置。

### 第 4 步：清 Node3 导出

Node3 上执行：

```powershell
$exp = '<Node3仓库>\platforms\node3_graph\exports'
Get-ChildItem $exp -Force -ErrorAction SilentlyContinue |
  Where-Object { $_.Name -ne '.gitignore' } |
  Remove-Item -Recurse -Force
```

图谱本身已由 Node1 的 `reset_demo_data.py --all` 清空，不需要重复写库。

### 第 5 步：刷新三个页面

- Node1 按 F5 或点“刷新状态”；
- Node2 点“刷新全部状态”；
- Node3 点“刷新连接与图谱状态”。

最终：

```text
Node1 图谱 0/0，任务为空，报告为空，数据源为空
Node2 无报告、无任务
Node3 图谱 0/0，共享仍显示已连接
```

### 可选：断开共享

比赛期间不要断；练习结束如果担心安全：

在 Node2、Node3 分别执行：

```powershell
net use \\192.168.0.199\JingLianShare /delete /y
```

下一次练习前重新建立只读会话。

---

## 五、关闭顺序

必须按：

```text
Node1 总控 → Node2 算力 → Node3 图平台 → Node3 Neo4j
```

### Node1

如果用的是 `start_platform.bat`：关闭该 PowerShell 窗口，或在窗口按 `Ctrl+C`。  
确认：

```powershell
Invoke-WebRequest http://127.0.0.1:8501/_stcore/health -UseBasicParsing
```

应报连接失败。

### Node2

关闭 `run_platform.ps1` 所在窗口或按 `Ctrl+C`。  
确认 8502 不再监听。

### Node3 图平台

关闭 `run_platform.ps1` 窗口或按 `Ctrl+C`。  
确认 8503 不再监听。

### Node3 Neo4j

最后关闭 Neo4j 控制台窗口或按 `Ctrl+C`。  
确认 7687/7474 不再监听。

> 不要反过来先关 Neo4j，再关 Node1；Node1 任务或清理会报错。

---

## 六、赛前快速检查清单

- [ ] Node3 Neo4j 控制台已启动；
- [ ] Node3 8503 页面 ok；
- [ ] Node2 8502 页面 ok；
- [ ] Node2 Ollama 11434 在线；
- [ ] Node1 8501 页面 ok；
- [ ] Node1 `graph_summary()` 能连到 Node3；
- [ ] Node2 页面显示 Node1 共享已连接；
- [ ] Node3 页面显示 Node1 共享已连接；
- [ ] `data/imports/transactions.csv` 已预置，Node1 页面能选到 42,175 条；
- [ ] 图库/任务为空（或赛前已清理）；
- [ ] 不要在执行清理后忘记恢复赛场数据；
- [ ] 浏览器只保留三个平台标签页；
- [ ] 三台电脑接电源，关闭睡眠；
- [ ] 已准备备用录屏。
