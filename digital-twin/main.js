import * as THREE from "three";
import { OrbitControls } from "./vendor/jsm/controls/OrbitControls.js";
import { GLTFLoader } from "./vendor/jsm/loaders/GLTFLoader.js";
import { EffectComposer } from "./vendor/jsm/postprocessing/EffectComposer.js";
import { RenderPass } from "./vendor/jsm/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "./vendor/jsm/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "./vendor/jsm/postprocessing/OutputPass.js";

// ---------------------------------------------------------------------------
// data / palette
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
// renderer / camera
// ---------------------------------------------------------------------------
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
renderer.setPixelRatio(Math.min(devicePixelRatio, 1.8));
renderer.setSize(innerWidth, innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 0.9;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
stageRoot.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.fog = new THREE.FogExp2(C.bg, 0.012);

const camera = new THREE.PerspectiveCamera(36, innerWidth / innerHeight, 0.1, 150);
camera.position.set(16, 10, 22);

const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0, 3.0, 0);
controls.enableDamping = true;
controls.dampingFactor = 0.055;
controls.minDistance = 8;
controls.maxDistance = 42;
controls.maxPolarAngle = Math.PI * 0.48;
controls.enablePan = false;
controls.autoRotate = true;
controls.autoRotateSpeed = 0.13;

const composer = new EffectComposer(renderer);
composer.setSize(innerWidth, innerHeight);
composer.addPass(new RenderPass(scene, camera));
const bloom = new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.3, 0.42, 0.94);
composer.addPass(bloom);
composer.addPass(new OutputPass());

// lights
scene.add(new THREE.HemisphereLight(0x8ad7ee, 0x01040a, 0.75));
const key = new THREE.DirectionalLight(0xdaf5ff, 1.5);
key.position.set(12, 22, 14);
key.castShadow = true;
key.shadow.mapSize.set(2048, 2048);
key.shadow.camera.left = -24;
key.shadow.camera.right = 24;
key.shadow.camera.top = 24;
key.shadow.camera.bottom = -24;
key.shadow.camera.near = 1;
key.shadow.camera.far = 60;
key.shadow.bias = -0.0002;
scene.add(key);
const rim = new THREE.DirectionalLight(0x2e7dff, 1.1);
rim.position.set(-15, 10, -10);
scene.add(rim);
const warm = new THREE.PointLight(0xffb55c, 1.5, 22, 2);
warm.position.set(8, 5, 2);
scene.add(warm);

// ambient particles
const dustGeo = new THREE.BufferGeometry();
const N = 900;
const pos = new Float32Array(N * 3);
for (let i = 0; i < N; i++) {
  const r = 15 + Math.random() * 24;
  const th = Math.random() * Math.PI * 2;
  const ph = Math.acos(2 * Math.random() - 1);
  pos[i * 3] = r * Math.sin(ph) * Math.cos(th);
  pos[i * 3 + 1] = Math.abs(r * Math.cos(ph)) * 0.7;
  pos[i * 3 + 2] = r * Math.sin(ph) * Math.sin(th);
}
dustGeo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
const dust = new THREE.Points(
  dustGeo,
  new THREE.PointsMaterial({ color: 0x3d8fa8, size: 0.035, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false })
);
scene.add(dust);

// ground
const floor = new THREE.Mesh(
  new THREE.PlaneGeometry(30, 26),
  new THREE.MeshStandardMaterial({ color: 0x01060b, metalness: 0.55, roughness: 0.45 })
);
floor.rotation.x = -Math.PI / 2;
floor.position.set(0, -0.06, 0);
floor.receiveShadow = true;
scene.add(floor);

// data-center room shell
const wallMat = new THREE.MeshStandardMaterial({ color: 0x030c13, metalness: 0.45, roughness: 0.7 });
const wallEdge = new THREE.MeshBasicMaterial({ color: 0x1b7c95, transparent: true, opacity: 0.35, blending: THREE.AdditiveBlending });
const backWall = new THREE.Mesh(new THREE.BoxGeometry(30, 7, 0.22), wallMat);
backWall.position.set(0, 3.5, -13.0);
backWall.receiveShadow = true;
scene.add(backWall);
for (const side of [-1, 1]) {
  const wall = new THREE.Mesh(new THREE.BoxGeometry(0.22, 7, 26), wallMat);
  wall.position.set(side * 15.0, 3.5, 0);
  wall.receiveShadow = true;
  scene.add(wall);
  const strip = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.035, 22), wallEdge);
  strip.position.set(side * 14.86, 6.25, 0);
  scene.add(strip);
}
for (let i = 0; i < 3; i++) {
  const strip = new THREE.Mesh(new THREE.BoxGeometry(26, 0.035, 0.045), wallEdge);
  strip.position.set(0, 6.35, -10.5 + i * 10.5);
  scene.add(strip);
}

