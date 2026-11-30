import * as THREE from "three";
import { OrbitControls } from "./vendor/jsm/controls/OrbitControls.js";
import { EffectComposer } from "./vendor/jsm/postprocessing/EffectComposer.js";
import { RenderPass } from "./vendor/jsm/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "./vendor/jsm/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "./vendor/jsm/postprocessing/OutputPass.js";

// ---------------------------------------------------------------------------
// palette / dom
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
// renderer / camera
// ---------------------------------------------------------------------------
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
renderer.setPixelRatio(Math.min(devicePixelRatio, 1.8));
renderer.setSize(innerWidth, innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
stageRoot.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.fog = new THREE.FogExp2(0x03111b, 0.0085);

const camera = new THREE.PerspectiveCamera(37, innerWidth / innerHeight, 0.1, 180);
camera.position.set(24, 21, 36);

const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0, 5.6, 0);
controls.enableDamping = true;
controls.dampingFactor = 0.05;
controls.minDistance = 16;
controls.maxDistance = 58;
controls.maxPolarAngle = Math.PI * 0.47;
controls.enablePan = false;
controls.autoRotate = true;
controls.autoRotateSpeed = 0.1;

const composer = new EffectComposer(renderer);
composer.setSize(innerWidth, innerHeight);
composer.addPass(new RenderPass(scene, camera));
const bloom = new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.36, 0.5, 0.86);
composer.addPass(bloom);
composer.addPass(new OutputPass());

// ---------------------------------------------------------------------------
// sky + atmosphere
// ---------------------------------------------------------------------------
const sky = new THREE.Mesh(
  new THREE.SphereGeometry(110, 40, 24),
  new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    vertexShader: `varying vec3 vP; void main(){vP=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}`,
    fragmentShader: `varying vec3 vP; void main(){
      vec3 n=normalize(vP);
      float h=clamp(n.y*.5+.5,0.,1.);
      vec3 low=vec3(.006,.025,.04);
      vec3 mid=vec3(.004,.07,.10);
      vec3 high=vec3(.001,.006,.014);
      vec3 col=mix(low,mid,smoothstep(.2,.62,h));
      col=mix(col,high,smoothstep(.62,.98,h));
      float glow=pow(max(0.,1.-abs(n.y-.02)*4.5),7.0)*.075;
      col+=vec3(.0,.55,.65)*glow;
      gl_FragColor=vec4(col,1.0);
    }`,
  })
);
scene.add(sky);

const starGeo = new THREE.BufferGeometry();
const starN = 1800;
const starPos = new Float32Array(starN * 3);
for (let i = 0; i < starN; i++) {
  const r = 35 + Math.random() * 60;
  const th = Math.random() * Math.PI * 2;
  const ph = Math.acos(2 * Math.random() - 1);
  starPos[i * 3] = r * Math.sin(ph) * Math.cos(th);
  starPos[i * 3 + 1] = Math.abs(r * Math.cos(ph)) * 0.65;
  starPos[i * 3 + 2] = r * Math.sin(ph) * Math.sin(th);
}
starGeo.setAttribute("position", new THREE.BufferAttribute(starPos, 3));
scene.add(new THREE.Points(starGeo, new THREE.PointsMaterial({
  color: 0x5bb3ca, size: 0.05, transparent: true, opacity: 0.5,
  blending: THREE.AdditiveBlending, depthWrite: false,
})));

// ---------------------------------------------------------------------------
// lights
// ---------------------------------------------------------------------------
scene.add(new THREE.HemisphereLight(0x89cfe4, 0x020509, 0.75));
const key = new THREE.DirectionalLight(0xdff5ff, 1.55);
key.position.set(14, 30, 18);
key.castShadow = true;
key.shadow.mapSize.set(2048, 2048);
key.shadow.camera.left = -38;
key.shadow.camera.right = 38;
key.shadow.camera.top = 38;
key.shadow.camera.bottom = -38;
key.shadow.camera.near = 1;
key.shadow.camera.far = 90;
key.shadow.bias = -0.0002;
scene.add(key);
const rim = new THREE.DirectionalLight(0x2f7bff, 1.15);
rim.position.set(-24, 18, -22);
scene.add(rim);
const warm = new THREE.PointLight(0xffb75c, 1.3, 35, 2);
warm.position.set(12, 7, 8);
scene.add(warm);

