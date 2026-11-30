import * as THREE from "three";
import { OrbitControls } from "./vendor/jsm/controls/OrbitControls.js";
import { GLTFLoader } from "./vendor/jsm/loaders/GLTFLoader.js";
import { EffectComposer } from "./vendor/jsm/postprocessing/EffectComposer.js";
import { RenderPass } from "./vendor/jsm/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "./vendor/jsm/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "./vendor/jsm/postprocessing/OutputPass.js";

const C = { bg: 0x02070d, cyan: 0x3de6d1, blue: 0x4b9dff, amber: 0xf4b84e, green: 0x67e5a8, red: 0xff6b7a };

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

const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
renderer.setPixelRatio(Math.min(devicePixelRatio, 1.8));
renderer.setSize(innerWidth, innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 0.94;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
stageRoot.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.fog = new THREE.FogExp2(0x031019, 0.014);
const camera = new THREE.PerspectiveCamera(38, innerWidth / innerHeight, 0.1, 160);
camera.position.set(16.5, 12.0, 26.0);
const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0, 3.4, 0);
controls.enableDamping = true;
controls.dampingFactor = 0.055;
controls.minDistance = 12;
controls.maxDistance = 46;
controls.maxPolarAngle = Math.PI * 0.47;
controls.enablePan = false;
controls.autoRotate = true;
controls.autoRotateSpeed = 0.1;

const composer = new EffectComposer(renderer);
composer.setSize(innerWidth, innerHeight);
composer.addPass(new RenderPass(scene, camera));
const bloom = new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.3, 0.46, 0.92);
composer.addPass(bloom);
composer.addPass(new OutputPass());

// ---------------------------------------------------------------------------
// data hall atmosphere
// ---------------------------------------------------------------------------
const sky = new THREE.Mesh(
  new THREE.SphereGeometry(90, 40, 24),
  new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    vertexShader: `varying vec3 vP; void main(){vP=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}`,
    fragmentShader: `varying vec3 vP; void main(){
      vec3 n=normalize(vP);
      float h=clamp(n.y*.5+.5,0.,1.);
      vec3 low=vec3(.002,.014,.024);
      vec3 mid=vec3(.002,.055,.078);
      vec3 high=vec3(.001,.005,.012);
      vec3 col=mix(low,mid,smoothstep(.18,.65,h));
      col=mix(col,high,smoothstep(.68,.98,h));
      float glow=pow(max(0.,1.-abs(n.y-.03)*4.6),8.0)*.06;
      col+=vec3(0.,.5,.58)*glow;
      gl_FragColor=vec4(col,1.);
    }`,
  })
);
scene.add(sky);

const starsGeo = new THREE.BufferGeometry();
const starN = 900;
const starPos = new Float32Array(starN * 3);
for (let i = 0; i < starN; i++) {
  const r = 30 + Math.random() * 55;
  const th = Math.random() * Math.PI * 2;
  const ph = Math.acos(2 * Math.random() - 1);
  starPos[i * 3] = r * Math.sin(ph) * Math.cos(th);
  starPos[i * 3 + 1] = Math.abs(r * Math.cos(ph)) * 0.6;
  starPos[i * 3 + 2] = r * Math.sin(ph) * Math.sin(th);
}
starsGeo.setAttribute("position", new THREE.BufferAttribute(starPos, 3));
scene.add(new THREE.Points(starsGeo, new THREE.PointsMaterial({
  color: 0x4aa8c0, size: 0.04, transparent: true, opacity: 0.45, blending: THREE.AdditiveBlending, depthWrite: false,
})));

scene.add(new THREE.HemisphereLight(0x8bd7ea, 0x01050a, 0.7));
const key = new THREE.DirectionalLight(0xe4f8ff, 1.5);
key.position.set(7, 24, 14);
key.castShadow = true;
key.shadow.mapSize.set(2048, 2048);
key.shadow.camera.left = -30;
key.shadow.camera.right = 30;
key.shadow.camera.top = 30;
key.shadow.camera.bottom = -30;
key.shadow.camera.near = 1;
key.shadow.camera.far = 80;
key.shadow.bias = -0.0002;
scene.add(key);
const rim = new THREE.DirectionalLight(0x2f7bff, 1.1);
rim.position.set(-18, 12, -14);
scene.add(rim);
const warm = new THREE.PointLight(0xffb35a, 1.0, 25, 2);
warm.position.set(9, 4, 3);
scene.add(warm);

