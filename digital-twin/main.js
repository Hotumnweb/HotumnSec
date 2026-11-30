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
renderer.toneMappingExposure = 0.86;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
stageRoot.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.fog = new THREE.FogExp2(0x031019, 0.011);

const camera = new THREE.PerspectiveCamera(38, innerWidth / innerHeight, 0.1, 160);
camera.position.set(18, 12, 24);

const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0, 4.0, 0);
controls.enableDamping = true;
controls.dampingFactor = 0.055;
controls.minDistance = 14;
controls.maxDistance = 48;
controls.maxPolarAngle = Math.PI * 0.47;
controls.enablePan = false;
controls.autoRotate = true;
controls.autoRotateSpeed = 0.11;

const composer = new EffectComposer(renderer);
composer.setSize(innerWidth, innerHeight);
composer.addPass(new RenderPass(scene, camera));
const bloom = new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.26, 0.45, 0.94);
composer.addPass(bloom);
composer.addPass(new OutputPass());

// ---------------------------------------------------------------------------
// ambient space
// ---------------------------------------------------------------------------
const sky = new THREE.Mesh(
  new THREE.SphereGeometry(100, 40, 24),
  new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    vertexShader: `varying vec3 vP; void main(){vP=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}`,
    fragmentShader: `varying vec3 vP; void main(){
      vec3 n=normalize(vP);
      float h=clamp(n.y*.5+.5,0.,1.);
      vec3 low=vec3(.003,.018,.03);
      vec3 mid=vec3(.002,.065,.09);
      vec3 high=vec3(.001,.006,.014);
      vec3 col=mix(low,mid,smoothstep(.22,.68,h));
      col=mix(col,high,smoothstep(.7,.98,h));
      float glow=pow(max(0.,1.-abs(n.y-.06)*5.0),8.0)*.085;
      col+=vec3(0.,.55,.62)*glow;
      gl_FragColor=vec4(col,1.);
    }`,
  })
);
scene.add(sky);

const starGeo = new THREE.BufferGeometry();
const starN = 1800;
const starPos = new Float32Array(starN * 3);
for (let i = 0; i < starN; i++) {
  const r = 30 + Math.random() * 65;
  const th = Math.random() * Math.PI * 2;
  const ph = Math.acos(2 * Math.random() - 1);
  starPos[i * 3] = r * Math.sin(ph) * Math.cos(th);
  starPos[i * 3 + 1] = Math.abs(r * Math.cos(ph)) * 0.65;
  starPos[i * 3 + 2] = r * Math.sin(ph) * Math.sin(th);
}
starGeo.setAttribute("position", new THREE.BufferAttribute(starPos, 3));
const stars = new THREE.Points(starGeo, new THREE.PointsMaterial({
  color: 0x55b6ce, size: 0.045, transparent: true, opacity: 0.5,
  blending: THREE.AdditiveBlending, depthWrite: false,
}));
scene.add(stars);

scene.add(new THREE.HemisphereLight(0x8ad8ee, 0x01040a, 0.8));
const key = new THREE.DirectionalLight(0xe2f8ff, 1.6);
key.position.set(10, 26, 16);
key.castShadow = true;
key.shadow.mapSize.set(2048, 2048);
key.shadow.camera.left = -28;
key.shadow.camera.right = 28;
key.shadow.camera.top = 28;
key.shadow.camera.bottom = -28;
key.shadow.camera.near = 1;
key.shadow.camera.far = 80;
key.shadow.bias = -0.0002;
scene.add(key);
const rim = new THREE.DirectionalLight(0x327cff, 1.3);
rim.position.set(-18, 12, -14);
scene.add(rim);
const warm = new THREE.PointLight(0xffb65a, 1.2, 28, 2);
warm.position.set(10, 5, 4);
scene.add(warm);

// ---------------------------------------------------------------------------
// luminous data arena
// ---------------------------------------------------------------------------
const arena = new THREE.Group();
scene.add(arena);
const disc = new THREE.Mesh(
  new THREE.CylinderGeometry(20, 20.7, 0.45, 128),
  new THREE.MeshPhysicalMaterial({ color: 0x020b12, metalness: 0.55, roughness: 0.55, clearcoat: 0.25, clearcoatRoughness: 0.4 })
);
disc.position.y = -0.22;
disc.receiveShadow = true;
arena.add(disc);
const discTop = new THREE.Mesh(
  new THREE.CircleGeometry(19.8, 128),
  new THREE.MeshPhysicalMaterial({ color: 0x03111a, metalness: 0.6, roughness: 0.46, clearcoat: 0.22, clearcoatRoughness: 0.35 })
);
discTop.rotation.x = -Math.PI / 2;
discTop.position.y = 0.01;
discTop.receiveShadow = true;
arena.add(discTop);

