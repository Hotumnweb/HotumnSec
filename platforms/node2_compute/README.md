# Node2 算力中心平台（端口 8502）

> 警链智析三机架构中的第二台：**只负责算力与研判报告生成**。
> 不修改 Node1 主平台、不写 Node1 的 `reports/` 与 `runtime/`、不碰 Node3 的 Neo4j 写操作。

| 项 | 值 |
| --- | --- |
| 入口 | `platforms/node2_compute/app.py` |
| 端口 | `8502` |
| Ollama | `http://127.0.0.1:11434`（本机） |
| 模型 | `qwen3.5-9b-tools:q4km`（以 `ollama list` 为准） |
| GPU | NVIDIA RTX 5060 Laptop，8151 MiB |
| 数据源 | Node1 共享目录 `\\192.168.10.1\JingLianShare`（只读） |
| 配置 | `platforms/node2_compute/config.json` |
| 产物 | `platforms/node2_compute/artifacts/`（报告 / 上传证据 / 操作日志） |

---

## 0. 赛前清理（推荐先做一次）

平台停止后，双击 `clean_data.bat`，或执行：

```bat
cd /d D:\jlzx_node2\repo\platforms\node2_compute
clean_data.bat
```

输入 `Y` 确认；无提示模式（适合写进演示流程）：

```bat
clean_data.bat /y
```

它会删除 `artifacts/` 下的报告、上传证据、操作日志、截图和日志，以及 `__pycache__`，
保留 `config.json` 和代码；**不会修改 Node1 共享（Node2 只读）**。
如果 8502 还在监听，脚本会提示先按 `Ctrl+C` 停止平台。

---

## 1. 启动

### 方式 A：双击 / CMD（推荐，赛场最省事）

直接双击本目录下的 `start_platform.bat`，或在 CMD 里执行：

```bat
cd /d D:\jlzx_node2\repo\platforms\node2_compute
start_platform.bat
```

脚本会检查 `python` 和 `streamlit`、提示 Node1 共享是否可达、启动 8502，并在窗口里保留运行日志。
**窗口不要关**；按 `Ctrl+C` 停止。

### Node1 共享掉线（重启/注销后）

SMB 会话属于当前 Windows 登录会话，重启或注销后会消失。`start_platform.bat` 已做自动重连：

1. 先尝试用 Windows 凭据管理器里保存的 `jlzx_reader` 凭据连接；
2. 失败会提示输入一次密码，成功后用 `cmdkey` 保存，以后不再询问。

手动重建（密码换成实际值）：

```bat
cmdkey /add:192.168.10.1 /user:192.168.10.1\jlzx_reader /pass:<密码>
net use \\192.168.10.1\JingLianShare /persistent:yes
Test-Path \\192.168.10.1\JingLianShare\runtime\tasks
```

查看已保存凭据：`cmdkey /list`（应出现 `Domain:target=192.168.10.1`、用户 `jlzx_reader`）。

### 方式 B：PowerShell

```powershell
cd D:\jlzx_node2\repo\platforms\node2_compute
.\run_platform.ps1
```

如果 `.\run_platform.ps1` 被记事本打开（`.ps1` 文件关联被改过），改用：

```powershell
powershell -ExecutionPolicy Bypass -File .\run_platform.ps1
```

### 方式 C：直接命令

```powershell
cd D:\jlzx_node2\repo\platforms\node2_compute
python -m streamlit run app.py --server.port 8502 --server.address 0.0.0.0 --server.headless true
```

打开 <http://192.168.20.1:8502>（内网地址）；本机调试也可用 <http://127.0.0.1:8502>。

> 平台已在 `.streamlit/config.toml` 固定 `browser.serverAddress = "192.168.20.1"`，
> 启动只显示内网 URL，不再显示 `External URL`（公网出口地址）。练习时不需要外网。
>
> 地址现状（离线三平台）：
> - Node2 内网 `192.168.20.1`（以太网），平台 `http://192.168.20.1:8502`；
> - Node1 内网 `192.168.10.1`，平台 8501，共享 `\\192.168.10.1\JingLianShare`；
> - Node3 内网 `192.168.30.1`，图平台 8503。
>
> **离线练习时请断开/禁用 Wi-Fi**，只保留 20 网段以太网：
> 否则 Wi-Fi 的默认路由（metric 更低）会抢占去 10/30 网段的流量，Node2 会 ping 不通 Node1/Node3。
> 只保留以太网后，默认路由走 `192.168.20.254`，10/20/30 三网段互通。

