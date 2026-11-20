const $ = id => document.getElementById(id);
const gallery = $('gallery');
const viewButtons = [...document.querySelectorAll('[data-view]')];
const frameButtons = [...document.querySelectorAll('[data-frame]')];
const sheetButtons = [...document.querySelectorAll('[data-sheet]')];
const canvas = $('model-canvas');
const stage = $('stage');
const viewer = $('viewer');
const clamp = (value, min, max) => Math.min(max, Math.max(min, value));
const radians = degrees => degrees * Math.PI / 180;
const views = { 'three-quarter': 12, front: 0, side: 90, back: 180 };
const defaults = { yaw: 12, pitch: 5, zoom: 1, offset: 0, frame: 'full', view: 'three-quarter' };
const cameraState = { ...defaults };
const pointers = new Map();
let sceneView;
let turning = false;
let animationFrame = 0;
let lastFrame;

function useIcon(button, name) {
  button.querySelector('use').setAttribute('href', './icons.svg#' + name);
}

function render() {
  if (!sceneView) return;
  const { renderer, scene, camera } = sceneView;
  const { yaw, pitch, zoom, offset, frame } = cameraState;
  const portrait = frame === 'portrait';
  const aspect = stage.clientWidth / Math.max(1, stage.clientHeight);
  const half = Math.max(portrait ? .395 : 1.055, (portrait ? .21 : .54) / aspect) / zoom;
  const target = (portrait ? 1.385 : .84) + offset;
  const a = radians(yaw), b = radians(pitch);
  camera.left = -half * aspect;
  camera.right = half * aspect;
  camera.top = half;
  camera.bottom = -half;
  camera.position.set(4 * Math.sin(a) * Math.cos(b), target + 4 * Math.sin(b), 4 * Math.cos(a) * Math.cos(b));
  camera.lookAt(0, target, 0);
  camera.updateProjectionMatrix();
  renderer.render(scene, camera);
}

function updateCamera() {
  const { yaw, zoom, view, frame } = cameraState;
  const angle = ((Math.round(yaw) % 360) + 360) % 360;
  $('angle-value').textContent = angle + '°';
  $('needle').style.transform = 'rotate(' + angle + 'deg)';
  $('zoom-value').textContent = Math.round(zoom * 100) + '%';
  $('zoom-out').disabled = zoom <= .7;
  $('zoom-in').disabled = zoom >= 2.8;
  viewButtons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.view === view)));
  frameButtons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.frame === frame)));
  render();
}

function animate(time) {
  animationFrame = 0;
  if (!turning || document.hidden || gallery.open) return;
  if (lastFrame !== undefined) cameraState.yaw = (cameraState.yaw + Math.min(time - lastFrame, 70) * .014) % 360;
  lastFrame = time;
  updateCamera();
  animationFrame = requestAnimationFrame(animate);
}

function scheduleTurning() {
  cancelAnimationFrame(animationFrame);
  lastFrame = undefined;
  if (turning && !document.hidden && !gallery.open) animationFrame = requestAnimationFrame(animate);
}

function setTurning(enabled) {
  turning = enabled;
  if (enabled) cameraState.view = null;
  $('spin').setAttribute('aria-pressed', String(enabled));
  useIcon($('spin'), enabled ? 'pause' : 'rotate');
  scheduleTurning();
}

function zoomBy(factor) {
  cameraState.zoom = clamp(cameraState.zoom * factor, .7, 2.8);
  updateCamera();
}

function reset() {
  setTurning(false);
  Object.assign(cameraState, defaults);
  updateCamera();
}

viewButtons.forEach(button => button.addEventListener('click', () => {
  setTurning(false);
  cameraState.view = button.dataset.view;
  cameraState.yaw = views[cameraState.view];
  cameraState.pitch = defaults.pitch;
  updateCamera();
}));
frameButtons.forEach(button => button.addEventListener('click', () => {
  cameraState.frame = button.dataset.frame;
  cameraState.zoom = 1;
  cameraState.offset = 0;
  updateCamera();
}));
$('spin').addEventListener('click', () => setTurning(!turning));
$('reset').addEventListener('click', reset);
$('zoom-out').addEventListener('click', () => zoomBy(1 / 1.2));
$('zoom-in').addEventListener('click', () => zoomBy(1.2));
document.addEventListener('visibilitychange', scheduleTurning);