function ringMesh(radius, tube, color, opacity) {
  const m = new THREE.Mesh(new THREE.TorusGeometry(radius, tube, 8, 160), new THREE.MeshBasicMaterial({
    color, transparent: true, opacity, blending: THREE.AdditiveBlending, depthWrite: false,
  }));
  m.rotation.x = Math.PI / 2;
  return m;
}
for (const [r, o] of [[3.0, 0.85], [5.4, 0.42], [8.4, 0.35], [12.2, 0.24], [16.0, 0.18], [19.4, 0.12]]) {
  const ring = ringMesh(r, 0.018, r < 6 ? C.cyan : 0x1a7187, o);
  ring.position.y = 0.025;
  arena.add(ring);
}
for (let i = 0; i < 24; i++) {
  const a = (i / 24) * Math.PI * 2;
  const line = new THREE.Mesh(new THREE.PlaneGeometry(0.018, 19), new THREE.MeshBasicMaterial({
    color: i % 3 === 0 ? C.cyan : 0x195f73,
    transparent: true, opacity: i % 3 === 0 ? 0.18 : 0.09,
    blending: THREE.AdditiveBlending, side: THREE.DoubleSide, depthWrite: false,
  }));
  line.rotation.x = -Math.PI / 2;
  line.rotation.z = -a;
  line.position.set(Math.cos(a) * 9.5, 0.028, Math.sin(a) * 9.5);
  arena.add(line);
}
const centerDais = new THREE.Mesh(
  new THREE.CylinderGeometry(3.4, 3.9, 0.6, 64),
  new THREE.MeshPhysicalMaterial({ color: 0x06131d, metalness: 0.6, roughness: 0.45, clearcoat: 0.3, clearcoatRoughness: 0.35 })
);
centerDais.position.y = 0.28;
centerDais.receiveShadow = true;
arena.add(centerDais);
const centerRing = ringMesh(3.35, 0.04, C.cyan, 0.75);
centerRing.position.y = 0.61;
arena.add(centerRing);

// vertical energy pylons: no buildings, pure data infrastructure
const pylons = [];
for (let i = 0; i < 14; i++) {
  const a = (i / 14) * Math.PI * 2 + 0.1;
  const r = 17.2;
  const h = 5.5 + (i % 4) * 1.7;
  const g = new THREE.Group();
  g.position.set(Math.cos(a) * r, 0, Math.sin(a) * r);
  const body = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.18, h, 6), new THREE.MeshStandardMaterial({
    color: 0x071923, metalness: 0.85, roughness: 0.25, emissive: 0x061b24, emissiveIntensity: 0.45,
  }));
  body.position.y = h / 2;
  g.add(body);
  for (let k = 0; k < 4; k++) {
    const halo = ringMesh(0.22 + k * 0.02, 0.01, i % 3 === 0 ? C.cyan : C.blue, 0.55 - k * 0.1);
    halo.position.y = h * 0.25 + k * 0.45;
    g.add(halo);
  }
  const top = new THREE.Mesh(new THREE.SphereGeometry(0.16, 10, 10), new THREE.MeshBasicMaterial({
    color: i % 3 === 0 ? C.cyan : C.blue,
  }));
  top.position.y = h + 0.1;
  g.add(top);
  arena.add(g);
  pylons.push(g);
}

// floating holographic screens around the arena
function panelTexture(title, accent) {
  const canvas = document.createElement("canvas");
  canvas.width = 512; canvas.height = 320;
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, 512, 320);
  ctx.strokeStyle = accent; ctx.globalAlpha = 0.6; ctx.lineWidth = 2;
  ctx.strokeRect(8, 8, 496, 304);
  ctx.globalAlpha = 1; ctx.fillStyle = accent;
  ctx.font = "700 26px Microsoft YaHei";
  ctx.fillText(title, 26, 52);
  ctx.font = "18px Microsoft YaHei"; ctx.fillStyle = "#a8cbd8";
  for (let i = 0; i < 4; i++) ctx.fillText(`DATA STREAM ${i + 1}  ·  ${String(42175 + i * 17)}`, 26, 104 + i * 38);
  ctx.globalAlpha = 0.22;
  for (let i = 0; i < 7; i++) ctx.fillRect(26, 230 + i * 12, 120 + Math.random() * 280, 2);
  const tex = new THREE.CanvasTexture(canvas); tex.colorSpace = THREE.SRGBColorSpace; return tex;
}
const holoPanels = [];
for (let i = 0; i < 6; i++) {
  const a = (i / 6) * Math.PI * 2 + 0.25;
  const tex = panelTexture(i % 2 === 0 ? "NEO4J / GRAPH" : "TASK / EVIDENCE", i % 2 === 0 ? "#3de6d1" : "#f4b84e");
  const panel = new THREE.Mesh(new THREE.PlaneGeometry(3.4, 2.1), new THREE.MeshBasicMaterial({
    map: tex, transparent: true, opacity: 0.52, side: THREE.DoubleSide, depthWrite: false,
  }));
  panel.position.set(Math.cos(a) * 14.7, 3.3 + (i % 2) * 0.7, Math.sin(a) * 14.7);
  panel.rotation.y = -a + Math.PI / 2;
  arena.add(panel);
  holoPanels.push(panel);
}

