import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { CONFIG } from './config.js';
import { DoorManager } from './doors.js';
import { CollisionSystem } from './collision.js';
import { FloorPlanManager } from './floorplan.js';
import { WalkController } from './controls.js';
import { GalleryCarousel } from './gallery.js';
import { MirrorManager } from './mirrors.js';

// ---------- DOM References ----------
const viewport = document.getElementById('viewport');
const roomLabelsEl = document.getElementById('room-labels');
const loadingScreen = document.getElementById('loading-screen');
const loadingBarFill = document.getElementById('loading-bar-fill');
const loadingStatus = document.getElementById('loading-status');
const btnLifeSize = document.getElementById('btn-mode-lifesize');
const btnBirdsEye = document.getElementById('btn-mode-birdseye');
const btnTopDown = document.getElementById('btn-topdown');
const floorplanCtaRow = document.getElementById('floorplan-cta-row');
const galleryLauncher = document.getElementById('gallery-launcher');
const unitDetailsPanel = document.getElementById('unit-details-panel');
const detailsScrim = document.getElementById('details-scrim');
const btnDetailsHandle = document.getElementById('btn-details-handle');
const btnFps = document.getElementById('btn-fps');
const btnDoors = document.getElementById('btn-doors');
const btnDoorsLabel = document.getElementById('btn-doors-label');
const btnHelp = document.getElementById('btn-help');
const helpModal = document.getElementById('help-modal');
const btnHelpClose = document.getElementById('btn-help-close');
const galleryModal = document.getElementById('gallery-modal');
const crosshairEl = document.getElementById('crosshair');
const interactionTipEl = document.getElementById('interaction-tip');
const teleportCueEl = document.getElementById('teleport-cue');
const teleportCueTextEl = document.getElementById('teleport-cue-text');
const roomNameEl = document.getElementById('room-name');
const modeHintEl = document.getElementById('mode-hint');
const joystickEl = document.getElementById('touch-joystick');
const knobEl = document.getElementById('touch-knob');

// ---------- Core Three.js Setup ----------
const renderer = new THREE.WebGLRenderer({
  antialias: true,
  powerPreference: 'high-performance',
});
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
viewport.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0xc8dff5);

const camera = new THREE.PerspectiveCamera(
  64,
  window.innerWidth / window.innerHeight,
  0.08,
  240
);

// OrbitControls for Bird's-Eye / Floor Plan mode
const orbitControls = new OrbitControls(camera, renderer.domElement);
orbitControls.enableDamping = true;
orbitControls.dampingFactor = 0.08;
orbitControls.maxPolarAngle = Math.PI * 0.46;
orbitControls.minPolarAngle = 0.02;
orbitControls.minDistance = 4.0;
orbitControls.maxDistance = 26.0;
orbitControls.enabled = false;

// ---------- Lighting (Bright Tropical Coastal Daylight + Soft Interior Fill) ----------
const hemiLight = new THREE.HemisphereLight(0xf3f8ff, 0xd8d0c4, 1.05);
hemiLight.position.set(6, 12, -4);
scene.add(hemiLight);

// Main sunlight from South-Southeast (streaming into Balcony, Living, Study, Bed 2, Master)
const sunLight = new THREE.DirectionalLight(0xfff8eb, 1.45);
sunLight.position.set(14, 18, 12);
sunLight.castShadow = true;
sunLight.shadow.mapSize.set(2048, 2048);
sunLight.shadow.camera.near = 2;
sunLight.shadow.camera.far = 45;
sunLight.shadow.camera.left = -12;
sunLight.shadow.camera.right = 14;
sunLight.shadow.camera.top = 12;
sunLight.shadow.camera.bottom = -12;
sunLight.shadow.bias = -0.0005;
sunLight.shadow.normalBias = 0.025;
scene.add(sunLight);
sunLight.target.position.set(6, 0, -4);
scene.add(sunLight.target);

// Gentle cool sky bounce from opposite side to keep North rooms & hallway luminous
const fillLight = new THREE.DirectionalLight(0xdcebff, 0.55);
fillLight.position.set(-8, 10, -14);
scene.add(fillLight);

// Soft interior fill lights so bathrooms, walk-in closet, kitchen & HS stay crisp with ceilings on
const interiorLightPositions = [
  [2.2, 2.55, -5.8, 0.42, 7.5], // Dining & Kitchen
  [6.0, 2.55, -5.6, 0.36, 6.0], // Bath 2 & Hallway
  [10.1, 2.55, -5.6, 0.36, 6.0], // Master Bath & WIC
  [5.8, 2.55, -7.5, 0.28, 4.5], // Household Shelter
];
for (const [lx, ly, lz, intensity, distance] of interiorLightPositions) {
  const pt = new THREE.PointLight(0xfffaf0, intensity, distance, 1.6);
  pt.position.set(lx, ly, lz);
  scene.add(pt);
}

