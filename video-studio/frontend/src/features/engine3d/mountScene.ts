import * as THREE from "three";
import { buildVoxelScene } from "./scenes";
import { getThreeTheme } from "./themes";
import { easeInOutQuad, easeOutCubic } from "./voxelBuilders";
import type { CameraMotionPreset, OverlayBadge, ThreeTheme } from "./types";

export const CAMERA_MOTION_OPTIONS: { id: CameraMotionPreset; label: string; description: string }[] = [
  { id: "orbit", label: "Smooth Orbit", description: "Gentle cinematic arc with subtle depth breathing" },
  { id: "dolly_in", label: "Dolly Push-In", description: "Slow eased zoom toward the hero hardware" },
  { id: "drift", label: "Parallax Drift", description: "Calm lateral slider glide across the scene" },
  { id: "crane", label: "Crane Reveal", description: "High overview descending smoothly to isometric angle" },
  { id: "showcase", label: "Hero Showcase", description: "Continuous slow showcase rotation" },
  { id: "static", label: "Static Tripod", description: "Locked isometric framing" },
];

export interface MountVoxelOptions {
  container: HTMLElement;
  templateId: string;
  visualConfig: Record<string, unknown>;
  theme?: ThreeTheme | string;
  durationSeconds: number;
  width?: number;
  height?: number;
  interactive?: boolean;
  cameraMotion?: CameraMotionPreset;
  onOverlay?: (overlay: OverlayBadge) => void;
}

export interface MountedVoxelController {
  seek(tSeconds: number): void;
  setCameraMotion(preset: CameraMotionPreset): void;
  resetCamera(): void;
  resize(width: number, height: number): void;
  getCanvas(): HTMLCanvasElement;
  dispose(): void;
}

function computeCameraRig(
  preset: CameraMotionPreset,
  t: number,
  duration: number,
  base: { yaw: number; pitch: number; dist: number; targetX: number; targetY: number; targetZ: number }
) {
  const safeDur = Math.max(3, duration);
  const progress = Math.max(0, Math.min(1, t / safeDur));
  const eased = easeInOutQuad(progress);

  switch (preset) {
    case "orbit":
      return {
        yaw: base.yaw + Math.sin((progress - 0.15) * Math.PI * 1.15) * 0.28,
        pitch: base.pitch + Math.sin(progress * Math.PI * 2) * 0.055,
        dist: base.dist * (1.03 - 0.08 * Math.sin(progress * Math.PI)),
        targetX: base.targetX + Math.sin(progress * Math.PI) * 0.22,
        targetY: base.targetY,
        targetZ: base.targetZ,
      };
    case "dolly_in": {
      const zoom = easeOutCubic(progress);
      return {
        yaw: base.yaw - 0.14 + 0.24 * eased,
        pitch: base.pitch + 0.08 - 0.11 * zoom,
        dist: base.dist * (1.14 - 0.26 * zoom),
        targetX: base.targetX,
        targetY: base.targetY + 0.1 * zoom,
        targetZ: base.targetZ + 0.35 * zoom,
      };
    }
    case "drift":
      return {
        yaw: base.yaw + Math.sin(progress * Math.PI * 1.5 - 0.6) * 0.16,
        pitch: base.pitch + 0.03 * Math.cos(progress * Math.PI * 2),
        dist: base.dist * 0.99,
        targetX: base.targetX + Math.sin(progress * Math.PI * 1.4 - 0.7) * 0.65,
        targetY: base.targetY + Math.sin(progress * Math.PI) * 0.2,
        targetZ: base.targetZ,
      };
    case "crane": {
      const descend = easeOutCubic(Math.min(1, progress * 1.15));
      return {
        yaw: base.yaw - 0.28 + 0.36 * eased,
        pitch: base.pitch + 0.42 * (1 - descend) - 0.03,
        dist: base.dist * (1.18 - 0.22 * descend),
        targetX: base.targetX,
        targetY: base.targetY + 0.35 * (1 - descend),
        targetZ: base.targetZ,
      };
    }
    case "showcase":
      return {
        yaw: base.yaw + progress * Math.PI * 0.85 - 0.25,
        pitch: base.pitch + Math.sin(progress * Math.PI * 2) * 0.07,
        dist: base.dist * (1.02 - 0.06 * Math.sin(progress * Math.PI)),
        targetX: base.targetX,
        targetY: base.targetY + 0.08 * Math.sin(progress * Math.PI * 2),
        targetZ: base.targetZ,
      };
    case "static":
    default:
      return {
        yaw: base.yaw,
        pitch: base.pitch,
        dist: base.dist,
        targetX: base.targetX,
        targetY: base.targetY,
        targetZ: base.targetZ,
      };
  }
}

