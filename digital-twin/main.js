import * as THREE from "three";
import { OrbitControls } from "./vendor/jsm/controls/OrbitControls.js";
import { GLTFLoader } from "./vendor/jsm/loaders/GLTFLoader.js";
import { EffectComposer } from "./vendor/jsm/postprocessing/EffectComposer.js";
import { RenderPass } from "./vendor/jsm/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "./vendor/jsm/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "./vendor/jsm/postprocessing/OutputPass.js";

const C = {
  bg: 0x02070d,
  cyan: 0x3de6d1,
  blue: 0x4b9dff,
  amber: 0xf4b84e,
  green: 0x67e5a8,
  red: 0xff6b7a,
};

const DATA = { rows: 42175, accounts: 3492, suspects: 93, gather: 10, rings: 12, fast: 37, strong: 61, weak: 32 };

const stageRoot = document.querySelector("#stage");
const labelRoot = document.querySelector("#labels");
const loading = document.querySelector("#loading");
const loadingFill = document.querySelector("#loading-fill");
const loadingText = document.querySelector("#loading-text");
const ui = {
  stageButtons: [...document.querySelectorAll(".stage-item")],
  stageCode: document.querySelector("#stage-code"),
  stageTitle: document.querySelector("#stage-title"),
  stageDesc: document.querySelector("#stage-desc"),
  stageProgress: document.querySelector("#stage-progress"),
  progressFill: document.querySelector("#progress-fill"),
  detailK: document.querySelector("#detail-k"),
  detailTitle: document.querySelector("#detail-title"),
  detailText: document.querySelector("#detail-text"),
  play: document.querySelector("#btn-play"),
  reset: document.querySelector("#btn-reset"),
  full: document.querySelector("#btn-full"),
};

const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
renderer.setPixelRatio(Math.min(devicePixelRatio, 1.7));
renderer.setSize(innerWidth, innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 0.92;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
stageRoot.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.fog = new THREE.FogExp2(C.bg, 0.006);

const camera = new THREE.PerspectiveCamera(36, innerWidth / innerHeight, 0.1, 180);
camera.position.set(31, 23, 39);

const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0, 3.2, 0);
controls.enableDamping = true;
controls.dampingFactor = 0.055;
controls.minDistance = 18;
controls.maxDistance = 75;
controls.maxPolarAngle = Math.PI * 0.46;
controls.enablePan = false;
controls.autoRotate = true;
controls.autoRotateSpeed = 0.12;
const __spin = parseFloat(new URLSearchParams(location.search).get("spin") || "");
if (!Number.isNaN(__spin)) controls.autoRotateSpeed = __spin;

const composer = new EffectComposer(renderer);
composer.setSize(innerWidth, innerHeight);
composer.addPass(new RenderPass(scene, camera));
const bloom = new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.3, 0.45, 1.0);
composer.addPass(bloom);
composer.addPass(new OutputPass());

// lights
scene.add(new THREE.HemisphereLight(0x83d5eb, 0x01050a, 0.9));
const key = new THREE.DirectionalLight(0xd9f3ff, 1.8);
key.position.set(24, 36, 20);
key.castShadow = true;
key.shadow.mapSize.set(2048, 2048);
key.shadow.camera.left = -45;
key.shadow.camera.right = 45;
key.shadow.camera.top = 45;
key.shadow.camera.bottom = -45;
key.shadow.camera.near = 1;
key.shadow.camera.far = 100;
key.shadow.bias = -0.0001;
scene.add(key);
const rim = new THREE.DirectionalLight(0x2f86ff, 1.15);
rim.position.set(-25, 18, -20);
scene.add(rim);
const warm = new THREE.PointLight(0xffb45a, 1.8, 40, 2);
warm.position.set(20, 8, 10);
scene.add(warm);

// backgrounds
const bg = new THREE.Mesh(
  new THREE.SphereGeometry(100, 32, 20),
  new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    vertexShader: `varying vec3 vPos; void main(){vPos=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}`,
    fragmentShader: `varying vec3 vPos; void main(){float h=normalize(vPos).y*.5+.5;vec3 a=vec3(.002,.012,.022);vec3 b=vec3(.01,.06,.085);gl_FragColor=vec4(mix(a,b,smoothstep(.2,.95,h)),1.0);}`,
  })
);
scene.add(bg);