// overhead ring / light rig
const rig = new THREE.Group();
rig.position.y = 11.5;
const rigRing = ringMesh(5.8, 0.05, C.cyan, 0.5);
rig.add(rigRing);
const rigRing2 = ringMesh(7.2, 0.025, 0x1d7188, 0.3);
rigRing2.position.y = 0.4;
rig.add(rigRing2);
for (let i = 0; i < 6; i++) {
  const a = (i / 6) * Math.PI * 2;
  const lamp = new THREE.Mesh(new THREE.BoxGeometry(0.35, 0.08, 0.08), new THREE.MeshBasicMaterial({ color: C.cyan }));
  lamp.position.set(Math.cos(a) * 5.8, 0, Math.sin(a) * 5.8);
  lamp.rotation.y = -a;
  rig.add(lamp);
  const cone = new THREE.Mesh(new THREE.CylinderGeometry(0.5, 2.4, 8, 16, 1, true), new THREE.MeshBasicMaterial({
    color: C.cyan, transparent: true, opacity: 0.018, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false,
  }));
  cone.position.set(Math.cos(a) * 3.2, -4.0, Math.sin(a) * 3.2);
  rig.add(cone);
}
arena.add(rig);

// ---------------------------------------------------------------------------
// load the data-center assets
// ---------------------------------------------------------------------------
const loader = new GLTFLoader();
let loaded = 0;
const total = 4;
function load(path) {
  return loader.loadAsync(path).then((g) => {
    loaded++;
    loadingFill.style.width = `${(loaded / total) * 100}%`;
    loadingText.textContent = `加载资产 ${loaded}/${total}`;
    return g;
  });
}
function fitObject(obj, height) {
  obj.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(obj);
  const size = box.getSize(new THREE.Vector3());
  const s = height / Math.max(size.y, 0.01);
  obj.scale.setScalar(s);
  obj.updateMatrixWorld(true);
  const box2 = new THREE.Box3().setFromObject(obj);
  const center = box2.getCenter(new THREE.Vector3());
  obj.position.x -= center.x;
  obj.position.z -= center.z;
  obj.position.y -= box2.min.y;
  return obj;
}
function model(gltf, height, tint = 0.72) {
  const obj = gltf.scene.clone(true);
  fitObject(obj, height);
  obj.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = true;
    o.receiveShadow = true;
    if (o.material) {
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      const cloned = mats.map((src) => {
        const m = src.clone();
        if (m.name && m.name.includes("led")) return m;
        if (m.color) m.color.multiplyScalar(tint);
        if ("metalness" in m) m.metalness = Math.min(0.72, (m.metalness ?? 0.2) + 0.1);
        if ("roughness" in m) m.roughness = Math.max(0.3, m.roughness ?? 0.5);
        return m;
      });
      o.material = Array.isArray(o.material) ? cloned : cloned[0];
    }
  });
  return obj;
}
const [holoGltf, consoleGltf, rackGltf, gpuGltf] = await Promise.all([
  load("assets/holo-map-table.glb"),
  load("assets/control-console.glb"),
  load("assets/server-rack.glb"),
  load("assets/graphics-card.glb"),
]);

// ---------------------------------------------------------------------------
// 3D financial graph — central hero
// ---------------------------------------------------------------------------
const graphRoot = new THREE.Group();
graphRoot.position.set(0, 6.4, 0);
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
const nodePositions = [];
for (let i = 0; i < 1100; i++) {
  const c = centers[i % 3];
  const rr = 0.4 + rand() * 1.2;
  const th = rand() * Math.PI * 2;
  const ph = Math.acos(2 * rand() - 1);
  nodePositions.push(new THREE.Vector3(
    c.x + rr * Math.sin(ph) * Math.cos(th) * 1.55,
    c.y + rr * Math.cos(ph) * 0.9,
    c.z + rr * Math.sin(ph) * Math.sin(th) * 1.55
  ));
}
for (let i = 0; i < 150; i++) nodePositions.push(new THREE.Vector3((rand() - 0.5) * 5.2, (rand() - 0.5) * 2.6, (rand() - 0.5) * 5.2));
const suspects = new Set();
while (suspects.size < 93) suspects.add(Math.floor(rand() * nodePositions.length));
const inst = new THREE.InstancedMesh(
  new THREE.SphereGeometry(0.038, 7, 7),
  new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.95 }),
  nodePositions.length
);
const dummy = new THREE.Object3D();
nodePositions.forEach((p, i) => {
  dummy.position.copy(p);
  dummy.scale.setScalar(suspects.has(i) ? 1.7 : 0.75 + rand() * 0.55);
  dummy.updateMatrix();
  inst.setMatrixAt(i, dummy.matrix);
  inst.setColorAt(i, suspects.has(i) ? new THREE.Color(rand() > 0.5 ? C.amber : C.red) : new THREE.Color(0x389bb8));
});
inst.instanceMatrix.needsUpdate = true;
inst.instanceColor.needsUpdate = true;
orbit.add(inst);
const ep = [];
for (let i = 0; i < nodePositions.length; i++) {
  const p = nodePositions[i];
  let n = 0;
  for (let j = i + 1; j < nodePositions.length && n < 3; j++) {
    const q = nodePositions[j];
    if (p.distanceTo(q) < 0.74) { ep.push(p.x, p.y, p.z, q.x, q.y, q.z); n++; }
  }
}
const eg = new THREE.BufferGeometry();
eg.setAttribute("position", new THREE.Float32BufferAttribute(ep, 3));
orbit.add(new THREE.LineSegments(eg, new THREE.LineBasicMaterial({
  color: 0x1f778d, transparent: true, opacity: 0.4, blending: THREE.AdditiveBlending,
})));
for (let i = 0; i < 20; i++) {
  const p = nodePositions[Math.floor(rand() * nodePositions.length)];
  const bead = new THREE.Mesh(new THREE.SphereGeometry(0.085, 8, 8), new THREE.MeshBasicMaterial({
    color: i % 3 === 0 ? C.red : C.amber,
  }));
  bead.position.copy(p);
  orbit.add(bead);
}
const halo1 = ringMesh(3.8, 0.016, C.green, 0.55);
orbit.add(halo1);
const halo2 = ringMesh(3.0, 0.01, C.cyan, 0.32);
halo2.rotation.x = Math.PI / 3;
orbit.add(halo2);

