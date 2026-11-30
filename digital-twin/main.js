import * as THREE from "three";
import { OrbitControls } from "./vendor/jsm/controls/OrbitControls.js";
import { GLTFLoader } from "./vendor/jsm/loaders/GLTFLoader.js";
import { EffectComposer } from "./vendor/jsm/postprocessing/EffectComposer.js";
import { RenderPass } from "./vendor/jsm/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "./vendor/jsm/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "./vendor/jsm/postprocessing/OutputPass.js";

// ---------------------------------------------------------------------------
// palette / data
// ---------------------------------------------------------------------------
const C = {
  bg: 0x02070d,
  cyan: 0x3de6d1,
  blue: 0x4b9dff,
  amber: 0xf4b84e,
  green: 0x67e5a8,
  red: 0xff6b7a,
};

const stageRoot = document.querySelector("#stage");
const labelRoot = document.querySelector("#labels");
const loading = document.querySelector("#loading");
const loadingFill = document.querySelector("#loading-fill");
const loadingText = document.querySelector("#loading-text");
const ui = {
  routeSteps: [...document.querySelectorAll(".flow-step")],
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

// ---------------------------------------------------------------------------
// renderer
// ---------------------------------------------------------------------------
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
renderer.setPixelRatio(Math.min(devicePixelRatio, 1.8));
renderer.setSize(innerWidth, innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
stageRoot.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.fog = new THREE.FogExp2(0x030b13, 0.009);

const camera = new THREE.PerspectiveCamera(38, innerWidth / innerHeight, 0.1, 160);
camera.position.set(8.5, 9.5, 22.5);

const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0, 3.2, 0);
controls.enableDamping = true;
controls.dampingFactor = 0.055;
controls.minDistance = 12;
controls.maxDistance = 44;
controls.maxPolarAngle = Math.PI * 0.47;
controls.enablePan = false;
controls.autoRotate = true;
controls.autoRotateSpeed = 0.11;

const composer = new EffectComposer(renderer);
composer.setSize(innerWidth, innerHeight);
composer.addPass(new RenderPass(scene, camera));
const bloom = new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.28, 0.45, 0.96);
composer.addPass(bloom);
composer.addPass(new OutputPass());

// ---------------------------------------------------------------------------
// background — no black walls, deep open data hall
// ---------------------------------------------------------------------------
const sky = new THREE.Mesh(
  new THREE.SphereGeometry(90, 40, 24),
  new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: {},
    vertexShader: `varying vec3 vP; void main(){vP=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}`,
    fragmentShader: `varying vec3 vP; void main(){
      vec3 n=normalize(vP);
      float h=smoothstep(-0.15,1.0,n.y);
      vec3 low=vec3(0.008,0.028,0.042);
      vec3 mid=vec3(0.008,0.070,0.095);
      vec3 high=vec3(0.001,0.006,0.014);
      vec3 col=mix(low,mid,h*0.8);
      col=mix(col,high,smoothstep(0.35,1.0,n.y));
      float glow=pow(max(0.0,1.0-abs(n.y-0.35)*2.2),6.0)*0.05;
      col+=vec3(0.0,0.5,0.55)*glow;
      gl_FragColor=vec4(col,1.0);
    }`,
  })
);
scene.add(sky);

// stars / dust
const dustGeo = new THREE.BufferGeometry();
const N = 1500;
const dustPos = new Float32Array(N * 3);
for (let i = 0; i < N; i++) {
  const r = 18 + Math.random() * 42;
  const th = Math.random() * Math.PI * 2;
  const ph = Math.acos(2 * Math.random() - 1);
  dustPos[i * 3] = r * Math.sin(ph) * Math.cos(th);
  dustPos[i * 3 + 1] = Math.abs(r * Math.cos(ph)) * 0.7;
  dustPos[i * 3 + 2] = r * Math.sin(ph) * Math.sin(th);
}
dustGeo.setAttribute("position", new THREE.BufferAttribute(dustPos, 3));
const dust = new THREE.Points(dustGeo, new THREE.PointsMaterial({
  color: 0x4aa1b9, size: 0.045, transparent: true, opacity: 0.55,
  blending: THREE.AdditiveBlending, depthWrite: false,
}));
scene.add(dust);

// ---------------------------------------------------------------------------
// lights
// ---------------------------------------------------------------------------
scene.add(new THREE.HemisphereLight(0x8ed8ee, 0x02060a, 0.8));
const key = new THREE.DirectionalLight(0xdff6ff, 1.7);
key.position.set(-4, 24, 12);
key.castShadow = true;
key.shadow.mapSize.set(2048, 2048);
key.shadow.camera.left = -26;
key.shadow.camera.right = 26;
key.shadow.camera.top = 26;
key.shadow.camera.bottom = -26;
key.shadow.camera.near = 1;
key.shadow.camera.far = 70;
key.shadow.bias = -0.0002;
scene.add(key);
const rim = new THREE.DirectionalLight(0x2c79ff, 1.25);
rim.position.set(-16, 10, -12);
scene.add(rim);
const warm = new THREE.PointLight(0xffb45a, 1.1, 30, 2);
warm.position.set(8, 4, 2);
scene.add(warm);

// ---------------------------------------------------------------------------
// floor / grid / route
// ---------------------------------------------------------------------------
const floor = new THREE.Mesh(
  new THREE.PlaneGeometry(60, 44),
  new THREE.MeshPhysicalMaterial({ color: 0x020a10, metalness: 0.55, roughness: 0.38, clearcoat: 0.55, clearcoatRoughness: 0.3 })
);
floor.rotation.x = -Math.PI / 2;
floor.position.y = -0.04;
floor.receiveShadow = true;
scene.add(floor);