const starsGeo = new THREE.BufferGeometry();
const starCount = 1600;
const starPos = new Float32Array(starCount * 3);
for (let i = 0; i < starCount; i++) {
  const r = 38 + Math.random() * 55;
  const th = Math.random() * Math.PI * 2;
  const ph = Math.acos(2 * Math.random() - 1);
  starPos[i * 3] = r * Math.sin(ph) * Math.cos(th);
  starPos[i * 3 + 1] = r * Math.cos(ph) * 0.55;
  starPos[i * 3 + 2] = r * Math.sin(ph) * Math.sin(th);
}
starsGeo.setAttribute("position", new THREE.BufferAttribute(starPos, 3));
const stars = new THREE.Points(
  starsGeo,
  new THREE.PointsMaterial({ color: 0x5eafc9, size: 0.055, transparent: true, opacity: 0.6, blending: THREE.AdditiveBlending, depthWrite: false })
);
scene.add(stars);

// floor / rings
const floor = new THREE.Mesh(
  new THREE.CircleGeometry(50, 128),
  new THREE.MeshStandardMaterial({ color: 0x01070d, metalness: 0.55, roughness: 0.5 })
);
floor.rotation.x = -Math.PI / 2;
floor.position.y = -0.06;
floor.receiveShadow = true;
scene.add(floor);

function addRing(radius, color, opacity, width = 0.035, y = 0.01) {
  const mesh = new THREE.Mesh(
    new THREE.RingGeometry(radius - width, radius + width, 180),
    new THREE.MeshBasicMaterial({ color, transparent: true, opacity, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, depthWrite: false })
  );
  mesh.rotation.x = -Math.PI / 2;
  mesh.position.y = y;
  scene.add(mesh);
  return mesh;
}
addRing(9.2, C.blue, 0.22);
addRing(15.2, C.cyan, 0.13);
addRing(23.8, 0x28657c, 0.16);
addRing(34.5, 0x1a4558, 0.12);
addRing(43.5, 0x17384a, 0.09);

// road rings
const roadMat = new THREE.MeshStandardMaterial({ color: 0x02090f, metalness: 0.35, roughness: 0.66 });
const innerRoad = new THREE.Mesh(new THREE.RingGeometry(16.4, 18.9, 180), roadMat);
innerRoad.rotation.x = -Math.PI / 2;
innerRoad.position.y = 0.015;
scene.add(innerRoad);
const outerRoad = new THREE.Mesh(new THREE.RingGeometry(30.1, 32.1, 180), roadMat);
outerRoad.rotation.x = -Math.PI / 2;
outerRoad.position.y = 0.015;
scene.add(outerRoad);
addRing(17.55, C.cyan, 0.24, 0.022, 0.03);
addRing(31.05, C.amber, 0.15, 0.018, 0.03);

// radial roads
const spokeMat = new THREE.MeshStandardMaterial({ color: 0x030d14, metalness: 0.25, roughness: 0.8 });
const spokeLineMat = new THREE.MeshBasicMaterial({ color: 0x217b8e, transparent: true, opacity: 0.14, blending: THREE.AdditiveBlending, depthWrite: false });
for (let i = 0; i < 12; i++) {
  const a = (i / 12) * Math.PI * 2;
  const spoke = new THREE.Mesh(new THREE.PlaneGeometry(1.35, 33), spokeMat);
  spoke.rotation.x = -Math.PI / 2;
  spoke.rotation.z = -a;
  spoke.position.set(Math.cos(a) * 23, 0.018, Math.sin(a) * 23);
  scene.add(spoke);
  const line = new THREE.Mesh(new THREE.PlaneGeometry(0.025, 33), spokeLineMat);
  line.rotation.x = -Math.PI / 2;
  line.rotation.z = -a;
  line.position.set(Math.cos(a) * 23, 0.03, Math.sin(a) * 23);
  scene.add(line);
}

// city cars
const cars = [];
const carGeo = new THREE.BoxGeometry(0.22, 0.1, 0.45);
const carColors = [C.cyan, C.amber, 0x9fc9dc];
for (let i = 0; i < 42; i++) {
  const mat = new THREE.MeshBasicMaterial({ color: carColors[i % carColors.length], transparent: true, opacity: 0.9 });
  const car = new THREE.Mesh(carGeo, mat);
  const ring = i % 2 === 0 ? 17.55 : 31.05;
  car.userData = { radius: ring, angle: Math.random() * Math.PI * 2, speed: (i % 2 ? 0.1 : -0.08) * (0.7 + Math.random() * 0.7) };
  car.rotation.y = 0;
  scene.add(car);
  cars.push(car);
}