// ---------- App State ----------
let mode = 'birdseye'; // Start on Floor Plan mode ('birdseye' | 'lifesize')
let doorManager = null;
let collision = null;
let floorPlan = null;
let walkController = null;
let galleryCarousel = null;
let mirrorManager = null;
let entranceBackdrop = null;
let modelRoot = null;
let skyboxTexture = null;

// Rich darker sandstone-caramel tan radial gradient (~25% darker for stronger contrast)
function createFloorPlanTanTexture() {
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 512;
  const ctx = canvas.getContext('2d');
  const grad = ctx.createRadialGradient(256, 224, 30, 256, 256, 375);
  grad.addColorStop(0, '#a89070');
  grad.addColorStop(0.55, '#927a5b');
  grad.addColorStop(1, '#786144');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 512, 512);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}
const floorPlanBgTexture = createFloorPlanTanTexture();

// Build a recessed dark-to-black gradient alcove behind Door_Entrance + flush threshold floor
// so there is zero gap beneath the entrance door and opening it shows a clean dark corridor fade.
function createEntranceBackdrop(root) {
  let trimL = null;
  let trimR = null;
  let trimT = null;
  root.traverse((obj) => {
    if (!obj.isMesh) return;
    if (obj.name === 'Door_Entrance_Trim_L') trimL = obj;
    else if (obj.name === 'Door_Entrance_Trim_R') trimR = obj;
    else if (obj.name === 'Door_Entrance_Trim_T') trimT = obj;
  });

  if (!trimL || !trimR || !trimT) return null;

  const box = new THREE.Box3()
    .expandByObject(trimL)
    .expandByObject(trimR)
    .expandByObject(trimT);

  const padX = 0.08;
  const minX = box.min.x - padX;
  const maxX = box.max.x + padX;
  const width = maxX - minX;
  const height = box.max.y + 0.08;
  const depth = 1.3;
  // Start alcove slightly inside outer wall thickness (behind door leaf) so no seam appears
  const frontZ = box.min.z + 0.04;
  // Extend threshold floor forward to overlap cleanly with interior Floor_Dining_Kitchen
  const thresholdMaxZ = box.max.z + 0.05;
  const floorDepth = thresholdMaxZ - (frontZ - depth);
  const floorCenterZ = (thresholdMaxZ + (frontZ - depth)) * 0.5;
  const cx = (minX + maxX) * 0.5;
  const cy = height * 0.5;

  // Back wall vertical/radial charcoal-to-black gradient
  const backCanvas = document.createElement('canvas');
  backCanvas.width = 256;
  backCanvas.height = 512;
  const bCtx = backCanvas.getContext('2d');
  const bGrad = bCtx.createRadialGradient(128, 290, 20, 128, 256, 260);
  bGrad.addColorStop(0, '#16181c');
  bGrad.addColorStop(0.55, '#090a0c');
  bGrad.addColorStop(1, '#020203');
  bCtx.fillStyle = bGrad;
  bCtx.fillRect(0, 0, 256, 512);
  const backTex = new THREE.CanvasTexture(backCanvas);
  backTex.colorSpace = THREE.SRGBColorSpace;

  // Side/floor/ceiling depth gradient fading from muted corridor shadow to pure black
  const sideCanvas = document.createElement('canvas');
  sideCanvas.width = 256;
  sideCanvas.height = 64;
  const sCtx = sideCanvas.getContext('2d');
  const sGrad = sCtx.createLinearGradient(0, 0, 256, 0);
  sGrad.addColorStop(0, '#1c1f24');
  sGrad.addColorStop(0.45, '#0b0c0f');
  sGrad.addColorStop(1, '#020203');
  sCtx.fillStyle = sGrad;
  sCtx.fillRect(0, 0, 256, 64);
  const sideTex = new THREE.CanvasTexture(sideCanvas);
  sideTex.colorSpace = THREE.SRGBColorSpace;

  const backMat = new THREE.MeshBasicMaterial({ map: backTex, side: THREE.FrontSide });
  const sideMat = new THREE.MeshBasicMaterial({ map: sideTex, side: THREE.FrontSide });

  const group = new THREE.Group();
  group.name = 'Entrance_BlackBackdrop';

  // Back panel (faces +Z into the apartment)
  const backPlane = new THREE.Mesh(new THREE.PlaneGeometry(width, height), backMat);
  backPlane.position.set(cx, cy, frontZ - depth);
  group.add(backPlane);

  // Left inner side wall (x = minX, faces +X; rotateY(+PI/2) puts u=0 at frontZ, u=1 at back)
  const leftPlane = new THREE.Mesh(new THREE.PlaneGeometry(depth, height), sideMat);
  leftPlane.rotation.y = Math.PI / 2;
  leftPlane.position.set(minX, cy, frontZ - depth * 0.5);
  leftPlane.material = sideMat.clone();
  leftPlane.material.side = THREE.DoubleSide;
  group.add(leftPlane);

  // Right inner side wall (x = maxX, faces -X; flip U so u=0 is at frontZ, u=1 at back)
  const rightPlane = new THREE.Mesh(new THREE.PlaneGeometry(depth, height), sideMat);
  rightPlane.rotation.y = -Math.PI / 2;
  rightPlane.position.set(maxX, cy, frontZ - depth * 0.5);
  rightPlane.scale.x = -1;
  rightPlane.material = sideMat.clone();
  rightPlane.material.side = THREE.DoubleSide;
  group.add(rightPlane);

  // Seamless flush threshold + alcove floor plane (y = -0.001) eliminates any gap beneath the door
  const floorPlane = new THREE.Mesh(new THREE.PlaneGeometry(floorDepth, width), sideMat);
  floorPlane.rotation.x = -Math.PI / 2;
  floorPlane.rotation.z = -Math.PI / 2;
  floorPlane.position.set(cx, -0.001, floorCenterZ);
  floorPlane.material = sideMat.clone();
  floorPlane.material.side = THREE.DoubleSide;
  group.add(floorPlane);

  // Ceiling plane (y = height, faces -Y)
  const ceilPlane = new THREE.Mesh(new THREE.PlaneGeometry(depth, width), sideMat);
  ceilPlane.rotation.x = Math.PI / 2;
  ceilPlane.rotation.z = Math.PI / 2;
  ceilPlane.position.set(cx, height, frontZ - depth * 0.5);
  ceilPlane.material = sideMat.clone();
  ceilPlane.material.side = THREE.DoubleSide;
  group.add(ceilPlane);

  group.visible = false; // Shown only in Life-Size mode
  scene.add(group);
  return group;
}