const grid = new THREE.GridHelper(58, 58, 0x0d3948, 0x061923);
grid.position.y = 0.01;
grid.material.transparent = true;
grid.material.opacity = 0.42;
scene.add(grid);

// route lane on floor
const routeMat = new THREE.MeshBasicMaterial({ color: 0x2a8799, transparent: true, opacity: 0.26, blending: THREE.AdditiveBlending, depthWrite: false });
const routeLane = new THREE.Mesh(new THREE.PlaneGeometry(23, 1.5), routeMat);
routeLane.rotation.x = -Math.PI / 2;
routeLane.position.set(0, 0.03, 0);
scene.add(routeLane);
for (let i = 0; i < 24; i++) {
  const x = -11 + i;
  const chevron = new THREE.Mesh(
    new THREE.ConeGeometry(0.2, 0.55, 3),
    new THREE.MeshBasicMaterial({ color: [C.cyan, C.blue, C.green, C.amber, C.red][Math.min(4, Math.floor((i + 11) / 4.4))], transparent: true, opacity: 0.75, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  chevron.rotation.z = -Math.PI / 2;
  chevron.rotation.x = Math.PI / 2;
  chevron.position.set(x, 0.04, 0.78);
  scene.add(chevron);
}

// ---------------------------------------------------------------------------
// helpers
// ---------------------------------------------------------------------------
const darkMetal = new THREE.MeshPhysicalMaterial({ color: 0x07131d, metalness: 0.78, roughness: 0.27, clearcoat: 1, clearcoatRoughness: 0.15 });
const trim = (color, opacity = 1) => new THREE.MeshBasicMaterial({ color, transparent: opacity < 1, opacity, blending: THREE.AdditiveBlending, depthWrite: false });

function base(radius, color, labelNo) {
  const g = new THREE.Group();
  const disc = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius * 1.06, 0.18, 64), darkMetal);
  disc.position.y = 0.09;
  disc.receiveShadow = true;
  g.add(disc);
  const rim1 = new THREE.Mesh(new THREE.TorusGeometry(radius + 0.16, 0.022, 8, 96), trim(color, 0.6));
  rim1.rotation.x = Math.PI / 2;
  rim1.position.y = 0.2;
  g.add(rim1);
  const rim2 = new THREE.Mesh(new THREE.TorusGeometry(radius * 0.6, 0.012, 8, 80), trim(color, 0.32));
  rim2.rotation.x = Math.PI / 2;
  rim2.position.y = 0.21;
  g.add(rim2);
  return g;
}

function beam(parent, color, height = 4.5, radius = 0.65) {
  const m = new THREE.Mesh(
    new THREE.CylinderGeometry(radius, radius * 1.3, height, 18, 1, true),
    new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.028, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  m.position.y = height / 2;
  parent.add(m);
  return m;
}

function canvasTex(w, h, draw) {
  const canvas = document.createElement("canvas");
  canvas.width = w; canvas.height = h;
  const ctx = canvas.getContext("2d");
  draw(ctx, w, h);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

function makeLabelTexture(text, color) {
  return canvasTex(512, 128, (ctx, w, h) => {
    ctx.fillStyle = "rgba(1, 10, 16, 0.72)";
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = color; ctx.globalAlpha = 0.7; ctx.lineWidth = 2;
    ctx.strokeRect(4, 4, w - 8, h - 8);
    ctx.fillStyle = color;
    ctx.font = "700 40px Consolas, Microsoft YaHei";
    ctx.fillText(text, 18, 78);
  });
}

// ---------------------------------------------------------------------------
// assets
// ---------------------------------------------------------------------------
const loader = new GLTFLoader();
const cache = new Map();
let loaded = 0;
const total = 4;
function load(path) {
  if (cache.has(path)) return cache.get(path);
  const p = loader.loadAsync(path).then((g) => {
    cache.set(path, g);
    loaded++;
    loadingText.textContent = `加载资产 ${loaded}/${total}`;
    loadingFill.style.width = `${(loaded / total) * 100}%`;
    return g;
  });
  cache.set(path, p);
  return p;
}

function fitObject(obj, targetHeight) {
  obj.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(obj);
  const size = box.getSize(new THREE.Vector3());
  const s = targetHeight / Math.max(size.y, 0.01);
  obj.scale.setScalar(s);
  obj.updateMatrixWorld(true);
  const box2 = new THREE.Box3().setFromObject(obj);
  const center = box2.getCenter(new THREE.Vector3());
  obj.position.x -= center.x;
  obj.position.z -= center.z;
  obj.position.y -= box2.min.y;
  return obj;
}

function darkenModel(obj, tint = 0.55) {
  obj.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = true;
    o.receiveShadow = true;
    if (o.material) {
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      const out = mats.map((src) => {
        const m = src.clone();
        if (m.name && m.name.includes("led")) return m;
        if (m.color) m.color.multiplyScalar(tint);
        if ("metalness" in m) m.metalness = Math.min(0.72, (m.metalness ?? 0.2) + 0.12);
        if ("roughness" in m) m.roughness = Math.max(0.28, m.roughness ?? 0.48);
        return m;
      });
      o.material = Array.isArray(o.material) ? out : out[0];
    }
  });
  return obj;
}

function localModel(gltf, height, tint = 0.55) {
  const obj = gltf.scene.clone(true);
  fitObject(obj, height);
  darkenModel(obj, tint);
  return obj;
}

const [consoleGltf, rackGltf, gpuGltf, holoGltf] = await Promise.all([
  load("assets/control-console.glb"),
  load("assets/server-rack.glb"),
  load("assets/graphics-card.glb"),
  load("assets/holo-map-table.glb"),
]);

// ---------------------------------------------------------------------------
// the 3D fund graph
// ---------------------------------------------------------------------------
const graphRoot = new THREE.Group();
scene.add(graphRoot);
const graphOrbit = new THREE.Group();
graphRoot.add(graphOrbit);

function mulberry32(a) {
  return function () {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const rand = mulberry32(20261130);
const clusterCenters = [
  new THREE.Vector3(-1.35, 0.4, 0.3),
  new THREE.Vector3(1.15, 0.1, -0.55),
  new THREE.Vector3(0.0, -0.7, 1.2),
];
const nodePositions = [];
for (let i = 0; i < 1000; i++) {
  const c = clusterCenters[i % 3];
  const radius = 0.45 + rand() * 1.25;
  const theta = rand() * Math.PI * 2;
  const phi = Math.acos(2 * rand() - 1);
  nodePositions.push(new THREE.Vector3(
    c.x + radius * Math.sin(phi) * Math.cos(theta) * 1.55,
    c.y + radius * Math.cos(phi) * 0.95,
    c.z + radius * Math.sin(phi) * Math.sin(theta) * 1.55
  ));
}
for (let i = 0; i < 120; i++) {
  nodePositions.push(new THREE.Vector3((rand() - 0.5) * 5.2, (rand() - 0.5) * 2.6, (rand() - 0.5) * 5.2));
}
const suspects = new Set();
while (suspects.size < 93) suspects.add(Math.floor(rand() * nodePositions.length));

const nodeGeo = new THREE.SphereGeometry(0.038, 7, 7);
const nodeMat = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.96 });
const nodes = new THREE.InstancedMesh(nodeGeo, nodeMat, nodePositions.length);
const dummy = new THREE.Object3D();
const NORMAL = new THREE.Color(0x3784a0);
const HOT = new THREE.Color(C.amber);
const RED = new THREE.Color(C.red);
nodePositions.forEach((p, i) => {
  dummy.position.copy(p);
  dummy.scale.setScalar(suspects.has(i) ? 1.8 : 0.75 + rand() * 0.65);
  dummy.updateMatrix();
  nodes.setMatrixAt(i, dummy.matrix);
  nodes.setColorAt(i, suspects.has(i) ? (rand() > 0.5 ? HOT : RED) : NORMAL);
});
nodes.instanceMatrix.needsUpdate = true;
nodes.instanceColor.needsUpdate = true;
graphOrbit.add(nodes);

const edgePos = [];
const edgeCol = [];
const eNormal = new THREE.Color(0x1e6279);
const eHot = new THREE.Color(0x9f6f21);
for (let i = 0; i < nodePositions.length; i++) {
  const p = nodePositions[i];
  let n = 0;
  for (let j = i + 1; j < nodePositions.length && n < 3; j++) {
    const q = nodePositions[j];
    if (p.distanceTo(q) < 0.76) {
      edgePos.push(p.x, p.y, p.z, q.x, q.y, q.z);
      const c = suspects.has(i) || suspects.has(j) ? eHot : eNormal;
      edgeCol.push(c.r, c.g, c.b, c.r, c.g, c.b);
      n++;
    }
  }
}
for (const c of clusterCenters) {
  for (let k = 0; k < 3; k++) {
    const rr = 0.62 + k * 0.44;
    const n = 14;
    for (let i = 0; i < n; i++) {
      const a = (i / n) * Math.PI * 2;
      const b = ((i + 1) / n) * Math.PI * 2;
      edgePos.push(c.x + Math.cos(a) * rr, c.y + Math.sin(a * 2) * 0.16, c.z + Math.sin(a) * rr);
      edgePos.push(c.x + Math.cos(b) * rr, c.y + Math.sin(b * 2) * 0.16, c.z + Math.sin(b) * rr);
      edgeCol.push(0.18, 0.5, 0.6, 0.18, 0.5, 0.6);
    }
  }
}
const edgesGeo = new THREE.BufferGeometry();
edgesGeo.setAttribute("position", new THREE.Float32BufferAttribute(edgePos, 3));
edgesGeo.setAttribute("color", new THREE.Float32BufferAttribute(edgeCol, 3));
graphOrbit.add(new THREE.LineSegments(edgesGeo, new THREE.LineBasicMaterial({
  vertexColors: true, transparent: true, opacity: 0.3,
})));
const evidenceBeads = [];
for (let i = 0; i < 18; i++) {
  const p = nodePositions[Math.floor(rand() * nodePositions.length)];
  const bead = new THREE.Mesh(new THREE.SphereGeometry(0.1, 10, 10), new THREE.MeshBasicMaterial({
    color: i % 3 === 0 ? C.red : C.amber, transparent: true, opacity: 0.92,
  }));
  bead.position.copy(p);
  graphOrbit.add(bead);
  evidenceBeads.push(bead);
}
const graphHalo = new THREE.Mesh(new THREE.TorusGeometry(3.2, 0.014, 8, 96), trim(C.green, 0.55));
graphHalo.rotation.x = Math.PI / 2;
graphOrbit.add(graphHalo);
const graphHalo2 = new THREE.Mesh(new THREE.TorusGeometry(2.6, 0.009, 8, 96), trim(C.cyan, 0.35));
graphHalo2.rotation.x = Math.PI / 3;
graphOrbit.add(graphHalo2);

// ---------------------------------------------------------------------------
// stations
// ---------------------------------------------------------------------------
const STATION_Y = 0;
const stationX = [-9, -4.5, 0, 4.5, 9];
const stationColors = [C.cyan, C.blue, C.green, C.amber, C.red];

function stationBase(x, color) {
  const g = base(2.15, color);
  g.position.set(x, 0, 0);
  scene.add(g);
  beam(g, color, 4.0, 0.58);
  return g;
}
stationBase(stationX[0], C.cyan);
stationBase(stationX[1], C.blue);
stationBase(stationX[2], C.green);
stationBase(stationX[3], C.amber);
stationBase(stationX[4], C.red);

// source: ledger stack + scanner arch
const source = new THREE.Group();
source.position.set(stationX[0], 0, 0);
scene.add(source);
const ledgerTex = canvasTex(1024, 700, (ctx, w, h) => {
  ctx.fillStyle = "rgba(2, 13, 21, 0.96)";
  ctx.fillRect(0, 0, w, h);
  ctx.strokeStyle = "rgba(61, 230, 209, 0.25)";
  ctx.lineWidth = 2;
  for (let y = 60; y < h; y += 48) { ctx.beginPath(); ctx.moveTo(36, y); ctx.lineTo(w - 36, y); ctx.stroke(); }
  ctx.fillStyle = "#3de6d1";
  ctx.font = "700 34px Microsoft YaHei";
  ctx.fillText("BANK FLOW / INGEST", 38, 70);
  ctx.font = "700 64px Consolas";
  ctx.fillText("42,175", 38, 150);
  ctx.font = "20px Microsoft YaHei";
  ctx.fillStyle = "rgba(215,244,250,0.86)";
  ["交易时间 / 金额 / 付款账号", "收款账号 / 摘要", "字段归一 · 去重 · 质量检查", "批次：2026-11-30"].forEach((t, i) => ctx.fillText(t, 40, 218 + i * 50));
  ctx.strokeStyle = "#3de6d1"; ctx.globalAlpha = 0.55; ctx.strokeRect(22, 22, w - 44, h - 44);
});
const ledgerGroup = new THREE.Group();
ledgerGroup.position.y = 2.45;
source.add(ledgerGroup);
for (let i = 0; i < 3; i++) {
  const body = new THREE.Mesh(
    new THREE.BoxGeometry(3.1, 2.05, 0.14),
    new THREE.MeshStandardMaterial({ color: 0x061720, metalness: 0.5, roughness: 0.3, emissive: 0x06212a, emissiveIntensity: 0.5 })
  );
  body.position.set((i - 1) * 0.22, i * 0.16, i * 0.1);
  body.rotation.y = -0.1 + i * 0.09;
  body.rotation.x = -0.03;
  ledgerGroup.add(body);
  const face = new THREE.Mesh(new THREE.PlaneGeometry(2.9, 1.88), new THREE.MeshBasicMaterial({ map: ledgerTex, transparent: true, opacity: 0.95 }));
  face.position.set(body.position.x, body.position.y, body.position.z + 0.08);
  face.rotation.copy(body.rotation);
  ledgerGroup.add(face);
  const frame = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(3.1, 2.05, 0.14)),
    new THREE.LineBasicMaterial({ color: C.cyan, transparent: true, opacity: 0.4 }));
  frame.position.copy(body.position);
  frame.rotation.copy(body.rotation);
  ledgerGroup.add(frame);
}
const sourceArch = new THREE.Mesh(new THREE.TorusGeometry(2.05, 0.05, 8, 72), trim(C.cyan, 0.8));
sourceArch.rotation.y = Math.PI / 2;
sourceArch.position.set(0.7, 2.2, 0);
source.add(sourceArch);
const sourceArch2 = new THREE.Mesh(new THREE.TorusGeometry(1.55, 0.024, 8, 64), trim(C.cyan, 0.45));
sourceArch2.rotation.y = Math.PI / 2;
sourceArch2.position.set(0.72, 2.2, 0);
source.add(sourceArch2);
const ledgerParticles = [];
for (let i = 0; i < 54; i++) {
  const p = new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.22, 0.014), new THREE.MeshBasicMaterial({
    color: C.cyan, transparent: true, opacity: 0.3, blending: THREE.AdditiveBlending, depthWrite: false,
  }));
  p.userData = { off: Math.random(), speed: 0.1 + Math.random() * 0.1 };
  source.add(p);
  ledgerParticles.push(p);
}
const pointSource = new THREE.PointLight(C.cyan, 1.4, 8, 2);
pointSource.position.set(0.4, 1.2, 0.6);
source.add(pointSource);