// loading helpers
const loader = new GLTFLoader();
const cache = new Map();
let loadedCount = 0;
let totalCount = 1;

function bump(text) {
  loadingText.textContent = text;
  loadingFill.style.width = `${Math.min(96, (loadedCount / totalCount) * 100)}%`;
}

async function load(path) {
  if (cache.has(path)) return cache.get(path);
  const gltf = await loader.loadAsync(path);
  cache.set(path, gltf);
  loadedCount += 1;
  bump(`加载资产 ${loadedCount}/${totalCount}`);
  return gltf;
}

function recolorCity(root) {
  root.traverse((obj) => {
    if (!obj.isMesh) return;
    obj.castShadow = true;
    obj.receiveShadow = true;
    if (obj.material) {
      const materials = Array.isArray(obj.material) ? obj.material : [obj.material];
      const cloned = materials.map((src) => {
        const mat = src.clone();
        if (mat.map) {
          mat.emissiveMap = mat.map;
          mat.emissive = new THREE.Color(0x1c5c6d);
          mat.emissiveIntensity = 0.26;
          mat.color.multiplyScalar(0.62);
        } else {
          mat.color.multiplyScalar(0.58);
          mat.emissive = new THREE.Color(0x0b3040);
          mat.emissiveIntensity = 0.18;
        }
        mat.metalness = 0.32;
        mat.roughness = 0.55;
        return mat;
      });
      obj.material = Array.isArray(obj.material) ? cloned : cloned[0];
    }
  });
  return root;
}

function placeAsset(gltf, { x, z, height, rotY = 0, tint = true }) {
  const wrapper = new THREE.Group();
  wrapper.position.set(x, 0, z);
  wrapper.rotation.y = rotY;
  const obj = gltf.scene.clone(true);
  obj.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(obj);
  const size = box.getSize(new THREE.Vector3());
  const scale = height / Math.max(size.y, 0.1);
  obj.scale.setScalar(scale);
  obj.updateMatrixWorld(true);
  const box2 = new THREE.Box3().setFromObject(obj);
  const center = box2.getCenter(new THREE.Vector3());
  obj.position.x -= center.x;
  obj.position.z -= center.z;
  obj.position.y -= box2.min.y;
  if (tint) recolorCity(obj);
  wrapper.add(obj);
  scene.add(wrapper);
  return wrapper;
}

// main hub
const hub = new THREE.Group();
scene.add(hub);
const hubGltf = await load("assets/main.glb");
const hubScene = hubGltf.scene;
hubScene.scale.setScalar(1.05);
hubScene.traverse((obj) => {
  if (obj.isMesh) {
    obj.castShadow = true;
    obj.receiveShadow = true;
  }
});
hub.add(hubScene);
hub.updateMatrixWorld(true);

// campus assets
totalCount = 1 + 12 + 5 + 3 + 1;
const commercialNames = [
  "building-skyscraper-a",
  "building-skyscraper-b",
  "building-skyscraper-c",
  "building-skyscraper-d",
  "building-skyscraper-e",
];
const industrialNames = [
  "building-a",
  "building-b",
  "building-c",
  "building-d",
  "building-e",
  "building-f",
  "building-g",
  "building-h",
  "building-i",
  "building-j",
];
const lowNames = ["low-detail-building-a", "low-detail-building-b", "low-detail-building-c", "low-detail-building-d"];
const assetTasks = [
  ...commercialNames.map((name) => load(`assets/city_commercial/${name}.glb`)),
  ...industrialNames.map((name) => load(`assets/city_industrial/${name}.glb`)),
  ...lowNames.map((name) => load(`assets/city_commercial/${name}.glb`)),
  load("assets/city_industrial/solar-panel-landscape-group.glb"),
  load("assets/city_industrial/shipping-container-a.glb"),
  load("assets/city_industrial/detail-tank-large.glb"),
  load("assets/city_industrial/water-tower.glb"),
];
const [commercialGltfs, industrialGltfs, lowGltfs, solarGltf, containerGltf, tankGltf, waterGltf] = await Promise.all([
  Promise.all(assetTasks.slice(0, 5)),
  Promise.all(assetTasks.slice(5, 15)),
  Promise.all(assetTasks.slice(15, 19)),
  assetTasks[19],
  assetTasks[20],
  assetTasks[21],
  assetTasks[22],
]);