function ring(radius, color, opacity, width = 0.018, y = 0.005) {
  const m = new THREE.Mesh(
    new THREE.RingGeometry(radius - width, radius + width, 160),
    new THREE.MeshBasicMaterial({ color, transparent: true, opacity, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  m.rotation.x = -Math.PI / 2;
  m.position.y = y;
  scene.add(m);
  return m;
}
ring(4.2, C.blue, 0.16);
ring(8.0, 0x1c5368, 0.2);
ring(11.5, 0x1a4558, 0.14);

// basic materials
const dark = new THREE.MeshPhysicalMaterial({ color: 0x06111c, metalness: 0.72, roughness: 0.3, clearcoat: 1, clearcoatRoughness: 0.16 });
const glow = (color, intensity = 1.2) => new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: intensity, metalness: 0.4, roughness: 0.2 });
const glass = (color, opacity = 0.16) => new THREE.MeshPhysicalMaterial({
  color, transparent: true, opacity, metalness: 0.25, roughness: 0.1,
  clearcoat: 1, clearcoatRoughness: 0.08, emissive: color, emissiveIntensity: 0.14, side: THREE.DoubleSide, depthWrite: false,
});
const additive = (color, opacity) => new THREE.MeshBasicMaterial({ color, transparent: true, opacity, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide });

function base(radius, color) {
  const g = new THREE.Group();
  const disc = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius * 1.06, 0.16, 64), dark);
  disc.position.y = 0.08;
  disc.receiveShadow = true;
  g.add(disc);
  const r = new THREE.Mesh(new THREE.TorusGeometry(radius + 0.18, 0.018, 8, 96), additive(color, 0.65));
  r.rotation.x = Math.PI / 2;
  r.position.y = 0.2;
  g.add(r);
  const inner = new THREE.Mesh(new THREE.TorusGeometry(radius * 0.55, 0.01, 8, 96), additive(color, 0.3));
  inner.rotation.x = Math.PI / 2;
  inner.position.y = 0.21;
  g.add(inner);
  return g;
}

// ---------------------------------------------------------------------------
// 3D fund graph — the hero, not decorative lines
// ---------------------------------------------------------------------------
const graphRoot = new THREE.Group();
graphRoot.position.set(-7.8, 5.0, -2.0);
scene.add(graphRoot);

function mulberry32(a) {
  return function () {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const rand = mulberry32(20261130);
const clusters = [
  new THREE.Vector3(-1.35, 0.4, 0.3),
  new THREE.Vector3(1.15, 0.1, -0.55),
  new THREE.Vector3(0.0, -0.7, 1.2),
];
const nodePositions = [];
const nodeCount = 900;
for (let i = 0; i < nodeCount; i++) {
  const c = clusters[i % 3];
  const radius = 0.55 + rand() * 1.2;
  const theta = rand() * Math.PI * 2;
  const phi = Math.acos(2 * rand() - 1);
  nodePositions.push(new THREE.Vector3(
    c.x + radius * Math.sin(phi) * Math.cos(theta) * 1.5,
    c.y + radius * Math.cos(phi) * 0.9,
    c.z + radius * Math.sin(phi) * Math.sin(theta) * 1.5
  ));
}
// a handful of long-range links make the network feel real
for (let i = 0; i < 120; i++) {
  nodePositions.push(new THREE.Vector3((rand() - 0.5) * 4.8, (rand() - 0.5) * 2.4, (rand() - 0.5) * 4.8));
}

const nodeGeo = new THREE.SphereGeometry(0.038, 7, 7);
const nodeMat = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.92 });
const nodeMesh = new THREE.InstancedMesh(nodeGeo, nodeMat, nodePositions.length);
const dummy = new THREE.Object3D();
const normal = new THREE.Color(0x377f9b);
const hot = new THREE.Color(C.amber);
const alarm = new THREE.Color(C.red);
const suspectIndices = new Set();
for (let i = 0; i < 93; i++) suspectIndices.add(Math.floor(rand() * nodePositions.length));
nodePositions.forEach((p, i) => {
  dummy.position.copy(p);
  dummy.scale.setScalar(suspectIndices.has(i) ? 1.6 : 0.85 + rand() * 0.6);
  dummy.updateMatrix();
  nodeMesh.setMatrixAt(i, dummy.matrix);
  nodeMesh.setColorAt(i, suspectIndices.has(i) ? (rand() > 0.55 ? hot : alarm) : normal);
});
nodeMesh.instanceMatrix.needsUpdate = true;
nodeMesh.instanceColor.needsUpdate = true;
graphRoot.add(nodeMesh);