// Unit Details drawer state: open by default on wide desktop Floor Plan (>= 1100px),
// auto-minimized when entering Life-Size or on narrow/mobile screens.
let detailsOpen = window.innerWidth >= 1100;
let lastWasMobileSheet = window.innerWidth <= 920;

function syncDetailsPanel() {
  const isMobileSheet = window.innerWidth <= 920;
  // Auto-collapse smoothly if viewport crosses from desktop into mobile sheet layout
  if (isMobileSheet && !lastWasMobileSheet) {
    detailsOpen = false;
  }
  lastWasMobileSheet = isMobileSheet;

  // Keep drawer available in BOTH Floor Plan and Life-Size modes
  unitDetailsPanel.classList.remove('hidden');
  unitDetailsPanel.classList.toggle('is-open', detailsOpen);
  detailsScrim.classList.toggle('hidden', !(detailsOpen && isMobileSheet));
  btnDetailsHandle.setAttribute('aria-expanded', String(detailsOpen));
}

function setDetailsOpen(open) {
  detailsOpen = open;
  syncDetailsPanel();
}

// Device-aware teleport cue & first-load Living Room beacon
const isTouchCapable =
  'ontouchstart' in window || navigator.maxTouchPoints > 0;
const defaultTeleportCue = isTouchCapable
  ? 'Double-tap any room to teleport'
  : 'Double-click any room to teleport';
let introBeaconActive = true;
let introBeaconTimer = null;
let touchTapResetTimer = null;

function setTeleportCueText(text, highlight = false) {
  teleportCueTextEl.textContent = text;
  teleportCueEl.classList.toggle('is-active', highlight);
}

function dismissIntroBeacon() {
  if (!introBeaconActive) return;
  introBeaconActive = false;
  if (introBeaconTimer) {
    clearTimeout(introBeaconTimer);
    introBeaconTimer = null;
  }
  teleportCueEl.classList.remove('is-intro-pulse');
}

