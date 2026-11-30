import * as THREE from "three";
import { OrbitControls } from "./vendor/OrbitControls.js";
import { CSS2DRenderer, CSS2DObject } from "./vendor/CSS2DRenderer.js";

// ---------- palette ----------
const C = {
  bg: 0x030a13,
  cyan: 0x35e0d0,
  blue: 0x58a6ff,
  amber: 0xf3b84b,
  green: 0x5ee6a8,
  red: 0xff6b7a,
  dim: 0x183b56,
  panel: 0x071625,
  metal: 0x0b1e31,
};

const stageEl = document.querySelector("#stage");
const detailTitle = document.querySelector("#detail-title");
const detailText = document.querySelector("#detail-text");
const stageKicker = document.querySelector("#stage-kicker");
const stageTitle = document.querySelector("#stage-title");
const stageDesc = document.querySelector("#stage-desc");
const stageButtons = [...document.querySelectorAll(".stage-item")];
const btnPlay = document.querySelector("#btn-play");
const btnReset = document.querySelector("#btn-reset");

const scene = new THREE.Scene();
scene.background = new THREE.Color(C.bg);
scene.fog = new THREE.FogExp2(C.bg, 0.014);

const camera = new THREE.PerspectiveCamera(38, window.innerWidth / window.innerHeight, 0.1, 120);
camera.position.set(15.5, 11.5, 18.5);

const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.1;
stageEl.appendChild(renderer.domElement);

const labelRenderer = new CSS2DRenderer();
labelRenderer.setSize(window.innerWidth, window.innerHeight);
labelRenderer.domElement.style.position = "absolute";
labelRenderer.domElement.style.inset = "0";
labelRenderer.domElement.style.pointerEvents = "none";
stageEl.appendChild(labelRenderer.domElement);

const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0, 2.2, 0.4);
controls.enableDamping = true;
controls.dampingFactor = 0.06;
controls.minDistance = 8;
controls.maxDistance = 36;
controls.maxPolarAngle = Math.PI * 0.46;
controls.enablePan = false;

// ---------- lights ----------
scene.add(new THREE.HemisphereLight(0x7bc7e8, 0x03070c, 1.2));
const key = new THREE.DirectionalLight(0xbfe8ff, 2.2);
key.position.set(8, 15, 10);
scene.add(key);
const rim = new THREE.DirectionalLight(0x2b7cff, 1.7);
rim.position.set(-12, 8, -8);
scene.add(rim);

const glowLights = [];
function addGlowLight(color, x, y, z) {
  const light = new THREE.PointLight(color, 2.4, 15, 2);
  light.position.set(x, y, z);
  scene.add(light);
  glowLights.push(light);
  return light;
}

// ---------- helpers ----------
const metalMat = (color = C.metal, emissive = 0x06182a, intensity = 0.45) =>
  new THREE.MeshStandardMaterial({
    color,
    metalness: 0.72,
    roughness: 0.36,
    emissive,
    emissiveIntensity: intensity,
  });

const glassMat = (color = C.cyan, opacity = 0.22) =>
  new THREE.MeshPhysicalMaterial({
    color,
    transparent: true,
    opacity,
    metalness: 0.25,
    roughness: 0.18,
    transmission: 0.18,
    thickness: 0.5,
    emissive: color,
    emissiveIntensity: 0.28,
    side: THREE.DoubleSide,
    depthWrite: false,
  });

const lineMat = (color, opacity = 0.8) =>
  new THREE.MeshBasicMaterial({
    color,
    transparent: true,
    opacity,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  });

function label(parent, y, code, name, sub, hot = false) {
  const el = document.createElement("div");
  el.className = "node-label" + (hot ? " hot" : "");
  el.innerHTML = `<div class="node-code">${code}</div><div class="node-name">${name}</div><div class="node-sub">${sub}</div>`;
  const obj = new CSS2DObject(el);
  obj.position.set(0, y, 0);
  parent.add(obj);
  return { el, obj };
}