---

## 2. 目录结构

```text
platforms/node2_compute/
├── app.py                  # 入口：侧边栏导航 + 顶部状态条
├── config.json             # 本平台算力配置（唯一可写的配置文件）
├── .streamlit/config.toml  # 本平台自己的深色主题与 8502 端口默认值
├── start_platform.bat      # CMD 一键启动（双击即可）
├── clean_data.bat          # 赛前清理运行数据（报告/日志/上传/截图）
├── run_platform.ps1        # PowerShell 启动脚本（异常后可直接重跑）
├── views/                  # 页面（目录名不能叫 pages，否则被 Streamlit 当多页应用）
│   ├── overview_page.py    # 算力总览
│   ├── config_page.py      # 算力配置 / 测试连接 / 预热
│   ├── observe_page.py     # GPU 与 Ollama 观察
│   ├── task_page.py        # 任务与证据（含上传兜底）
│   ├── report_page.py      # 报告生成 / 重生成 / 产物列表
│   └── logs_page.py        # 日志解读与时间线
├── config_store.py         # 配置校验与原子写入
├── ollama_client.py        # /api/tags、/api/ps、/api/chat（流式）
├── gpu_probe.py            # nvidia-smi 检测与解析
├── node1_reader.py         # Node1 共享目录只读访问
├── evidence.py             # 证据字段白名单清洗、KPI 归纳、prompt 构造
├── evidence_flow.py        # 证据来源统一解析（任务 / 最新 / 上传）
├── report_service.py       # 生成指标整理与落盘
├── artifacts_store.py      # 报告、上传、操作日志（只写 artifacts/）
├── timeline.py             # 任务时间线、阶段/调用/失败汇总
├── diagnose.py             # HTTP / 连接 / 共享 / GPU 错误解读
├── cached.py               # Streamlit 短 TTL 缓存
├── common.py               # 页面共用工具
├── theme.py                # 本平台主题组件
├── scripts/
│   ├── selftest.py         # 服务层自测（真实调用模型 + 生成报告）
│   ├── ui_smoke.py         # AppTest 逐页冒烟
│   └── gen_test_data.py    # 仅供开发自测：用合成数据生成测试任务/证据
└── artifacts/              # 运行时产物（不进版本库）
```

> `artifacts/test_node1/` 只用于开发自测，**平台默认不读取**；默认数据源始终是 Node1 共享目录。

---

## 3. 页面

1. **算力总览**：Node1 数据源 / Ollama / 模型 / GPU / 最新任务五个状态卡；
   GPU 利用率、显存、Ollama 延迟、最近任务耗时、证据命中；最近报告与本平台操作。
2. **算力配置**：编辑 `ollama_base_url / model / num_ctx / temperature / max_tokens /
   think / keep_alive / request_timeout_s`，保存到 `config.json`；
   “测试连接”调用 `GET /api/tags` 显示延迟与模型列表；
   “预热模型”调用 `POST /api/chat` 做一次短推理，显示**模型加载耗时**、生成 tokens 与 tok/s。
   > 默认 `max_tokens=1800`；触顶时报告可能被截断，平台会提示调大后重新生成。
3. **GPU 与 Ollama**：执行
   `nvidia-smi --query-gpu=name,memory.total,memory.used,utilization.gpu,temperature.gpu --format=csv,noheader`，
   显示名称、显存已用/总量、利用率、温度与原始输出；`/api/tags`、`/api/ps` 表格、
   连接延迟、Ollama 显存与 GPU 已用显存的交叉核对。
4. **任务与证据**：读 `runtime/tasks/*.json` 选最新任务，显示状态、数据源、解析数、账户数、边数、
   evidence 的 gather/cycles/fast_io、`node_calls`、日志最后 N 行、任务时间线；
   未连接 Node1 时明确显示“未连接 Node1 数据源”，并提供**手动上传 evidence JSON**兜底。