// outer commercial skyline
commercialGltfs.forEach((g, i) => {
  const a = (i / commercialNames.length) * Math.PI * 2 + 0.18;
  const r = 27 + (i % 2) * 2.8;
  placeAsset(g, {
    x: Math.cos(a) * r,
    z: Math.sin(a) * r,
    height: 4.3 + (i % 3) * 1.25,
    rotY: -a + Math.PI / 2,
  });
});

// industrial data halls ring
industrialGltfs.forEach((g, i) => {
  const a = (i / industrialNames.length) * Math.PI * 2 + 0.1;
  const r = 20.2 + (i % 3) * 1.2;
  placeAsset(g, {
    x: Math.cos(a) * r,
    z: Math.sin(a) * r,
    height: 2.1 + (i % 3) * 0.55,
    rotY: -a,
  });
});

// far skyline
lowGltfs.forEach((g, i) => {
  const a = (i / lowNames.length) * Math.PI * 2 + 0.5;
  const r = 36.5 + (i % 2) * 2;
  placeAsset(g, {
    x: Math.cos(a) * r,
    z: Math.sin(a) * r,
    height: 2.4 + (i % 3) * 0.8,
    rotY: -a,
  });
});

// solar farm
for (let i = 0; i < 4; i++) {
  placeAsset(solarGltf, {
    x: -25 + (i % 2) * 4.3,
    z: 5.5 + Math.floor(i / 2) * 4.1,
    height: 1.1,
    rotY: 0.4,
  });
}

// containers cluster
for (let i = 0; i < 4; i++) {
  placeAsset(containerGltf, {
    x: 18 + (i % 2) * 2.8,
    z: -8 + Math.floor(i / 2) * 2.2,
    height: 0.85,
    rotY: i % 2 ? 0.35 : -0.2,
  });
}
placeAsset(tankGltf, { x: -20, z: -8, height: 2.2, rotY: 0.3 });
placeAsset(waterGltf, { x: 25, z: 8, height: 3.0, rotY: 0.1 });

// source / report portals
function portal(x, z, color, label) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  const base = new THREE.Mesh(new THREE.CylinderGeometry(2.6, 2.9, 0.18, 6), new THREE.MeshStandardMaterial({ color: 0x04121d, metalness: 0.7, roughness: 0.3 }));
  base.position.y = 0.09;
  base.receiveShadow = true;
  g.add(base);
  const ring = new THREE.Mesh(new THREE.TorusGeometry(2.05, 0.055, 8, 72), new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false }));
  ring.rotation.x = Math.PI / 2;
  ring.position.y = 0.18;
  g.add(ring);
  const arch = new THREE.Mesh(new THREE.TorusGeometry(2.0, 0.055, 8, 72), new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false }));
  arch.rotation.y = Math.PI / 2;
  arch.position.y = 2.25;
  g.add(arch);
  const beam = new THREE.Mesh(
    new THREE.CylinderGeometry(0.7, 1.2, 3.8, 16, 1, true),
    new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.035, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  beam.position.y = 1.9;
  g.add(beam);
  const light = new THREE.PointLight(color, 1.3, 16, 2);
  light.position.y = 2.3;
  g.add(light);
  scene.add(g);
  return { group: g, anchor: new THREE.Vector3(x, 4.5, z), color, label };
}
const source = portal(-11, 8, C.cyan, "源数据入口");
const report = portal(11, -8, C.amber, "报告 / 证据归档");

