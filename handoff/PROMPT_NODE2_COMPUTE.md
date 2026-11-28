# 任务：在 Node2 实现“算力中心平台”

> 交给 Node2 电脑上的 DeepSeek Harness 执行。  
> 先通读仓库：https://github.com/Hotumnweb/HotumnSec  
> 不要修改 Node1 主平台，也不要修改 Node3 图平台。

## 一、背景

项目已有三台电脑：

- Node1：总控平台（Streamlit，8501），负责任务下发/队列/报告；
- Node2：GPU + Ollama，当前模型 `qwen3.5-9b-tools:q4km`，Ollama `11434`；
- Node3：Neo4j（7687/7474）+ 图分析平台。

现在要在 **Node2 新增一个独立的“算力中心平台”**，端口 `8502`，用于：

1. 观察和配置算力；
2. GPU 检测；
3. 读取 Node1 最新任务/证据；
4. 生成/重生成研判报告；
5. 解读任务日志和调用记录；
6. 展示算力与任务时间线。

## 二、硬性边界

- 新建目录：`platforms/node2_compute/`；
- 启动入口：`platforms/node2_compute/app.py`；
- 端口：`8502`；
- 不要修改 `app.py`、`workbench/pages/`、`agents/`、`main.py`；
- 不要写 Node1 的 `reports/`、`runtime/`；
- 不要删除或修改 Node1 的 `.env`；
- 不要访问 Node3 的 Neo4j 写操作；
- 不读取 `is_laundering` / `is_synthetic_mule` 标签；
- 本地生成物只写 `platforms/node2_compute/artifacts/`。

## 三、环境

```powershell
conda activate fraud_agent
cd /d <仓库目录>
```

已安装：Streamlit 1.67、requests、pandas、python-dotenv。  
Node2 的 Ollama 应该在本机：

```text
http://127.0.0.1:11434
```

模型：

```text
qwen3.5-9b-tools:q4km
```

如果模型名不同，以 `ollama list` 为准，并在平台配置页显示。

## 四、平台页面

### 1. 顶部状态

显示：

- Node1 共享目录是否可读；
- Node2 Ollama 是否在线；
- 当前模型；
- GPU 是否可用；
- 最新任务号。

### 2. 算力配置

显示/编辑本地配置：

```json
{
  "ollama_base_url": "http://127.0.0.1:11434",
  "model": "qwen3.5-9b-tools:q4km",
  "num_ctx": 8192,
  "temperature": 0.1,
  "max_tokens": 1400,
  "think": false
}
```

保存到：

```text
platforms/node2_compute/config.json
```

要求：

- “测试连接”按钮调用 `/api/tags`；
- “预热模型”按钮调用 `/api/chat` 做一次短推理，并显示加载耗时；
- 不要回写 Node1 `.env`。

### 3. GPU / Ollama 观察

**GPU：**

调用：

```powershell
nvidia-smi --query-gpu=name,memory.total,memory.used,utilization.gpu,temperature.gpu --format=csv,noheader
```

显示：

- GPU 名称；
- 显存总量/已用；
- GPU 利用率；
- 温度；
- 如果命令不存在，明确显示“未检测到 nvidia-smi”，不要造数据。

**Ollama：**

- `GET /api/tags`：模型列表；
- `GET /api/ps`：已加载模型、显存占用、过期时间；
- 显示连接延迟。

### 4. 任务与证据读取

Node1 共享目录通过环境变量配置：

```text
NODE1_SHARE=\\192.168.0.199\JingLianShare
```

如果未配置，默认尝试：

```text
\\192.168.0.199\JingLianShare
```

从共享目录读取：

```text
runtime/tasks/*.json
reports/*_evidence.json
reports/*_report.md
```

选择最新任务（按 `updated_at` 或文件 mtime）。  
显示：

- 任务号；
- 状态；
- 数据源；
- `intermediate` 中的解析数、账户数、边数；
- `node_calls` 时间线；
- `logs` 最后 N 行；
- evidence 的 gather/cycles/fast_io 数量。

如果共享目录不可用：

- 显示明确错误；
- 提供“手动上传 evidence JSON”入口；
- 上传后同样能生成报告。

### 5. 报告生成

从 evidence 构造报告 prompt，不要读标签。  
调用 Ollama：

```text
POST /api/chat
```

要求：

- 流式显示生成内容；
- 记录耗时、tokens、tok/s、模型名；
- 保存到：

```text
platforms/node2_compute/artifacts/report_<task_id>.md
platforms/node2_compute/artifacts/report_<task_id>.json
```

JSON 至少：

```json
{
  "task_id": "...",
  "model": "...",
  "elapsed_s": 0,
  "eval_count": 0,
  "tokens_per_second": 0,
  "report_path": "..."
}
```

不要覆盖 Node1 的 `reports/`。

报告结构建议：

1. 资金网络特征；
2. 重点账户与规则命中；
3. 风险判断；
4. 下一步侦查建议。

### 6. 日志解读

展示：

- Node1 每个阶段的耗时；
- 每个 `node_calls` 的 target/service/status/duration；
- 失败/降级信息；
- Node2 自己的操作日志（连接、预热、报告生成）。

日志不要显示账号密码。

## 五、启动与自测

```powershell
cd platforms\node2_compute
streamlit run app.py --server.port 8502 --server.address 0.0.0.0
```

自测：

1. 打开 `http://127.0.0.1:8502`；
2. Ollama 状态为在线；
3. GPU 信息有真实输出或明确“不可用”；
4. 能从共享目录读到 Node1 最新任务（没有则显示提示）；
5. 手动上传 evidence 后能生成报告；
6. 报告文件写入 artifacts；
7. 页面无异常；
8. 不修改 Node1 任何文件。

## 六、交付内容

完成后请输出：

- 新增/修改文件清单；
- 启动命令；
- 自测结果（含真实 GPU/模型/任务号）；
- 未完成项和限制；
- 不要宣称未测试的功能已通过。

## 七、验收标准

- [ ] 8502 可访问；
- [ ] 可读取本机 Ollama；
- [ ] GPU 检测真实；
- [ ] 可读取 Node1 最新任务/证据（或手动上传兜底）；
- [ ] 能生成一份报告；
- [ ] 任务时间线和日志可读；
- [ ] 不修改 Node1/Node3；
- [ ] 页面无异常。