// Node1: holo table + consoles + task cards
const node1 = new THREE.Group();
node1.position.set(stationX[1], 0, 0);
scene.add(node1);
const holo = localModel(holoGltf, 1.4, 0.72);
holo.position.set(0, 0.18, 0);
node1.add(holo);
for (const [x, ry] of [[1.9, -0.55], [-1.9, 0.55]]) {
  const cons = localModel(consoleGltf, 0.95, 0.75);
  cons.position.set(x, 0, 0.15);
  cons.rotation.y = ry;
  node1.add(cons);
}
const taskCards = [];
const taskTitles = ["TASK", "QUEUE", "REPORT", "NODE"];
taskTitles.forEach((t, i) => {
  const tex = makeLabelTexture(t, "#4b9dff");
  const card = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 0.24), new THREE.MeshBasicMaterial({ map: tex, transparent: true, opacity: 0.8 }));
  const a = -0.9 + i * 0.6;
  card.position.set(Math.cos(a) * 1.25, 2.25 + i * 0.02, Math.sin(a) * 0.8);
  card.rotation.y = -a + Math.PI / 2;
  node1.add(card);
  taskCards.push(card);
});

// Node2: racks + GPU + cooling rings
const node2 = new THREE.Group();
node2.position.set(stationX[3], 0, 0);
scene.add(node2);
for (let i = 0; i < 3; i++) {
  const a = -0.65 + i * 0.65;
  const rack = localModel(rackGltf, 1.9, 0.62);
  rack.position.set(Math.cos(a) * 1.25, 0, Math.sin(a) * 0.65 - 0.25);
  rack.rotation.y = -a + Math.PI / 2;
  node2.add(rack);
}
const gpu = localModel(gpuGltf, 0.62, 0.82);
gpu.position.set(0, 2.7, 0);
gpu.rotation.z = 0.08;
node2.add(gpu);
const coolRings = [];
for (let i = 0; i < 3; i++) {
  const r = new THREE.Mesh(new THREE.TorusGeometry(1.25 + i * 0.17, 0.013, 8, 90), trim(C.amber, 0.55 - i * 0.11));
  r.rotation.x = Math.PI / 2 + i * 0.16;
  r.position.y = 1.4 + i * 0.27;
  node2.add(r);
  coolRings.push(r);
}
const pointNode2 = new THREE.PointLight(C.amber, 1.2, 8, 2);
pointNode2.position.set(0, 1.5, 0);
node2.add(pointNode2);