// ---------------------------------------------------------------------------
// ground / grid / roads
// ---------------------------------------------------------------------------
const ground = new THREE.Mesh(
  new THREE.PlaneGeometry(92, 72),
  new THREE.MeshPhysicalMaterial({ color: 0x020a10, metalness: 0.7, roughness: 0.28, clearcoat: 0.7, clearcoatRoughness: 0.25 })
);
ground.rotation.x = -Math.PI / 2;
ground.position.y = -0.02;
ground.receiveShadow = true;
scene.add(ground);

const grid = new THREE.GridHelper(70, 70, 0x0b3443, 0x061a24);
grid.position.y = 0.02;
grid.material.transparent = true;
grid.material.opacity = 0.32;
scene.add(grid);

const roadMat = new THREE.MeshStandardMaterial({ color: 0x01060a, metalness: 0.35, roughness: 0.45 });
const laneMat = new THREE.MeshBasicMaterial({ color: 0x1e8ea0, transparent: true, opacity: 0.35, blending: THREE.AdditiveBlending, depthWrite: false });
for (const z of [-5.0, 5.0]) {
  const road = new THREE.Mesh(new THREE.PlaneGeometry(58, 2.4), roadMat);
  road.rotation.x = -Math.PI / 2;
  road.position.set(0, 0.03, z);
  scene.add(road);
  for (const lane of [-0.55, 0.55]) {
    const line = new THREE.Mesh(new THREE.PlaneGeometry(58, 0.035), laneMat);
    line.rotation.x = -Math.PI / 2;
    line.position.set(0, 0.04, z + lane);
    scene.add(line);
  }
}
for (const x of [-18, -10, 10, 18]) {
  const road = new THREE.Mesh(new THREE.PlaneGeometry(2.2, 46), roadMat);
  road.rotation.x = -Math.PI / 2;
  road.position.set(x, 0.03, -2);
  scene.add(road);
}
// central plaza rings
const plazaMat = new THREE.MeshBasicMaterial({ color: 0x1b8b9b, transparent: true, opacity: 0.25, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false });
for (const r of [5.2, 8.6, 12.2]) {
  const ring = new THREE.Mesh(new THREE.RingGeometry(r - 0.02, r + 0.02, 160), plazaMat);
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.05;
  scene.add(ring);
}

// ---------------------------------------------------------------------------
// generated facades / towers
// ---------------------------------------------------------------------------
function facadeTexture(variant) {
  const w = 256, h = 512;
  const canvas = document.createElement("canvas");
  canvas.width = w; canvas.height = h;
  const ctx = canvas.getContext("2d");
  const grad = ctx.createLinearGradient(0, 0, 0, h);
  grad.addColorStop(0, "#07141e");
  grad.addColorStop(1, "#020a12");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, w, h);
  const cols = 18;
  const rows = 38;
  const cw = w / cols;
  const ch = h / rows;
  for (let y = 0; y < rows; y++) {
    for (let x = 0; x < cols; x++) {
      const r = Math.random();
      let color = null;
      if (r > 0.56) color = variant === 0 ? "#bff4ff" : variant === 1 ? "#70c4ee" : "#ffe0a6";
      if (r > 0.94) color = "#ff8b8b";
      if (color) {
        ctx.globalAlpha = 0.18 + Math.random() * 0.52;
        ctx.fillStyle = color;
        ctx.fillRect(x * cw + 1.2, y * ch + 2, cw - 2.4, ch - 4);
      } else {
        ctx.globalAlpha = 0.16;
        ctx.fillStyle = "#0a2634";
        ctx.fillRect(x * cw + 1.2, y * ch + 2, cw - 2.4, ch - 4);
      }
    }
  }
  ctx.globalAlpha = 0.45;
  ctx.fillStyle = "#021018";
  for (let x = 0; x < cols; x++) ctx.fillRect(x * cw, 0, 1.5, h);
  for (let y = 0; y < rows; y++) ctx.fillRect(0, y * ch, w, 1);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}
