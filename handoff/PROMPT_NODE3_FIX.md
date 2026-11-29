# 任务：修复 Node3 图分析平台的“真实数据接入”

> 交给 Node3 电脑（`192.168.0.198`）上的 DeepSeek Harness 执行。  
> 代码已提交：`platforms/node3_graph/`，commit `b3eda01`。  
> 不要修改 Node1 主平台，也不要修改 Node2 算力平台。

## 一、当前验收结论

代码质量、空态、六个预设查询的临时图测试都通过了。  
但 **真实三平台联调还没通过**，有两个硬阻塞。

从 Node1（192.168.0.199）实测：

```text
Node3 8503 health = ok
Node3 7687 = False
Node3 7474 = False
```

Node3 页面上：

```text
正式图谱：0 账户 / 0 转账
Node1 共享目录：未连接
```

所以现在六个按钮只能查临时测试图，不能查 Node1 真实任务。

---

## 二、必须修复的 2 个问题

### 1. Neo4j 只监听了本机，Node1 连不上

Node3 的 Neo4j 进程在 7687/7474 上可能只绑定 `localhost`，Node1 访问不到。

在 Node3 上检查配置：

```powershell
Get-Service *neo4j*
# 找到 neo4j.conf 实际路径
```

把监听地址改成 LAN 可访问：

```ini
server.default_listen_address=0.0.0.0
server.bolt.listen_address=:7687
server.http.listen_address=:7474
```

然后：

```powershell
Restart-Service <neo4j服务名>
```

Windows 防火墙只放行 Node1/Node2：

```powershell
New-NetFirewallRule -DisplayName "Neo4j Bolt from Node1/Node2" `
  -Direction Inbound -Protocol TCP -LocalPort 7687 `
  -RemoteAddress 192.168.0.199,192.168.0.200 -Action Allow

New-NetFirewallRule -DisplayName "Neo4j HTTP from Node1/Node2" `
  -Direction Inbound -Protocol TCP -LocalPort 7474 `
  -RemoteAddress 192.168.0.199,192.168.0.200 -Action Allow
```

验收（在 Node1 执行）：

```powershell
Test-NetConnection 192.168.0.198 -Port 7687
Test-NetConnection 192.168.0.198 -Port 7474
```

两个都必须是 `True`。

注意：

- 不要把 7474/7687 暴露到公网；
- 保持密码认证，不要把认证关掉；
- 改配置前备份 `neo4j.conf`。

### 2. Node1 共享目录没有连接

在 Node3 上执行：

```powershell
net use \\192.168.0.199\JingLianShare `
  /user:192.168.0.199\jlzx_reader <password> /persistent:yes

Test-Path \\192.168.0.199\JingLianShare\runtime\tasks
Test-Path \\192.168.0.199\JingLianShare\reports
```

两项都必须 `True`。  
平台顶部“Node1 对照”应显示已连接，或至少能列出最新任务号。

如果凭据失效：

```powershell
net use \\192.168.0.199\JingLianShare /delete
# 重新 net use
```

---

## 三、Node1 侧会做的配合

Node1 确认 7687 可达后，会把：

```ini
NEO4J_URI=bolt://192.168.0.198:7687
```

写入 `.env`，重启主平台，再跑一条真实任务。  
任务会把真实图谱写入 Node3 的 Neo4j。

这一步由 Node1 侧完成，Node3 不要修改 Node1。

---

## 四、真实数据验收

Node1 跑完真实任务后，在 Node3 平台点“刷新连接与图谱状态”，要求：

| 功能 | 真实数据要求 |
|---|---|
| 图谱规模 | 账户 ≈ 3,492 / 转账 ≈ 42,175（以 Node1 任务为准） |
| 多层归集 | 返回真实账户，不报错 |
| 环形转账 | 返回真实环路 |
| 快进快出 | 返回真实账户 |
| 账户资金往来 | 两张表 + 资金图 |
| 导出证据 | 导出 CSV/JSON 到 `exports/` |

同时：

- 不出现“临时测试图”“演示/示例数据”字样；
- 不要自动写测试数据进正式库；
- README 注明正式数据来源是 Node1 任务。

---

## 五、提交要求

修复后：

```powershell
cd <Node3仓库>
git add platforms/node3_graph
git commit -m "fix: Node3 Neo4j LAN监听与Node1共享接入"
git push origin main
```

输出：

1. Neo4j 配置文件修改点；
2. `Test-NetConnection` 在 Node1 的实测结果；
3. `Test-Path` 结果；
4. 当前真实图谱是否已接入；
5. commit hash；
6. 仍未完成项。

不要声称“Node1 真实数据跑通”，除非 Node1 已经实际写入并页面显示真实账户数。