// Node3: graph + platform
const node3 = new THREE.Group();
node3.position.set(stationX[2], 0, 0);
scene.add(node3);
graphRoot.position.set(stationX[2], 5.0, 0);
const pointNode3 = new THREE.PointLight(C.green, 1.7, 10, 2);
pointNode3.position.set(0, 4.5, 0);
node3.add(pointNode3);
for (let i = 0; i < 3; i++) {
  const r = new THREE.Mesh(new THREE.TorusGeometry(2.2 + i * 0.3, 0.01, 8, 96), trim(C.green, 0.4 - i * 0.08));
  r.rotation.x = Math.PI / 2;
  r.rotation.z = i * 0.25;
  r.position.y = 0.9 + i * 0.55;
  node3.add(r);
}

// report: free-standing evidence dossier, no wall
const report = new THREE.Group();
report.position.set(stationX[4], 0, 0);
scene.add(report);
const pointReport = new THREE.PointLight(C.red, 1.0, 7, 2);
pointReport.position.set(0, 2.2, 0.5);
report.add(pointReport);
function reportTex(title, color, lines) {
  return canvasTex(760, 480, (ctx, w, h) => {
    ctx.fillStyle = "rgba(3, 13, 21, 0.96)";
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = color; ctx.globalAlpha = 0.65; ctx.lineWidth = 2;
    ctx.strokeRect(16, 16, w - 32, h - 32);
    ctx.fillStyle = color;
    ctx.font = "700 34px Microsoft YaHei";
    ctx.fillText(title, 30, 62);
    ctx.font = "21px Microsoft YaHei";
    ctx.fillStyle = "#bddbe8";
    lines.forEach((t, i) => ctx.fillText(t, 30, 120 + i * 44));
    ctx.globalAlpha = 0.28;
    for (let i = 0; i < 6; i++) {
      ctx.fillRect(30, 300 + i * 22, 120 + rand() * 320, 3);
    }
  });
}
const reportCards = [];
const reportDefs = [
  ["资金网络特征", "#3de6d1", ["42,175 条流水", "3,492 个账户", "42,175 条转账边", "93 个可疑账户"]],
  ["重点账户", "#f4b84e", ["归集 10 个", "环链 12 条 / 51 户", "快进快出 37 个", "强证据 61"]],
  ["风险判断", "#ff6b7a", ["多层归集", "环环相扣", "快进快出", "交叉印证"]],
  ["侦查建议", "#67e5a8", ["锁定核心账户", "追查环路节点", "核查卡农过渡", "固定证据链"]],
];
const reportCardsGroup = new THREE.Group();
report.add(reportCardsGroup);
reportDefs.forEach((def, i) => {
  const tex = reportTex(def[0], def[1], def[2]);
  const card = new THREE.Mesh(new THREE.PlaneGeometry(2.55, 1.6), new THREE.MeshBasicMaterial({
    map: tex, transparent: true, opacity: 0.98, side: THREE.DoubleSide,
  }));
  const col = i % 2 === 0 ? -1.35 : 1.35;
  const row = i < 2 ? 2.25 : 4.0;
  card.position.set(col, row, 0.05);
  reportCardsGroup.add(card);
  const frame = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.PlaneGeometry(2.55, 1.6)),
    new THREE.LineBasicMaterial({ color: def[1], transparent: true, opacity: 0.6 }));
  frame.position.copy(card.position);
  reportCardsGroup.add(frame);
  reportCards.push(card);
});
for (const side of [-1.95, 1.95]) {
  const post = new THREE.Mesh(new THREE.BoxGeometry(0.08, 4.7, 0.08), darkMetal);
  post.position.set(side, 2.35, 0);
  report.add(post);
  const cap = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.08, 0.12), trim(C.red, 0.7));
  cap.position.set(side, 4.72, 0);
  report.add(cap);
}
const reportBeam = new THREE.Mesh(new THREE.TorusGeometry(1.85, 0.012, 8, 96), trim(C.red, 0.27));
reportBeam.rotation.z = Math.PI / 2;
reportBeam.position.y = 3.0;
report.add(reportBeam);