// ---------------------------------------------------------------------------
// raised floor, cable trays, open hall
// ---------------------------------------------------------------------------
const floor = new THREE.Mesh(
  new THREE.PlaneGeometry(44, 32),
  new THREE.MeshPhysicalMaterial({ color: 0x020a11, metalness: 0.55, roughness: 0.42, clearcoat: 0.4, clearcoatRoughness: 0.35 })
);
floor.rotation.x = -Math.PI / 2;
floor.position.y = -0.03;
floor.receiveShadow = true;
scene.add(floor);

const grid = new THREE.GridHelper(42, 42, 0x0a2e3c, 0x051823);
grid.position.y = 0.015;
grid.material.transparent = true;
grid.material.opacity = 0.34;
scene.add(grid);

// floor tile accent strips
for (const z of [-7.2, 7.2]) {
  const strip = new THREE.Mesh(new THREE.PlaneGeometry(34, 0.06), new THREE.MeshBasicMaterial({
    color: 0x1a7082, transparent: true, opacity: 0.22, blending: THREE.AdditiveBlending, depthWrite: false,
  }));
  strip.rotation.x = -Math.PI / 2;
  strip.position.set(0, 0.03, z);
  scene.add(strip);
}
// cable trays along the floor
for (const z of [-4.4, 4.4]) {
  const tray = new THREE.Mesh(new THREE.BoxGeometry(32, 0.12, 0.6), new THREE.MeshStandardMaterial({
    color: 0x07141d, metalness: 0.8, roughness: 0.3,
  }));
  tray.position.set(0, 0.26, z);
  tray.receiveShadow = true;
  scene.add(tray);
  const glow = new THREE.Mesh(new THREE.BoxGeometry(31, 0.02, 0.05), new THREE.MeshBasicMaterial({
    color: C.cyan, transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending,
  }));
  glow.position.set(0, 0.33, z);
  scene.add(glow);
}

// overhead cable trays and light rig
for (const z of [-4.4, 4.4]) {
  const tray = new THREE.Mesh(new THREE.BoxGeometry(32, 0.1, 0.5), new THREE.MeshStandardMaterial({
    color: 0x07141d, metalness: 0.85, roughness: 0.3,
  }));
  tray.position.set(0, 5.3, z);
  scene.add(tray);
  for (let i = 0; i < 7; i++) {
    const x = -13 + i * 4.4;
    const lamp = new THREE.Mesh(new THREE.BoxGeometry(1.0, 0.04, 0.12), new THREE.MeshBasicMaterial({
      color: C.cyan, transparent: true, opacity: 0.75,
    }));
    lamp.position.set(x, 5.22, z);
    scene.add(lamp);
  }
}
for (let i = 0; i < 4; i++) {
  const beam = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.12, 9.2), new THREE.MeshStandardMaterial({
    color: 0x07141d, metalness: 0.85, roughness: 0.3,
  }));
  beam.position.set(-12 + i * 8, 5.3, 0);
  scene.add(beam);
}

// background server rack rows — depth, no walls
function rackRow(n, z, x0, gap, height, tint) {
  const list = [];
  for (let i = 0; i < n; i++) {
    const g = new THREE.Group();
    g.position.set(x0 + i * gap, 0, z);
    list.push(g);
  }
  return list;
}

// ---------------------------------------------------------------------------
// helpers / assets
// ---------------------------------------------------------------------------
const loader = new GLTFLoader();
let loaded = 0;
const total = 4;
function load(path) {
  return loader.loadAsync(path).then((g) => {
    loaded++;
    loadingFill.style.width = `${(loaded / total) * 100}%`;
    loadingText.textContent = `加载设备资产 ${loaded}/${total}`;
    return g;
  });
}
function fit(obj, height) {
  obj.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(obj);
  const size = box.getSize(new THREE.Vector3());
  obj.scale.setScalar(height / Math.max(size.y, 0.01));
  obj.updateMatrixWorld(true);
  const b2 = new THREE.Box3().setFromObject(obj);
  const c = b2.getCenter(new THREE.Vector3());
  obj.position.x -= c.x;
  obj.position.z -= c.z;
  obj.position.y -= b2.min.y;
  return obj;
}
function darken(obj, tint = 0.7) {
  obj.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = true;
    o.receiveShadow = true;
    if (!o.material) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    const out = mats.map((src) => {
      const m = src.clone();
      if (m.name && m.name.includes("led")) return m;
      if (m.color) m.color.multiplyScalar(tint);
      if ("metalness" in m) m.metalness = Math.min(0.72, (m.metalness ?? 0.2) + 0.12);
      if ("roughness" in m) m.roughness = Math.max(0.3, m.roughness ?? 0.5);
      return m;
    });
    o.material = Array.isArray(o.material) ? out : out[0];
  });
  return obj;
}
function model(gltf, height, tint = 0.72) {
  const o = gltf.scene.clone(true);
  fit(o, height);
  return darken(o, tint);
}