const facades = [facadeTexture(0), facadeTexture(1), facadeTexture(2)];
const facadeMat = (idx, tint = 0x9db7c2, intensity = 0.55) => new THREE.MeshStandardMaterial({
  color: tint,
  map: facades[idx % facades.length],
  emissiveMap: facades[idx % facades.length],
  emissive: new THREE.Color(0xffffff),
  emissiveIntensity: intensity * 0.82,
  metalness: 0.55,
  roughness: 0.3,
});
const edgeMat = (color, opacity = 0.38) => new THREE.LineBasicMaterial({ color, transparent: true, opacity, blending: THREE.AdditiveBlending });

function createTower({ x, z, h, w = 2.4, d = 2.4, variant = 0, tint = 0x9db7c2, detail = false, light = C.cyan }) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  const scale = h / 7.5;
  const lowerH = h * 0.68;
  const upperH = h * 0.32;
  const lower = new THREE.Mesh(new THREE.BoxGeometry(w, lowerH, d), facadeMat(variant, tint, detail ? 0.56 : 0.3));
  lower.position.y = lowerH / 2;
  lower.castShadow = true;
  lower.receiveShadow = true;
  g.add(lower);
  const upper = new THREE.Mesh(new THREE.BoxGeometry(w * 0.74, upperH, d * 0.74), facadeMat(variant, tint, detail ? 0.62 : 0.3));
  upper.position.y = lowerH + upperH / 2;
  upper.castShadow = true;
  g.add(upper);
  const crown = new THREE.Mesh(new THREE.BoxGeometry(w * 0.58, 0.25, d * 0.58), new THREE.MeshStandardMaterial({
    color: 0x0a1c26, metalness: 0.8, roughness: 0.25, emissive: light, emissiveIntensity: 0.35,
  }));
  crown.position.y = h + 0.12;
  g.add(crown);
  if (detail) {
    const edge1 = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(w, lowerH, d)), edgeMat(light, 0.32));
    edge1.position.y = lowerH / 2;
    g.add(edge1);
    const edge2 = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(w * 0.74, upperH, d * 0.74)), edgeMat(light, 0.26));
    edge2.position.y = lowerH + upperH / 2;
    g.add(edge2);
    const antenna = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.045, 1.2, 6), new THREE.MeshBasicMaterial({ color: 0x9eefff }));
    antenna.position.y = h + 0.8;
    g.add(antenna);
    const beacon = new THREE.Mesh(new THREE.SphereGeometry(0.08, 8, 8), new THREE.MeshBasicMaterial({ color: C.red }));
    beacon.position.y = h + 1.42;
    g.add(beacon);
  } else {
    const cap = new THREE.Mesh(new THREE.BoxGeometry(0.25, 0.3, 0.25), new THREE.MeshBasicMaterial({ color: light, transparent: true, opacity: 0.6 }));
    cap.position.y = h + 0.25;
    g.add(cap);
  }
  scene.add(g);
  return g;
}

// central three platform towers + source / archive
const central = [
  createTower({ x: -7, z: 0, h: 7.6, w: 2.6, d: 2.6, variant: 1, tint: 0xa8c8d8, detail: true, light: C.blue }),
  createTower({ x: 0, z: 0, h: 10.6, w: 2.9, d: 2.9, variant: 0, tint: 0xa8d8d8, detail: true, light: C.green }),
  createTower({ x: 7, z: 0, h: 8.4, w: 2.6, d: 2.6, variant: 2, tint: 0xc8c0aa, detail: true, light: C.amber }),
];

// city perimeter
const cityTowers = [];
for (let x = -26; x <= 26; x += 6.2) {
  for (let z = -10; z >= -22; z -= 6.0) {
    if (Math.abs(x) < 12 && z > -13) continue;
    if (Math.abs(Math.abs(x) - 14) < 4.5 && z > 0) continue;
    const h = 2.3 + Math.random() * 6.5;
    cityTowers.push(createTower({
      x: x + (Math.random() - 0.5) * 1.5,
      z: z + (Math.random() - 0.5) * 1.4,
      h,
      w: 1.6 + Math.random() * 1.6,
      d: 1.6 + Math.random() * 1.6,
      variant: Math.floor(Math.random() * 3),
      tint: 0x7c9eac,
      detail: false,
      light: Math.random() > 0.5 ? C.cyan : C.amber,
    }));
  }
}
for (let i = 0; i < 14; i++) {
  const side = i % 2 === 0 ? -1 : 1;
  const x = side * (16 + Math.random() * 9);
  const z = -11 + Math.random() * 7;
  const h = 2.4 + Math.random() * 5.5;
  if (Math.abs(x) < 22 && z > -1.0) continue;
  cityTowers.push(createTower({
    x, z, h,
    w: 1.8 + Math.random() * 2.2,
    d: 1.8 + Math.random() * 2.2,
    variant: Math.floor(Math.random() * 3),
    tint: 0x8cabb8,
    detail: false,
    light: Math.random() > 0.5 ? C.cyan : C.amber,
  }));
}

