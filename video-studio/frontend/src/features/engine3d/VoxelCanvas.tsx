import { useEffect, useRef, useState } from "react";
import { Pause, Play, RotateCcw } from "lucide-react";
import { mountVoxelScene, type MountedVoxelController } from "./mountScene";
import { getThreeTheme } from "./themes";
import type { CameraMotionPreset, OverlayBadge, ThreeTheme } from "./types";

interface VoxelCanvasProps {
  templateId: string;
  visualConfig: Record<string, unknown>;
  themeId?: string;
  theme?: ThreeTheme;
  durationSeconds?: number;
  aspect?: "9:16" | "16:9";
  cameraMotion?: CameraMotionPreset;
  autoPlay?: boolean;
  showControls?: boolean;
}

export function VoxelCanvas({
  templateId,
  visualConfig,
  themeId,
  theme,
  durationSeconds = 8,
  aspect = "9:16",
  cameraMotion,
  autoPlay = true,
  showControls = true,
}: VoxelCanvasProps) {
  const hostRef = useRef<HTMLDivElement | null>(null);
  const ctrlRef = useRef<MountedVoxelController | null>(null);
  const [playing, setPlaying] = useState(autoPlay);
  const [time, setTime] = useState(0);
  const [overlay, setOverlay] = useState<OverlayBadge>({});
  const timeRef = useRef(0);
  const resolvedTheme = theme || getThreeTheme(themeId);
  const configKey = JSON.stringify(visualConfig);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;
    const ctrl = mountVoxelScene({
      container: host,
      templateId,
      visualConfig,
      theme: resolvedTheme,
      durationSeconds,
      cameraMotion,
      interactive: true,
      onOverlay: setOverlay,
    });
    ctrlRef.current = ctrl;
    timeRef.current = 0;
    setTime(0);

    const ro = new ResizeObserver((entries) => {
      const rect = entries[0]?.contentRect;
      if (rect && rect.width > 0 && rect.height > 0) {
        ctrl.resize(rect.width, rect.height);
      }
    });
    ro.observe(host);

    return () => {
      ro.disconnect();
      ctrl.dispose();
      ctrlRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [templateId, configKey, resolvedTheme.id, durationSeconds, aspect]);

  useEffect(() => {
    if (cameraMotion) {
      ctrlRef.current?.setCameraMotion(cameraMotion);
    }
  }, [cameraMotion]);

  useEffect(() => {
    if (!playing) return;
    let raf = 0;
    let last = performance.now();
    const tick = (now: number) => {
      const dt = Math.min(0.08, (now - last) / 1000);
      last = now;
      const next = (timeRef.current + dt) % Math.max(3, durationSeconds);
      timeRef.current = next;
      setTime(next);
      ctrlRef.current?.seek(next);
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing, durationSeconds]);

  const isPortrait = aspect === "9:16";

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 8, alignItems: "center" }}>
      <div
        style={{
          position: "relative",
          width: isPortrait ? "min(100%, 340px)" : "100%",
          aspectRatio: isPortrait ? "9 / 16" : "16 / 9",
          borderRadius: 10,
          overflow: "hidden",
          border: `1px solid ${resolvedTheme.border_color}`,
          background: resolvedTheme.background_color,
          boxShadow: "0 16px 40px rgba(0, 0, 0, 0.55)",
        }}
      >
        <div ref={hostRef} style={{ width: "100%", height: "100%" }} />

        {/* Crisp HTML Overlay matching reference video typography */}
        <div
          style={{
            position: "absolute",
            inset: 0,
            pointerEvents: "none",
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            padding: isPortrait ? "20px 18px" : "16px 22px",
          }}
        >
          <div>
            {overlay.eyebrow && (
              <div
                style={{
                  color: resolvedTheme.primary_color,
                  fontSize: isPortrait ? 11 : 12,
                  fontWeight: 800,
                  letterSpacing: "0.1em",
                  textTransform: "uppercase",
                  textAlign: "center",
                  marginBottom: 4,
                  textShadow: "0 2px 12px rgba(0,0,0,0.8)",
                }}
              >
                {overlay.eyebrow}
              </div>
            )}
            {overlay.title && (
              <div
                style={{
                  color: resolvedTheme.text_color,
                  fontSize: isPortrait ? 16 : 19,
                  fontWeight: 800,
                  lineHeight: 1.2,
                  textAlign: "center",
                  textShadow: "0 2px 16px rgba(0,0,0,0.85)",
                }}
              >
                {overlay.title}
              </div>
            )}
            {overlay.subtitle && (
              <div
                style={{
                  color: resolvedTheme.muted_text_color,
                  fontSize: 12,
                  textAlign: "center",
                  marginTop: 4,
                }}
              >
                {overlay.subtitle}
              </div>
            )}
            {overlay.metric && (
              <div
                style={{
                  display: "flex",
                  justifyContent: "flex-end",
                  marginTop: 8,
                }}
              >
                <span
                  className="mono"
                  style={{
                    fontSize: 11,
                    fontWeight: 700,
                    color: resolvedTheme.text_color,
                    background: "rgba(15, 23, 42, 0.72)",
                    border: `1px solid ${resolvedTheme.border_color}`,
                    borderRadius: 6,
                    padding: "2px 8px",
                  }}
                >
                  {overlay.metric}
                </span>
              </div>
            )}
          </div>

          {overlay.footer && (
            <div
              style={{
                textAlign: "center",
                fontSize: 11.5,
                fontWeight: 700,
                color: resolvedTheme.highlight_color,
                background: "rgba(8, 9, 12, 0.72)",
                border: `1px solid ${resolvedTheme.border_color}`,
                borderRadius: 8,
                padding: "5px 10px",
                alignSelf: "center",
              }}
            >
              {overlay.footer}
            </div>
          )}
        </div>
      </div>

      {showControls && (
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 8,
            width: isPortrait ? "min(100%, 340px)" : "100%",
          }}
        >
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => setPlaying((p) => !p)}
            title={playing ? "Pause" : "Play"}
          >
            {playing ? <Pause size={13} /> : <Play size={13} />}
          </button>
          <input
            type="range"
            min={0}
            max={Math.max(3, durationSeconds)}
            step={0.05}
            value={time}
            onChange={(e) => {
              const v = Number(e.target.value);
              setPlaying(false);
              timeRef.current = v;
              setTime(v);
              ctrlRef.current?.seek(v);
            }}
            style={{ flex: 1, accentColor: resolvedTheme.primary_color }}
          />
          <span className="mono" style={{ fontSize: 11, color: "var(--text-muted)", minWidth: 38 }}>
            {time.toFixed(1)}s
          </span>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={() => ctrlRef.current?.resetCamera()}
            title="Reset camera angle (drag canvas to orbit)"
          >
            <RotateCcw size={13} />
          </button>
        </div>
      )}
    </div>
  );
}