const [rackGltf, consoleGltf, gpuGltf, holoGltf] = await Promise.all([
  load("assets/server-rack.glb"),
  load("assets/control-console.glb"),
  load("assets/graphics-card.glb"),
  load("assets/holo-map-table.glb"),
]);

// background aisle racks
for (let i = 0; i < 10; i++) {
  const r = model(rackGltf, 2.0, 0.45);
  r.position.set(-13.5 + i * 3.0, 0, -8.0);
  scene.add(r);
}
for (let i = 0; i < 7; i++) {
  const r = model(rackGltf, 1.9, 0.4);
  r.position.set(-11 + i * 3.6, 0, -11.6);
  scene.add(r);
}
// pipes / conduits above the back racks
for (const y of [4.0, 4.3]) {
  const pipe = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 28, 8), new THREE.MeshStandardMaterial({
    color: 0x0a202b, metalness: 0.8, roughness: 0.35,
  }));
  pipe.rotation.z = Math.PI / 2;
  pipe.position.set(0, y, -7.4);
  scene.add(pipe);
}

// ---------------------------------------------------------------------------
// central fund graph above Node3
// ---------------------------------------------------------------------------
const graphRoot = new THREE.Group();
graphRoot.position.set(0, 6.1, 0);
scene.add(graphRoot);
const orbit = new THREE.Group();
graphRoot.add(orbit);
function rng(seed) {
  return function () {
    seed |= 0; seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const rand = rng(20261130);
const centers = [new THREE.Vector3(-1.4, 0.35, 0.1), new THREE.Vector3(1.25, 0.15, -0.5), new THREE.Vector3(0, -0.55, 1.2)];
const positions = [];
for (let i = 0; i < 1100; i++) {
  const c = centers[i % 3];
  const rr = 0.4 + rand() * 1.2;
  const th = rand() * Math.PI * 2;
  const ph = Math.acos(2 * rand() - 1);
  positions.push(new THREE.Vector3(
    c.x + rr * Math.sin(ph) * Math.cos(th) * 1.55,
    c.y + rr * Math.cos(ph) * 0.9,
    c.z + rr * Math.sin(ph) * Math.sin(th) * 1.55
  ));
}
for (let i = 0; i < 130; i++) positions.push(new THREE.Vector3((rand() - 0.5) * 5.0, (rand() - 0.5) * 2.5, (rand() - 0.5) * 5.0));
const suspects = new Set();
while (suspects.size < 93) suspects.add(Math.floor(rand() * positions.length));
const inst = new THREE.InstancedMesh(
  new THREE.SphereGeometry(0.038, 7, 7),
  new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.95 }),
  positions.length
);
const dummy = new THREE.Object3D();
positions.forEach((p, i) => {
  dummy.position.copy(p);
  dummy.scale.setScalar(suspects.has(i) ? 1.65 : 0.75 + rand() * 0.5);
  dummy.updateMatrix();
  inst.setMatrixAt(i, dummy.matrix);
  inst.setColorAt(i, suspects.has(i) ? new THREE.Color(rand() > 0.5 ? C.amber : C.red) : new THREE.Color(0x389bb8));
});
inst.instanceMatrix.needsUpdate = true;
inst.instanceColor.needsUpdate = true;
orbit.add(inst);
const ep = [];
for (let i = 0; i < positions.length; i++) {
  const p = positions[i];
  let n = 0;
  for (let j = i + 1; j < positions.length && n < 3; j++) {
    const q = positions[j];
    if (p.distanceTo(q) < 0.74) { ep.push(p.x, p.y, p.z, q.x, q.y, q.z); n++; }
  }
}
const eg = new THREE.BufferGeometry();
eg.setAttribute("position", new THREE.Float32BufferAttribute(ep, 3));
orbit.add(new THREE.LineSegments(eg, new THREE.LineBasicMaterial({
  color: 0x1f758a, transparent: true, opacity: 0.38, blending: THREE.AdditiveBlending,
})));
const halo = new THREE.Mesh(new THREE.TorusGeometry(3.3, 0.012, 8, 96), new THREE.MeshBasicMaterial({
  color: C.green, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending,
}));
halo.rotation.x = Math.PI / 2;
orbit.add(halo);
const graphBeam = new THREE.Mesh(new THREE.CylinderGeometry(0.35, 2.4, 5.4, 20, 1, true), new THREE.MeshBasicMaterial({
  color: C.green, transparent: true, opacity: 0.025, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false,
}));
graphBeam.position.y = -2.7;
graphRoot.add(graphBeam);

