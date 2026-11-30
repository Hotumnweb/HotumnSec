# 警链智析 · 资金穿透数字孪生

> 三台电脑 · 三个平台 · 一条可复核的证据链  
> 开放式数据厅视角：单向数据流 + 资金图谱 + 流水账本 + 服务器集群 + 证据档案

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

也可手动：

```powershell
cd /d E:\JingLianZhiXi_MultiAgent_FundTrace\digital-twin
python -m http.server 8600 --bind 127.0.0.1
```

资产、Three.js 模块全部本地加载，不依赖外网 CDN。

---

## 2. 场景与数据流

五个环节在 3D 场景里严格从左到右排列：

`	ext
01 源数据 → 02 Node1 总控 → 03 Node3 图谱 → 04 Node2 算力 → 05 报告归档
`

只有一条数据总线，不再交叉乱飞；底部有同序路线条，左侧有阶段列表。

每个物件的含义：

| 场景对象 | 含义 |
|---|---|
| 左侧账本堆叠 + 交易行 | 数据源：42,175 条银行流水进入 Node1 |
| 中央全息桌 + 控制台 | Node1 总控：任务、队列、Supervisor 调度 |
| 左上方发光网络 | Node3 图数据：3,492 个账户、42,175 条转账边、93 个可疑账户 |
| 右侧竖排机柜 + GPU | Node2 算力：服务器机柜、GPU、Ollama 报告生成 |
| 后墙四块档案面板 | 证据报告：资金网络、重点账户、风险判断、侦查建议 |
| 流动光点 / 光轨 | 数据流：源 → Node1 → Node3 → Node2 → 归档 |

对应的五个阶段：

```text
01 原始流水接入
02 解析 / 图谱写入
03 图规则分析
04 AI 研判报告
05 证据归档 / 复核
```

---

## 3. 操作

- 拖动：旋转
- 滚轮：缩放
- 点击发光标签：查看平台职责
- 左侧 01–05 阶段：切换流程
- 播放 / 重置视角 / 全屏

---

## 4. 数据口径

```text
原始流水：42,175
图账户：3,492
转账边：42,175
可疑账户：93
归集 / 环链 / 快进快出：10 / 12 / 37
报告速度：31.35 tok/s
全流程：54.0 秒
```

当前是赛前联调口径的流程数字孪生，不是实时任务镜像。

---

## 5. 资产与许可

- 场景与数据流：Three.js 程序化建模
- 服务器机柜、控制台、GPU、全息桌：Grab3D **CC0** 免费模型
- 许可：CC0 1.0，可商用、免署名
- `vendor/` 内置 Three.js 及后期模块，不请求 CDN

---

## 6. 文件结构

```text
digital-twin/
├─ index.html
├─ styles.css
├─ main.js
├─ start_digital_twin.bat
├─ assets/
│  ├─ server-rack.glb
│  ├─ control-console.glb
│  ├─ graphics-card.glb
│  ├─ holo-map-table.glb
│  └─ LICENSE_grab3d.txt
├─ vendor/
├─ preview-digital-twin.png
└─ README.md
```

---

## 7. 限制

- 目前是流程孪生，不接实时任务；
- 900 个图节点是 3,492 个账户的视觉采样，不是全量图；
- 机柜、GPU、全息桌是 CC0 模型，整体数据流是程序化动画；
- 下一步可接 Node1 `runtime/tasks`、Node3 查询结果和 Node2 报告 evidence，做成真实任务驱动的实时孪生。