function showIntroBeacon() {
  if (!introBeaconActive || !floorPlan) return;
  const livingCenter = floorPlan.getRoomCenter('Living');
  if (livingCenter) {
    floorPlan.showReticleAt(new THREE.Vector3(livingCenter.x, 0.02, livingCenter.z));
  }
  teleportCueEl.classList.add('is-intro-pulse');
  introBeaconTimer = setTimeout(() => {
    if (introBeaconActive) {
      dismissIntroBeacon();
      if (mode === 'birdseye' && !hasPointerMoved) {
        floorPlan?.hideReticle();
      }
    }
  }, 4800);
}
// Smooth camera transition state
let transition = null;
let lastWalkPose = {
  x: CONFIG.initialPose.position.x,
  z: CONFIG.initialPose.position.z,
  yaw: CONFIG.initialPose.yaw,
  pitch: CONFIG.initialPose.pitch,
};

// Raycaster & pointer state
const raycaster = new THREE.Raycaster();
const pointerNDC = new THREE.Vector2();
let lastPointerClient = { clientX: window.innerWidth * 0.5, clientY: window.innerHeight * 0.5 };
let hasPointerMoved = false;
let lastHoverCheck = 0;

// Mobile double-tap tracker for Bird's-Eye teleport
let lastTapTime = 0;
let lastTapPos = { x: 0, y: 0 };

// ---------- Load 360° Panoramic Backdrop ----------
function loadSkybox() {
  return new Promise((resolve) => {
    const texLoader = new THREE.TextureLoader();
    texLoader.load(
      CONFIG.skyboxUrl,
      (tex) => {
        tex.mapping = THREE.EquirectangularReflectionMapping;
        tex.colorSpace = THREE.SRGBColorSpace;
        skyboxTexture = tex;
        if (mode === 'lifesize') {
          scene.background = tex;
        }
        scene.backgroundRotation.y = CONFIG.skyboxRotationY;

        // Generate soft environment reflections from the coastal panorama
        const pmrem = new THREE.PMREMGenerator(renderer);
        pmrem.compileEquirectangularShader();
        const envRT = pmrem.fromEquirectangular(tex);
        scene.environment = envRT.texture;
        scene.environmentIntensity = 0.55;
        pmrem.dispose();
        resolve();
      },
      undefined,
      () => {
        resolve();
      }
    );
  });
}

// ---------- Load Apartment GLB ----------
function loadApartment() {
  return new Promise((resolve, reject) => {
    const loader = new GLTFLoader();
    loader.load(
      CONFIG.modelUrl,
      (gltf) => {
        modelRoot = gltf.scene;
        modelRoot.traverse((obj) => {
          if (!obj.isMesh) return;
          const name = obj.name || '';
          const isGlass =
            name.includes('Glass') ||
            (obj.material && obj.material.transparent && obj.material.opacity < 0.9);

          obj.castShadow = !isGlass && !name.startsWith('Floor_') && !name.startsWith('Slab_');
          obj.receiveShadow = true;

          // Refine materials for crisp WebGL rendering
          if (obj.material) {
            if (obj.material.name === 'Mat_ClearGlass') {
              obj.material.transparent = true;
              obj.material.opacity = 0.22;
              obj.material.roughness = 0.06;
              obj.material.depthWrite = false;
            } else if (obj.material.name === 'Mat_FrostedGlass') {
              obj.material.transparent = true;
              obj.material.opacity = 0.72;
              obj.material.roughness = 0.38;
            } else if (obj.material.name === 'Mat_SmokedGlass') {
              obj.material.transparent = true;
              obj.material.opacity = 0.74;
              obj.material.roughness = 0.08;
            } else if (obj.material.name === 'Mat_Mirror') {
              obj.material.metalness = 0.92;
              obj.material.roughness = 0.06;
            }
          }
        });

        scene.add(modelRoot);
        resolve(modelRoot);
      },
      (progress) => {
        if (progress.total > 0) {
          const pct = Math.min(95, Math.round((progress.loaded / progress.total) * 90) + 8);
          loadingBarFill.style.width = `${pct}%`;
          loadingStatus.textContent = `Loading 3D residence (${pct}%)…`;
        }
      },
      (err) => reject(err)
    );
  });
}

// ---------- Mode Switching & Smooth Transitions ----------
function startCameraTransition({
  toPos,
  toQuat,
  toTarget = null,
  duration = 0.65,
  onComplete = null,
}) {
  transition = {
    startTime: performance.now() / 1000,
    duration,
    fromPos: camera.position.clone(),
    toPos: toPos.clone(),
    fromQuat: camera.quaternion.clone(),
    toQuat: toQuat.clone(),
    toTarget: toTarget ? toTarget.clone() : null,
    onComplete,
  };
}