// ---------------------------------------------------------------------------
// three real machines + source/archive
// ---------------------------------------------------------------------------
function basePlate(x, z, color, radius = 2.6) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  const disc = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius * 1.04, 0.18, 48), new THREE.MeshPhysicalMaterial({
    color: 0x06131c, metalness: 0.78, roughness: 0.25, clearcoat: 0.7,
  }));
  disc.position.y = 0.09;
  disc.receiveShadow = true;
  g.add(disc);
  const ring = new THREE.Mesh(new THREE.TorusGeometry(radius + 0.12, 0.018, 8, 80), new THREE.MeshBasicMaterial({
    color, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending,
  }));
  ring.rotation.x = Math.PI / 2;
  ring.position.y = 0.2;
  g.add(ring);
  scene.add(g);
  return g;
}

// Source: data intake workstation (rack + console + feed screen)
const source = new THREE.Group();
source.position.set(-12.0, 0, 5.0);
scene.add(source);
basePlate(-12.0, 5.0, C.cyan);
const srcRack = model(rackGltf, 2.2, 0.62);
srcRack.position.set(-0.8, 0, 0.35);
srcRack.rotation.y = 0.35;
source.add(srcRack);
const srcConsole = model(consoleGltf, 1.0, 0.72);
srcConsole.position.set(1.25, 0, -0.55);
srcConsole.rotation.y = -0.5;
source.add(srcConsole);
const srcScreenCanvas = document.createElement("canvas");
srcScreenCanvas.width = 900; srcScreenCanvas.height = 420;
const sctx = srcScreenCanvas.getContext("2d");
sctx.fillStyle = "rgba(2,12,20,.96)"; sctx.fillRect(0, 0, 900, 420);
sctx.strokeStyle = C.cyan; sctx.globalAlpha = .55; sctx.lineWidth = 2; sctx.strokeRect(10, 10, 880, 400);
sctx.globalAlpha = 1; sctx.fillStyle = "#3de6d1"; sctx.font = "700 34px Consolas"; sctx.fillText("SOURCE / CSV INGEST", 28, 58);
sctx.font = "700 82px Consolas"; sctx.fillText("42,175", 28, 158);
sctx.font = "700 24px Microsoft YaHei"; sctx.fillStyle = "#d8f3f7"; sctx.fillText("银行流水 · 字段归一 · 去重", 28, 214);
sctx.fillStyle = "#6b9aaa"; sctx.font = "18px Microsoft YaHei";
["交易时间 / 金额 / 付款账号", "收款账号 / 摘要", "批次 2026-11-30", "导入 Node1"].forEach((t, i) => sctx.fillText(t, 30, 270 + i * 34));
const srcTex = new THREE.CanvasTexture(srcScreenCanvas); srcTex.colorSpace = THREE.SRGBColorSpace;
const srcScreen = new THREE.Mesh(new THREE.PlaneGeometry(2.8, 1.3), new THREE.MeshBasicMaterial({ map: srcTex, transparent: true, side: THREE.DoubleSide }));
srcScreen.position.set(0.15, 2.35, 0.15);
srcScreen.rotation.y = -0.15;
source.add(srcScreen);
const srcGlow = new THREE.PointLight(C.cyan, 0.75, 8, 2);
srcGlow.position.set(0.25, 1.4, 0.2);
source.add(srcGlow);