5. **报告生成**：从 evidence 构造 prompt（字段白名单，不含任何标签）→ 流式调用 `/api/chat` →
   显示耗时、tokens、tok/s、首 token、模型名 → 保存
   `artifacts/report_<task_id>.md` 与 `artifacts/report_<task_id>.json`。
6. **日志与时间线**：阶段耗时表 + 横条对比、`node_calls` 表、失败/降级解读、任务时间线、
   原始日志与 Node2 操作日志（`artifacts/ops_log.jsonl`，敏感字段已脱敏）。

---

## 4. 读取 Node1 数据

共享目录优先级：

1. `config.json` 的 `node1_share`（页面里“NODE1_SHARE 覆盖”）；
2. 环境变量 `NODE1_SHARE`；
3. 默认 `\\192.168.10.1\JingLianShare`。

只读文件：

```text
runtime/tasks/<task_id>.json
reports/<case_id>_evidence.json
reports/<case_id>_report.md      # 仅用于只读对照
```

任务按 `updated_at` 排序（缺失时回退 mtime）。任务里的 `evidence_path` 若是 Node1 本机绝对路径，
平台先按文件名到共享 `reports/` 下找，再按 `case_id` 匹配，最后按时间兜底最新一份。

**未连通时**：页面显示“未连接 Node1 数据源”和诊断（TCP 445 / 共享名 / 权限），
不会自动改用任何本地测试数据；可用“手动上传 evidence JSON”继续出报告，
上传文件会先剔除标签字段，再存到 `artifacts/uploads/`。

### Node1 侧开启共享（由 Node1 管理员执行）

```powershell
# 1) 只读账号（密码另定）
$pw = Read-Host -AsSecureString "jlzx_reader password"
New-LocalUser -Name "jlzx_reader" -Password $pw -PasswordNeverExpires

# 2) 只读共享项目目录（路径按 Node1 实际目录）
New-SmbShare -Name "JingLianShare" -Path "E:\JingLianZhiXi_MultiAgent_FundTrace" -ReadAccess "jlzx_reader"

# 3) 只放行 Node2 的 445
New-NetFirewallRule -DisplayName "JingLianShare SMB from Node2" `
  -Direction Inbound -Protocol TCP -LocalPort 445 -RemoteAddress 192.168.0.200,192.168.20.1 -Action Allow
```

Node2 侧（与运行平台同一个 Windows 用户）：

```powershell
net use \\192.168.10.1\JingLianShare /user:192.168.10.1\jlzx_reader <password> /persistent:yes
Test-Path \\192.168.10.1\JingLianShare\runtime\tasks
```

### 开发自测数据（不是平台数据源）

```powershell
python scripts\gen_test_data.py    # 生成 artifacts/test_node1，仅供自测
python scripts\selftest.py         # Node1 未连通时自动改用该测试数据，并在输出中标注
```

---

## 5. 报告生成

- prompt 只引用白名单事实：账户、上游数、汇入金额、离散系数、环链账户/跳数/金额/跨度、
  快进快出命中次数/转出金额；标签字段在清洗阶段即删除，prompt 里不可能出现；
- 报告明确写“基于 Node1 生成的 evidence JSON 与图规则结果”，不写 Node2 直查图数据库；
- 证据口径写清楚：快进快出**规则命中** 37 个账户，其中 5 个同时命中强证据，
  去掉重叠后的**唯一辅助账户 32 个**；强证据 61、去重可疑 93；报告中的数字都必须能在 evidence 中找到；
- 报告结构固定四段：资金网络特征 / 重点账户与规则命中 / 风险判断 / 下一步侦查建议；
- 流式输出，生成结束写入 Markdown（案件号、任务号、模型、耗时、tok/s、证据来源）与 JSON：

```json
{
  "task_id": "T...",
  "case_id": "...",
  "model": "qwen3.5-9b-tools:q4km",
  "elapsed_s": 37.49,
  "eval_count": 880,
  "tokens_per_second": 23.82,
  "report_path": "platforms/node2_compute/artifacts/report_T....md",
  "generated_at": "...",
  "evidence_source": "Node1 最新任务 evidence.json",
  "gpu": {"name": "NVIDIA GeForce RTX 5060 Laptop GPU", "utilization_pct": 48, "temperature_c": 64}
}
```

额外字段：`first_token_s`、`load_s`、`prompt_eval_count`、`wall_tokens_per_second`、
`hit_max_tokens`、`num_ctx / temperature / max_tokens / think`、`evidence_path / evidence_sha256`。

---

## 6. 自测

```powershell
cd platforms\node2_compute