function switchToBirdsEye(topDown = false, immediate = false) {
  if (!floorPlan || !walkController) return;
  if (mode === 'lifesize' && !immediate) {
    lastWalkPose = {
      x: camera.position.x,
      z: camera.position.z,
      yaw: walkController.yaw,
      pitch: walkController.pitch,
    };
  }
  mode = 'birdseye';
  walkController.setEnabled(false);
  orbitControls.enabled = false; // Enabled once glide finishes
  doorManager.setHoveredDoor(null);
  hideTip();

  // Cut away ceilings, ceiling lamps/wires, and bulkheads; apply rich tan gradient backdrop
  floorPlan.setCeilingsVisible(false);
  floorPlan.setLabelsVisible(true);
  if (entranceBackdrop) entranceBackdrop.visible = false;
  scene.background = floorPlanBgTexture;

  btnLifeSize.classList.remove('active');
  btnLifeSize.setAttribute('aria-selected', 'false');
  btnBirdsEye.classList.add('active');
  btnBirdsEye.setAttribute('aria-selected', 'true');
  btnTopDown.classList.remove('hidden');
  floorplanCtaRow.classList.remove('hidden');
  teleportCueEl.classList.remove('hidden');
  setTeleportCueText(defaultTeleportCue, false);
  btnFps.classList.add('hidden');
  crosshairEl.classList.add('hidden');
  modeHintEl.classList.add('hidden');
  document.body.classList.add('mode-floorplan');
  roomNameEl.textContent = 'Floor Plan';
  // Open by default on wide desktop Floor Plan; keep collapsed on mobile
  detailsOpen = window.innerWidth >= 1100;
  syncDetailsPanel();

  const pose = floorPlan.getDefaultBirdsEyePose(topDown, camera.aspect);
  if (immediate) {
    transition = null;
    camera.position.copy(pose.position);
    camera.lookAt(pose.target);
    orbitControls.target.copy(pose.target);
    orbitControls.update();
    orbitControls.enabled = true;
    return;
  }

  const dummyCam = camera.clone();
  dummyCam.position.copy(pose.position);
  dummyCam.lookAt(pose.target);

  startCameraTransition({
    toPos: pose.position,
    toQuat: dummyCam.quaternion,
    toTarget: pose.target,
    duration: 0.65,
    onComplete: () => {
      orbitControls.target.copy(pose.target);
      orbitControls.update();
      orbitControls.enabled = true;
    },
  });
}

function switchToLifeSize(targetX = null, targetZ = null, customYaw = null) {
  if (!floorPlan || !walkController) return;
  mode = 'lifesize';
  orbitControls.enabled = false;
  galleryCarousel?.close();
  dismissIntroBeacon();
  floorPlan.setLabelsVisible(false);
  floorPlan.setCeilingsVisible(true);
  if (entranceBackdrop) entranceBackdrop.visible = true;
  if (skyboxTexture) {
    scene.background = skyboxTexture;
  }
  hideTip();

  btnBirdsEye.classList.remove('active');
  btnBirdsEye.setAttribute('aria-selected', 'false');
  btnLifeSize.classList.add('active');
  btnLifeSize.setAttribute('aria-selected', 'true');
  btnTopDown.classList.add('hidden');
  floorplanCtaRow.classList.add('hidden');
  teleportCueEl.classList.add('hidden');
  btnFps.classList.remove('hidden');
  modeHintEl.classList.remove('hidden');
  document.body.classList.remove('mode-floorplan');
  // Auto-minimize Unit Details drawer when entering Life-Size mode (still expandable via handle)
  detailsOpen = false;
  syncDetailsPanel();
  modeHintEl.innerHTML =
    '<kbd>WASD</kbd> / <kbd>Arrows</kbd> Move &middot; Drag to look &middot; Click doors to open';

  const destX = targetX !== null ? targetX : lastWalkPose.x;
  const destZ = targetZ !== null ? targetZ : lastWalkPose.z;
  const resolved = collision.resolvePosition(destX, destZ, CONFIG.playerRadius);

  // Pick a pleasant initial facing direction when teleporting (toward South/Balcony or apartment center)
  let destYaw = customYaw !== null ? customYaw : lastWalkPose.yaw;
  let destPitch = targetX !== null ? 0 : lastWalkPose.pitch;
  if (targetX !== null && customYaw === null) {
    destYaw = Math.PI; // Look South toward natural daylight & coastal panorama
  }

  const dummyCam = camera.clone();
  dummyCam.rotation.order = 'YXZ';
  dummyCam.position.set(resolved.x, CONFIG.eyeHeight, resolved.z);
  dummyCam.rotation.set(destPitch, destYaw, 0, 'YXZ');

  startCameraTransition({
    toPos: dummyCam.position,
    toQuat: dummyCam.quaternion,
    duration: 0.65,
    onComplete: () => {
      walkController.setPose(resolved.x, resolved.z, destYaw, destPitch);
      walkController.setEnabled(true);
      roomNameEl.textContent = collision.getRoomNameAt(resolved.x, resolved.z);
    },
  });
}

