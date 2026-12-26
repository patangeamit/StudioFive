import { useCallback, useEffect, useState } from "react";
import { Download, Film, Rocket } from "lucide-react";
import { TimelineEditor } from "../timeline/TimelineEditor";
import { api, ApiError, formatDuration } from "../../services/api";
import type {
  ExportStatusResponse,
  Project,
  StoryboardScene,
  TTSProviderStatus,
} from "../../types/api";

interface ExportStageProps {
  project: Project;
  onProjectUpdated: (project: Project) => void;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function ExportStage({ project, onProjectUpdated }: ExportStageProps) {
  const [scenes, setScenes] = useState<StoryboardScene[]>([]);
  const [exportState, setExportState] = useState<ExportStatusResponse | null>(null);
  const [ttsProviders, setTtsProviders] = useState<TTSProviderStatus[]>([]);
  const [quality, setQuality] = useState<"final" | "draft">("draft");
  const [paddingSeconds, setPaddingSeconds] = useState(0.3);
  const [ttsProviderId, setTtsProviderId] = useState(project.tts_provider_id || "macos_say");
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [notice, setNotice] = useState<{ kind: "ok" | "err" | "warn"; text: string } | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [sb, exp, settings] = await Promise.all([
        api.getStoryboard(project.id),
        api.getExportStatus(project.id),
        api.getSettings(),
      ]);
      setScenes(sb.scenes);
      setExportState(exp);
      setTtsProviders(settings.runtime_status.tts);
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof Error ? err.message : "Failed to load export status.",
      });
    } finally {
      setLoading(false);
    }
  }, [project.id]);

  useEffect(() => {
    setLoading(true);
    loadAll();
  }, [loadAll]);

  const latestJob = exportState?.latest_job;
  const isRendering =
    latestJob?.status === "pending" || latestJob?.status === "running";

  useEffect(() => {
    if (!isRendering) return;
    const timer = window.setInterval(async () => {
      try {
        const [exp, sb] = await Promise.all([
          api.getExportStatus(project.id),
          api.getStoryboard(project.id),
        ]);
        setExportState(exp);
        setScenes(sb.scenes);
        if (exp.latest_job?.status === "completed") {
          const refreshed = await api.getProject(project.id);
          onProjectUpdated(refreshed);
          setNotice({ kind: "ok", text: "Final MP4 export completed and verified!" });
        } else if (exp.latest_job?.status === "failed") {
          setNotice({
            kind: "err",
            text: exp.latest_job.error_message || "Export failed.",
          });
        }
      } catch {
        // retry next tick
      }
    }, 2000);
    return () => window.clearInterval(timer);
  }, [isRendering, onProjectUpdated, project.id]);

  async function handleMove(idx: number, dir: -1 | 1) {
    const nextIdx = idx + dir;
    if (nextIdx < 0 || nextIdx >= scenes.length) return;
    const reordered = [...scenes];
    const [moved] = reordered.splice(idx, 1);
    reordered.splice(nextIdx, 0, moved);
    setScenes(reordered.map((s, i) => ({ ...s, position: i })));
    try {
      await api.reorderStoryboard(
        project.id,
        reordered.map((s) => s.id)
      );
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof Error ? err.message : "Failed to reorder scenes.",
      });
      loadAll();
    }
  }

  async function handleDurationChange(scene: StoryboardScene, newDuration: number) {
    try {
      const updated = await api.updateScene(scene.id, {
        estimated_duration_seconds: newDuration,
      });
      setScenes((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof Error ? err.message : "Failed to update duration.",
      });
    }
  }

  async function startExport() {
    setStarting(true);
    setNotice(null);
    try {
      const job = await api.startFinalRender(project.id, {
        quality,
        padding_seconds: paddingSeconds,
        tts_provider_id: ttsProviderId,
      });
      setExportState((prev) =>
        prev ? { ...prev, latest_job: job } : { project_id: project.id, available: false, video_url: null, download_url: null, metadata: null, latest_job: job }
      );
      setNotice({
        kind: "warn",
        text: "Final export job queued. Ensure `python backend/manage.py run_worker` is running.",
      });
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof ApiError ? err.message : "Failed to start export.",
      });
    } finally {
      setStarting(false);
    }
  }

  const audioReadyCount = scenes.filter((s) => Boolean(s.audio_file_path)).length;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16, minWidth: 0 }}>
      {/* Export Control Panel */}
      <div className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Final Render & Export</h2>
            <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 2 }}>
              Audio-first Manim rendering + FFmpeg canonical re-encoding/concatenation (H.264 + AAC MP4).
            </div>
          </div>
          <div className="row-actions">
            {isRendering && latestJob && (
              <button
                type="button"
                className="btn"
                onClick={() => api.cancelJob(latestJob.id).then(() => loadAll())}
              >
                Cancel
              </button>
            )}
            <button
              type="button"
              className="btn btn-primary"
              onClick={startExport}
              disabled={scenes.length === 0 || isRendering || starting}
            >
              <Rocket size={14} />
              {isRendering ? `Rendering (${latestJob?.progress ?? 0}%)...` : "Render & Export MP4"}
            </button>
          </div>
        </div>

        <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <div
            className="form-grid"
            style={{ gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))" }}
          >
            <div className="field">
              <label className="field-label">Export Quality</label>
              <select
                className="select"
                value={quality}
                onChange={(e) => setQuality(e.target.value as "final" | "draft")}
              >
                <option value="draft">Draft (1280×720 @ 30 FPS — fast)</option>
                <option value="final">
                  Final ({project.export_width}×{project.export_height} @ {project.export_fps} FPS)
                </option>
              </select>
            </div>
            <div className="field">
              <label className="field-label">Scene Tail Padding (s)</label>
              <input
                type="number"
                step="0.1"
                min="0"
                max="3"
                className="input mono"
                value={paddingSeconds}
                onChange={(e) => setPaddingSeconds(Math.max(0, Math.min(3, Number(e.target.value) || 0)))}
              />
            </div>
            <div className="field">
              <label className="field-label">Fallback TTS (for missing WAVs)</label>
              <select
                className="select"
                value={ttsProviderId}
                onChange={(e) => setTtsProviderId(e.target.value)}
              >
                {ttsProviders.map((p) => (
                  <option key={p.provider_id} value={p.provider_id}>
                    {p.display_name} {p.available ? "" : "(unavailable)"}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <span className="badge badge-neutral">Scenes: {scenes.length}</span>
            <span
              className={`badge ${
                audioReadyCount === scenes.length && scenes.length > 0
                  ? "badge-ok"
                  : "badge-warn"
              }`}
            >
              Narration WAVs: {audioReadyCount} / {scenes.length}
            </span>
          </div>

          {latestJob && (
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              <div
                style={{
                  height: 6,
                  background: "var(--bg-input)",
                  borderRadius: 4,
                  overflow: "hidden",
                  border: "1px solid var(--border-subtle)",
                }}
              >
                <div
                  style={{
                    height: "100%",
                    width: `${latestJob.progress}%`,
                    background:
                      latestJob.status === "failed"
                        ? "var(--status-err)"
                        : latestJob.status === "completed"
                        ? "var(--status-ok)"
                        : "var(--accent)",
                    transition: "width 250ms ease",
                  }}
                />
              </div>
              <div style={{ fontSize: 12, color: "var(--text-secondary)", display: "flex", justifyContent: "space-between" }}>
                <span>
                  Job status: <strong className="mono">{latestJob.status}</strong> ({latestJob.progress}%)
                </span>
                {(latestJob.status === "failed" || latestJob.status === "cancelled") && (
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => api.retryJob(latestJob.id).then(() => loadAll())}
                  >
                    Retry Export
                  </button>
                )}
              </div>
            </div>
          )}

          {latestJob?.status === "failed" && latestJob.error_message && (
            <div
              className="banner banner-err mono"
              style={{
                display: "block",
                whiteSpace: "pre",
                overflowX: "auto",
                maxHeight: 220,
                overflowY: "auto",
                fontSize: 11.5,
                lineHeight: 1.5,
              }}
            >
              {latestJob.error_message}
            </div>
          )}

          {notice && (
            <div
              className={`banner ${
                notice.kind === "ok"
                  ? "banner-ok"
                  : notice.kind === "err"
                  ? "banner-err"
                  : "banner-warn"
              }`}
              style={{
                display: "block",
                whiteSpace: "pre-wrap",
                overflowX: "auto",
                maxHeight: 200,
                overflowY: "auto",
              }}
            >
              {notice.text}
            </div>
          )}
        </div>
      </div>

      {/* Horizontal Timeline */}
      {!loading && (
        <TimelineEditor
          scenes={scenes}
          paddingSeconds={paddingSeconds}
          onMove={handleMove}
          onDurationChange={handleDurationChange}
        />
      )}

      {/* Completed Final Video Player */}
      <div className="panel">
        <div className="panel-header">
          <div>
            <h3 className="panel-title">Final Exported Video</h3>
            {exportState?.metadata && (
              <div className="mono" style={{ fontSize: 11.5, color: "var(--text-muted)", marginTop: 2 }}>
                {exportState.metadata.width}×{exportState.metadata.height} @{" "}
                {exportState.metadata.fps} FPS ·{" "}
                {formatDuration(exportState.metadata.duration_seconds)} ·{" "}
                {formatBytes(exportState.metadata.size_bytes)}
              </div>
            )}
          </div>
          {exportState?.available && exportState.download_url && (
            <a className="btn btn-primary btn-sm" href={exportState.download_url} download>
              <Download size={14} /> Download MP4
            </a>
          )}
        </div>
        <div className="panel-body">
          {exportState?.available && exportState.video_url ? (
            <video
              key={exportState.metadata?.export_file_path ?? exportState.video_url}
              src={`${exportState.video_url}?v=${encodeURIComponent(
                exportState.metadata?.export_file_path ?? ""
              )}`}
              controls
              preload="metadata"
              style={{
                width: "100%",
                maxHeight: 560,
                borderRadius: "var(--radius-md)",
                background: "#000",
                border: "1px solid var(--border-subtle)",
              }}
            />
          ) : (
            <div className="empty-state" style={{ padding: "36px 20px" }}>
              <div className="empty-icon">
                <Film size={18} />
              </div>
              <div className="empty-title">No final export yet</div>
              <div className="empty-desc">
                Click <strong>Render & Export MP4</strong> to synthesize missing narration, render
                audio-synced Manim scenes, and mux them with FFmpeg.
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
