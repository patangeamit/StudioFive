import { mountVoxelScene, type MountedVoxelController } from "./mountScene";
import type { CameraMotionPreset, OverlayBadge, ThreeTheme } from "./types";

interface InitSpec {
  template_id: string;
  visual_config: Record<string, unknown>;
  theme: ThreeTheme;
  width: number;
  height: number;
  fps: number;
  duration_seconds: number;
  camera_motion?: CameraMotionPreset;
}

declare global {
  interface Window {
    __STUDIO_3D__?: {
      ready: boolean;
      init(spec: InitSpec): void;
      seek(tSeconds: number): void;
      dispose(): void;
    };
  }
}

let activeCtrl: MountedVoxelController | null = null;

function applyOverlay(overlay: OverlayBadge, theme: ThreeTheme, width: number, height: number) {
  const isPortrait = height > width;
  const scale = isPortrait ? width / 540 : height / 540;

  const overlayEl = document.getElementById("overlay")!;
  overlayEl.style.padding = `${Math.round(32 * scale)}px ${Math.round(28 * scale)}px`;

  const eyebrow = document.getElementById("eyebrow")!;
  eyebrow.textContent = overlay.eyebrow || "";
  eyebrow.style.display = overlay.eyebrow ? "block" : "none";
  eyebrow.style.color = theme.primary_color;
  eyebrow.style.fontSize = `${Math.round((isPortrait ? 19 : 18) * scale)}px`;
  eyebrow.style.marginBottom = `${Math.round(8 * scale)}px`;

  const title = document.getElementById("title")!;
  title.textContent = overlay.title || "";
  title.style.display = overlay.title ? "block" : "none";
  title.style.color = theme.text_color;
  title.style.fontSize = `${Math.round((isPortrait ? 28 : 30) * scale)}px`;

  const subtitle = document.getElementById("subtitle")!;
  subtitle.textContent = overlay.subtitle || "";
  subtitle.style.display = overlay.subtitle ? "block" : "none";
  subtitle.style.color = theme.muted_text_color;
  subtitle.style.fontSize = `${Math.round(18 * scale)}px`;

  const metric = document.getElementById("metric")!;
  const metricRow = document.getElementById("metric-row")!;
  metricRow.style.display = overlay.metric ? "flex" : "none";
  metric.textContent = overlay.metric || "";
  metric.style.color = theme.text_color;
  metric.style.border = `1px solid ${theme.border_color}`;
  metric.style.fontSize = `${Math.round(17 * scale)}px`;
  metric.style.padding = `${Math.round(5 * scale)}px ${Math.round(14 * scale)}px`;

  const footer = document.getElementById("footer")!;
  footer.textContent = overlay.footer || "";
  footer.style.display = overlay.footer ? "block" : "none";
  footer.style.color = theme.highlight_color;
  footer.style.border = `1px solid ${theme.border_color}`;
  footer.style.fontSize = `${Math.round(17 * scale)}px`;
  footer.style.padding = `${Math.round(9 * scale)}px ${Math.round(18 * scale)}px`;
}

window.__STUDIO_3D__ = {
  ready: true,
  init(spec: InitSpec) {
    if (activeCtrl) {
      activeCtrl.dispose();
      activeCtrl = null;
    }
    const host = document.getElementById("webgl")!;
    document.body.style.background = spec.theme.background_color;
    activeCtrl = mountVoxelScene({
      container: host,
      templateId: spec.template_id,
      visualConfig: spec.visual_config,
      theme: spec.theme,
      durationSeconds: spec.duration_seconds,
      width: spec.width,
      height: spec.height,
      cameraMotion:
        spec.camera_motion ||
        (spec.visual_config.camera_motion as CameraMotionPreset | undefined),
      interactive: false,
      onOverlay: (ov) => applyOverlay(ov, spec.theme, spec.width, spec.height),
    });
  },
  seek(tSeconds: number) {
    activeCtrl?.seek(tSeconds);
  },
  dispose() {
    activeCtrl?.dispose();
    activeCtrl = null;
  },
};