// data paths
const pSource = new THREE.Vector3(-11, 4.8, 8);
const pHub = new THREE.Vector3(0, 6.2, 0);
const pReport = new THREE.Vector3(11, 4.8, -8);
const flowSpecs = [
  {
    color: C.cyan,
    points: [pSource, new THREE.Vector3(-7.5, 7.8, 5.3), new THREE.Vector3(-4, 8.0, 2.8), pReport.clone().set(0, 6.3, 0)],
  },
  {
    color: C.amber,
    points: [pHub, new THREE.Vector3(4, 7.8, -2.8), new THREE.Vector3(7.5, 8.0, -5.3), pReport],
  },
];
const flows = [];
const packets = [];
flowSpecs.forEach((spec, idx) => {
  const curve = new THREE.CatmullRomCurve3(spec.points, false, "catmullrom", 0.48);
  const tube = new THREE.Mesh(
    new THREE.TubeGeometry(curve, 120, 0.025, 6, false),
    new THREE.MeshBasicMaterial({ color: spec.color, transparent: true, opacity: 0.18, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  scene.add(tube);
  for (let i = 0; i < 12; i++) {
    const p = new THREE.Mesh(
      new THREE.SphereGeometry(0.075, 8, 8),
      new THREE.MeshBasicMaterial({ color: spec.color, transparent: true, opacity: 0.18, blending: THREE.AdditiveBlending, depthWrite: false })
    );
    p.userData = { path: idx, offset: i / 12, speed: 0.025 + Math.random() * 0.015 };
    scene.add(p);
    packets.push(p);
  }
  flows.push({ curve, tube, index: idx });
});

// labels
const labelDefs = [
  { id: "source", kind: "src", title: "源数据入口", sub: "42,175 条 · CSV", pos: source.anchor.clone(),
    info: "本次任务流水从导入目录进入 Node1，生成任务并下发解析。" },
  { id: "n1", kind: "n1", title: "NODE 1 / 总控", sub: "TASK · QUEUE · REPORT", pos: new THREE.Vector3(-5.2, 5.85, 2.2),
    info: "Node1 总控平台：任务下发、Supervisor 调度、队列、报告汇总和节点状态。" },
  { id: "n2", kind: "n2", title: "NODE 2 / 算力", sub: "GPU · OLLAMA · REPORT", pos: new THREE.Vector3(5.2, 5.85, -0.9),
    info: "Node2 算力中心：GPU / Ollama、算力配置、报告生成和日志解读。" },
  { id: "n3", kind: "n3", title: "NODE 3 / 图数据", sub: "NEO4J · PANDAS · RULES", pos: new THREE.Vector3(0, 5.8, -5.3),
    info: "Node3 图分析：Neo4j 只读、pandas 明细、六个预设查询和证据导出。" },
  { id: "report", kind: "rep", title: "报告 / 证据", sub: "REPORT · EVIDENCE", pos: report.anchor.clone(),
    info: "报告与 evidence 归档到 Node1，关键数字可回到证据 JSON 复核。" },
];
const labels = labelDefs.map((def) => {
  const el = document.createElement("div");
  el.className = `twin-label ${def.kind}`;
  el.innerHTML = `<b>${def.title}</b><span>${def.sub}</span>`;
  labelRoot.appendChild(el);
  el.addEventListener("click", (event) => {
    event.stopPropagation();
    setDetail(def);
    setStageActive(def.id);
    controls.autoRotate = false;
  });
  return { ...def, el };
});

function setDetail(def) {
  ui.detailK.textContent = "CURRENT FOCUS / 当前聚焦";
  ui.detailTitle.textContent = def.title;
  ui.detailText.textContent = def.info;
}

function setStageActive(target) {
  labels.forEach((l) => l.el.classList.toggle("active", l.id === target));
}

// stages
const stages = [
  { code: "STAGE 01 / INGEST", title: "原始流水接入", desc: "42,175 条流水从外部导入，Node1 生成任务并开始解析。", target: "source", path: 0, focus: source },
  { code: "STAGE 02 / PARSE+GRAPH", title: "解析 / 图谱写入", desc: "Node1 统一字段后写入 Node3：3,492 个账户、42,175 条转账边。", target: "n1", path: 0, focus: null },
  { code: "STAGE 03 / GRAPH RULES", title: "图规则分析", desc: "Node3 只读查询：归集 10、环链 12 条 / 51 个账户、快进快出 37。", target: "n3", path: 0, focus: null },
  { code: "STAGE 04 / REPORT", title: "AI 研判报告", desc: "evidence 进入 Node2，本地 Qwen 生成报告；约 33 秒、31 tok/s，不读标签。", target: "n2", path: 1, focus: null },
  { code: "STAGE 05 / ARCHIVE", title: "证据归档 / 复核", desc: "报告与 evidence 回到 Node1，形成可追溯、可复核的证据链。", target: "report", path: 1, focus: report },
];

let stageIndex = 0;
let playing = true;
let stageStart = performance.now();
let activePath = 0;
const STAGE_MS = 6200;

function setStage(index, pause = false) {
  stageIndex = ((index % stages.length) + stages.length) % stages.length;
  const stage = stages[stageIndex];
  ui.stageCode.textContent = stage.code;
  ui.stageTitle.textContent = stage.title;
  ui.stageDesc.textContent = stage.desc;
  activePath = stage.path;
  stageStart = performance.now();
  if (pause) {
    playing = false;
    ui.play.textContent = "播放";
    controls.autoRotate = false;
  }
  ui.stageButtons.forEach((b, i) => b.classList.toggle("active", i === stageIndex));
  setStageActive(stage.target);
  const def = labels.find((l) => l.id === stage.target);
  if (def) setDetail(def);
  ui.stageProgress.textContent = `${String(stageIndex + 1).padStart(2, "0")} / 05`;
}

ui.stageButtons.forEach((button) => {
  button.addEventListener("click", () => setStage(Number(button.dataset.stage), true));
});

ui.play.addEventListener("click", () => {
  playing = !playing;
  ui.play.textContent = playing ? "暂停" : "播放";
  if (playing) controls.autoRotate = true;
  stageStart = performance.now();
});

ui.reset.addEventListener("click", () => {
  camera.position.set(31, 23, 39);
  controls.target.set(0, 3.2, 0);
  controls.update();
});

ui.full.addEventListener("click", () => {
  if (!document.fullscreenElement) document.documentElement.requestFullscreen?.();
  else document.exitFullscreen?.();
});

// label projection
const temp = new THREE.Vector3();
function updateLabels() {
  for (const l of labels) {
    temp.copy(l.pos).project(camera);
    const visible = temp.z > -1 && temp.z < 1 && temp.x > -1.1 && temp.x < 1.1;
    l.el.style.visibility = visible ? "visible" : "hidden";
    l.el.style.left = `${(temp.x * 0.5 + 0.5) * innerWidth}px`;
    l.el.style.top = `${(-temp.y * 0.5 + 0.5) * innerHeight}px`;
  }
}

// animation
const clock = new THREE.Clock();
let t = 0;
const tempV = new THREE.Vector3();

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);
  t += dt;

  if (playing && performance.now() - stageStart > STAGE_MS) setStage(stageIndex + 1);
  const stage = stages[stageIndex];
  const progress = Math.min((performance.now() - stageStart) / STAGE_MS, 1);
  ui.progressFill.style.width = `${progress * 100}%`;

  // data packets
  for (const p of packets) {
    const path = flows[p.userData.path];
    const u = (p.userData.offset + t * p.userData.speed) % 1;
    p.position.copy(path.curve.getPointAt(u));
    const active = p.userData.path === stage.path;
    p.material.opacity = active ? 0.95 : 0.12;
    p.scale.setScalar(active ? 1 : 0.55);
  }
  flows.forEach((f) => {
    f.tube.material.opacity = f.index === stage.path ? 0.35 : 0.1;
  });

  // hub motion
  const core = hub.getObjectByName("MetaAgentCore");
  const graph = hub.getObjectByName("FundGraph");
  const streams = hub.getObjectByName("DataStreams");
  if (core) {
    core.rotation.y += dt * 0.2;
    core.children.forEach((c, i) => {
      if (c.isMesh && (c.name.includes("Ring") || c.name.includes("coreShell"))) c.rotation.z += dt * (0.06 + i * 0.02);
    });
  }
  if (graph) graph.rotation.y += dt * 0.03;
  if (streams) {
    streams.children.forEach((c, i) => {
      if (c.isMesh) c.material.opacity = 0.18 + 0.16 * (0.5 + 0.5 * Math.sin(t * 1.8 + i));
    });
  }

  // portals
  for (const portalObj of [source, report]) {
    portalObj.group.children.forEach((c) => {
      if (c.isMesh && c.geometry && c.geometry.type === "TorusGeometry") c.rotation.z += dt * 0.25;
    });
  }

  // cars
  for (const car of cars) {
    const d = car.userData;
    d.angle += d.speed * dt;
    car.position.set(Math.cos(d.angle) * d.radius, 0.07, Math.sin(d.angle) * d.radius);
    car.rotation.y = -d.angle + Math.PI / 2;
  }

  // active station scale
  hub.scale.lerp(tempV.set(1, 1, 1), 0.02);
  if (stage.focus) {
    stage.focus.group.scale.lerp(tempV.set(1.04, 1.04, 1.04), 0.06);
  } else {
    source.group.scale.lerp(tempV.set(1, 1, 1), 0.06);
    report.group.scale.lerp(tempV.set(1, 1, 1), 0.06);
  }

  stars.rotation.y += dt * 0.001;
  controls.update();
  composer.render();
  updateLabels();
}

// initial
setStage(0);
setDetail(labels[0]);
updateLabels();
loadingFill.style.width = "100%";
loadingText.textContent = "数字孪生已就绪";
setTimeout(() => loading.classList.add("hide"), 350);
animate();

addEventListener("resize", () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
  composer.setSize(innerWidth, innerHeight);
  bloom.resolution.set(innerWidth, innerHeight);
  updateLabels();
});