function makeBase(radius, color) {
  const group = new THREE.Group();
  const disc = new THREE.Mesh(
    new THREE.CylinderGeometry(radius, radius * 1.04, 0.16, 64),
    metalMat(0x071a2a, color, 0.36)
  );
  disc.position.y = 0.08;
  group.add(disc);

  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(radius + 0.18, 0.025, 8, 96),
    lineMat(color, 0.85)
  );
  ring.rotation.x = Math.PI / 2;
  ring.position.y = 0.24;
  group.add(ring);

  const innerRing = new THREE.Mesh(
    new THREE.TorusGeometry(radius * 0.62, 0.014, 8, 96),
    lineMat(color, 0.42)
  );
  innerRing.rotation.x = Math.PI / 2;
  innerRing.position.y = 0.25;
  group.add(innerRing);

  return group;
}

function makeStand() {
  const stand = new THREE.Group();
  for (let i = 0; i < 4; i++) {
    const angle = (Math.PI * 2 * i) / 4;
    const box = new THREE.Mesh(
      new THREE.BoxGeometry(0.08, 1.35, 0.08),
      metalMat(0x0a2032, C.cyan, 0.5)
    );
    box.position.set(Math.cos(angle) * 1.25, 0.76, Math.sin(angle) * 1.25);
    stand.add(box);
  }
  return stand;
}

// ---------- world floor / stars ----------
const floor = new THREE.Mesh(
  new THREE.PlaneGeometry(70, 70),
  new THREE.MeshStandardMaterial({
    color: 0x030912,
    metalness: 0.55,
    roughness: 0.62,
    transparent: true,
    opacity: 0.92,
  })
);
floor.rotation.x = -Math.PI / 2;
floor.position.y = -0.01;
scene.add(floor);

const grid = new THREE.GridHelper(54, 54, 0x1b4a62, 0x0b2332);
grid.position.y = 0.005;
grid.material.transparent = true;
grid.material.opacity = 0.27;
scene.add(grid);

const starGeo = new THREE.BufferGeometry();
const starCount = 900;
const starPos = new Float32Array(starCount * 3);
for (let i = 0; i < starCount; i++) {
  const r = 28 + Math.random() * 46;
  const theta = Math.random() * Math.PI * 2;
  const phi = Math.acos(2 * Math.random() - 1);
  starPos[i * 3] = r * Math.sin(phi) * Math.cos(theta);
  starPos[i * 3 + 1] = r * Math.cos(phi) * 0.72;
  starPos[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta);
}
starGeo.setAttribute("position", new THREE.BufferAttribute(starPos, 3));
const stars = new THREE.Points(
  starGeo,
  new THREE.PointsMaterial({
    color: 0x5db4cf,
    size: 0.065,
    transparent: true,
    opacity: 0.55,
    sizeAttenuation: true,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  })
);
scene.add(stars);

// ---------- stations ----------
const stations = {};

// Source: raw data rack
const source = new THREE.Group();
source.position.set(0, 0, 9.2);
source.add(makeBase(1.65, C.cyan));
const rack = new THREE.Mesh(new THREE.BoxGeometry(2.55, 1.5, 1.3), metalMat(0x071927, C.cyan, 0.28));
rack.position.y = 1.15;
source.add(rack);
const sourceSlabs = [];
for (let i = 0; i < 4; i++) {
  const slab = new THREE.Mesh(
    new THREE.BoxGeometry(2.72, 0.045, 1.38),
    new THREE.MeshBasicMaterial({
      color: i % 2 ? 0x2ccbbb : 0x7fd1ff,
      transparent: true,
      opacity: 0.36,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    })
  );
  slab.position.y = 0.7 + i * 0.27;
  source.add(slab);
  sourceSlabs.push(slab);
}
const sourceLabel = label(source, 3.05, "EDGE / SOURCE", "原始流水入口", "42,175 条 · CSV 批次", true);
stations.source = { group: source, label: sourceLabel, color: C.cyan, info: "原始流水入口。赛前数据通过 Node1 导入目录进入总控，先做字段识别、去重与归一。" };
scene.add(source);
addGlowLight(C.cyan, 0, 1.2, 9.2);