// ---------------------------------------------------------------------------
// source gateway
// ---------------------------------------------------------------------------
const source = new THREE.Group();
source.position.set(-10, 0, 6);
scene.add(source);
const sourceBase = new THREE.Mesh(new THREE.CylinderGeometry(2.4, 2.55, 0.22, 48), new THREE.MeshPhysicalMaterial({
  color: 0x06131c, metalness: 0.75, roughness: 0.25,
}));
sourceBase.position.y = 0.11;
sourceBase.receiveShadow = true;
source.add(sourceBase);
for (const side of [-1, 1]) {
  const pylon = new THREE.Mesh(new THREE.BoxGeometry(0.22, 4.2, 0.22), new THREE.MeshStandardMaterial({ color: 0x07141d, metalness: 0.8, roughness: 0.25 }));
  pylon.position.set(side * 2.05, 2.1, 0);
  source.add(pylon);
  const strip = new THREE.Mesh(new THREE.BoxGeometry(0.04, 3.6, 0.04), new THREE.MeshBasicMaterial({ color: C.cyan }));
  strip.position.set(side * 2.04, 2.1, 0.13);
  source.add(strip);
}
const sourceArch = new THREE.Mesh(new THREE.TorusGeometry(1.88, 0.045, 8, 72), new THREE.MeshBasicMaterial({
  color: C.cyan, transparent: true, opacity: 0.85, blending: THREE.AdditiveBlending,
}));
sourceArch.position.set(0, 2.1, 0);
sourceArch.rotation.x = Math.PI / 2;
source.add(sourceArch);
const sourceTop = new THREE.Mesh(new THREE.BoxGeometry(4.4, 0.18, 0.32), new THREE.MeshStandardMaterial({ color: 0x0a1c26, metalness: 0.8, roughness: 0.3 }));
sourceTop.position.set(0, 4.2, 0);
source.add(sourceTop);
const sourceTex = (() => {
  const canvas = document.createElement("canvas");
  canvas.width = 700; canvas.height = 260;
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, 700, 260);
  ctx.strokeStyle = "#3de6d1"; ctx.globalAlpha = 0.45; ctx.strokeRect(8, 8, 684, 244);
  ctx.globalAlpha = 1; ctx.fillStyle = "#3de6d1";
  ctx.font = "700 26px Consolas"; ctx.fillText("SOURCE / CSV INGEST", 28, 46);
  ctx.font = "700 56px Consolas"; ctx.fillText("42,175", 28, 128);
  ctx.font = "18px Microsoft YaHei"; ctx.fillStyle = "#c8eef3";
  ctx.fillText("银行流水 · 42,175 条 · Node1 导入", 28, 178);
  const tex = new THREE.CanvasTexture(canvas); tex.colorSpace = THREE.SRGBColorSpace; return tex;
})();
const sourceScreen = new THREE.Mesh(new THREE.PlaneGeometry(4.2, 1.56), new THREE.MeshBasicMaterial({
  map: sourceTex, transparent: true, side: THREE.DoubleSide,
}));
sourceScreen.position.set(0, 2.3, 0.4);
source.add(sourceScreen);
const sourceParticles = [];
for (let i = 0; i < 90; i++) {
  const p = new THREE.Mesh(new THREE.BoxGeometry(0.025, 0.2, 0.02), new THREE.MeshBasicMaterial({
    color: C.cyan, transparent: true, opacity: 0.35, blending: THREE.AdditiveBlending, depthWrite: false,
  }));
  p.userData = { off: Math.random(), speed: 0.08 + Math.random() * 0.1 };
  source.add(p);
  sourceParticles.push(p);
}

