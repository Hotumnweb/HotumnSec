# Node2 算力平台验收记录

> 验收时间：2026-11-28  
> Node2 地址：http://192.168.0.200:8502  
> 远程 commit：`9737e2b3e66c2ced27ffb140d119b0cb7b3d1daf`

## 结论

**功能验收通过，集成验收通过。**  
可以进入 Node3 图分析平台阶段。

## 1. 真实联通

| 项 | 实测 |
|---|---|
| Node2 `/_stcore/health` | `ok` |
| Node1 共享目录 | `\\192.168.0.199\JingLianShare` |
| `Test-Path ...\runtime\tasks` | True |
| Node1 最新任务 | `T20261128_210326_0ef9` |
| 任务状态 | completed |
| 数据源 | `data/imports/transactions.csv` |
| 流水 / 账户 / 边 | 42,175 / 3,492 / 42,175 |
| 可疑账户 | 93 |
| 归集 / 环链 / 快进快出 | 10 / 12 / 37 |
| 强证据 / 唯一辅助 | 61 / 32 |

Node2 页面实际显示：

```text
Node1 共享目录：已连接
Ollama：在线
GPU：NVIDIA GeForce RTX 5060 Laptop GPU
最新任务：T20261128_210326_0ef9
```

## 2. 报告

报告头部：

```text
证据来源：Node1 最新任务 evidence.json
说明：本报告由 Node2 算力平台基于 evidence JSON 生成，
未读取 is_laundering / is_synthetic_mule 等标签字段。
```

- 生成耗时：32.77 s
- 速度：31.35 tok/s
- tokens：989
- 不再出现“演示镜像/示例数据”；
- 首段表述为“基于 Node1 生成的 evidence JSON 与图规则结果”。

## 3. 代码

Node2 代码已在远程仓库：

```text
platforms/node2_compute/
```

提交：

```text
e949012 feat: Node2 算力中心平台
9737e2b docs: 更新 Node2 真实任务实测与报告来源标签
```

## 4. 仍存在的运行注意事项

1. Node1 的只读账号 `jlzx_reader` 和 `net use` 会话不能丢；Node1 改密/重启后要重建。
2. Node1 有一条早期中断任务 `T20261128_205837_b628` 停在 running；不影响最新任务选择，但赛前应清理。
3. Node2 平台是会话后台启动；比赛必须用 `run_platform.ps1` 重新启动，不能关掉会话。
4. SMB 账号赛后应改密或删除。

## 5. 下一步

Node3 机器：`192.168.0.198`  
提示词：`handoff/PROMPT_NODE3_GRAPH.md`