// Node1: control tower
const node1 = new THREE.Group();
node1.position.set(0, 0, 2.7);
node1.add(makeBase(1.95, C.blue));
node1.add(makeStand());
const tower = new THREE.Mesh(
  new THREE.CylinderGeometry(0.72, 1.06, 2.5, 6, 1, true),
  glassMat(C.blue, 0.13)
);
tower.position.y = 1.55;
node1.add(tower);
const node1Core = new THREE.Mesh(
  new THREE.IcosahedronGeometry(0.48, 1),
  new THREE.MeshStandardMaterial({
    color: 0x7fe7ff,
    emissive: C.blue,
    emissiveIntensity: 1.2,
    metalness: 0.4,
    roughness: 0.2,
  })
);
node1Core.position.y = 2.2;
node1.add(node1Core);
const node1Rings = [];
for (let i = 0; i < 3; i++) {
  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(1.15 - i * 0.16, 0.02, 8, 80),
    lineMat(C.blue, 0.7 - i * 0.12)
  );
  ring.rotation.x = Math.PI / 2;
  ring.position.y = 0.85 + i * 0.72;
  node1.add(ring);
  node1Rings.push(ring);
}
const node1Label = label(node1, 4.05, "NODE 1 / CONTROL", "总控平台", "任务 · 队列 · 报告 · 7 页");
stations.node1 = { group: node1, label: node1Label, color: C.blue, info: "Node1 总控。只做任务下发、Supervisor 调度、队列、报告汇总和节点状态；不重复做图数据库界面。" };
scene.add(node1);
addGlowLight(C.blue, 0, 2.8, 2.7);

// Node2: compute reactor
const node2 = new THREE.Group();
node2.position.set(6.15, 0, -1.8);
node2.add(makeBase(1.8, C.amber));
const reactorCore = new THREE.Mesh(
  new THREE.IcosahedronGeometry(0.62, 2),
  new THREE.MeshStandardMaterial({
    color: 0xffd38a,
    emissive: C.amber,
    emissiveIntensity: 1.5,
    metalness: 0.45,
    roughness: 0.18,
  })
);
reactorCore.position.y = 2.25;
node2.add(reactorCore);
const node2Rings = [];
for (let i = 0; i < 3; i++) {
  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(1.2 + i * 0.18, 0.024, 8, 80),
    lineMat(C.amber, 0.7 - i * 0.12)
  );
  ring.position.y = 1.35 + i * 0.52;
  ring.rotation.x = Math.PI / 2 + i * 0.14;
  ring.rotation.z = i * 0.3;
  node2.add(ring);
  node2Rings.push(ring);
}
const orbitNodes = new THREE.Group();
orbitNodes.position.y = 2.25;
node2.add(orbitNodes);
for (let i = 0; i < 6; i++) {
  const orbit = new THREE.Mesh(
    new THREE.SphereGeometry(0.06, 12, 12),
    new THREE.MeshBasicMaterial({ color: C.amber, transparent: true, opacity: 0.9 })
  );
  const a = (i / 6) * Math.PI * 2;
  orbit.position.set(Math.cos(a) * 1.55, Math.sin(a * 2) * 0.2, Math.sin(a) * 1.55);
  orbitNodes.add(orbit);
}
const node2Label = label(node2, 4.25, "NODE 2 / COMPUTE", "算力中心", "GPU · Ollama · 报告生成");
stations.node2 = { group: node2, label: node2Label, color: C.amber, info: "Node2 算力中心。负责 Ollama 模型、GPU 观测、算力配置、报告生成和日志解读；不写图数据库。" };
scene.add(node2);
addGlowLight(C.amber, 6.15, 2.4, -1.8);

