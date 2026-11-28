# 任务：修复 Node2 算力平台的集成问题（第二轮）

> 交给 Node2 电脑上的 DeepSeek Harness 执行。  
> 当前平台：`http://127.0.0.1:8502` / `http://192.168.0.200:8502`  
> 代码目录：`D:\jlzx_node2\repo\platforms\node2_compute`

## 一、当前结论

功能面基本合格：GPU、Ollama、配置、报告、日志、页面都有了。  
但 **还不能通过三平台联合验收**，有 4 个必须修复的问题。

---

## 二、必须修复的 4 个问题

### 1. Node1 真实共享目录没有联通

现在 Node2 只验证了“本地镜像”和“手动上传 evidence”，真实 Node1 最新任务读取未成功。

从 Node2 测试：

```powershell
Test-NetConnection 192.168.0.199 -Port 445
Test-Path \\192.168.0.199\JingLianShare\runtime\tasks
```

当前结果应该是失败/不存在。

要求：

- 与 Node1 侧确认 SMB 共享已建立；
- Node2 能读取：

```text
\\192.168.0.199\JingLianShare\runtime\tasks\*.json
\\192.168.0.199\JingLianShare\reports\*_evidence.json
```

- 读取到的最新任务必须是 **Node1 真实任务号**，不是 `n2demo`；
- 如果 Node1 暂时无法开 SMB，必须在平台里明确显示“未连接 Node1 数据源”，但 **不允许自动使用演示镜像冒充实时数据**。

Node1 建议的共享配置（由有管理员权限的人在 Node1 执行）：

```powershell
# 1) 新建只读账号（密码自己定，不要用弱密码）
$pw = Read-Host -AsSecureString "jlzx_reader password"
New-LocalUser -Name "jlzx_reader" -Password $pw -PasswordNeverExpires

# 2) 只读共享项目目录
New-SmbShare -Name "JingLianShare" `
  -Path "E:\JingLianZhiXi_MultiAgent_FundTrace" `
  -ReadAccess "jlzx_reader"

# 3) 只放行 Node2 的 445
New-NetFirewallRule -DisplayName "JingLianShare SMB from Node2" `
  -Direction Inbound -Protocol TCP -LocalPort 445 `
  -RemoteAddress 192.168.0.200 -Action Allow
```

Node2 侧建立凭据（在运行平台同一个 Windows 用户下执行）：

```powershell
net use \\192.168.0.199\JingLianShare `
  /user:192.168.0.199\jlzx_reader <password> /persistent:yes

Test-Path \\192.168.0.199\JingLianShare\runtime\tasks
```

平台配置里 `NODE1_SHARE` 仍使用：

```text
\\192.168.0.199\JingLianShare
```

### 2. 页面/报告里不能出现“演示镜像”字样

现在报告头部会出现：

```text
证据来源：共享目录 演示镜像
```

这不允许出现在赛场平台上。

要求：

- 删除“演示镜像”“demo”“示例数据”“内置数据”等字样；
- 真实共享时写：

```text
证据来源：Node1 最新任务 evidence.json
```

- 手动上传时写：

```text
证据来源：本地上传 evidence.json
```

- 不要再自动生成/展示基于 `data/synthetic_aml` 的“演示镜像”；
- 本地镜像只保留给开发自测，不能作为平台默认数据源。

### 3. 报告里的数据来源表述必须准确

现在报告写：

```text
本次研判基于图数据库对 42,175 条交易流水……
```

Node2 平台并没有直接查询图数据库，它读的是 Node1 的 evidence JSON。

改成：

```text
本次研判基于 Node1 生成的 evidence JSON 与图规则结果……
```

不要写“Node2 查询了 Neo4j”；如果确实没有查，就不要这么写。

同时修正辅助证据表述：

- 图规则快进快出命中 37 个账户；
- 强证据 61 个；
- 去重后可疑 93 个；
- 如果报告写“辅助证据 32”，必须解释清楚是“去掉与强证据重叠后的唯一辅助账户 32”，不能与 37 混用。

要求报告中的每个数字都能在 evidence JSON 中找到来源。

### 4. Node2 代码必须提交到 HotumnSec

当前 Node2 本地 `git status` 只有：

```text
?? platforms/
```

代码还没有进入远程仓库，主平台无法拉取复核。

要求：

```powershell
cd D:\jlzx_node2\repo
git status
git add platforms/node2_compute
git commit -m "feat: Node2 算力中心平台"
git push origin main
```

确认：

```powershell
git ls-remote origin refs/heads/main
```

把 commit hash 输出出来。

不要提交：

- `artifacts/`
- 本地 `demo_node1` 镜像
- 任何密码、token、真实任务数据

---

## 三、修复后的验收标准

| 项 | 要求 |
|---|---|
| 8502 可访问 | 本机与 `192.168.0.200:8502` 的 `/_stcore/health` 返回 `ok` |
| Node1 共享 | `Test-Path \\192.168.0.199\JingLianShare\runtime\tasks` 为 True |
| 真实任务 | 能列出 Node1 最新任务，任务号不是 `n2demo` |
| 真实证据 | 能读取同一任务的 `*_evidence.json` |
| 报告 | 基于真实 evidence 生成，头部来源为 Node1 任务，不含“演示镜像” |
| 数字 | 93/61/37/32 的口径与 evidence 对齐 |
| 启动 | 服务异常后可用 `run_platform.ps1` 重新启动 |
| 页面 | 6 页无异常 |
| Git | `platforms/node2_compute` 已提交并推送 |

## 四、交付反馈格式

请回复：

1. 修改/新增文件清单；
2. 真实 Node1 任务号；
3. `Test-Path` 结果；
4. 报告头部前 10 行；
5. commit hash；
6. 仍然存在的限制。

不要声称未验证的共享路径已通。
