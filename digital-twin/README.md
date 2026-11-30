# 警链智析 · 资金穿透数字孪生

> 三台电脑 · 三个平台 · 一条可复核的证据链  
> 三节点沙盘 + 城市级算力园区 + 数据流线 + 自动巡演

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

页面是本地 Three.js 场景；资产已经放在 `assets/`，不依赖外网 CDN。

---

## 2. 页面内容

### 中心：三平台沙盘

- Node1 总控
- Node2 算力
- Node3 图数据
- 中央元智能体核心与资金图谱

### 外围：城市级算力园区

- 商业楼宇与工业数据机房
- 环形道路、车辆流线
- 太阳能板、集装箱、储罐、水塔
- 源数据入口与报告/证据归档门户

### 数据流

```text
源数据入口 → Node1 解析 → Node3 图谱 → 图规则
→ Node2 报告 → Node1 证据归档
```

---

## 3. 操作

- 拖动：旋转视角
- 滚轮：缩放
- 点击发光标签：查看平台职责
- 左侧 01–05 阶段：点击切换
- 播放：自动巡演
- 重置视角：回到默认构图
- 全屏：投屏

---

## 4. 数据口径

页面当前使用赛前联调口径：

```text
原始流水：42,175
图账户：3,492
可疑账户：93
归集 / 环链 / 快进快出：10 / 12 / 37
报告速度：31.35 tok/s
全流程：54.0 秒
```

这是流程数字孪生，不是实时任务镜像；后续可以接 `runtime/tasks`、Node2 报告耗时和 Node3 图谱规模，变成任务驱动的实时孪生。

---

## 5. 资产与许可

- 主沙盘：项目原有 `main.glb`
- 城市楼宇/工业建筑：Kenney **City Kit (Commercial / Industrial)**
- 许可：Creative Commons CC0，可商用；原始许可文件保留在 `assets/LICENSE_*.txt`
- Three.js 及后期模块：本地 `vendor/`，不依赖外网

---

## 6. 文件结构

```text
digital-twin/
├─ index.html
├─ styles.css
├─ main.js
├─ start_digital_twin.bat
├─ assets/
│  ├─ main.glb
│  ├─ city_commercial/
│  ├─ city_industrial/
│  └─ LICENSE_*.txt
├─ vendor/
│  ├─ three.module.js
│  ├─ three.core.js
│  └─ jsm/
├─ preview-digital-twin.png
└─ README.md
```

---

## 7. 限制

- 第一版为赛前流程口径，不是实时数据；
- 城市建筑为程序化摆放的 CC0 低模资产，风格是科技园区而非实景城市；
- 摄像机自动旋转可以在赛场上关闭/暂停；
- 需要在有 WebGL 的 Chrome/Edge 中运行。