// Node3: graph vault
const node3 = new THREE.Group();
node3.position.set(-6.15, 0, -1.8);
node3.add(makeBase(1.8, C.green));
const graphCluster = new THREE.Group();
graphCluster.position.y = 2.1;
node3.add(graphCluster);
const graphNodes = [];
const graphPositions = [];
for (let i = 0; i < 26; i++) {
  const theta = Math.random() * Math.PI * 2;
  const phi = Math.acos(2 * Math.random() - 1);
  const r = 0.6 + Math.random() * 1.25;
  const p = new THREE.Vector3(
    r * Math.sin(phi) * Math.cos(theta),
    r * Math.cos(phi) * 0.72,
    r * Math.sin(phi) * Math.sin(theta)
  );
  graphPositions.push(p);
  const node = new THREE.Mesh(
    new THREE.SphereGeometry(0.055 + Math.random() * 0.035, 12, 12),
    new THREE.MeshBasicMaterial({ color: i % 4 === 0 ? C.cyan : C.green, transparent: true, opacity: 0.9 })
  );
  node.position.copy(p);
  graphCluster.add(node);
  graphNodes.push(node);
}
const graphEdges = [];
for (let i = 0; i < graphPositions.length; i++) {
  const targets = [i + 1, i + 4, i + 7].filter((j) => j < graphPositions.length && Math.random() > 0.35);
  for (const j of targets) {
    const geo = new THREE.BufferGeometry().setFromPoints([graphPositions[i], graphPositions[j]]);
    const line = new THREE.Line(geo, new THREE.LineBasicMaterial({ color: C.green, transparent: true, opacity: 0.2 }));
    graphCluster.add(line);
    graphEdges.push(line);
  }
}
const vaultRing = new THREE.Mesh(
  new THREE.TorusGeometry(1.75, 0.025, 8, 96),
  lineMat(C.green, 0.5)
);
vaultRing.rotation.x = Math.PI / 2;
node3.add(vaultRing);
const node3Label = label(node3, 4.2, "NODE 3 / GRAPH", "图分析平台", "Neo4j · pandas · 6 个预设");
stations.node3 = { group: node3, label: node3Label, color: C.green, info: "Node3 图分析。只读 Neo4j，用 pandas 把关系结果变成明细，六个按钮完成归集、环链、快进快出、账户往来和导出。" };
scene.add(node3);
addGlowLight(C.green, -6.15, 2.2, -1.8);

// Report / evidence archive
const report = new THREE.Group();
report.position.set(0, 0, -8);
report.add(makeBase(1.6, C.amber));
const tablet = new THREE.Mesh(
  new THREE.BoxGeometry(2.35, 1.4, 0.08),
  new THREE.MeshStandardMaterial({
    color: 0xf4d7a0,
    emissive: C.amber,
    emissiveIntensity: 0.42,
    transparent: true,
    opacity: 0.9,
    metalness: 0.3,
    roughness: 0.28,
  })
);
tablet.position.y = 1.8;
tablet.rotation.x = -0.12;
report.add(tablet);
for (let i = 0; i < 4; i++) {
  const bar = new THREE.Mesh(
    new THREE.BoxGeometry(1.45 - i * 0.18, 0.035, 0.02),
    new THREE.MeshBasicMaterial({ color: i === 0 ? 0xffe5b0 : 0x9fd9e8, transparent: true, opacity: 0.75 })
  );
  bar.position.set(-0.18 + i * 0.03, 1.98 - i * 0.22, 0.06);
  report.add(bar);
}
const reportLabel = label(report, 3.25, "REPORT / EVIDENCE", "研判报告与证据归档", "报告 · evidence.json · 可复核");
reportLabel.obj.position.set(-2.0, 3.45, 0);
stations.report = { group: report, label: reportLabel, color: C.amber, info: "报告与证据归档。Node2 输出报告，Node1 汇总报告与 evidence；所有关键数字都能回溯到证据文件。" };
scene.add(report);
addGlowLight(C.amber, 0, 1.8, -8);