// ---------- Hover & Click Interaction ----------
function showTip(text) {
  interactionTipEl.textContent = text;
  interactionTipEl.classList.remove('hidden');
}

function hideTip() {
  interactionTipEl.classList.add('hidden');
}

function raycastDoors(clientPos = null) {
  if (!doorManager || !modelRoot) return null;
  if (clientPos === null) {
    pointerNDC.set(0, 0);
  } else {
    pointerNDC.x = (clientPos.clientX / window.innerWidth) * 2 - 1;
    pointerNDC.y = -(clientPos.clientY / window.innerHeight) * 2 + 1;
  }
  raycaster.setFromCamera(pointerNDC, camera);
  // Raycast full visible model first so solid walls properly occlude doors behind them
  const hits = raycaster.intersectObject(modelRoot, true);
  for (const hit of hits) {
    if (!hit.object.visible) continue;
    // Limit click distance in life-size mode to a comfortable room reach (5.5m)
    if (mode === 'lifesize' && hit.distance > 5.5) return null;
    const door = doorManager.getDoorFromMesh(hit.object);
    if (door) return door;
    // Stop at first opaque non-door surface (walls, cabinets, etc.)
    const mat = hit.object.material;
    const isTransparentGlass = mat && mat.transparent && mat.opacity < 0.35;
    if (!isTransparentGlass) return null;
  }
  return null;
}

function raycastWalkableFloor(clientX, clientY) {
  if (!floorPlan) return null;
  pointerNDC.x = (clientX / window.innerWidth) * 2 - 1;
  pointerNDC.y = -(clientY / window.innerHeight) * 2 + 1;
  raycaster.setFromCamera(pointerNDC, camera);
  const hits = raycaster.intersectObjects(floorPlan.walkableFloorMeshes, false);
  if (hits.length === 0) return null;
  return hits[0].point;
}

function updateHoverFeedback(now) {
  if (transition || galleryCarousel?.isOpen || !doorManager || !floorPlan) return;
  if (now - lastHoverCheck < 0.04) return;
  lastHoverCheck = now;

  if (mode === 'lifesize') {
    if (!walkController.isPointerLocked && !hasPointerMoved) {
      doorManager.setHoveredDoor(null);
      hideTip();
      return;
    }
    const queryPos = walkController.isPointerLocked ? null : lastPointerClient;
    const door = raycastDoors(queryPos);
    doorManager.setHoveredDoor(door);
    viewport.classList.toggle('is-hover-interactive', Boolean(door));
    crosshairEl.classList.toggle('active-target', Boolean(door));
    if (door) {
      const action = door.isOpen ? 'Close' : 'Open';
      showTip(`Click to ${action} ${door.label}`);
    } else {
      hideTip();
    }
  } else {
    if (!hasPointerMoved) {
      doorManager.setHoveredDoor(null);
      if (!introBeaconActive) {
        floorPlan.hideReticle();
      }
      hideTip();
      return;
    }
    dismissIntroBeacon();
    // Bird's-eye mode: check door click OR walkable floor teleport reticle
    const door = raycastDoors(lastPointerClient);
    doorManager.setHoveredDoor(door);
    if (door) {
      floorPlan.hideReticle();
      viewport.classList.add('is-hover-interactive');
      const action = door.isOpen ? 'Close' : 'Open';
      setTeleportCueText(`Click to ${action} ${door.label}`, true);
      hideTip();
      return;
    }

    const pt = raycastWalkableFloor(lastPointerClient.clientX, lastPointerClient.clientY);
    if (pt) {
      floorPlan.showReticleAt(pt);
      viewport.classList.add('is-hover-interactive');
      const rName = collision.getRoomNameAt(pt.x, pt.z);
      const verb = isTouchCapable ? 'Double-tap' : 'Double-click';
      setTeleportCueText(`${verb} to teleport to ${rName}`, true);
      hideTip();
    } else {
      floorPlan.hideReticle();
      viewport.classList.remove('is-hover-interactive');
      setTeleportCueText(defaultTeleportCue, false);
      hideTip();
    }
  }
}

function updateDoorsButtonLabel() {
  if (!doorManager) return;
  const anyClosed = doorManager.areAnyClosed();
  btnDoorsLabel.textContent = anyClosed ? 'Open Doors' : 'Close Doors';
  btnDoors.classList.toggle('active', !anyClosed);
}