export function mountVoxelScene(opts: MountVoxelOptions): MountedVoxelController {
  const {
    container,
    templateId,
    visualConfig,
    durationSeconds,
    interactive = true,
  } = opts;
  const theme =
    typeof opts.theme === "string" || !opts.theme
      ? getThreeTheme(opts.theme)
      : opts.theme;

  const width = Math.max(1, opts.width || container.clientWidth || 640);
  const height = Math.max(1, opts.height || container.clientHeight || 360);
  const aspect = width / height;
  const isPortrait = aspect < 0.9;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(theme.background_color);
  scene.fog = new THREE.FogExp2(theme.background_color, 0.022);

  const renderer = new THREE.WebGLRenderer({
    antialias: true,
    preserveDrawingBuffer: true,
    powerPreference: "high-performance",
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(width, height);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;

  container.innerHTML = "";
  renderer.domElement.style.display = "block";
  renderer.domElement.style.width = "100%";
  renderer.domElement.style.height = "100%";
  container.appendChild(renderer.domElement);

  const camera = new THREE.PerspectiveCamera(isPortrait ? 42 : 34, aspect, 0.1, 140);

  // Orbit spherical state — pull back in 9:16 so horizontal span fits with generous margins
  const baseRig = {
    yaw: 0.05,
    pitch: 0.56,
    dist: isPortrait ? 27.5 : 16.2,
    targetX: 0,
    targetY: isPortrait ? 1.15 : 0.85,
    targetZ: 0.25,
  };
  let userOffsetYaw = 0;
  let userOffsetPitch = 0;
  let userScaleDist = 1;
  let activeMotion: CameraMotionPreset =
    opts.cameraMotion ||
    ((visualConfig.camera_motion as CameraMotionPreset | undefined) ?? "orbit");

  const built = buildVoxelScene(templateId, scene, visualConfig, theme);
  opts.onOverlay?.(built.overlay);

  // Studio lighting
  const hemi = new THREE.HemisphereLight("#dbeafe", "#0b0d14", 0.95);
  scene.add(hemi);

  const key = new THREE.DirectionalLight("#ffffff", 1.85);
  key.position.set(9, 15, 11);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.camera.near = 2;
  key.shadow.camera.far = 42;
  key.shadow.camera.left = -10;
  key.shadow.camera.right = 10;
  key.shadow.camera.top = 10;
  key.shadow.camera.bottom = -10;
  scene.add(key);

  const rim = new THREE.DirectionalLight(theme.primary_color, 0.78);
  rim.position.set(-10, 7, -8);
  scene.add(rim);

  const fill = new THREE.DirectionalLight(theme.accent_color, 0.52);
  fill.position.set(10, 5, -9);
  scene.add(fill);

  function applyCamera(t: number) {
    const rig = computeCameraRig(activeMotion, t, durationSeconds, baseRig);
    const yaw = rig.yaw + userOffsetYaw;
    const pitch = Math.max(0.18, Math.min(1.28, rig.pitch + userOffsetPitch));
    const dist = Math.max(8, Math.min(42, rig.dist * userScaleDist));
    const x = rig.targetX + Math.sin(yaw) * Math.cos(pitch) * dist;
    const y = rig.targetY + Math.sin(pitch) * dist;
    const z = rig.targetZ + Math.cos(yaw) * Math.cos(pitch) * dist;
    camera.position.set(x, y, z);
    camera.lookAt(rig.targetX, rig.targetY, rig.targetZ);
  }

  let currentT = 0;
  function renderAt(t: number) {
    currentT = t;
    built.update(t, Math.max(3, durationSeconds));
    applyCamera(t);
    renderer.render(scene, camera);
  }

  // Optional mouse drag orbit (applies additive offset so camera motion stays smooth!)
  let dragging = false;
  let lastX = 0;
  let lastY = 0;
  const onDown = (e: PointerEvent) => {
    if (!interactive) return;
    dragging = true;
    lastX = e.clientX;
    lastY = e.clientY;
    renderer.domElement.setPointerCapture(e.pointerId);
  };
  const onMove = (e: PointerEvent) => {
    if (!dragging) return;
    const dx = e.clientX - lastX;
    const dy = e.clientY - lastY;
    lastX = e.clientX;
    lastY = e.clientY;
    userOffsetYaw -= dx * 0.008;
    userOffsetPitch += dy * 0.007;
    renderAt(currentT);
  };
  const onUp = () => {
    dragging = false;
  };
  const onWheel = (e: WheelEvent) => {
    if (!interactive) return;
    e.preventDefault();
    userScaleDist = Math.max(0.55, Math.min(1.7, userScaleDist + e.deltaY * 0.001));
    renderAt(currentT);
  };

  if (interactive) {
    renderer.domElement.style.cursor = "grab";
    renderer.domElement.addEventListener("pointerdown", onDown);
    renderer.domElement.addEventListener("pointermove", onMove);
    renderer.domElement.addEventListener("pointerup", onUp);
    renderer.domElement.addEventListener("pointercancel", onUp);
    renderer.domElement.addEventListener("wheel", onWheel, { passive: false });
  }

  renderAt(0.0);

  return {
    seek(tSeconds: number) {
      renderAt(tSeconds);
    },
    setCameraMotion(preset: CameraMotionPreset) {
      activeMotion = preset;
      renderAt(currentT);
    },
    resetCamera() {
      userOffsetYaw = 0;
      userOffsetPitch = 0;
      userScaleDist = 1;
      renderAt(currentT);
    },
    resize(w: number, h: number) {
      const safeW = Math.max(1, w);
      const safeH = Math.max(1, h);
      const a = safeW / safeH;
      const portrait = a < 0.9;
      baseRig.dist = portrait ? 27.5 : 16.2;
      baseRig.targetY = portrait ? 1.15 : 0.85;
      camera.aspect = a;
      camera.fov = portrait ? 42 : 34;
      camera.updateProjectionMatrix();
      renderer.setSize(safeW, safeH);
      renderAt(currentT);
    },
    getCanvas() {
      return renderer.domElement;
    },
    dispose() {
      if (interactive) {
        renderer.domElement.removeEventListener("pointerdown", onDown);
        renderer.domElement.removeEventListener("pointermove", onMove);
        renderer.domElement.removeEventListener("pointerup", onUp);
        renderer.domElement.removeEventListener("pointercancel", onUp);
        renderer.domElement.removeEventListener("wheel", onWheel);
      }
      built.dispose();
      renderer.dispose();
      if (renderer.domElement.parentNode === container) {
        container.removeChild(renderer.domElement);
      }
    },
  };
}