// ---------- flow paths ----------
const positions = {
  source: new THREE.Vector3(0, 1.55, 9.2),
  node1: new THREE.Vector3(0, 2.0, 2.7),
  node3: new THREE.Vector3(-6.15, 2.1, -1.8),
  node2: new THREE.Vector3(6.15, 2.1, -1.8),
  report: new THREE.Vector3(0, 1.7, -8),
};

const pathDefs = [
  {
    color: C.cyan,
    points: [
      positions.source.clone(),
      new THREE.Vector3(0, 2.6, 7.1),
      new THREE.Vector3(0.1, 2.8, 5.2),
      positions.node1.clone(),
    ],
  },
  {
    color: C.green,
    points: [
      positions.node1.clone(),
      new THREE.Vector3(-2.8, 3.7, 1.8),
      new THREE.Vector3(-5.2, 3.6, 0.4),
      positions.node3.clone(),
    ],
  },
  {
    color: C.amber,
    points: [
      positions.node3.clone(),
      new THREE.Vector3(-3.2, 4.6, -2.2),
      new THREE.Vector3(2.8, 4.8, -2.2),
      positions.node2.clone(),
    ],
  },
  {
    color: C.amber,
    points: [
      positions.node2.clone(),
      new THREE.Vector3(4.3, 3.8, -4.7),
      new THREE.Vector3(1.6, 3.2, -6.6),
      positions.report.clone(),
    ],
  },
];

const paths = [];
const packets = [];

pathDefs.forEach((def, pathIndex) => {
  const curve = new THREE.CatmullRomCurve3(def.points, false, "catmullrom", 0.45);
  const tube = new THREE.Mesh(
    new THREE.TubeGeometry(curve, 110, 0.028, 5, false),
    new THREE.MeshBasicMaterial({
      color: def.color,
      transparent: true,
      opacity: 0.15,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    })
  );
  scene.add(tube);

  const glowTube = new THREE.Mesh(
    new THREE.TubeGeometry(curve, 110, 0.065, 5, false),
    new THREE.MeshBasicMaterial({
      color: def.color,
      transparent: true,
      opacity: 0.035,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    })
  );
  scene.add(glowTube);

  for (let i = 0; i < 7; i++) {
    const mesh = new THREE.Mesh(
      new THREE.SphereGeometry(0.075, 12, 12),
      new THREE.MeshBasicMaterial({
        color: def.color,
        transparent: true,
        opacity: 0.5,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      })
    );
    mesh.userData.pathIndex = pathIndex;
    mesh.userData.offset = i / 7;
    mesh.userData.speed = 0.035 + Math.random() * 0.012;
    scene.add(mesh);
    packets.push(mesh);
  }

  paths.push({ curve, tube, glowTube, color: def.color, pathIndex });
});

// ---------- labels for flow ----------
function flowLabel(text, position) {
  const el = document.createElement("div");
  el.className = "node-label flow";
  el.innerHTML = `<div class="node-sub">${text}</div>`;
  const obj = new CSS2DObject(el);
  obj.position.copy(position);
  scene.add(obj);
}
flowLabel("42,175 条 → 解析归一", new THREE.Vector3(-0.2, 3.5, 6.0));
flowLabel("写入 Neo4j · 3,492 账户", new THREE.Vector3(-3.3, 4.5, 1.9));
flowLabel("evidence → 报告", new THREE.Vector3(3.5, 4.9, -2.7));
flowLabel("报告 / 证据归档", new THREE.Vector3(1.6, 3.5, -6.4));

// ---------- node picking ----------
const hitTargets = [];
Object.entries(stations).forEach(([key, station]) => {
  const hit = new THREE.Mesh(
    new THREE.SphereGeometry(2.2, 16, 16),
    new THREE.MeshBasicMaterial({ transparent: true, opacity: 0, depthWrite: false })
  );
  hit.position.copy(station.group.position);
  hit.position.y = 1.8;
  hit.userData.stationKey = key;
  scene.add(hit);
  hitTargets.push(hit);
});

const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
let pointerDown = null;