// ---------- Event Listeners ----------
renderer.domElement.addEventListener('pointermove', (e) => {
  hasPointerMoved = true;
  lastPointerClient.clientX = e.clientX;
  lastPointerClient.clientY = e.clientY;
});

renderer.domElement.addEventListener('pointerleave', () => {
  hasPointerMoved = false;
  doorManager?.setHoveredDoor(null);
  if (!introBeaconActive) {
    floorPlan?.hideReticle();
  }
  if (mode === 'birdseye') {
    setTeleportCueText(defaultTeleportCue, false);
  }
  hideTip();
});

// Bird's-eye double-click teleport (desktop)
renderer.domElement.addEventListener('dblclick', (e) => {
  if (mode !== 'birdseye' || transition) return;
  const pt = raycastWalkableFloor(e.clientX, e.clientY);
  if (pt) {
    switchToLifeSize(pt.x, pt.z);
  }
});

// Bird's-eye single click door toggle + mobile double-tap teleport
let birdDownPos = { x: 0, y: 0 };
renderer.domElement.addEventListener('pointerdown', (e) => {
  if (mode !== 'birdseye') return;
  birdDownPos.x = e.clientX;
  birdDownPos.y = e.clientY;
});

renderer.domElement.addEventListener('pointerup', (e) => {
  if (mode !== 'birdseye' || transition) return;
  const moved = Math.hypot(e.clientX - birdDownPos.x, e.clientY - birdDownPos.y);
  if (moved > 6) return;

  // Touch single-tap preview ring & double-tap teleport
  if (e.pointerType === 'touch') {
    dismissIntroBeacon();
    const now = performance.now();
    const tapDist = Math.hypot(e.clientX - lastTapPos.x, e.clientY - lastTapPos.y);
    const pt = raycastWalkableFloor(e.clientX, e.clientY);
    if (now - lastTapTime < 420 && tapDist < 44 && pt) {
      lastTapTime = 0;
      if (touchTapResetTimer) clearTimeout(touchTapResetTimer);
      switchToLifeSize(pt.x, pt.z);
      return;
    }
    lastTapTime = now;
    lastTapPos.x = e.clientX;
    lastTapPos.y = e.clientY;
    if (pt) {
      floorPlan.showReticleAt(pt);
      const rName = collision.getRoomNameAt(pt.x, pt.z);
      setTeleportCueText(`Tap again to teleport to ${rName}`, true);
      if (touchTapResetTimer) clearTimeout(touchTapResetTimer);
      touchTapResetTimer = setTimeout(() => {
        if (mode === 'birdseye') {
          floorPlan.hideReticle();
          setTeleportCueText(defaultTeleportCue, false);
        }
      }, 2400);
      return;
    }
  }

  // Click a door even from Bird's-Eye view
  const door = raycastDoors({ clientX: e.clientX, clientY: e.clientY });
  if (door) {
    doorManager.toggleDoor(door);
    updateDoorsButtonLabel();
  }
});

// HUD buttons
btnLifeSize.addEventListener('click', () => {
  if (mode !== 'lifesize') switchToLifeSize();
});

btnBirdsEye.addEventListener('click', () => {
  if (mode !== 'birdseye') switchToBirdsEye(false);
});

btnTopDown.addEventListener('click', () => {
  if (mode === 'birdseye') switchToBirdsEye(true);
});

galleryLauncher.addEventListener('click', () => {
  if (mode === 'birdseye') {
    if (window.innerWidth <= 920) setDetailsOpen(false);
    galleryCarousel?.toggle();
  }
});

btnDetailsHandle.addEventListener('click', () => {
  setDetailsOpen(!detailsOpen);
});

detailsScrim.addEventListener('click', () => {
  setDetailsOpen(false);
});

btnFps.addEventListener('click', () => {
  if (mode === 'lifesize' && walkController) {
    walkController.togglePointerLock();
  }
});

btnDoors.addEventListener('click', () => {
  if (!doorManager) return;
  doorManager.setAllOpen(doorManager.areAnyClosed());
  updateDoorsButtonLabel();
});

btnHelp.addEventListener('click', () => {
  helpModal.classList.toggle('hidden');
});

btnHelpClose.addEventListener('click', () => {
  helpModal.classList.add('hidden');
});

helpModal.addEventListener('click', (e) => {
  if (e.target === helpModal) helpModal.classList.add('hidden');
});