// ---------------------------------------------------------------------------
// archive / evidence towers
// ---------------------------------------------------------------------------
const archive = new THREE.Group();
archive.position.set(14, 0, 8);
scene.add(archive);
createTower({ x: 14, z: 9.8, h: 7.8, w: 2.4, d: 2.4, variant: 2, tint: 0xb9aa98, detail: true, light: C.red });
const archivePedestal = new THREE.Mesh(
  new THREE.CylinderGeometry(2.4, 2.55, 1.5, 32),
  new THREE.MeshStandardMaterial({ color: 0x0b1119, metalness: 0.7, roughness: 0.3 })
);
archivePedestal.position.set(14, 0.75, 8);
archivePedestal.receiveShadow = true;
scene.add(archivePedestal);

const archBase = new THREE.Mesh(new THREE.CylinderGeometry(2.4, 2.55, 0.22, 48), new THREE.MeshPhysicalMaterial({
  color: 0x0d0a0b, metalness: 0.75, roughness: 0.25,
}));
archBase.position.y = 0.11;
archive.add(archBase);
const archiveCore = new THREE.Mesh(new THREE.BoxGeometry(1.8, 3.4, 1.8), new THREE.MeshPhysicalMaterial({
  color: 0x3a121a, metalness: 0.5, roughness: 0.2, emissive: C.red, emissiveIntensity: 0.08, transparent: true, opacity: 0.24,
}));
archiveCore.position.y = 1.7;
archive.add(archiveCore);
const archiveCards = [];
const archiveTitles = ["资金网络", "重点账户", "风险判断", "侦查建议"];
const archiveTexs = archiveTitles.map((t, i) => {
  const canvas = document.createElement("canvas");
  canvas.width = 320; canvas.height = 420;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "rgba(7,10,15,.95)";
  ctx.fillRect(0, 0, 320, 420);
  const color = i === 2 ? "#ff6b7a" : i === 1 ? "#f4b84e" : i === 3 ? "#67e5a8" : "#3de6d1";
  ctx.strokeStyle = color; ctx.globalAlpha = 0.6; ctx.strokeRect(8, 8, 304, 404);
  ctx.globalAlpha = 1; ctx.fillStyle = color; ctx.font = "700 22px Microsoft YaHei"; ctx.fillText(t, 22, 48);
  ctx.fillStyle = "#a9c8d4"; ctx.font = "16px Microsoft YaHei";
  const lines = i === 0 ? ["42,175 条流水", "3,492 个账户", "42,175 条边"] : i === 1 ? ["归集 10 个", "环链 12 条", "快进快出 37 个"] : i === 2 ? ["多层归集", "环形流转", "交叉印证"] : ["锁定核心账户", "追查环路节点", "固定证据链"];
  lines.forEach((ln, k) => ctx.fillText(ln, 24, 105 + k * 42));
  ctx.globalAlpha = 0.25;
  for (let k = 0; k < 5; k++) ctx.fillRect(24, 280 + k * 20, 120 + Math.random() * 150, 2);
  const tex = new THREE.CanvasTexture(canvas); tex.colorSpace = THREE.SRGBColorSpace; return tex;
});
archiveTitles.forEach((t, i) => {
  const card = new THREE.Mesh(new THREE.PlaneGeometry(1.62, 2.02), new THREE.MeshBasicMaterial({
    map: archiveTexs[i], transparent: true, side: THREE.DoubleSide,
  }));
  card.position.set(i % 2 === 0 ? -1.45 : 1.45, i < 2 ? 3.8 : 5.55, 3.35);
  card.rotation.y = 0;
  archive.add(card);
  archiveCards.push(card);
});
for (const side of [-2.1, 2.1]) {
  const post = new THREE.Mesh(new THREE.BoxGeometry(0.07, 4.4, 0.07), new THREE.MeshStandardMaterial({ color: 0x180b10, metalness: 0.7, roughness: 0.3 }));
  post.position.set(side, 2.2, 3.25);
  archive.add(post);
  const cap = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.06, 0.1), new THREE.MeshBasicMaterial({ color: C.red }));
  cap.position.set(side, 4.43, 3.25);
  archive.add(cap);
}
const archiveHalo = new THREE.Mesh(new THREE.TorusGeometry(2.3, 0.018, 8, 96), new THREE.MeshBasicMaterial({
  color: C.red, transparent: true, opacity: 0.6, blending: THREE.AdditiveBlending,
}));
archiveHalo.rotation.x = Math.PI / 2;
archiveHalo.position.y = 0.25;
archive.add(archiveHalo);