function setDetail(key) {
  const station = stations[key];
  if (!station) return;
  detailTitle.textContent = station.label.el.querySelector(".node-name")?.textContent || key;
  detailText.textContent = station.info;
}

renderer.domElement.addEventListener("pointerdown", (event) => {
  pointerDown = { x: event.clientX, y: event.clientY };
});

renderer.domElement.addEventListener("pointerup", (event) => {
  if (!pointerDown) return;
  const dx = event.clientX - pointerDown.x;
  const dy = event.clientY - pointerDown.y;
  pointerDown = null;
  if (Math.hypot(dx, dy) > 6) return;

  pointer.x = (event.clientX / window.innerWidth) * 2 - 1;
  pointer.y = -(event.clientY / window.innerHeight) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  const hit = raycaster.intersectObjects(hitTargets, false)[0];
  if (hit) {
    const key = hit.object.userData.stationKey;
    setDetail(key);
    stageKicker.textContent = "NODE INSPECT / DETAIL";
    stageTitle.textContent = stations[key].label.el.querySelector(".node-name")?.textContent || key;
    stageDesc.textContent = stations[key].info;
  }
});

btnReset.addEventListener("click", () => {
  camera.position.set(15.5, 11.5, 18.5);
  controls.target.set(0, 2.2, 0.4);
  controls.update();
});

// ---------- stages ----------
const stages = [
  {
    code: "STAGE 01 / SOURCE",
    title: "原始流水接入",
    desc: "42,175 条银行流水进入总控，先做字段识别、去重与归一。",
    target: "source",
    path: null,
  },
  {
    code: "STAGE 02 / PARSE",
    title: "解析与字段归一",
    desc: "统一成五个字段：交易时间、金额、付款账号、收款账号、摘要；Node1 开始调度。",
    target: "node1",
    path: 0,
  },
  {
    code: "STAGE 03 / GRAPH",
    title: "图谱写入 Node3",
    desc: "Node1 通过远程连接把 3,492 个账户、42,175 条转账边写入 Node3 的 Neo4j。",
    target: "node3",
    path: 1,
  },
  {
    code: "STAGE 04 / RULES",
    title: "三条图规则分析",
    desc: "多层归集 10、环形链 12 条 / 51 个账户、快进快出 37 个；强证据 61、辅助 32。",
    target: "node3",
    path: 2,
  },
  {
    code: "STAGE 05 / REPORT",
    title: "AI 研判报告",
    desc: "Node3 证据进入 Node2，本地模型生成报告，约 33 秒、31 tok/s；不读标签，关键数字可回溯 evidence。",
    target: "node2",
    path: 2,
  },
  {
    code: "STAGE 06 / ARCHIVE",
    title: "证据归档",
    desc: "报告、evidence JSON 和关键账户明细回到 Node1，形成可复核闭环。",
    target: "report",
    path: 3,
  },
];

let stageIndex = 0;
let playing = true;
let stageStart = performance.now();
const STAGE_MS = 5600;
let activePath = -1;
let hoverPulse = 0;

function setStage(index, pause = false) {
  stageIndex = ((index % stages.length) + stages.length) % stages.length;
  const stage = stages[stageIndex];
  stageKicker.textContent = stage.code;
  stageTitle.textContent = stage.title;
  stageDesc.textContent = stage.desc;
  activePath = stage.path;
  stageStart = performance.now();
  if (pause) {
    playing = false;
    btnPlay.textContent = "播放";
  }
  stageButtons.forEach((button, i) => {
    button.classList.toggle("active", i === stageIndex);
    button.classList.toggle("hot", i === stageIndex);
  });
  Object.entries(stations).forEach(([key, station]) => {
    station.label.el.classList.toggle("hot", key === stage.target);
  });
  if (stage.target) setDetail(stage.target);
}

stageButtons.forEach((button) => {
  button.addEventListener("click", () => {
    setStage(Number(button.dataset.stage), true);
  });
});