// Keyboard shortcuts
window.addEventListener('keydown', (e) => {
  if (galleryCarousel?.isOpen) return;
  if (e.code === 'Tab' || e.code === 'KeyM') {
    e.preventDefault();
    if (mode === 'lifesize') switchToBirdsEye(false);
    else switchToLifeSize();
  } else if (e.code === 'KeyG' && mode === 'birdseye') {
    e.preventDefault();
    galleryCarousel?.toggle();
  } else if (e.code === 'KeyI') {
    e.preventDefault();
    setDetailsOpen(!detailsOpen);
  } else if (e.code === 'KeyF' && mode === 'lifesize') {
    e.preventDefault();
    walkController?.togglePointerLock();
  } else if (e.code === 'KeyR') {
    if (mode === 'lifesize' && walkController) {
      walkController.setPose(
        CONFIG.initialPose.position.x,
        CONFIG.initialPose.position.z,
        CONFIG.initialPose.yaw,
        CONFIG.initialPose.pitch
      );
    } else if (mode === 'birdseye') {
      switchToBirdsEye(false);
    }
  } else if (e.key === '?') {
    helpModal.classList.toggle('hidden');
  } else if (e.code === 'Escape') {
    helpModal.classList.add('hidden');
  }
});

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
  syncDetailsPanel();
});

// ---------- Render Loop ----------
const clock = new THREE.Clock();

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);
  const elapsed = clock.elapsedTime;

  if (transition) {
    const t = Math.min(1, (performance.now() / 1000 - transition.startTime) / transition.duration);
    // Cubic ease-in-out
    const eased = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
    camera.position.lerpVectors(transition.fromPos, transition.toPos, eased);
    camera.quaternion.slerpQuaternions(transition.fromQuat, transition.toQuat, eased);

    if (t >= 1) {
      const cb = transition.onComplete;
      transition = null;
      cb?.();
    }
  } else if (mode === 'lifesize' && walkController) {
    walkController.update(dt);
    roomNameEl.textContent = collision.getRoomNameAt(
      camera.position.x,
      camera.position.z
    );
  } else if (mode === 'birdseye') {
    orbitControls.update();
  }

  doorManager?.update(dt);
  floorPlan?.update(camera, window.innerWidth, window.innerHeight, elapsed);
  mirrorManager?.update(camera, transition ? 'transition' : mode);
  updateHoverFeedback(elapsed);

  renderer.render(scene, camera);
}

// ---------- Bootstrap ----------
async function init() {
  try {
    await Promise.all([loadSkybox(), loadApartment()]);
    loadingBarFill.style.width = '100%';
    loadingStatus.textContent = 'Preparing apartment…';

    doorManager = new DoorManager(modelRoot);
    collision = new CollisionSystem(modelRoot, doorManager);
    floorPlan = new FloorPlanManager(scene, modelRoot, roomLabelsEl, (x, z) => {
      switchToLifeSize(x, z);
    });
    mirrorManager = new MirrorManager(scene, modelRoot);
    entranceBackdrop = createEntranceBackdrop(modelRoot);

    galleryCarousel = new GalleryCarousel({
      modalEl: galleryModal,
      photos: CONFIG.galleryPhotos,
      onTeleportRoom: (roomLabel) => {
        const pt = floorPlan.getRoomCenter(roomLabel);
        if (pt) {
          switchToLifeSize(pt.x, pt.z);
        }
      },
    });

    walkController = new WalkController({
      camera,
      domElement: renderer.domElement,
      collision,
      joystickEl,
      knobEl,
      onDoorClick: (clientPos) => {
        const door = raycastDoors(clientPos);
        if (door) {
          doorManager.toggleDoor(door);
          updateDoorsButtonLabel();
        }
      },
      onPointerLockChange: (locked) => {
        btnFps.classList.toggle('active', locked);
        crosshairEl.classList.toggle('hidden', !locked);
        if (locked) {
          modeHintEl.innerHTML =
            '<kbd>WASD</kbd> Move &middot; Move mouse to look &middot; Click crosshair on door &middot; <kbd>Esc</kbd> Unlock';
        } else if (mode === 'lifesize') {
          modeHintEl.innerHTML =
            '<kbd>WASD</kbd> / <kbd>Arrows</kbd> Move &middot; Drag to look &middot; Click doors to open';
        }
      },
    });

    // Start directly on angled 3D Bird's-Eye Floor Plan mode + gentle first-load teleport beacon
    updateDoorsButtonLabel();
    switchToBirdsEye(false, true);
    showIntroBeacon();

    animate();

    // Fade out loading screen smoothly
    requestAnimationFrame(() => {
      loadingScreen.classList.add('fade-out');
    });
  } catch (err) {
    console.error('Failed to initialize CapeViewer:', err);
    loadingStatus.textContent = `Error loading 3D model: ${err.message || err}`;
  }
}

init();