// holographic containment cage around the graph
const cage = new THREE.Mesh(
  new THREE.IcosahedronGeometry(4.35, 1),
  new THREE.MeshBasicMaterial({
    color: C.green, wireframe: true, transparent: true, opacity: 0.075,
    blending: THREE.AdditiveBlending, depthWrite: false,
  })
);
graphRoot.add(cage);
const orbitRingA = new THREE.Mesh(new THREE.TorusGeometry(4.4, 0.012, 6, 120), new THREE.MeshBasicMaterial({
  color: C.cyan, transparent: true, opacity: 0.4, blending: THREE.AdditiveBlending,
}));
orbitRingA.rotation.x = Math.PI / 2.6;
graphRoot.add(orbitRingA);
const orbitRingB = new THREE.Mesh(new THREE.TorusGeometry(4.1, 0.008, 6, 120), new THREE.MeshBasicMaterial({
  color: C.amber, transparent: true, opacity: 0.28, blending: THREE.AdditiveBlending,
}));
orbitRingB.rotation.x = Math.PI / 1.6;
orbitRingB.rotation.z = 0.5;
graphRoot.add(orbitRingB);

// giant architectural ring behind the stage — gives the scene a tech-altar silhouette
const grandRing = new THREE.Mesh(new THREE.TorusGeometry(9.2, 0.028, 8, 180), new THREE.MeshBasicMaterial({
  color: 0x247d93, transparent: true, opacity: 0.32, blending: THREE.AdditiveBlending,
}));
grandRing.position.set(0, 6.2, -1.4);
grandRing.rotation.x = Math.PI * 0.02;
scene.add(grandRing);
const grandRing2 = new THREE.Mesh(new THREE.TorusGeometry(8.4, 0.012, 8, 180), new THREE.MeshBasicMaterial({
  color: C.cyan, transparent: true, opacity: 0.16, blending: THREE.AdditiveBlending,
}));
grandRing2.position.set(0, 6.2, -1.4);
grandRing2.rotation.z = 0.35;
scene.add(grandRing2);

// station arches: sci-fi frames, not buildings
function stationArch(x, z, color, radius = 2.5) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  const arch = new THREE.Mesh(new THREE.TorusGeometry(radius, 0.035, 8, 80), new THREE.MeshBasicMaterial({
    color, transparent: true, opacity: 0.45, blending: THREE.AdditiveBlending,
  }));
  arch.position.y = 2.2;
  arch.rotation.x = 0;
  g.add(arch);
  const sideA = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 1.9, 6), new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.55 }));
  sideA.position.set(-radius, 1.0, 0);
  g.add(sideA);
  const sideB = sideA.clone();
  sideB.position.x = radius;
  g.add(sideB);
  scene.add(g);
}
stationArch(-11.5, 4.6, C.cyan);
stationArch(-6.0, 1.6, C.blue);
stationArch(6.0, 1.6, C.amber);
stationArch(11.5, 4.6, C.red);

const coreLight = new THREE.PointLight(C.green, 1.2, 12, 2);
coreLight.position.set(0, 6.4, 0);
scene.add(coreLight);
const coreBeam = new THREE.Mesh(new THREE.CylinderGeometry(0.4, 3.2, 6.0, 24, 1, true), new THREE.MeshBasicMaterial({
  color: C.green, transparent: true, opacity: 0.03, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false,
}));
coreBeam.position.set(0, 3.2, 0);
scene.add(coreBeam);