// edges: nearest-neighbor links + deliberate rings
const edgePositions = [];
const edgeColors = [];
const edgeColorNormal = new THREE.Color(0x1e6078);
const edgeColorHot = new THREE.Color(0x9b6d22);
for (let i = 0; i < nodePositions.length; i++) {
  const p = nodePositions[i];
  let links = 0;
  for (let j = i + 1; j < nodePositions.length && links < 3; j++) {
    const q = nodePositions[j];
    const d = p.distanceTo(q);
    if (d < 0.75) {
      edgePositions.push(p.x, p.y, p.z, q.x, q.y, q.z);
      const c = suspectIndices.has(i) || suspectIndices.has(j) ? edgeColorHot : edgeColorNormal;
      edgeColors.push(c.r, c.g, c.b, c.r, c.g, c.b);
      links++;
    }
  }
}
// explicit rings around cluster centers
for (const c of clusters) {
  for (let k = 0; k < 4; k++) {
    const rr = 0.65 + k * 0.42;
    const n = 12;
    for (let i = 0; i < n; i++) {
      const a = (i / n) * Math.PI * 2;
      const b = ((i + 1) / n) * Math.PI * 2;
      edgePositions.push(c.x + Math.cos(a) * rr, c.y + Math.sin(a * 2) * 0.15, c.z + Math.sin(a) * rr);
      edgePositions.push(c.x + Math.cos(b) * rr, c.y + Math.sin(b * 2) * 0.15, c.z + Math.sin(b) * rr);
      edgeColors.push(0.2, 0.55, 0.62, 0.2, 0.55, 0.62);
    }
  }
}
const edgeGeo = new THREE.BufferGeometry();
edgeGeo.setAttribute("position", new THREE.Float32BufferAttribute(edgePositions, 3));
edgeGeo.setAttribute("color", new THREE.Float32BufferAttribute(edgeColors, 3));
const edges = new THREE.LineSegments(edgeGeo, new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.28 }));
graphRoot.add(edges);

// visible "evidence" nodes as larger glowing beads
const evidenceGroup = new THREE.Group();
for (let i = 0; i < 16; i++) {
  const p = nodePositions[Math.floor(rand() * nodePositions.length)];
  const bead = new THREE.Mesh(new THREE.SphereGeometry(0.095, 10, 10), glow(i % 3 === 0 ? C.red : C.amber, 1.1));
  bead.position.copy(p);
  evidenceGroup.add(bead);
}
graphRoot.add(evidenceGroup);
const graphRing = new THREE.Mesh(new THREE.TorusGeometry(3.15, 0.014, 8, 96), additive(C.green, 0.48));
graphRing.rotation.x = Math.PI / 2;
graphRoot.add(graphRing);
const graphRing2 = new THREE.Mesh(new THREE.TorusGeometry(2.55, 0.008, 8, 96), additive(C.cyan, 0.3));
graphRing2.rotation.x = Math.PI / 3;
graphRoot.add(graphRing2);

// graph platform / label
const node3 = new THREE.Group();
node3.position.set(-7.8, 0, -2.0);
node3.add(base(2.7, C.green));
verticalBeam(node3, C.green, 4.5, 0.65);
scene.add(node3);

// ---------------------------------------------------------------------------
// labels
// ---------------------------------------------------------------------------
const labelLayer = labelRoot;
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
  labelLayer.appendChild(el);
  const item = { id, kind, title, info, pos, el };
  labels.push(item);
  return item;
}