// ---------------------------------------------------------------------------
// graph above Node3 tower
// ---------------------------------------------------------------------------
const graphRoot = new THREE.Group();
graphRoot.position.set(0, 12.0, 0);
scene.add(graphRoot);
const graphOrbit = new THREE.Group();
graphRoot.add(graphOrbit);
function rng(seed) {
  return function () {
    seed |= 0; seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const rand = rng(20261130);
const nodePositions = [];
const centers = [new THREE.Vector3(-1.4, 0.4, 0.2), new THREE.Vector3(1.2, 0.2, -0.5), new THREE.Vector3(0, -0.6, 1.2)];
for (let i = 0; i < 950; i++) {
  const c = centers[i % 3];
  const radius = 0.4 + rand() * 1.2;
  const theta = rand() * Math.PI * 2;
  const phi = Math.acos(2 * rand() - 1);
  nodePositions.push(new THREE.Vector3(
    c.x + radius * Math.sin(phi) * Math.cos(theta) * 1.5,
    c.y + radius * Math.cos(phi) * 0.9,
    c.z + radius * Math.sin(phi) * Math.sin(theta) * 1.5
  ));
}
for (let i = 0; i < 100; i++) nodePositions.push(new THREE.Vector3((rand() - 0.5) * 4.8, (rand() - 0.5) * 2.4, (rand() - 0.5) * 4.8));
const suspects = new Set();
while (suspects.size < 93) suspects.add(Math.floor(rand() * nodePositions.length));
const inst = new THREE.InstancedMesh(
  new THREE.SphereGeometry(0.036, 7, 7),
  new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.95 }),
  nodePositions.length
);
const dummy = new THREE.Object3D();
nodePositions.forEach((p, i) => {
  dummy.position.copy(p);
  dummy.scale.setScalar(suspects.has(i) ? 1.65 : 0.75 + rand() * 0.5);
  dummy.updateMatrix();
  inst.setMatrixAt(i, dummy.matrix);
  inst.setColorAt(i, suspects.has(i) ? new THREE.Color(rand() > 0.5 ? C.amber : C.red) : new THREE.Color(0x3995b2));
});
inst.instanceMatrix.needsUpdate = true;
inst.instanceColor.needsUpdate = true;
graphOrbit.add(inst);
const edgesPos = [];
for (let i = 0; i < nodePositions.length; i++) {
  const p = nodePositions[i];
  let n = 0;
  for (let j = i + 1; j < nodePositions.length && n < 3; j++) {
    const q = nodePositions[j];
    if (p.distanceTo(q) < 0.74) {
      edgesPos.push(p.x, p.y, p.z, q.x, q.y, q.z);
      n++;
    }
  }
}
const edgesGeo = new THREE.BufferGeometry();
edgesGeo.setAttribute("position", new THREE.Float32BufferAttribute(edgesPos, 3));
graphOrbit.add(new THREE.LineSegments(edgesGeo, new THREE.LineBasicMaterial({
  color: 0x1e6d83, transparent: true, opacity: 0.42, blending: THREE.AdditiveBlending,
})));
const graphHalo = new THREE.Mesh(new THREE.TorusGeometry(3.0, 0.012, 8, 96), new THREE.MeshBasicMaterial({ color: C.green, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending }));
graphHalo.rotation.x = Math.PI / 2;
graphOrbit.add(graphHalo);
const graphHalo2 = new THREE.Mesh(new THREE.TorusGeometry(2.45, 0.009, 8, 96), new THREE.MeshBasicMaterial({ color: C.cyan, transparent: true, opacity: 0.35, blending: THREE.AdditiveBlending }));
graphHalo2.rotation.x = Math.PI / 3;
graphOrbit.add(graphHalo2);
const graphLabelBeam = new THREE.Mesh(new THREE.CylinderGeometry(0.8, 1.8, 5.5, 18, 1, true), new THREE.MeshBasicMaterial({
  color: C.green, transparent: true, opacity: 0.03, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false,
}));
graphLabelBeam.position.y = -3.2;
graphRoot.add(graphLabelBeam);