// labels
const labels = [];
function addLabel(id, kind, title, sub, pos, info) {
  const el = document.createElement("div");
  el.className = `twin-label ${kind}`;
  el.innerHTML = `<b>${title}</b><span>${sub}</span>`;
  el.addEventListener("click", (e) => {
    e.stopPropagation();
    setDetail(title, info);
    labels.forEach((l) => l.el.classList.toggle("active", l.id === id));
    controls.autoRotate = false;
  });
  labelRoot.appendChild(el);
  const item = { id, kind, title, info, pos, el };
  labels.push(item);
  return item;
}
addLabel("source", "src", "源数据入口", "42,175 条 · CSV", new THREE.Vector3(stationX[0], 4.4, 0),
  "银行流水从导入目录进入 Node1，做字段归一、去重与质量检查。");
addLabel("n1", "n1", "NODE 1 / 总控", "TASK · QUEUE · REPORT", new THREE.Vector3(stationX[1], 4.28, 0),
  "Node1 总控：任务下发、Supervisor 调度、任务队列、报告汇总和节点状态。");
addLabel("n3", "n3", "NODE 3 / 图数据", "NEO4J · PANDAS · RULES", new THREE.Vector3(stationX[2], 8.0, 0),
  "Node3 图分析：3,492 个账户、42,175 条边，执行归集、环链、快进快出规则。");