// vertical light beam helper
function verticalBeam(parent, color, height = 4, radius = 0.55) {
  const m = new THREE.Mesh(
    new THREE.CylinderGeometry(radius, radius * 1.25, height, 16, 1, true),
    new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.035, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  m.position.y = height / 2;
  parent.add(m);
  return m;
}

// ---------------------------------------------------------------------------
// source: bank-flow ledger waterfall
// ---------------------------------------------------------------------------
function canvasTexture(draw, w = 1024, h = 680) {
  const canvas = document.createElement("canvas");
  canvas.width = w; canvas.height = h;
  const ctx = canvas.getContext("2d");
  draw(ctx, w, h);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

function ledgerTexture(title, count, accent, lines) {
  return canvasTexture((ctx, w, h) => {
    ctx.fillStyle = "rgba(2, 12, 20, 0.92)";
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = "rgba(61, 230, 209, 0.18)";
    ctx.lineWidth = 2;
    for (let y = 48; y < h; y += 54) {
      ctx.beginPath(); ctx.moveTo(42, y); ctx.lineTo(w - 42, y); ctx.stroke();
    }
    ctx.fillStyle = accent;
    ctx.font = "700 34px Microsoft YaHei";
    ctx.fillText(title, 42, 72);
    ctx.font = "700 68px Consolas, Microsoft YaHei";
    ctx.fillText(count, 42, 158);
    ctx.font = "18px Microsoft YaHei";
    ctx.fillStyle = "rgba(206, 235, 245, 0.72)";
    lines.forEach((ln, i) => ctx.fillText(ln, 42, 214 + i * 54));
    ctx.strokeStyle = accent;
    ctx.globalAlpha = 0.5;
    ctx.strokeRect(24, 24, w - 48, h - 48);
  });
}

const source = new THREE.Group();
source.position.set(-0.5, 0, 8.4);
source.add(base(2.25, C.cyan));
verticalBeam(source, C.cyan, 4.0, 0.7);
const ledgerGroup = new THREE.Group();
ledgerGroup.position.y = 2.7;
source.add(ledgerGroup);
const ledgerTex = ledgerTexture(
  "BANK FLOW / INGEST",
  "42,175",
  "#3de6d1",
  ["银行流水 · CSV 批次", "交易时间 / 金额 / 付款账号", "收款账号 / 摘要", "字段归一 · 去重 · 质量检查"]
);
for (let i = 0; i < 3; i++) {
  const body = new THREE.Mesh(
    new THREE.BoxGeometry(2.9, 1.95, 0.16),
    new THREE.MeshStandardMaterial({ color: 0x061621, metalness: 0.55, roughness: 0.35, emissive: 0x08222b, emissiveIntensity: 0.45 })
  );
  body.position.set((i - 1) * 0.24, i * 0.18, i * 0.12);
  body.rotation.y = -0.12 + i * 0.1;
  body.rotation.x = -0.04;
  ledgerGroup.add(body);

  const face = new THREE.Mesh(
    new THREE.PlaneGeometry(2.7, 1.8),
    new THREE.MeshBasicMaterial({ map: ledgerTex, transparent: true, opacity: 0.94, side: THREE.DoubleSide })
  );
  face.position.set(body.position.x, body.position.y, body.position.z + 0.085);
  face.rotation.copy(body.rotation);
  ledgerGroup.add(face);

  const frame = new THREE.LineSegments(
    new THREE.EdgesGeometry(new THREE.BoxGeometry(2.9, 1.95, 0.16)),
    new THREE.LineBasicMaterial({ color: C.cyan, transparent: true, opacity: 0.28 })
  );
  frame.position.copy(body.position);
  frame.rotation.copy(body.rotation);
  ledgerGroup.add(frame);
}
const ledgerParticles = [];
for (let i = 0; i < 64; i++) {
  const p = new THREE.Mesh(
    new THREE.BoxGeometry(0.018, 0.28, 0.012),
    new THREE.MeshBasicMaterial({ color: C.cyan, transparent: true, opacity: 0.35, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  p.userData = { off: Math.random(), speed: 0.08 + Math.random() * 0.12 };
  source.add(p);
  ledgerParticles.push(p);
}
const node1LabelAnchor = new THREE.Vector3();
labels.push(addLabel("source", "src", "源数据入口", "42,175 条 · CSV", new THREE.Vector3(-0.5, 4.4, 8.4),
  "数据从导入目录进入 Node1，先做字段归一、去重与质量检查。"));
scene.add(source);

// ---------------------------------------------------------------------------
// assets
// ---------------------------------------------------------------------------
const loader = new GLTFLoader();
const cache = new Map();
let loadedCount = 0;
let totalCount = 1;
function updateLoading(text) {
  loadingText.textContent = text;
  loadingFill.style.width = `${Math.min(95, (loadedCount / totalCount) * 100)}%`;
}
async function load(path) {
  if (cache.has(path)) return cache.get(path);
  const g = await loader.loadAsync(path);
  cache.set(path, g);
  loadedCount++;
  updateLoading(`加载资产 ${loadedCount}/${totalCount}`);
  return g;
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
function placeModel(gltf, x, z, height, rotY = 0, cast = true) {
  const wrapper = new THREE.Group();
  wrapper.position.set(x, 0, z);
  wrapper.rotation.y = rotY;
  const obj = gltf.scene.clone(true);
  fitObject(obj, height);
  obj.traverse((o) => {
    if (o.isMesh) {
      o.castShadow = cast;
      o.receiveShadow = true;
    }
  });
  wrapper.add(obj);
  scene.add(wrapper);
  return wrapper;
}

function tintRack(obj) {
  obj.traverse((o) => {
    if (!o.isMesh || !o.material) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    const out = mats.map((src) => {
      const m = src.clone();
      if (m.name && m.name.includes("led")) return m;
      if (m.color) m.color.setHex(0x516974);
      m.metalness = 0.72;
      m.roughness = 0.34;
      return m;
    });
    o.material = Array.isArray(o.material) ? out : out[0];
  });
  return obj;
}

function localModel(gltf, targetHeight) {
  const obj = gltf.scene.clone(true);
  fitObject(obj, targetHeight);
  obj.traverse((o) => {
    if (o.isMesh) {
      o.castShadow = true;
      o.receiveShadow = true;
      if (o.material) {
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        const cloned = mats.map((src) => {
          const mat = src.clone();
          if (mat.color) mat.color.multiplyScalar(0.58);
          if ("metalness" in mat) mat.metalness = Math.min(0.65, (mat.metalness ?? 0.2) + 0.1);
          if ("roughness" in mat) mat.roughness = Math.max(0.3, mat.roughness ?? 0.5);
          return mat;
        });
        o.material = Array.isArray(o.material) ? cloned : cloned[0];
      }
    }
  });
  return obj;
}

// load source/report/platform assets
totalCount = 4;
const [consoleGltf, rackGltf, gpuGltf, holoTableGltf] = await Promise.all([
  load("assets/control-console.glb"),
  load("assets/server-rack.glb"),
  load("assets/graphics-card.glb"),
  load("assets/holo-map-table.glb"),
]);

// Node1 command center: holo table + two consoles
const node1 = new THREE.Group();
node1.position.set(0, 0, 2.2);
node1.add(base(2.7, C.blue));
verticalBeam(node1, C.blue, 4.4, 0.7);
const holo = localModel(holoTableGltf, 1.6);
holo.position.set(0, 0.2, 0);
node1.add(holo);
const consoleA = localModel(consoleGltf, 1.05);
consoleA.position.set(2.5, 0, -0.2);
consoleA.rotation.y = -0.5;
node1.add(consoleA);
const consoleB = localModel(consoleGltf, 1.05);
consoleB.position.set(-2.5, 0, -0.2);
consoleB.rotation.y = 0.5;
node1.add(consoleB);
scene.add(node1);

// Node2 compute: server racks + floating GPU
const node2 = new THREE.Group();
node2.position.set(8.2, 0, -2.0);
node2.add(base(2.5, C.amber));
verticalBeam(node2, C.amber, 4.0, 0.8);
for (let i = 0; i < 4; i++) {
  const a = -0.7 + i * 0.47;
  const rack = tintRack(localModel(rackGltf, 2.2));
  rack.position.set(Math.cos(a) * 1.6, 0, Math.sin(a) * 0.9);
  rack.rotation.y = -a + Math.PI / 2;
  node2.add(rack);
}
const gpu = localModel(gpuGltf, 0.58);
gpu.position.set(0, 3.1, 0);
gpu.rotation.z = 0.1;
node2.add(gpu);
scene.add(node2);

// server room aisles: real racks, not decorative boxes
for (const side of [-1, 1]) {
  for (let i = 0; i < 7; i++) {
    const rack = tintRack(localModel(rackGltf, 2.0));
    rack.position.set(side * 10.9, 0, -7.5 + i * 2.25);
    rack.rotation.y = side * Math.PI / 2;
    scene.add(rack);
    const led = new THREE.PointLight(C.cyan, 0.18, 3.5, 2);
    led.position.set(side * 10.2, 1.4, -7.5 + i * 2.25);
    scene.add(led);
  }
}

const node2Rings = [];
for (let i = 0; i < 3; i++) {
  const r = new THREE.Mesh(new THREE.TorusGeometry(1.5 + i * 0.2, 0.012, 8, 96), additive(C.amber, 0.55 - i * 0.1));
  r.rotation.x = Math.PI / 2 + i * 0.18;
  r.position.y = 1.6 + i * 0.3;
  node2.add(r);
  node2Rings.push(r);
}

// labels for platforms
addLabel("n1", "n1", "NODE 1 / 总控", "TASK · QUEUE · REPORT", new THREE.Vector3(0, 4.35, 2.2),
  "Node1 总控：任务下发、Supervisor 调度、任务队列、报告汇总和节点状态。");
addLabel("n3", "n3", "NODE 3 / 图数据", "NEO4J · PANDAS · RULES", new THREE.Vector3(-7.8, 8.2, -2.0),
  "Node3 图分析：Neo4j 只读、pandas 明细、六个预设查询和证据导出。");
addLabel("n2", "n2", "NODE 2 / 算力", "GPU · OLLAMA · REPORT", new THREE.Vector3(8.2, 4.3, -2.0),
  "Node2 算力：真实服务器机柜、GPU、Ollama、报告生成和日志解读。");

// ---------------------------------------------------------------------------
// report dossier
// ---------------------------------------------------------------------------
function reportTexture(title, color, lines) {
  return canvasTexture((ctx, w, h) => {
    ctx.fillStyle = "rgba(3, 13, 21, 0.94)";
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = color;
    ctx.globalAlpha = 0.55;
    ctx.lineWidth = 2;
    ctx.strokeRect(20, 20, w - 40, h - 40);
    ctx.fillStyle = color;
    ctx.font = "700 38px Microsoft YaHei";
    ctx.fillText(title, 34, 72);
    ctx.globalAlpha = 1;
    ctx.font = "22px Microsoft YaHei";
    ctx.fillStyle = "#b8d6e4";
    lines.forEach((ln, i) => ctx.fillText(ln, 34, 138 + i * 50));
    ctx.fillStyle = color;
    ctx.globalAlpha = 0.4;
    for (let i = 0; i < 5; i++) ctx.fillRect(34, 420 + i * 24, 110 + Math.random() * 360, 3);
  }, 860, 560);
}

const report = new THREE.Group();
report.position.set(0, 0, -12.1);
report.add(base(2.5, C.amber));
verticalBeam(report, C.amber, 4.0, 0.8);
const reportCards = [];
const cardDefs = [
  ["资金网络特征", "#3de6d1", ["42,175 条流水", "3,492 个账户", "42,175 条转账边", "93 个可疑账户"]],
  ["重点账户", "#f4b84e", ["归集 10 个", "环链 12 条 / 51 户", "快进快出 37 个", "强证据 61 / 辅助 32"]],
  ["风险判断", "#ff6b7a", ["多层归集", "环形流转", "快进快出", "交叉印证"]],
  ["侦查建议", "#67e5a8", ["锁定核心账户", "追查环路节点", "核查卡农过渡", "固定证据链"]],
];
cardDefs.forEach((def, i) => {
  const tex = reportTexture(def[0], def[1], def[2]);
  const card = new THREE.Mesh(
    new THREE.PlaneGeometry(3.5, 2.15),
    new THREE.MeshBasicMaterial({ map: tex, transparent: true, side: THREE.DoubleSide, opacity: 0.96 })
  );
  card.position.set(i % 2 === 0 ? -1.7 : 1.7, i < 2 ? 2.35 : 4.35, 0.1);
  card.userData.baseY = card.position.y;
  card.rotation.y = 0;
  report.add(card);
  reportCards.push(card);
  const frame = new THREE.LineSegments(
    new THREE.EdgesGeometry(new THREE.PlaneGeometry(3.5, 2.15)),
    new THREE.LineBasicMaterial({ color: def[1], transparent: true, opacity: 0.5 })
  );
  frame.position.copy(card.position);
  frame.rotation.copy(card.rotation);
  report.add(frame);
});
const reportLabel = addLabel("report", "rep", "报告 / 证据归档", "REPORT · EVIDENCE JSON",
  new THREE.Vector3(0, 5.5, -12.1),
  "报告与 evidence 归档到 Node1；四段式报告，关键数字可回到 evidence JSON 复核。");
scene.add(report);

// ---------------------------------------------------------------------------
// data flow paths
// ---------------------------------------------------------------------------
const P = {
  source: new THREE.Vector3(-0.5, 3.0, 8.4),
  node1: new THREE.Vector3(0, 3.5, 2.2),
  graph: new THREE.Vector3(-7.8, 5.0, -2.0),
  node2: new THREE.Vector3(8.2, 3.2, -2.0),
  report: new THREE.Vector3(0, 3.2, -9.5),
};
const pathDefs = [
  { color: C.cyan, points: [P.source, new THREE.Vector3(-0.2, 5.4, 5.8), new THREE.Vector3(0.2, 5.2, 3.7), P.node1] },
  { color: C.green, points: [P.node1, new THREE.Vector3(-2.2, 5.8, 1.0), new THREE.Vector3(-5.2, 7.4, -0.6), P.graph] },
  { color: C.amber, points: [P.graph, new THREE.Vector3(-3.0, 7.8, -2.0), new THREE.Vector3(3.4, 7.8, -2.0), P.node2] },
  { color: C.amber, points: [P.node2, new THREE.Vector3(5.3, 4.8, -4.8), new THREE.Vector3(2.3, 3.8, -7.8), P.report] },
];
const flows = [];
const packets = [];
pathDefs.forEach((def, idx) => {
  const curve = new THREE.CatmullRomCurve3(def.points, false, "catmullrom", 0.5);
  const tube = new THREE.Mesh(
    new THREE.TubeGeometry(curve, 128, 0.02, 6, false),
    new THREE.MeshBasicMaterial({ color: def.color, transparent: true, opacity: 0.15, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  scene.add(tube);
  for (let i = 0; i < 10; i++) {
    const p = new THREE.Mesh(
      new THREE.SphereGeometry(0.065, 8, 8),
      new THREE.MeshBasicMaterial({ color: def.color, transparent: true, opacity: 0.2, blending: THREE.AdditiveBlending, depthWrite: false })
    );
    p.userData = { path: idx, offset: i / 10, speed: 0.035 + Math.random() * 0.02 };
    scene.add(p);
    packets.push(p);
  }
  flows.push({ curve, tube, index: idx });
});

// ---------------------------------------------------------------------------
// stage state
// ---------------------------------------------------------------------------
const stages = [
  { code: "STAGE 01 / INGEST", title: "原始流水接入", desc: "42,175 条银行流水进入 Node1，开始字段识别与质量检查。", target: "source", path: 0 },
  { code: "STAGE 02 / PARSE+GRAPH", title: "解析 / 图谱写入", desc: "Node1 统一五个字段，写入 Node3 Neo4j：3,492 个账户、42,175 条转账边。", target: "n1", path: 1 },
  { code: "STAGE 03 / GRAPH RULES", title: "图规则分析", desc: "Node3 在资金图上执行归集、环链、快进快出：10 / 12 / 37。", target: "n3", path: 2 },
  { code: "STAGE 04 / REPORT", title: "AI 研判报告", desc: "evidence 进入 Node2，本地 Qwen 生成四段式报告；约 33 秒、31 tok/s。", target: "n2", path: 2 },
  { code: "STAGE 05 / ARCHIVE", title: "证据归档 / 复核", desc: "报告与 evidence JSON 回到 Node1，形成可追溯、可复核的证据链。", target: "report", path: 3 },
];
let stageIndex = 0;
let playing = true;
let stageStart = performance.now();
let activePath = 0;
const STAGE_MS = 6200;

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
  activePath = s.path;
  stageStart = performance.now();
  if (pause) {
    playing = false;
    ui.play.textContent = "播放";
    controls.autoRotate = false;
  }
  ui.stageButtons.forEach((b, i) => b.classList.toggle("active", i === stageIndex));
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
  camera.position.set(16, 10, 22);
  controls.target.set(0, 3.0, 0);
  controls.update();
});
ui.full.addEventListener("click", () => {
  if (!document.fullscreenElement) document.documentElement.requestFullscreen?.();
  else document.exitFullscreen?.();
});

// ---------------------------------------------------------------------------
// label projection
// ---------------------------------------------------------------------------
const projected = new THREE.Vector3();
function updateLabels() {
  for (const l of labels) {
    projected.copy(l.pos).project(camera);
    const visible = projected.z > -1 && projected.z < 1 && projected.x > -1.12 && projected.x < 1.12;
    l.el.style.visibility = visible ? "visible" : "hidden";
    l.el.style.left = `${(projected.x * 0.5 + 0.5) * innerWidth}px`;
    l.el.style.top = `${(-projected.y * 0.5 + 0.5) * innerHeight}px`;
  }
}

// ---------------------------------------------------------------------------
// animation
// ---------------------------------------------------------------------------
const clock = new THREE.Clock();
let time = 0;
const tmpV = new THREE.Vector3();

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);
  time += dt;

  if (playing && performance.now() - stageStart > STAGE_MS) setStage(stageIndex + 1);
  const progress = Math.min((performance.now() - stageStart) / STAGE_MS, 1);
  ui.progressFill.style.width = `${progress * 100}%`;

  for (const p of packets) {
    const path = flows[p.userData.path];
    const u = (p.userData.offset + time * p.userData.speed) % 1;
    p.position.copy(path.curve.getPointAt(u));
    const active = p.userData.path === activePath;
    p.material.opacity = active ? 1 : 0.12;
    p.scale.setScalar(active ? 1.1 : 0.55);
  }
  flows.forEach((f) => {
    f.tube.material.opacity = f.index === activePath ? 0.42 : 0.1;
  });

  graphRoot.rotation.y += dt * 0.1;
  graphRoot.rotation.z = Math.sin(time * 0.15) * 0.025;
  evidenceGroup.children.forEach((b, i) => {
    b.scale.setScalar(1 + Math.sin(time * 2.2 + i) * 0.22);
  });
  graphRing.rotation.z += dt * 0.06;
  graphRing2.rotation.z -= dt * 0.025;

  ledgerGroup.rotation.y = Math.sin(time * 0.25) * 0.08;
  ledgerParticles.forEach((p, i) => {
    const d = p.userData;
    const y = 3.9 - ((time * d.speed + d.off) % 1) * 2.4;
    p.position.set((Math.random() - 0.5) * 0.8 + Math.sin(i) * 0.4, y, 0.7);
    p.material.opacity = 0.18 + 0.2 * (0.5 + 0.5 * Math.sin(time * 1.8 + i));
  });

  node2Rings.forEach((r, i) => {
    r.rotation.z += dt * (0.18 + i * 0.05);
  });
  if (gpu) {
    gpu.rotation.y += dt * 0.6;
    gpu.position.y = 3.1 + Math.sin(time * 1.6) * 0.06;
  }

  reportCards.forEach((card, i) => {
    card.position.y = (card.userData.baseY ?? 2.75) + Math.sin(time * 1.2 + i) * 0.03;
  });

  labels.forEach((l) => {
    l.el.classList.toggle("active", l.id === stages[stageIndex].target);
  });

  if (stages[stageIndex].target === "n3") {
    graphRoot.scale.lerp(tmpV.set(1.035, 1.035, 1.035), 0.04);
  } else {
    graphRoot.scale.lerp(tmpV.set(1, 1, 1), 0.04);
  }
  source.scale.lerp(tmpV.set(stages[stageIndex].target === "source" ? 1.025 : 1, stages[stageIndex].target === "source" ? 1.025 : 1, stages[stageIndex].target === "source" ? 1.025 : 1), 0.05);
  report.scale.lerp(tmpV.set(stages[stageIndex].target === "report" ? 1.04 : 1, stages[stageIndex].target === "report" ? 1.04 : 1, stages[stageIndex].target === "report" ? 1.04 : 1), 0.05);

  dust.rotation.y += dt * 0.0015;
  controls.update();
  composer.render();
  updateLabels();
}

setStage(0);
setDetail("原始流水接入", "42,175 条流水进入导入目录，Node1 开始建任务。");
updateLabels();
loadingFill.style.width = "100%";
loadingText.textContent = "数字孪生已就绪";
setTimeout(() => loading.classList.add("hide"), 450);
animate();

addEventListener("resize", () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
  composer.setSize(innerWidth, innerHeight);
  bloom.resolution.set(innerWidth, innerHeight);
  updateLabels();
});