// ---------------------------------------------------------------------------
// data flows: one ordered route, no crossing
// ---------------------------------------------------------------------------
const stationPos = [
  new THREE.Vector3(-10, 5.0, 6.0),
  new THREE.Vector3(-7, 6.4, 1.3),
  new THREE.Vector3(0, 12.6, 0.8),
  new THREE.Vector3(7, 6.4, 1.3),
  new THREE.Vector3(14, 6.4, 8.0),
];
const routeColors = [C.cyan, C.blue, C.green, C.amber];
const flowSegments = [];
const flowPackets = [];
for (let i = 0; i < 4; i++) {
  const curve = new THREE.CatmullRomCurve3([
    stationPos[i],
    new THREE.Vector3((stationPos[i].x + stationPos[i + 1].x) / 2, Math.max(stationPos[i].y, stationPos[i + 1].y) + 1.2, 1.0),
    stationPos[i + 1],
  ], false, "catmullrom", 0.4);
  const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 64, 0.035, 6, false), new THREE.MeshBasicMaterial({
    color: routeColors[i], transparent: true, opacity: 0.2, blending: THREE.AdditiveBlending, depthWrite: false,
  }));
  scene.add(tube);
  const arrows = [];
  for (let k = 0; k < 5; k++) {
    const u = (k + 0.5) / 5;
    const p = curve.getPointAt(u);
    const tangent = curve.getTangentAt(u);
    const arrow = new THREE.Mesh(new THREE.ConeGeometry(0.09, 0.25, 3), new THREE.MeshBasicMaterial({
      color: routeColors[i], transparent: true, opacity: 0.24, blending: THREE.AdditiveBlending, depthWrite: false,
    }));
    arrow.position.copy(p);
    arrow.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), tangent);
    scene.add(arrow);
    arrows.push(arrow);
  }
  const packets = [];
  for (let k = 0; k < 5; k++) {
    const p = new THREE.Mesh(new THREE.SphereGeometry(0.06, 7, 7), new THREE.MeshBasicMaterial({
      color: routeColors[i], transparent: true, opacity: 0.2, blending: THREE.AdditiveBlending, depthWrite: false,
    }));
    p.userData = { offset: k / 5, speed: 0.07 + Math.random() * 0.02, curve };
    scene.add(p);
    packets.push(p);
    flowPackets.push(p);
  }
  flowSegments.push({ tube, arrows, packets, index: i });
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
  const item = { id, kind, title, info, pos, el };
  labels.push(item);
}
addLabel("source", "src", "源数据入口", "42,175 条 · CSV", new THREE.Vector3(-10, 6.0, 6),
  "银行流水从导入目录进入 Node1，做字段归一、去重和质量检查。");
addLabel("n1", "n1", "NODE 1 / 总控", "TASK · QUEUE · REPORT", new THREE.Vector3(-7, 9.2, 0),
  "Node1 总控：任务下发、Supervisor 调度、任务队列、报告汇总和节点状态。");
addLabel("n3", "n3", "NODE 3 / 图数据", "NEO4J · PANDAS · RULES", new THREE.Vector3(0, 17.0, 0),
  "Node3 图分析：3,492 个账户、42,175 条边，执行归集、环链、快进快出规则。");
addLabel("n2", "n2", "NODE 2 / 算力", "GPU · OLLAMA · REPORT", new THREE.Vector3(7, 9.2, 0),
  "Node2 算力：服务器机柜、GPU、Ollama 本地报告和日志解读。");
addLabel("report", "rep", "报告 / 证据归档", "REPORT · EVIDENCE JSON", new THREE.Vector3(14, 9.2, 11.4),
  "报告与 evidence 归档到 Node1，四块证据面板对应网络、账户、判断、建议。");

// ---------------------------------------------------------------------------
// stage logic
// ---------------------------------------------------------------------------
const stages = [
  { code: "STAGE 01 / INGEST", title: "原始流水接入", desc: "42,175 条银行流水进入 Node1，开始字段识别与质量检查。", target: "source", seg: 0 },
  { code: "STAGE 02 / PARSE+GRAPH", title: "解析 / 图谱写入", desc: "Node1 归一五字段后写入 Node3：3,492 个账户、42,175 条转账边。", target: "n1", seg: 0 },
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
  camera.position.set(24, 21, 36);
  controls.target.set(0, 5.6, 0);
  controls.update();
});
ui.full.addEventListener("click", () => {
  if (!document.fullscreenElement) document.documentElement.requestFullscreen?.();
  else document.exitFullscreen?.();
});