// Node1: two racks + control console + holo table
const node1 = new THREE.Group();
node1.position.set(-6.0, 0, 2.0);
scene.add(node1);
basePlate(-6.0, 2.0, C.blue);
for (const [dx, dz, ry] of [[-1.05, 0.55, 0.1], [-1.05, -1.55, 0.1]]) {
  const r = model(rackGltf, 2.35, 0.72);
  r.position.set(-7.05, 0, 2.55 + dz);
  r.rotation.y = 0.1;
  scene.add(r);
}
const c1 = model(consoleGltf, 0.95, 0.75);
c1.position.set(1.0, 0, 0.35);
c1.rotation.y = -0.5;
node1.add(c1);
const holo = model(holoGltf, 1.15, 0.78);
holo.position.set(1.05, 0.2, -0.6);
node1.add(holo);
const n1Light = new THREE.PointLight(C.blue, 0.7, 8, 2);
n1Light.position.set(0.8, 1.5, 0.2);
node1.add(n1Light);

// Node2: three racks + GPU mounted on top
const node2 = new THREE.Group();
node2.position.set(6.0, 0, 2.0);
scene.add(node2);
basePlate(6.0, 2.0, C.amber);
for (let i = 0; i < 3; i++) {
  const r = model(rackGltf, 2.2 - i * 0.08, 0.65);
  r.position.set(6.35, 0, 2.55 - i * 1.15);
  r.rotation.y = -0.12;
  scene.add(r);
}
const gpu = model(gpuGltf, 0.65, 0.85);
gpu.position.set(5.9, 2.65, 1.9);
gpu.rotation.z = 0.08;
node2.add(gpu);
const cool = [];
for (let i = 0; i < 2; i++) {
  const r = new THREE.Mesh(new THREE.TorusGeometry(1.25 + i * 0.16, 0.012, 8, 80), new THREE.MeshBasicMaterial({
    color: C.amber, transparent: true, opacity: 0.5 - i * 0.12, blending: THREE.AdditiveBlending,
  }));
  r.rotation.x = Math.PI / 2;
  r.position.y = 1.4 + i * 0.3;
  node2.add(r);
  cool.push(r);
}
const n2Light = new THREE.PointLight(C.amber, 0.7, 8, 2);
n2Light.position.set(5.9, 1.5, 2.0);
node2.add(n2Light);

// Node3: database racks + graph overhead
const node3 = new THREE.Group();
node3.position.set(0, 0, 0);
scene.add(node3);
basePlate(0, 0, C.green, 2.9);
for (const [x, z, ry] of [[-1.0, -0.55, 0.15], [1.0, -0.55, -0.15]]) {
  const r = model(rackGltf, 2.55, 0.55);
  r.position.set(x, 0, z);
  r.rotation.y = ry;
  scene.add(r);
}
const n3Light = new THREE.PointLight(C.green, 0.8, 9, 2);
n3Light.position.set(0, 2.4, 0);
node3.add(n3Light);

// Archive: two racks + four evidence panels
const archive = new THREE.Group();
archive.position.set(12.0, 0, 5.0);
scene.add(archive);
basePlate(12.0, 5.0, C.red);
for (const [dx, dz] of [[-0.9, 0.45], [0.9, 0.45]]) {
  const r = model(rackGltf, 2.1, 0.55);
  r.position.set(12.0 + dx, 0, 5.0 + dz);
  r.rotation.y = 0;
  scene.add(r);
}
function evidenceTexture(title, color, lines) {
  const canvas = document.createElement("canvas");
  canvas.width = 640; canvas.height = 420;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "rgba(3,10,16,.97)"; ctx.fillRect(0, 0, 640, 420);
  ctx.strokeStyle = color; ctx.globalAlpha = 0.7; ctx.lineWidth = 2; ctx.strokeRect(10, 10, 620, 400);
  ctx.globalAlpha = 1; ctx.fillStyle = color; ctx.font = "700 30px Microsoft YaHei"; ctx.fillText(title, 24, 54);
  ctx.fillStyle = "#bddce8"; ctx.font = "20px Microsoft YaHei";
  lines.forEach((l, i) => ctx.fillText(l, 26, 118 + i * 46));
  ctx.globalAlpha = 0.24;
  for (let i = 0; i < 5; i++) ctx.fillRect(26, 290 + i * 16, 110 + Math.random() * 330, 2);
  const tex = new THREE.CanvasTexture(canvas); tex.colorSpace = THREE.SRGBColorSpace; return tex;
}
const evTex = [
  evidenceTexture("资金网络", "#3de6d1", ["42,175 条流水", "3,492 个账户", "93 个可疑"]),
  evidenceTexture("重点账户", "#f4b84e", ["归集 10 个", "环链 12 条", "快进快出 37"]),
  evidenceTexture("风险判断", "#ff6b7a", ["多层归集", "环环相扣", "交叉印证"]),
  evidenceTexture("侦查建议", "#67e5a8", ["锁定核心", "追查环路", "固定证据"]),
];
const evPanels = [];
for (let i = 0; i < 4; i++) {
  const p = new THREE.Mesh(new THREE.PlaneGeometry(1.35, 0.9), new THREE.MeshBasicMaterial({
    map: evTex[i], transparent: true, opacity: 0.96, side: THREE.DoubleSide,
  }));
  p.position.set(i % 2 === 0 ? -0.65 : 0.65, i < 2 ? 1.45 : 2.5, 1.2);
  archive.add(p);
  evPanels.push(p);
}
const evLight = new THREE.PointLight(C.red, 0.6, 7, 2);
evLight.position.set(0, 1.6, 1.0);
archive.add(evLight);