const pointerPosition = event => ({ x: event.clientX, y: event.clientY });
const distance = ([a, b]) => Math.hypot(b.x - a.x, b.y - a.y);

canvas.addEventListener('pointerdown', event => {
  if (!sceneView || (event.pointerType === 'mouse' && event.button !== 0)) return;
  canvas.focus({ preventScroll: true });
  canvas.setPointerCapture(event.pointerId);
  pointers.set(event.pointerId, pointerPosition(event));
  setTurning(false);
});
canvas.addEventListener('pointermove', event => {
  const previous = pointers.get(event.pointerId);
  if (!previous) return;
  const before = [...pointers.values()];
  const point = pointerPosition(event);
  pointers.set(event.pointerId, point);
  const dx = point.x - previous.x, dy = point.y - previous.y;
  if (pointers.size === 2) {
    const previousDistance = distance(before);
    if (previousDistance > 1) {
      cameraState.offset = clamp(cameraState.offset + dy / stage.clientHeight / cameraState.zoom, -.8, .8);
      zoomBy(distance([...pointers.values()]) / previousDistance);
    }
  } else if (pointers.size === 1) {
    if (event.shiftKey) cameraState.offset = clamp(cameraState.offset + dy * 1.7 / stage.clientHeight / cameraState.zoom, -.8, .8);
    else {
      if (!dx && !dy) return;
      cameraState.view = null;
      cameraState.yaw = (cameraState.yaw - dx * .42) % 360;
      cameraState.pitch = clamp(cameraState.pitch + dy * .24, -32, 60);
    }
    updateCamera();
  }
});
for (const event of ['pointerup', 'pointercancel', 'lostpointercapture']) {
  canvas.addEventListener(event, e => pointers.delete(e.pointerId));
}
canvas.addEventListener('wheel', event => {
  if (!sceneView) return;
  event.preventDefault();
  const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? stage.clientHeight : 1;
  zoomBy(Math.exp(-clamp(event.deltaY * unit, -200, 200) * .0015));
}, { passive: false });
canvas.addEventListener('keydown', event => {
  if (!sceneView) return;
  if (event.key.startsWith('Arrow')) {
    setTurning(false);
    cameraState.view = null;
    if (event.key === 'ArrowLeft') cameraState.yaw -= 10;
    if (event.key === 'ArrowRight') cameraState.yaw += 10;
    if (event.key === 'ArrowUp') cameraState.pitch = clamp(cameraState.pitch + 5, -32, 60);
    if (event.key === 'ArrowDown') cameraState.pitch = clamp(cameraState.pitch - 5, -32, 60);
    updateCamera();
  } else if (event.key === '+' || event.key === '=') zoomBy(1.2);
  else if (event.key === '-') zoomBy(1 / 1.2);
  else if (event.key === 'Home') reset();
  else return;
  event.preventDefault();
});

function updateFullscreen() {
  const active = document.fullscreenElement === viewer || viewer.classList.contains('full-window');
  $('fullscreen').setAttribute('aria-label', active ? '전체 화면 종료' : '뷰어 전체 화면');
  $('fullscreen').title = active ? '전체 화면 종료' : '전체 화면';
  useIcon($('fullscreen'), active ? 'collapse' : 'expand');
}
$('fullscreen').addEventListener('click', async () => {
  if (document.fullscreenElement === viewer) await document.exitFullscreen();
  else if (viewer.classList.contains('full-window')) viewer.classList.remove('full-window');
  else {
    try { await viewer.requestFullscreen(); }
    catch { viewer.classList.add('full-window'); }
  }
  updateFullscreen();
});
document.addEventListener('fullscreenchange', updateFullscreen);
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && viewer.classList.contains('full-window')) {
    viewer.classList.remove('full-window');
    updateFullscreen();
  }
});