// ---------------------------------------------------------------------------
// stations: source, node1, node2, archive
// ---------------------------------------------------------------------------
function stationBase(x, z, color) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  const b = new THREE.Mesh(new THREE.CylinderGeometry(2.0, 2.15, 0.24, 48), new THREE.MeshPhysicalMaterial({
    color: 0x06131c, metalness: 0.8, roughness: 0.22, clearcoat: 1,
  }));
  b.position.y = 0.12;
  b.receiveShadow = true;
  g.add(b);
  const r1 = ringMesh(2.0, 0.022, color, 0.7); r1.position.y = 0.25; g.add(r1);
  const r2 = ringMesh(1.45, 0.012, color, 0.35); r2.position.y = 0.26; g.add(r2);
  scene.add(g);
  return g;
}

// source: data gate + falling records (no building)
const source = new THREE.Group();
source.position.set(-11.5, 0, 4.6);
scene.add(source);
source.add(stationBase(0, 0, C.cyan));
for (const side of [-1, 1]) {
  const p = new THREE.Mesh(new THREE.BoxGeometry(0.14, 4.2, 0.14), new THREE.MeshStandardMaterial({
    color: 0x06131b, metalness: 0.8, roughness: 0.25,
  }));
  p.position.set(side * 1.55, 2.1, 0);
  source.add(p);
  const strip = new THREE.Mesh(new THREE.BoxGeometry(0.035, 3.7, 0.035), new THREE.MeshBasicMaterial({ color: C.cyan }));
  strip.position.set(side * 1.53, 2.1, 0.1);
  source.add(strip);
}
const gateArch = new THREE.Mesh(new THREE.TorusGeometry(1.48, 0.045, 8, 72), new THREE.MeshBasicMaterial({
  color: C.cyan, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending,
}));
gateArch.position.y = 2.1;
gateArch.rotation.x = Math.PI / 2;
source.add(gateArch);
const gateTop = new THREE.Mesh(new THREE.BoxGeometry(3.4, 0.12, 0.22), new THREE.MeshStandardMaterial({ color: 0x081a24, metalness: 0.8, roughness: 0.25 }));
gateTop.position.y = 4.18;
source.add(gateTop);
const sourceFall = [];
for (let i = 0; i < 70; i++) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.18, 0.02), new THREE.MeshBasicMaterial({
    color: C.cyan, transparent: true, opacity: 0.35, blending: THREE.AdditiveBlending, depthWrite: false,
  }));
  m.userData = { off: Math.random(), speed: 0.1 + Math.random() * 0.12 };
  source.add(m);
  sourceFall.push(m);
}
const sourceLabelY = 4.6;
const sourceGlow = new THREE.PointLight(C.cyan, 0.0, 1, 2);
sourceGlow.position.set(0, 1.5, 0);
source.add(sourceGlow);

// Node1: holo command table
const node1 = new THREE.Group();
node1.position.set(-6.0, 0, 1.6);
scene.add(node1);
node1.add(stationBase(0, 0, C.blue));
const holo = model(holoGltf, 1.35, 0.82);
holo.position.set(0, 0.25, 0);
node1.add(holo);
for (const [x, ry] of [[1.8, -0.55], [-1.8, 0.55]]) {
  const con = model(consoleGltf, 0.9, 0.8);
  con.position.set(x, 0, 0.1);
  con.rotation.y = ry;
  node1.add(con);
}
const taskPanels = [];
for (let i = 0; i < 4; i++) {
  const a = -0.8 + i * 0.5;
  const panel = new THREE.Mesh(new THREE.PlaneGeometry(0.8, 0.42), new THREE.MeshBasicMaterial({
    color: [C.cyan, C.blue, C.green, C.amber][i], transparent: true, opacity: 0.28,
    side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false,
  }));
  panel.position.set(Math.cos(a) * 1.3, 1.8, Math.sin(a) * 0.7);
  panel.rotation.y = -a + Math.PI / 2;
  node1.add(panel);
  taskPanels.push(panel);
}
const n1Light = new THREE.PointLight(C.blue, 0.65, 8, 2);
n1Light.position.set(0, 1.4, 0);
node1.add(n1Light);

// Node2: racks + GPU
const node2 = new THREE.Group();
node2.position.set(6.0, 0, 1.6);
scene.add(node2);
node2.add(stationBase(0, 0, C.amber));
for (let i = 0; i < 3; i++) {
  const a = -0.65 + i * 0.65;
  const rack = model(rackGltf, 1.85, 0.62);
  rack.position.set(Math.cos(a) * 1.1, 0, Math.sin(a) * 0.55);
  rack.rotation.y = -a + Math.PI / 2;
  node2.add(rack);
}
const gpu = model(gpuGltf, 0.62, 0.85);
gpu.position.set(0, 2.3, 0);
gpu.rotation.z = 0.08;
node2.add(gpu);
const cool = [];
for (let i = 0; i < 3; i++) {
  const r = ringMesh(1.15 + i * 0.18, 0.012, C.amber, 0.55 - i * 0.1);
  r.position.y = 1.25 + i * 0.26;
  node2.add(r);
  cool.push(r);
}
const n2Light = new THREE.PointLight(C.amber, 0.65, 8, 2);
n2Light.position.set(0, 1.4, 0);
node2.add(n2Light);