# 服务层：配置 / Ollama / GPU / Node1 数据源 / 标签剔除 / 预热 / 真实生成报告
python scripts\selftest.py
python scripts\selftest.py --skip-generate   # 不调用模型

# 页面层：AppTest 逐页运行 app.py，检查无异常
python scripts\ui_smoke.py
```

实测（2026-11-28，RTX 5060 Laptop / qwen3.5-9b-tools:q4km / num_ctx=8192 / max_tokens=1800）：

- Node1 共享：`\\192.168.10.1\JingLianShare` 已连通（445 放通，只读账号 jlzx_reader）；
- 真实任务：`T20261128_210326_0ef9`（data/imports/transactions.csv，42,175 条；Node1 耗时 54 s）；
- 真实证据：归集 10、环链 12、快进快出命中 37、强证据 61、唯一辅助 32（重叠 5）、可疑 93；
- 报告：989 tokens / 32.77 s / 31.35 tok/s，来源“Node1 最新任务 evidence.json”，完整四段、未触顶；
- `/api/tags` 25~55 ms、`/api/ps` 14 ms；预热加载 0.02 s、出字 34~39 tok/s；
- 生成期间 GPU 实测 48% / 64 °C，空闲 0% / 49~53 °C；显存 6.06 / 7.96 GiB。

> tok/s 随模型驻留、显存占用、其他程序抢 GPU 波动；平台显示的是 Ollama 返回的
> `eval_count / eval_duration`，不是前端估算。

---

## 7. 边界与已知限制

- 只读 Node1 共享目录；所有写操作只落在 `platforms/node2_compute/`（`config.json` 与 `artifacts/`）；
- 不读取、不修改 Node1 的 `.env`；不写 Node1 的 `reports/`、`runtime/`；
- 不访问 Node3 的 Neo4j，不包含任何 Cypher 写操作；
- 标签字段（`is_laundering`、`is_synthetic_mule` 等）在清洗阶段删除，上传证据也只保存清洗后的副本；
- **Node1 的 SMB 445 未放通时无法直连**：平台明确显示“未连接 Node1 数据源”，
  不会自动使用本地测试数据冒充实时数据；
- 若 Node1 任务未生成 evidence（例如只跑了图分析），任务页会提示无证据，需先让 Node1 产证据；
- 单机单模型：生成报告与预热共用 8 GB 显存，生成期间 GPU 利用率会明显上升；
- 平台是单进程 Streamlit，**不要**同时开多个 8502 实例抢同一份 `artifacts/`。

---

## 8. 验收对照

| 验收项 | 实现位置 | 自测方式 |
| --- | --- | --- |
| 8502 可访问 | `app.py` / `.streamlit/config.toml` | `curl http://192.168.20.1:8502/_stcore/health` |
| 可读取本机 Ollama | 配置页、GPU 页 | `scripts/selftest.py` 第 2 步 |
| GPU 检测真实 | `gpu_probe.py` | `scripts/selftest.py` 第 3 步 |
| Node1 真实任务/证据 | `node1_reader.py`、任务页 | `Test-Path \\192.168.10.1\JingLianShare\runtime\tasks` |
| 能生成一份报告 | 报告页 / `report_service.py` | `scripts/selftest.py` 第 8 步 |
| 任务时间线与日志可读 | `timeline.py`、日志页 | 连接 Node1 后任务页/日志页 |
| 不修改 Node1/Node3 | 全平台只写 artifacts | 自测里的 evidence 哈希校验 |
| 页面无异常 | `views/*` | `scripts/ui_smoke.py` 6 页 |
| 代码已入远程仓库 | `platforms/node2_compute/` | `git ls-remote origin refs/heads/main` |