addLabel("n2", "n2", "NODE 2 / 算力", "GPU · OLLAMA · REPORT", new THREE.Vector3(stationX[3], 4.25, 0),
  "Node2 算力：服务器机柜、GPU、Ollama 本地报告和日志解读。");
addLabel("report", "rep", "报告 / 证据归档", "REPORT · EVIDENCE JSON", new THREE.Vector3(stationX[4], 5.25, 0),
  "报告与 evidence 归档到 Node1；四块证据面板对应网络、账户、判断、建议。");

// ---------------------------------------------------------------------------
// data bus — one linear direction, no crossings
// ---------------------------------------------------------------------------
const busRoot = new THREE.Group();
scene.add(busRoot);
const segments = [];
const packets = [];
for (let i = 0; i < 4; i++) {
  const x1 = stationX[i] + 1.6;
  const x2 = stationX[i + 1] - 1.6;
  const color = stationColors[i];
  const curve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(x1, 2.15, 0),
    new THREE.Vector3((x1 + x2) / 2, 2.35, 0),
    new THREE.Vector3(x2, 2.15, 0),
  ], false, "catmullrom", 0.35);
  const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 40, 0.045, 6, false), new THREE.MeshBasicMaterial({
    color, transparent: true, opacity: 0.2, blending: THREE.AdditiveBlending, depthWrite: false,
  }));
  busRoot.add(tube);
  // directional chevrons along the bus
  const arrows = [];
  for (let k = 0; k < 5; k++) {
    const u = (k + 0.5) / 5;
    const p = curve.getPointAt(u);
    const tangent = curve.getTangentAt(u);
    const arrow = new THREE.Mesh(new THREE.ConeGeometry(0.1, 0.28, 3), trim(color, 0.65));
    arrow.position.copy(p);
    arrow.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), tangent);
    busRoot.add(arrow);
    arrows.push(arrow);
  }
  const segPackets = [];
  for (let k = 0; k < 6; k++) {
    const p = new THREE.Mesh(new THREE.SphereGeometry(0.06, 7, 7), new THREE.MeshBasicMaterial({
      color, transparent: true, opacity: 0.2, blending: THREE.AdditiveBlending, depthWrite: false,
    }));
    p.userData = { offset: k / 6, speed: 0.09 + Math.random() * 0.025, path: curve };
    busRoot.add(p);
    segPackets.push(p);
    packets.push(p);
  }
  segments.push({ tube, arrows, packets: segPackets, color, index: i });
}

// ---------------------------------------------------------------------------
// environment depth: ceiling truss, hanging lights, back racks, pillars
// ---------------------------------------------------------------------------
// ceiling beams
for (const z of [-5.2, 5.2]) {
  const beam = new THREE.Mesh(new THREE.BoxGeometry(34, 0.12, 0.16), new THREE.MeshStandardMaterial({ color: 0x0a1a24, metalness: 0.8, roughness: 0.3 }));
  beam.position.set(0, 8.2, z);
  scene.add(beam);
}
for (let i = 0; i < 7; i++) {
  const x = -12 + i * 4;
  const cross = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.12, 10.4), new THREE.MeshStandardMaterial({ color: 0x0a1a24, metalness: 0.8, roughness: 0.3 }));
  cross.position.set(x, 8.2, 0);
  scene.add(cross);
  const light = new THREE.Mesh(new THREE.BoxGeometry(1.5, 0.05, 0.2), trim(C.cyan, 0.65));
  light.position.set(x, 8.05, 0);
  scene.add(light);
  const cone = new THREE.Mesh(new THREE.CylinderGeometry(0.9, 2.5, 6.2, 20, 1, true), new THREE.MeshBasicMaterial({
    color: C.cyan, transparent: true, opacity: 0.022, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false,
  }));
  cone.position.set(x, 4.9, 0);
  scene.add(cone);
}
// back rack rows (depth, not walls)
for (let i = 0; i < 10; i++) {
  const rack = localModel(rackGltf, 2.0, 0.5);
  rack.position.set(-13 + i * 2.85, 0, -6.8);
  rack.rotation.y = 0;
  scene.add(rack);
}
for (let i = 0; i < 6; i++) {
  const rack = localModel(rackGltf, 2.0, 0.45);
  rack.position.set(-11 + i * 4.4, 0, -10.5);
  rack.rotation.y = 0;
  scene.add(rack);
}
// vertical data pillars in the distance
for (const [x, z, h, c] of [[-15, -12, 7, C.cyan], [-8, -14, 5, C.blue], [8, -14, 6, C.amber], [15, -12, 8, C.green]]) {
  const pillar = new THREE.Group();
  const body = new THREE.Mesh(new THREE.BoxGeometry(0.6, h, 0.6), new THREE.MeshStandardMaterial({ color: 0x07131b, metalness: 0.65, roughness: 0.4 }));
  body.position.y = h / 2;
  pillar.add(body);
  for (let k = 0; k < 5; k++) {
    const stripe = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.03, 0.62), trim(c, 0.23));
    stripe.position.y = 0.8 + k * (h - 1) / 5;
    pillar.add(stripe);
  }
  const top = new THREE.Mesh(new THREE.SphereGeometry(0.12, 8, 8), trim(c, 0.7));
  top.position.y = h + 0.1;
  pillar.add(top);
  pillar.position.set(x, 0, z);
  scene.add(pillar);
}
// cables / pipes on floor
const cableMat = new THREE.MeshBasicMaterial({ color: 0x0c3242, transparent: true, opacity: 0.65 });
for (const z of [-2.2, 2.2]) {
  const cable = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 24, 8), cableMat);
  cable.rotation.z = Math.PI / 2;
  cable.position.set(0, 0.16, z);
  scene.add(cable);
}
// floating data shards
const shards = [];
for (let i = 0; i < 28; i++) {
  const shard = new THREE.Mesh(new THREE.PlaneGeometry(0.22, 0.08), new THREE.MeshBasicMaterial({
    color: i % 4 === 0 ? C.amber : C.cyan, transparent: true, opacity: 0.3 + Math.random() * 0.3,
    blending: THREE.AdditiveBlending, side: THREE.DoubleSide, depthWrite: false,
  }));
  shard.userData = {
    x: -11 + Math.random() * 22,
    y: 1 + Math.random() * 5.5,
    z: (Math.random() - 0.5) * 7,
    phase: Math.random() * Math.PI * 2,
    speed: 0.2 + Math.random() * 0.4,
  };
  scene.add(shard);
  shards.push(shard);
}