// Archive: four evidence panels on a free stand
const archive = new THREE.Group();
archive.position.set(11.5, 0, 4.6);
scene.add(archive);
archive.add(stationBase(0, 0, C.red));
const archiveTextures = [];
const archiveDefs = [
  ["资金网络", "#3de6d1", ["42,175 条流水", "3,492 个账户", "93 个可疑"]],
  ["重点账户", "#f4b84e", ["归集 10 个", "环链 12 条", "快进快出 37"]],
  ["风险判断", "#ff6b7a", ["多层归集", "环环相扣", "交叉印证"]],
  ["侦查建议", "#67e5a8", ["锁定核心", "追查环路", "固定证据"]],
];
archiveDefs.forEach(([title, color, lines]) => {
  const canvas = document.createElement("canvas");
  canvas.width = 512; canvas.height = 340;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "rgba(2, 10, 16, .95)"; ctx.fillRect(0, 0, 512, 340);
  ctx.strokeStyle = color; ctx.globalAlpha = 0.65; ctx.lineWidth = 2; ctx.strokeRect(10, 10, 492, 320);
  ctx.globalAlpha = 1; ctx.fillStyle = color; ctx.font = "700 28px Microsoft YaHei"; ctx.fillText(title, 26, 55);
  ctx.fillStyle = "#bfdce8"; ctx.font = "19px Microsoft YaHei";
  lines.forEach((ln, i) => ctx.fillText(ln, 28, 118 + i * 42));
  ctx.globalAlpha = 0.22;
  for (let i = 0; i < 5; i++) ctx.fillRect(28, 260 + i * 13, 110 + Math.random() * 260, 2);
  const tex = new THREE.CanvasTexture(canvas); tex.colorSpace = THREE.SRGBColorSpace; archiveTextures.push(tex);
});
const archiveCards = [];
archiveDefs.forEach(([title, color], i) => {
  const card = new THREE.Mesh(new THREE.PlaneGeometry(2.0, 1.3), new THREE.MeshBasicMaterial({
    map: archiveTextures[i], transparent: true, opacity: 0.96, side: THREE.DoubleSide,
  }));
  card.position.set(i % 2 === 0 ? -1.15 : 1.15, i < 2 ? 1.55 : 2.9, 0.2);
  archive.add(card);
  archiveCards.push(card);
});
for (const side of [-1.5, 1.5]) {
  const post = new THREE.Mesh(new THREE.BoxGeometry(0.06, 3.5, 0.06), new THREE.MeshStandardMaterial({ color: 0x140a0d, metalness: 0.7, roughness: 0.3 }));
  post.position.set(side, 1.75, 0.1);
  archive.add(post);
}
const archHalo = ringMesh(2.1, 0.022, C.red, 0.55);
archHalo.position.y = 3.7;
archive.add(archHalo);
const archLight = new THREE.PointLight(C.red, 0.6, 7, 2);
archLight.position.set(0, 1.8, 0);
archive.add(archLight);