// label projection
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
// things in motion
// ---------------------------------------------------------------------------
const cars = [];
const carGeo = new THREE.BoxGeometry(0.16, 0.1, 0.4);
for (let i = 0; i < 46; i++) {
  const mat = new THREE.MeshBasicMaterial({
    color: i % 3 === 0 ? C.amber : i % 3 === 1 ? C.cyan : 0x9fc9d8,
    transparent: true, opacity: 0.9,
  });
  const car = new THREE.Mesh(carGeo, mat);
  const road = i % 2 === 0 ? 5.0 : -5.0;
  car.userData = { z: road, x: -28 + Math.random() * 56, speed: (i % 2 === 0 ? 1 : -1) * (1.4 + Math.random() * 1.8) };
  scene.add(car);
  cars.push(car);
}
const drones = [];
for (let i = 0; i < 20; i++) {
  const drone = new THREE.Mesh(new THREE.SphereGeometry(0.045, 6, 6), new THREE.MeshBasicMaterial({
    color: i % 3 === 0 ? C.amber : C.cyan, transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending,
  }));
  drone.userData = { phase: Math.random() * Math.PI * 2, radius: 8 + Math.random() * 9, y: 3 + Math.random() * 9, speed: 0.1 + Math.random() * 0.2 };
  scene.add(drone);
  drones.push(drone);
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
  const stage = stages[stageIndex];
  ui.progressFill.style.width = `${Math.min((performance.now() - stageStart) / STAGE_MS, 1) * 100}%`;

  for (const p of flowPackets) {
    const u = (p.userData.offset + time * p.userData.speed) % 1;
    p.position.copy(p.userData.curve.getPointAt(u));
  }
  flowSegments.forEach((s, i) => {
    const active = i === stage.seg;
    s.tube.material.opacity = active ? 0.6 : 0.09;
    s.arrows.forEach((a) => { a.material.opacity = active ? 0.9 : 0.12; });
    s.packets.forEach((p) => {
      p.material.opacity = active ? 0.95 : 0.06;
      p.scale.setScalar(active ? 1.15 : 0.5);
    });
  });

  graphOrbit.rotation.y += dt * 0.12;
  graphHalo.rotation.z += dt * 0.05;
  graphHalo2.rotation.z -= dt * 0.025;

  sourceArch.rotation.z += dt * 0.22;
  sourceParticles.forEach((p, i) => {
    const d = p.userData;
    const y = 4.0 - ((time * d.speed + d.off) % 1) * 2.6;
    p.position.set((Math.random() - 0.5) * 1.1 + Math.sin(i) * 0.25, y, 0.6);
    p.material.opacity = 0.15 + 0.22 * (0.5 + 0.5 * Math.sin(time * 2 + i));
  });
  archiveHalo.rotation.z += dt * 0.1;
  archiveCards.forEach((c, i) => { c.position.y = 1.85 + Math.sin(time * 1.2 + i) * 0.04; });

  cars.forEach((car) => {
    const d = car.userData;
    d.x += d.speed * dt;
    if (d.x > 30) d.x = -30;
    if (d.x < -30) d.x = 30;
    car.position.set(d.x, 0.09, d.z + (d.speed > 0 ? 0.45 : -0.45));
    car.rotation.y = d.speed > 0 ? Math.PI / 2 : -Math.PI / 2;
  });
  drones.forEach((drone) => {
    const d = drone.userData;
    const a = time * d.speed + d.phase;
    drone.position.set(Math.cos(a) * d.radius, d.y + Math.sin(time * 0.7 + d.phase) * 0.5, Math.sin(a) * d.radius * 0.6);
  });

  const target = stage.target;
  graphRoot.scale.lerp(tmpV.set(target === "n3" ? 1.035 : 1, target === "n3" ? 1.035 : 1, target === "n3" ? 1.035 : 1), 0.04);
  source.scale.lerp(tmpV.set(target === "source" ? 1.035 : 1, target === "source" ? 1.035 : 1, target === "source" ? 1.035 : 1), 0.05);
  archive.scale.lerp(tmpV.set(target === "report" ? 1.035 : 1, target === "report" ? 1.035 : 1, target === "report" ? 1.035 : 1), 0.05);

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