btnPlay.addEventListener("click", () => {
  playing = !playing;
  btnPlay.textContent = playing ? "暂停" : "播放";
  stageStart = performance.now();
});

// ---------- animation ----------
const clock = new THREE.Clock();
let elapsed = 0;

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);
  elapsed += dt;

  if (playing && performance.now() - stageStart > STAGE_MS) {
    setStage(stageIndex + 1);
  }

  // packet positions
  for (const packet of packets) {
    const path = paths[packet.userData.pathIndex];
    const t = (packet.userData.offset + elapsed * packet.userData.speed) % 1;
    const p = path.curve.getPointAt(t);
    packet.position.copy(p);
    const isActive = packet.userData.pathIndex === activePath;
    packet.material.opacity = isActive ? 0.95 : 0.14;
    packet.scale.setScalar(isActive ? 1 : 0.62);
    if (isActive) {
      packet.material.color.setHex(path.color);
      packet.material.blending = THREE.AdditiveBlending;
    }
  }

  // path glow
  paths.forEach((path) => {
    path.tube.material.opacity = path.pathIndex === activePath ? 0.55 : 0.12;
    path.glowTube.material.opacity = path.pathIndex === activePath ? 0.12 : 0.025;
  });

  // stations idle animation
  node1Rings.forEach((ring, i) => {
    ring.rotation.z += dt * (0.2 + i * 0.08);
  });
  node1Core.rotation.y += dt * 0.55;
  node1Core.scale.setScalar(1 + Math.sin(elapsed * 2.2) * 0.04);

  node2Rings.forEach((ring, i) => {
    ring.rotation.z += dt * (0.22 + i * 0.13);
  });
  reactorCore.rotation.x += dt * 0.35;
  reactorCore.rotation.y += dt * 0.6;
  orbitNodes.rotation.y += dt * 0.65;
  orbitNodes.rotation.z += dt * 0.12;

  graphCluster.rotation.y += dt * 0.16;
  graphCluster.rotation.x = Math.sin(elapsed * 0.35) * 0.08;
  graphNodes.forEach((node, i) => {
    node.scale.setScalar(1 + Math.sin(elapsed * 2 + i * 0.7) * 0.22);
  });
  graphEdges.forEach((edge, i) => {
    edge.material.opacity = 0.1 + 0.12 * (0.5 + 0.5 * Math.sin(elapsed * 1.4 + i));
  });
  vaultRing.rotation.z += dt * 0.1;

  sourceSlabs.forEach((slab, i) => {
    slab.position.y = 0.7 + i * 0.27 + Math.sin(elapsed * 1.7 + i) * 0.035;
    slab.material.opacity = 0.24 + 0.14 * (0.5 + 0.5 * Math.sin(elapsed * 2 + i));
  });

  report.position.y = Math.sin(elapsed * 1.1) * 0.04;
  tablet.rotation.y = Math.sin(elapsed * 0.45) * 0.04;

  // station emphasis
  Object.entries(stations).forEach(([key, station]) => {
    const active = stages[stageIndex].target === key;
    const targetScale = active ? 1.035 : 1;
    station.group.scale.lerp(new THREE.Vector3(targetScale, targetScale, targetScale), 0.08);
    station.group.children.forEach((child) => {
      if (child.material && child.material.emissiveIntensity !== undefined) {
        // keep original tone; do not over-brighten
      }
    });
  });

  // stars slow drift
  stars.rotation.y += dt * 0.003;
  stars.rotation.x += dt * 0.001;

  controls.update();
  renderer.render(scene, camera);
  labelRenderer.render(scene, camera);
}

window.addEventListener("resize", () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
  labelRenderer.setSize(window.innerWidth, window.innerHeight);
});

// initial state
const requestedStage = Number(new URLSearchParams(window.location.search).get("stage"));
if (Number.isInteger(requestedStage) && requestedStage >= 1 && requestedStage <= stages.length) {
  setStage(requestedStage - 1, true);
} else {
  setStage(0);
}
animate();