// ---------------------------------------------------------------------------
// one route: source → node1 → graph → node2 → archive
// ---------------------------------------------------------------------------
const routePoints = [
  new THREE.Vector3(-11.5, 3.5, 4.6),
  new THREE.Vector3(-6.0, 4.0, 1.6),
  new THREE.Vector3(0, 10.0, 0),
  new THREE.Vector3(6.0, 4.0, 1.6),
  new THREE.Vector3(11.5, 3.5, 4.6),
];
const routeColors = [C.cyan, C.blue, C.green, C.amber];
const flowSegments = [];
const flowPackets = [];
for (let i = 0; i < 4; i++) {
  const curve = new THREE.CatmullRomCurve3([
    routePoints[i],
    new THREE.Vector3((routePoints[i].x + routePoints[i + 1].x) / 2, Math.max(routePoints[i].y, routePoints[i + 1].y) + 1.4, (routePoints[i].z + routePoints[i + 1].z) / 2),
    routePoints[i + 1],
  ], false, "catmullrom", 0.4);
  const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 64, 0.035, 6, false), new THREE.MeshBasicMaterial({
    color: routeColors[i], transparent: true, opacity: 0.18, blending: THREE.AdditiveBlending, depthWrite: false,
  }));
  scene.add(tube);
  const arrows = [];
  for (let k = 0; k < 5; k++) {
    const u = (k + 0.5) / 5;
    const p = curve.getPointAt(u);
    const t = curve.getTangentAt(u);
    const ar = new THREE.Mesh(new THREE.ConeGeometry(0.09, 0.26, 3), new THREE.MeshBasicMaterial({
      color: routeColors[i], transparent: true, opacity: 0.7, blending: THREE.AdditiveBlending, depthWrite: false,
    }));
    ar.position.copy(p);
    ar.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), t);
    scene.add(ar);
    arrows.push(ar);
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
// data conveyor / factory gantry — physical data line, no buildings
// ---------------------------------------------------------------------------
const beltPoints = [
  new THREE.Vector3(-11.5, 0.62, 4.6),
  new THREE.Vector3(-8.8, 0.62, 3.0),
  new THREE.Vector3(-6.0, 0.62, 1.6),
  new THREE.Vector3(-3.0, 0.62, 0.8),
  new THREE.Vector3(0, 0.62, 0),
  new THREE.Vector3(3.0, 0.62, 0.8),
  new THREE.Vector3(6.0, 0.62, 1.6),
  new THREE.Vector3(8.8, 0.62, 3.0),
  new THREE.Vector3(11.5, 0.62, 4.6),
];
const beltCurve = new THREE.CatmullRomCurve3(beltPoints, false, "catmullrom", 0.35);
const belt = new THREE.Mesh(
  new THREE.TubeGeometry(beltCurve, 180, 0.34, 8, false),
  new THREE.MeshStandardMaterial({ color: 0x0a1822, metalness: 0.78, roughness: 0.32 })
);
belt.castShadow = true;
belt.receiveShadow = true;
scene.add(belt);
const beltLine = new THREE.Mesh(
  new THREE.TubeGeometry(beltCurve, 180, 0.015, 6, false),
  new THREE.MeshBasicMaterial({ color: C.cyan, transparent: true, opacity: 0.65, blending: THREE.AdditiveBlending })
);
beltLine.position.y = 0.035;
scene.add(beltLine);
// conveyor support struts
for (let i = 0; i < 18; i++) {
  const u = (i + 0.5) / 18;
  const p = beltCurve.getPointAt(u);
  const leg = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.55, 0.08), new THREE.MeshStandardMaterial({ color: 0x08141d, metalness: 0.8, roughness: 0.3 }));
  leg.position.set(p.x, 0.3, p.z);
  scene.add(leg);
  const glow = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.03, 0.03), new THREE.MeshBasicMaterial({ color: C.cyan }));
  glow.position.set(p.x, 0.62, p.z);
  scene.add(glow);
}
// data crates on the conveyor
const crates = [];
for (let i = 0; i < 22; i++) {
  const color = [C.cyan, C.blue, C.green, C.amber][i % 4];
  const crate = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.2, 0.28), new THREE.MeshStandardMaterial({
    color: 0x07121b, metalness: 0.6, roughness: 0.35, emissive: color, emissiveIntensity: 0.45,
  }));
  crate.userData = { off: i / 22, speed: 0.025 + Math.random() * 0.012, color };
  scene.add(crate);
  crates.push(crate);
}
// overhead gantry frames
for (let i = 0; i < 5; i++) {
  const x = -12 + i * 6;
  const g = new THREE.Group();
  for (const z of [-3.8, 3.8]) {
    const post = new THREE.Mesh(new THREE.BoxGeometry(0.12, 6.8, 0.12), new THREE.MeshStandardMaterial({ color: 0x07131c, metalness: 0.85, roughness: 0.3 }));
    post.position.set(x, 3.4, z);
    g.add(post);
    const strip = new THREE.Mesh(new THREE.BoxGeometry(0.035, 5.8, 0.035), new THREE.MeshBasicMaterial({ color: C.cyan, transparent: true, opacity: 0.35 }));
    strip.position.set(x + 0.07, 3.4, z);
    g.add(strip);
  }
  const beam = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.14, 7.8), new THREE.MeshStandardMaterial({ color: 0x07131c, metalness: 0.85, roughness: 0.3 }));
  beam.position.set(x, 6.8, 0);
  g.add(beam);
  const lamp = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.05, 2.2), new THREE.MeshBasicMaterial({ color: C.cyan, transparent: true, opacity: 0.8 }));
  lamp.position.set(x, 6.65, 0);
  g.add(lamp);
  scene.add(g);
}
// background server racks: depth, not walls
for (let i = 0; i < 8; i++) {
  const rack = model(rackGltf, 1.9, 0.45);
  rack.position.set(-12 + i * 3.4, 0, -7.0);
  scene.add(rack);
}
// pipes along the back of the stage
for (const z of [-5.2, -6.2]) {
  const pipe = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 26, 8), new THREE.MeshStandardMaterial({ color: 0x0a1e27, metalness: 0.8, roughness: 0.35 }));
  pipe.rotation.z = Math.PI / 2;
  pipe.position.set(0, 0.65, z);
  scene.add(pipe);
}

// floating shards / dust around stage
const shards = [];
for (let i = 0; i < 60; i++) {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(0.3, 0.1), new THREE.MeshBasicMaterial({
    color: i % 4 === 0 ? C.amber : C.cyan, transparent: true, opacity: 0.25 + Math.random() * 0.3,
    blending: THREE.AdditiveBlending, side: THREE.DoubleSide, depthWrite: false,
  }));
  m.userData = {
    radius: 5 + Math.random() * 12,
    angle: Math.random() * Math.PI * 2,
    y: 0.8 + Math.random() * 9,
    speed: 0.04 + Math.random() * 0.08,
    phase: Math.random() * Math.PI * 2,
  };
  scene.add(m);
  shards.push(m);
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
addLabel("source", "src", "源数据入口", "42,175 条 · CSV", new THREE.Vector3(-11.5, 5.6, 4.6),
  "银行流水从导入目录进入 Node1，做字段归一、去重和质量检查。");
