# 警链智析 · 资金穿透数字孪生

> 三台电脑 · 三个平台 · 一条可复核的证据链  
> 第一版：Three.js 浏览器交互数字孪生（无 Blender，离线可跑）

---

## 1. 运行

双击：

```text
start_digital_twin.bat
```

浏览器打开：

```text
http://127.0.0.1:8600
```

也可以手动：

```powershell
cd /d E:\JingLianZhiXi_MultiAgent_FundTrace\digital-twin
python -m http.server 8600 --bind 127.0.0.1
```

然后打开 `http://127.0.0.1:8600`。

本机预览：

- `preview-stage3.png`：图谱写入阶段
- `preview-stage5.png`：AI 研判阶段
- `preview-tour.mp4`：自动巡演片段

> 本机没有 Blender，本版走 Three.js 程序化数字孪生；不是 Blender 渲染。

---

## 2. 操作

- 拖拽：旋转视角
- 滚轮：缩放
- 点击 3D 平台节点：右侧显示该节点职责
- 底部六个阶段：点击跳到指定阶段
- 暂停 / 播放：控制自动巡演
- 重置视角：回到默认构图
- URL 参数：`?stage=1` 到 `?stage=6` 直接打开指定阶段

---

## 3. 六个数据阶段

| 阶段 | 内容 | 视觉 |
|---|---|---|
| 01 原始流水 | 42,175 条流水从入口进入 | 数据栈 + 数据包 |
| 02 解析归一 | Node1 解析、去重、统一五字段 | 数据流向总控塔 |
| 03 图谱写入 | Node1 写 Node3 Neo4j：3,492 账户 / 42,175 边 | 数据包进入图数据节点 |
| 04 规则分析 | 归集 10、环链 12、快进快出 37 | 图谱节点脉冲 |
| 05 AI 研判 | evidence 进入 Node2，本地模型生成报告 | 算力反应堆点亮 |
| 06 证据归档 | 报告与 evidence 回到 Node1 | 报告舱点亮 |

---

## 4. 数据口径

当前展示的是赛前联调口径：

```text
原始流水：42,175
图账户：3,492
转账边：42,175
可疑账户：93
归集：10
环链：12 条 / 51 个账户
快进快出：37
强证据：61
唯一辅助：32
```

`source-note` 已注明：

> 数据流为赛前联调口径，现场任务以平台实际结果为准。

后续接入真实任务时，只需要把 `main.js` 里的数字或 HUD 改成读取 `runtime/tasks` / `evidence.json` 的接口。

---

## 5. 文件结构

```text
digital-twin/
├─ index.html              # 页面与 HUD
├─ styles.css              # 深色大屏样式
├─ main.js                 # Three.js 场景、数据流、阶段状态
├─ vendor/
│  ├─ three.module.js      # 本地 Three.js
│  ├─ three.core.js
│  ├─ OrbitControls.js
│  └─ CSS2DRenderer.js
├─ start_digital_twin.bat  # 本地启动
├─ package.json
└─ preview-stage1.png      # 首版截图
```

`node_modules/` 只用于安装依赖，页面实际引用 `vendor/` 下的本地文件，不依赖外网 CDN。

---

## 6. 与三平台的关系

这不是替代三个真实平台，而是它们的**流程解释层**：

```text
Node1 总控：任务 / 队列 / 报告
Node2 算力：Ollama / GPU / 报告生成
Node3 图数据：Neo4j / pandas / 六个查询
```

数字孪生把“原始数据 → 清洗 → 建图 → 规则 → 报告 → 归档”的路径可视化，适合放在 PPT 或大屏上作为开场、转场和答辩解释。

---

## 7. 限制

- 第一版是赛前联调口径，不是实时读取平台状态；
- 数据包是流程动画，不代表真实网络包；
- 场景为程序化建模，不是 Blender 渲染；
- 如果需要接入真实任务，下一步把 HUD 数据改成读取 Node1 的 `runtime/tasks` 和 evidence JSON。