function showSheet(name) {
  const selected = sheetButtons.find(button => button.dataset.sheet === name);
  $('gallery-image').src = './images/' + name + '.webp';
  $('gallery-image').alt = '리안 · ' + selected.textContent.trim() + ' 일러스트';
  sheetButtons.forEach(button => button.setAttribute('aria-pressed', String(button === selected)));
}
document.querySelectorAll('[data-art]').forEach(button => button.addEventListener('click', () => {
  showSheet(button.dataset.art);
  gallery.showModal();
  scheduleTurning();
}));
sheetButtons.forEach(button => button.addEventListener('click', () => showSheet(button.dataset.sheet)));
$('gallery-close').addEventListener('click', () => gallery.close());
gallery.addEventListener('close', scheduleTurning);
gallery.addEventListener('click', event => {
  if (event.target !== gallery) return;
  const box = gallery.getBoundingClientRect();
  if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) gallery.close();
});

function addFloor(T, scene, shadow) {
  shadow.colorSpace = T.SRGBColorSpace;
  const contact = new T.Mesh(new T.PlaneGeometry(1.904, 1.904), new T.MeshBasicMaterial({
    map: shadow, transparent: true, depthWrite: false
  }));
  contact.rotation.x = -Math.PI / 2;
  contact.position.y = -.001;
  scene.add(contact);

  const lineMaterial = new T.LineBasicMaterial({ color: 0xd5c6a4, transparent: true, opacity: .29 });
  const point = (a, r) => new T.Vector3(Math.cos(a) * r, -.002, Math.sin(a) * r);
  const ring = Array.from({ length: 144 }, (_, i) => point(i * Math.PI / 72, .73));
  scene.add(new T.LineLoop(new T.BufferGeometry().setFromPoints(ring), lineMaterial));
  const ticks = [];
  for (let i = 0; i < 48; i++) {
    const a = i * Math.PI / 24;
    ticks.push(point(a, .743), point(a, i % 6 === 0 ? .78 : .754));
  }
  scene.add(new T.LineSegments(new T.BufferGeometry().setFromPoints(ticks), lineMaterial));
}

async function loadModel() {
  const T = await import('./runtime/three.js');
  const renderer = new T.WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: 'low-power' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = T.SRGBColorSpace;
  const scene = new T.Scene();
  scene.add(new T.HemisphereLight(0xfff7e9, 0xb6b4b4, 1.72));
  const key = new T.DirectionalLight(0xfff2e1, 2.05);
  key.position.set(-2.6, 4.8, 3.4);
  scene.add(key);
  const rim = new T.DirectionalLight(0xe2eaff, 1.55);
  rim.position.set(2.4, 2.1, -2.6);
  scene.add(rim);
  const [gltf, shadow] = await Promise.all([
    new T.GLTFLoader().loadAsync('./lian.glb'), new T.TextureLoader().loadAsync('./images/shadow.png')
  ]);
  addFloor(T, scene, shadow);
  scene.add(gltf.scene);
  sceneView = { scene, renderer, camera: new T.OrthographicCamera(-1, 1, 1, -1, .01, 18) };
  function resize() {
    renderer.setSize(stage.clientWidth, stage.clientHeight, false);
    render();
  }
  new ResizeObserver(resize).observe(stage);
  resize();
  for (const button of [...viewButtons, ...frameButtons, $('spin'), $('reset')]) button.disabled = false;
  updateCamera();
  $('status').hidden = true;
  // Three restores its resources after a context loss. Redraw the static view too.
  canvas.addEventListener('webglcontextrestored', () => requestAnimationFrame(render));
}

$('retry').addEventListener('click', () => location.reload());
loadModel().catch(error => {
  console.error(error);
  $('status').querySelector('p').textContent = '3D 화면을 열 수 없습니다. WebGL을 지원하는 브라우저에서 다시 시도해 주세요.';
  $('retry').hidden = false;
});