addLabel("n1", "n1", "NODE 1 / 总控", "TASK · QUEUE · REPORT", new THREE.Vector3(-6.0, 3.9, 1.6),
  "Node1 总控：任务下发、Supervisor 调度、任务队列、报告汇总和节点状态。");
addLabel("n3", "n3", "NODE 3 / 图数据", "NEO4J · PANDAS · RULES", new THREE.Vector3(0, 11.4, 0),
  "Node3 图分析：3,492 个账户、42,175 条边，执行归集、环链、快进快出规则。");
addLabel("n2", "n2", "NODE 2 / 算力", "GPU · OLLAMA · REPORT", new THREE.Vector3(6.0, 3.9, 1.6),
  "Node2 算力：服务器机柜、GPU、Ollama 本地报告和日志解读。");
addLabel("report", "rep", "报告 / 证据归档", "REPORT · EVIDENCE JSON", new THREE.Vector3(11.5, 4.9, 4.6),
  "报告与 evidence 归档到 Node1；四块证据面板对应网络、账户、判断、建议。");

// ---------------------------------------------------------------------------
// stage state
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
  camera.position.set(18, 12, 24);
  controls.target.set(0, 4.0, 0);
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

  for (const crate of crates) {
    const u = (crate.userData.off + time * crate.userData.speed) % 1;
    const pos = beltCurve.getPointAt(u);
    crate.position.set(pos.x, 0.86, pos.z);
    crate.rotation.y = time * 0.8 + crate.userData.off * 6.0;
  }
  for (const p of flowPackets) {
    const u = (p.userData.offset + time * p.userData.speed) % 1;
    p.position.copy(p.userData.curve.getPointAt(u));
  }
  flowSegments.forEach((s, i) => {
    const active = i === stage.seg;
    s.tube.material.opacity = active ? 0.58 : 0.09;
    s.arrows.forEach((a) => { a.material.opacity = active ? 0.9 : 0.12; });
    s.packets.forEach((p) => {
      p.material.opacity = active ? 1 : 0.06;
      p.scale.setScalar(active ? 1.15 : 0.5);
    });
  });

  orbit.rotation.y += dt * 0.12;
  cage.rotation.y -= dt * 0.04;
  orbitRingA.rotation.z += dt * 0.05;
  orbitRingB.rotation.z -= dt * 0.035;
  grandRing.rotation.z += dt * 0.01;
  grandRing2.rotation.z -= dt * 0.012;
  halo1.rotation.z += dt * 0.05;
  halo2.rotation.z -= dt * 0.025;
  archiveCards.forEach((c, i) => { c.position.y = (i < 2 ? 1.55 : 2.75) + Math.sin(time * 1.1 + i) * 0.03; });
  node1.children.forEach((c) => {
    if (c.geometry && c.geometry.type === "PlaneGeometry") c.rotation.z = Math.sin(time * 0.8) * 0.02;
  });
  cool.forEach((r, i) => { r.rotation.z += dt * (0.18 + i * 0.06); });
  gpu.rotation.y += dt * 0.6;
  gpu.position.y = 2.3 + Math.sin(time * 1.6) * 0.06;
  sourceFall.forEach((m, i) => {
    const d = m.userData;
    const y = 4.0 - ((time * d.speed + d.off) % 1) * 2.3;
    m.position.set((Math.random() - 0.5) * 0.8 + Math.sin(i) * 0.28, y, 0.55);
    m.material.opacity = 0.15 + 0.22 * (0.5 + 0.5 * Math.sin(time * 2 + i));
  });
  holoPanels.forEach((p, i) => { p.position.y = 3.3 + (i % 2) * 0.7 + Math.sin(time * 0.7 + i) * 0.08; });
  pylons.forEach((p, i) => { p.rotation.y += dt * (0.06 + (i % 3) * 0.02); });
  rig.rotation.y += dt * 0.035;
  shards.forEach((m) => {
    const d = m.userData;
    const a = d.angle + time * d.speed;
    m.position.set(Math.cos(a) * d.radius, d.y + Math.sin(time * 0.6 + d.phase) * 0.35, Math.sin(a) * d.radius);
    m.rotation.y = a + Math.PI / 2;
  });
  stars.rotation.y += dt * 0.0015;

  graphRoot.scale.lerp(tmpV.set(stage.target === "n3" ? 1.04 : 1, stage.target === "n3" ? 1.04 : 1, stage.target === "n3" ? 1.04 : 1), 0.04);
  source.scale.lerp(tmpV.set(stage.target === "source" ? 1.035 : 1, stage.target === "source" ? 1.035 : 1, stage.target === "source" ? 1.035 : 1), 0.05);
  archive.scale.lerp(tmpV.set(stage.target === "report" ? 1.035 : 1, stage.target === "report" ? 1.035 : 1, stage.target === "report" ? 1.035 : 1), 0.05);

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