// floor stage labels — make the left-to-right process unmistakable
const stationMeta = [
  ["01", "INGEST", C.cyan],
  ["02", "COMMAND", C.blue],
  ["03", "GRAPH", C.green],
  ["04", "COMPUTE", C.amber],
  ["05", "ARCHIVE", C.red],
];
stationMeta.forEach(([no, name, color], i) => {
  const colorHex = "#" + color.toString(16).padStart(6, "0");
  const tex = canvasTex(640, 220, (ctx, w, h) => {
    ctx.fillStyle = "rgba(2, 12, 18, 0.84)";
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = colorHex;
    ctx.globalAlpha = 0.6;
    ctx.lineWidth = 3;
    ctx.strokeRect(5, 5, w - 10, h - 10);
    ctx.globalAlpha = 1;
    ctx.fillStyle = colorHex;
    ctx.font = "700 70px Consolas";
    ctx.fillText(no, 24, 92);
    ctx.fillStyle = "#dff6ff";
    ctx.font = "700 34px Microsoft YaHei";
    ctx.fillText(name, 24, 150);
  });
  const plane = new THREE.Mesh(
    new THREE.PlaneGeometry(2.1, 0.72),
    new THREE.MeshBasicMaterial({ map: tex, transparent: true, opacity: 0.92, side: THREE.DoubleSide, depthWrite: false })
  );
  plane.rotation.x = -Math.PI / 2;
  plane.position.set(stationX[i], 0.055, 2.0);
  scene.add(plane);
});

// ---------------------------------------------------------------------------
// stage logic
// ---------------------------------------------------------------------------
const stages = [
  { code: "STAGE 01 / INGEST", title: "原始流水接入", desc: "42,175 条银行流水进入 Node1，开始字段识别与质量检查。", target: "source", seg: 0 },
  { code: "STAGE 02 / PARSE+GRAPH", title: "解析 / 图谱写入", desc: "Node1 归一五字段后写入 Node3：3,492 个账户、42,175 条转账边。", target: "n1", seg: 1 },
  { code: "STAGE 03 / GRAPH RULES", title: "图规则分析", desc: "Node3 在资金图上执行归集、环链、快进快出：10 / 12 / 37。", target: "n3", seg: 2 },
  { code: "STAGE 04 / REPORT", title: "AI 研判报告", desc: "证据进入 Node2，本地 Qwen 生成四段式报告；约 33 秒、31 tok/s。", target: "n2", seg: 3 },
  { code: "STAGE 05 / ARCHIVE", title: "证据归档 / 复核", desc: "报告和 evidence 回到 Node1，形成可追溯、可复核的证据链。", target: "report", seg: 3 },
];
let stageIndex = 0;
let playing = true;
let stageStart = performance.now();
const STAGE_MS = 6500;

function setDetail(title, text) {
  ui.detailK.textContent = "CURRENT FOCUS / 当前聚焦";
  ui.detailTitle.textContent = title;
  ui.detailText.textContent = text;
}
function setStage(index, pause = false) {
  stageIndex = ((index % stages.length) + stages.length) % stages.length;
  const s = stages[stageIndex];
  ui.stageCode.textContent = s.code;
  ui.stageTitle.textContent = s.title;
  ui.stageDesc.textContent = s.desc;
  ui.stageProgress.textContent = `${String(stageIndex + 1).padStart(2, "0")} / 05`;
  stageStart = performance.now();
  if (pause) {
    playing = false;
    ui.play.textContent = "播放";
    controls.autoRotate = false;
  }
  ui.stageButtons.forEach((b, i) => b.classList.toggle("active", i === stageIndex));
  ui.routeSteps.forEach((el, i) => {
    el.classList.toggle("active", i === stageIndex);
    el.classList.toggle("done", i < stageIndex);
  });
  labels.forEach((l) => l.el.classList.toggle("active", l.id === s.target));
  const label = labels.find((l) => l.id === s.target);
  if (label) setDetail(label.title, label.info);
}