// ---------------------------------------------------------------------------
// physical data cables: source → n1 → n3 → n2 → archive
// ---------------------------------------------------------------------------
const cablePts = [
  new THREE.Vector3(-11.8, 0.5, 4.7),
  new THREE.Vector3(-8.5, 0.35, 3.4),
  new THREE.Vector3(-6.0, 0.4, 2.0),
  new THREE.Vector3(-3.0, 0.35, 0.9),
  new THREE.Vector3(0, 0.4, 0),
  new THREE.Vector3(3.0, 0.35, 0.9),
  new THREE.Vector3(6.0, 0.4, 2.0),
  new THREE.Vector3(9.0, 0.35, 3.4),
  new THREE.Vector3(11.8, 0.5, 4.7),
];
const cableCurve = new THREE.CatmullRomCurve3(cablePts, false, "catmullrom", 0.4);
const cable = new THREE.Mesh(new THREE.TubeGeometry(cableCurve, 180, 0.055, 6, false), new THREE.MeshStandardMaterial({
  color: 0x07131c, metalness: 0.6, roughness: 0.4,
}));
cable.castShadow = true;
scene.add(cable);
const cableGlow = new THREE.Mesh(new THREE.TubeGeometry(cableCurve, 180, 0.012, 6, false), new THREE.MeshBasicMaterial({
  color: C.cyan, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending,
}));
cableGlow.position.y = 0.02;
scene.add(cableGlow);
const cablePackets = [];
for (let i = 0; i < 20; i++) {
  const p = new THREE.Mesh(new THREE.SphereGeometry(0.05, 7, 7), new THREE.MeshBasicMaterial({
    color: i % 4 === 0 ? C.amber : C.cyan, transparent: true, opacity: 0.2, blending: THREE.AdditiveBlending,
  }));
  p.userData = { off: i / 20, speed: 0.045 + Math.random() * 0.02 };
  scene.add(p);
  cablePackets.push(p);
}

// data center ceiling / cable bundles
for (let i = 0; i < 5; i++) {
  const x = -12 + i * 6;
  const hanger = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 1.4, 6), new THREE.MeshStandardMaterial({ color: 0x0b2630, metalness: 0.8, roughness: 0.35 }));
  hanger.position.set(x, 6.0, 0);
  scene.add(hanger);
}
const ceilingGlow = new THREE.Mesh(new THREE.BoxGeometry(30, 0.04, 0.1), new THREE.MeshBasicMaterial({
  color: C.cyan, transparent: true, opacity: 0.55,
}));
ceilingGlow.position.set(0, 6.7, 0);
scene.add(ceilingGlow);

