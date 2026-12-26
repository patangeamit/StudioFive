import { ArrowLeft, ArrowRight, Film, Volume2 } from "lucide-react";
import { formatDuration } from "../../services/api";
import type { StoryboardScene } from "../../types/api";

interface TimelineEditorProps {
  scenes: StoryboardScene[];
  paddingSeconds: number;
  onMove: (index: number, direction: -1 | 1) => void;
  onDurationChange: (scene: StoryboardScene, newDuration: number) => void;
}

export function TimelineEditor({
  scenes,
  paddingSeconds,
  onMove,
  onDurationChange,
}: TimelineEditorProps) {
  const effectiveDuration = (s: StoryboardScene) =>
    s.actual_audio_duration_seconds
      ? s.actual_audio_duration_seconds + paddingSeconds
      : s.estimated_duration_seconds;

  const totalEffective = scenes.reduce((acc, s) => acc + effectiveDuration(s), 0);

  if (scenes.length === 0) {
    return null;
  }

  return (
    <div className="panel">
      <div className="panel-header">
        <div>
          <h3 className="panel-title">Horizontal Timeline</h3>
          <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 2 }}>
            Audio-first sync: final export uses measured WAV duration +{" "}
            <span className="mono">{paddingSeconds.toFixed(1)}s</span> pause per scene.
          </div>
        </div>
        <span className="mono" style={{ fontSize: 12.5, color: "var(--text-primary)" }}>
          Total: {formatDuration(totalEffective)}
        </span>
      </div>

      <div
        className="panel-body"
        style={{
          overflowX: "auto",
          overflowY: "hidden",
          maxWidth: "100%",
          paddingBottom: 14,
        }}
      >
        <div
          style={{
            display: "flex",
            gap: 10,
            width: "max-content",
            paddingBottom: 6,
          }}
        >
          {scenes.map((scene, idx) => {
            const effDur = effectiveDuration(scene);
            const widthPx = Math.max(150, Math.min(340, Math.round(effDur * 10)));
            const hasAudio = Boolean(scene.audio_file_path && scene.actual_audio_duration_seconds);
            const mismatch =
              hasAudio &&
              Math.abs(
                scene.estimated_duration_seconds - (scene.actual_audio_duration_seconds ?? 0)
              ) > 0.5;

            return (
              <div
                key={scene.id}
                style={{
                  width: widthPx,
                  flexShrink: 0,
                  background: "var(--bg-input)",
                  border: "1px solid var(--border-default)",
                  borderRadius: "var(--radius-md)",
                  padding: 10,
                  display: "flex",
                  flexDirection: "column",
                  gap: 8,
                }}
              >
                {/* Header row with reorder arrows */}
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
                  <span
                    style={{
                      fontSize: 12,
                      fontWeight: 600,
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                      whiteSpace: "nowrap",
                    }}
                    title={scene.title}
                  >
                    {idx + 1}. {scene.title}
                  </span>
                  <div style={{ display: "flex", gap: 2 }}>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      style={{ padding: "2px 4px" }}
                      onClick={() => onMove(idx, -1)}
                      disabled={idx === 0}
                      title="Move earlier"
                    >
                      <ArrowLeft size={12} />
                    </button>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      style={{ padding: "2px 4px" }}
                      onClick={() => onMove(idx, 1)}
                      disabled={idx === scenes.length - 1}
                      title="Move later"
                    >
                      <ArrowRight size={12} />
                    </button>
                  </div>
                </div>

                {/* Video track block */}
                <div
                  style={{
                    background:
                      scene.video_status === "ready"
                        ? "rgba(90, 166, 245, 0.16)"
                        : "var(--bg-elevated)",
                    border: "1px solid rgba(90, 166, 245, 0.35)",
                    borderRadius: "var(--radius-sm)",
                    padding: "5px 8px",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    fontSize: 11,
                  }}
                >
                  <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                    <Film size={11} /> Video
                  </span>
                  <span className="mono">{effDur.toFixed(1)}s</span>
                </div>

                {/* Audio track block */}
                <div
                  style={{
                    background: hasAudio
                      ? "var(--status-ok-soft)"
                      : "var(--status-warn-soft)",
                    border: `1px solid ${
                      hasAudio
                        ? "rgba(63, 185, 132, 0.35)"
                        : "rgba(216, 158, 60, 0.35)"
                    }`,
                    borderRadius: "var(--radius-sm)",
                    padding: "5px 8px",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    fontSize: 11,
                  }}
                >
                  <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                    <Volume2 size={11} /> Audio
                  </span>
                  <span className="mono">
                    {hasAudio ? `${scene.actual_audio_duration_seconds!.toFixed(2)}s` : "missing"}
                  </span>
                </div>

                {/* Estimated duration quick adjust */}
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    fontSize: 11,
                    color: "var(--text-muted)",
                  }}
                >
                  <span>Est. dur</span>
                  <div style={{ display: "flex", alignItems: "center", gap: 4 }}>
                    <input
                      type="number"
                      min={3}
                      max={180}
                      className="input mono"
                      style={{ width: 58, padding: "2px 6px", fontSize: 11, textAlign: "right" }}
                      defaultValue={scene.estimated_duration_seconds}
                      onBlur={(e) => {
                        const val = Number(e.target.value);
                        if (Number.isFinite(val) && val >= 3 && val <= 180 && val !== scene.estimated_duration_seconds) {
                          onDurationChange(scene, val);
                        }
                      }}
                    />
                    <span>s</span>
                  </div>
                </div>

                {mismatch && (
                  <div style={{ fontSize: 10.5, color: "var(--status-warn)" }}>
                    Re-timed on export to match WAV
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