ui.stageButtons.forEach((b) => b.addEventListener("click", () => setStage(Number(b.dataset.stage), true)));
ui.play.addEventListener("click", () => {
  playing = !playing;
  ui.play.textContent = playing ? "暂停" : "播放";
  if (playing) controls.autoRotate = true;
  stageStart = performance.now();
});
ui.reset.addEventListener("click", () => {
  camera.position.set(8.5, 9.5, 22.5);
  controls.target.set(0, 3.2, 0);
  controls.update();
});
ui.full.addEventListener("click", () => {
  if (!document.fullscreenElement) document.documentElement.requestFullscreen?.();
  else document.exitFullscreen?.();
});

// labels projection
const projected = new THREE.Vector3();
function updateLabels() {
  for (const l of labels) {
    projected.copy(l.pos).project(camera);
    const vis = projected.z > -1 && projected.z < 1 && projected.x > -1.12 && projected.x < 1.12;
    l.el.style.visibility = vis ? "visible" : "hidden";
    l.el.style.left = `${(projected.x * 0.5 + 0.5) * innerWidth}px`;
    l.el.style.top = `${(-projected.y * 0.5 + 0.5) * innerHeight}px`;
  }
}

// ---------------------------------------------------------------------------
// animate
// ---------------------------------------------------------------------------
const clock = new THREE.Clock();
let time = 0;
const tmpV = new THREE.Vector3();

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);
  time += dt;

  if (playing && performance.now() - stageStart > STAGE_MS) setStage(stageIndex + 1);
  const stage = stages[stageIndex];
  ui.progressFill.style.width = `${Math.min((performance.now() - stageStart) / STAGE_MS, 1) * 100}%`;

  for (const p of packets) {
    const u = (p.userData.offset + time * p.userData.speed) % 1;
    p.position.copy(p.userData.path.getPointAt(u));
    const active = segments[stage.seg].packets.includes(p);
    p.material.opacity = active ? 1 : 0.1;
    p.scale.setScalar(active ? 1.15 : 0.5);
  }
  segments.forEach((s, i) => {
    const active = i === stage.seg;
    s.tube.material.opacity = active ? 0.7 : 0.14;
    s.arrows.forEach((a) => { a.material.opacity = active ? 0.9 : 0.2; });
  });

  graphOrbit.rotation.y += dt * 0.11;
  graphHalo.rotation.z += dt * 0.05;
  graphHalo2.rotation.z -= dt * 0.02;
  evidenceBeads.forEach((b, i) => b.scale.setScalar(1 + Math.sin(time * 2.4 + i) * 0.2));

  ledgerGroup.rotation.y = Math.sin(time * 0.3) * 0.07;
  ledgerParticles.forEach((p, i) => {
    const d = p.userData;
    const y = 3.55 - ((time * d.speed + d.off) % 1) * 2.5;
    p.position.set((Math.random() - 0.5) * 0.7 + Math.sin(i) * 0.4, y, 0.55);
    p.material.opacity = 0.18 + 0.16 * (0.5 + 0.5 * Math.sin(time * 1.8 + i));
  });
  sourceArch.rotation.z += dt * 0.25;
  sourceArch2.rotation.z -= dt * 0.16;

  taskCards.forEach((c, i) => { c.position.y = 2.25 + Math.sin(time * 1.2 + i) * 0.04; });
  coolRings.forEach((r, i) => { r.rotation.z += dt * (0.22 + i * 0.06); });
  gpu.rotation.y += dt * 0.7;
  gpu.position.y = 2.7 + Math.sin(time * 1.7) * 0.07;
  reportCards.forEach((c, i) => { c.position.y = (i < 2 ? 2.25 : 4.0) + Math.sin(time * 1.1 + i) * 0.03; });

  shards.forEach((s) => {
    const d = s.userData;
    s.position.set(d.x + Math.sin(time * 0.4 + d.phase) * 0.4, d.y + Math.sin(time * d.speed + d.phase) * 0.25, d.z);
    s.rotation.y = time * 0.25 + d.phase;
  });

  // active station / graph pulse
  const targetId = stage.target;
  graphRoot.scale.lerp(tmpV.set(targetId === "n3" ? 1.035 : 1, targetId === "n3" ? 1.035 : 1, targetId === "n3" ? 1.035 : 1), 0.04);
  node1.scale.lerp(tmpV.set(targetId === "n1" ? 1.03 : 1, targetId === "n1" ? 1.03 : 1, targetId === "n1" ? 1.03 : 1), 0.05);
  node2.scale.lerp(tmpV.set(targetId === "n2" ? 1.03 : 1, targetId === "n2" ? 1.03 : 1, targetId === "n2" ? 1.03 : 1), 0.05);
  source.scale.lerp(tmpV.set(targetId === "source" ? 1.03 : 1, targetId === "source" ? 1.03 : 1, targetId === "source" ? 1.03 : 1), 0.05);
  report.scale.lerp(tmpV.set(targetId === "report" ? 1.03 : 1, targetId === "report" ? 1.03 : 1, targetId === "report" ? 1.03 : 1), 0.05);

  dust.rotation.y += dt * 0.0018;
  controls.update();
  composer.render();
  updateLabels();
}

setStage(0);
setDetail("原始流水接入", "42,175 条银行流水进入导入目录，Node1 开始建任务。");
updateLabels();
loadingFill.style.width = "100%";
loadingText.textContent = "数字孪生已就绪";
setTimeout(() => loading.classList.add("hide"), 400);
animate();

addEventListener("resize", () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
  composer.setSize(innerWidth, innerHeight);
  bloom.resolution.set(innerWidth, innerHeight);
  updateLabels();
});