// ---------------------------------------------------------------------------
// floating dust / sparks
// ---------------------------------------------------------------------------
const sparks = [];
for (let i = 0; i < 90; i++) {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(0.12, 0.04), new THREE.MeshBasicMaterial({
    color: i % 4 === 0 ? C.amber : C.cyan, transparent: true, opacity: 0.18 + Math.random() * 0.25,
    blending: THREE.AdditiveBlending, side: THREE.DoubleSide, depthWrite: false,
  }));
  m.userData = { x: -15 + Math.random() * 30, y: 0.8 + Math.random() * 5.5, z: -2 + Math.random() * 12, phase: Math.random() * Math.PI * 2, speed: 0.15 + Math.random() * 0.3 };
  scene.add(m);
  sparks.push(m);
}

// ---------------------------------------------------------------------------
// labels
// ---------------------------------------------------------------------------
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
  labels.push({ id, kind, title, info, pos, el });
}
addLabel("source", "src", "源数据入口", "42,175 条 · CSV", new THREE.Vector3(-12.0, 4.5, 5.0),
  "银行流水从导入目录进入 Node1，做字段归一、去重和质量检查。");
addLabel("n1", "n1", "NODE 1 / 总控", "TASK · QUEUE · REPORT", new THREE.Vector3(-6.0, 3.4, 2.0),
  "Node1 总控：任务下发、Supervisor 调度、任务队列、报告汇总和节点状态。");
addLabel("n3", "n3", "NODE 3 / 图数据", "NEO4J · PANDAS · RULES", new THREE.Vector3(0, 9.2, 0),
  "Node3 图分析：3,492 个账户、42,175 条边，执行归集、环链、快进快出规则。");
addLabel("n2", "n2", "NODE 2 / 算力", "GPU · OLLAMA · REPORT", new THREE.Vector3(6.0, 3.4, 2.0),
  "Node2 算力：服务器机柜、GPU、Ollama 本地报告和日志解读。");
addLabel("report", "rep", "报告 / 证据归档", "REPORT · EVIDENCE JSON", new THREE.Vector3(12.0, 4.2, 5.0),
  "报告与 evidence 归档到 Node1；四块证据面板对应网络、账户、判断、建议。");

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
const STAGE_MS = 7000;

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
  camera.position.set(16.5, 12.0, 26.0);
  controls.target.set(0, 3.4, 0);
  controls.update();
});
ui.full.addEventListener("click", () => {
  if (!document.fullscreenElement) document.documentElement.requestFullscreen?.();
  else document.exitFullscreen?.();
});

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

  cablePackets.forEach((p) => {
    const u = (p.userData.off + time * p.userData.speed) % 1;
    const pos = cableCurve.getPointAt(u);
    p.position.set(pos.x, pos.y + 0.12, pos.z);
    p.material.opacity = 0.85;
  });

  orbit.rotation.y += dt * 0.11;
  halo.rotation.z += dt * 0.04;
  cool.forEach((r, i) => { r.rotation.z += dt * (0.22 + i * 0.05); });
  gpu.rotation.y += dt * 0.55;
  gpu.position.y = 2.65 + Math.sin(time * 1.6) * 0.05;
  evPanels.forEach((p, i) => { p.position.y = (i < 2 ? 1.5 : 2.55) + Math.sin(time * 1.1 + i) * 0.03; });
  sparks.forEach((s) => {
    const d = s.userData;
    s.position.set(d.x + Math.sin(time * 0.3 + d.phase) * 0.3, d.y + Math.sin(time * d.speed + d.phase) * 0.2, d.z);
    s.rotation.y = time * 0.2 + d.phase;
  });

  graphRoot.scale.lerp(tmpV.set(stage.target === "n3" ? 1.035 : 1, stage.target === "n3" ? 1.035 : 1, stage.target === "n3" ? 1.035 : 1), 0.04);
  node1.scale.lerp(tmpV.set(stage.target === "n1" ? 1.025 : 1, stage.target === "n1" ? 1.025 : 1, stage.target === "n1" ? 1.025 : 1), 0.05);
  node2.scale.lerp(tmpV.set(stage.target === "n2" ? 1.025 : 1, stage.target === "n2" ? 1.025 : 1, stage.target === "n2" ? 1.025 : 1), 0.05);
  source.scale.lerp(tmpV.set(stage.target === "source" ? 1.025 : 1, stage.target === "source" ? 1.025 : 1, stage.target === "source" ? 1.025 : 1), 0.05);
  archive.scale.lerp(tmpV.set(stage.target === "report" ? 1.025 : 1, stage.target === "report" ? 1.025 : 1, stage.target === "report" ? 1.025 : 1), 0.05);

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

