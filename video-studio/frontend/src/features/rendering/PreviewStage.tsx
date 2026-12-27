import { useCallback, useEffect, useState } from "react";
import { Film, Play, RefreshCw, Volume2 } from "lucide-react";
import { ErrorBoundary } from "../../components/ErrorBoundary";
import { CAMERA_MOTION_OPTIONS } from "../engine3d/mountScene";
import type { CameraMotionPreset } from "../engine3d/types";
import { VoxelCanvas } from "../engine3d/VoxelCanvas";
import { api, ApiError, formatDuration } from "../../services/api";
import type {
  GenerationJob,
  Project,
  StoryboardScene,
  TTSProviderStatus,
  TTSRuntimeStatus,
} from "../../types/api";

interface PreviewStageProps {
  project: Project;
}

export function PreviewStage({ project }: PreviewStageProps) {
  const [scenes, setScenes] = useState<StoryboardScene[]>([]);
  const [videoJobs, setVideoJobs] = useState<Record<string, GenerationJob>>({});
  const [audioJobs, setAudioJobs] = useState<Record<string, GenerationJob>>({});
  const [ttsProviders, setTtsProviders] = useState<TTSProviderStatus[]>([]);
  const [selectedProvider, setSelectedProvider] = useState<string>(
    project.tts_provider_id || "macos_say"
  );
  const [selectedSpeaker, setSelectedSpeaker] = useState<string>(project.speaker_id || "");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<{ kind: "ok" | "err" | "warn"; text: string } | null>(null);
  const [videoBust, setVideoBust] = useState<Record<string, string>>({});
  const [audioBust, setAudioBust] = useState<Record<string, string>>({});
  const [ttsRuntime, setTtsRuntime] = useState<TTSRuntimeStatus | null>(null);
  const [unloading, setUnloading] = useState(false);
  const [previewViewMode, setPreviewViewMode] = useState<"mp4" | "live3d">("mp4");
  const [savingCamera, setSavingCamera] = useState(false);

  const loadData = useCallback(async () => {
    try {
      const [sb, jobs, settings] = await Promise.all([
        api.getStoryboard(project.id),
        api.listProjectJobs(project.id),
        api.getSettings(),
      ]);
      setScenes(sb.scenes);
      setTtsProviders(settings.runtime_status.tts);
      setSelectedId((prev) => {
        if (prev && sb.scenes.some((s) => s.id === prev)) return prev;
        return sb.scenes[0]?.id ?? null;
      });
      const vMap: Record<string, GenerationJob> = {};
      const aMap: Record<string, GenerationJob> = {};
      for (const j of jobs) {
        if (j.job_type === "scene_preview" && j.scene && !vMap[j.scene]) vMap[j.scene] = j;
        if (j.job_type === "audio_generation" && j.scene && !aMap[j.scene]) aMap[j.scene] = j;
      }
      setVideoJobs(vMap);
      setAudioJobs(aMap);
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof Error ? err.message : "Failed to load preview state.",
      });
    } finally {
      setLoading(false);
    }
  }, [project.id]);

  useEffect(() => {
    setLoading(true);
    loadData();
  }, [loadData]);

  const hasActiveJobs =
    Object.values(videoJobs).some((j) => j.status === "pending" || j.status === "running") ||
    Object.values(audioJobs).some((j) => j.status === "pending" || j.status === "running");

  useEffect(() => {
    if (!hasActiveJobs) return;
    const timer = window.setInterval(async () => {
      try {
        const [sb, jobs] = await Promise.all([
          api.getStoryboard(project.id),
          api.listProjectJobs(project.id),
        ]);
        setScenes(sb.scenes);
        const nextV: Record<string, GenerationJob> = {};
        const nextA: Record<string, GenerationJob> = {};
        for (const j of jobs) {
          if (j.job_type === "scene_preview" && j.scene && !nextV[j.scene]) {
            const prev = videoJobs[j.scene];
            if (prev && prev.status !== "completed" && j.status === "completed") {
              setVideoBust((b) => ({ ...b, [j.scene!]: String(Date.now()) }));
            }
            nextV[j.scene] = j;
          }
          if (j.job_type === "audio_generation" && j.scene && !nextA[j.scene]) {
            const prev = audioJobs[j.scene];
            if (prev && prev.status !== "completed" && j.status === "completed") {
              setAudioBust((b) => ({ ...b, [j.scene!]: String(Date.now()) }));
            }
            nextA[j.scene] = j;
          }
        }
        setVideoJobs(nextV);
        setAudioJobs(nextA);
      } catch {
        // retry next tick
      }
    }, 1500);
    return () => window.clearInterval(timer);
  }, [hasActiveJobs, videoJobs, audioJobs, project.id]);

  const activeTtsStatus = ttsProviders.find((p) => p.provider_id === selectedProvider);

  // Poll live model-load state for Indic-Speak (unloaded / loading / loaded + idle countdown)
  useEffect(() => {
    if (selectedProvider !== "indic_speak") {
      setTtsRuntime(null);
      return;
    }
    let cancelled = false;
    const poll = () => {
      api
        .getTTSRuntimeStatus("indic_speak")
        .then((res) => {
          if (!cancelled) setTtsRuntime(res);
        })
        .catch(() => {});
    };
    poll();
    const timer = window.setInterval(poll, 3000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [selectedProvider]);

  async function handleUnloadModel() {
    setUnloading(true);
    setNotice(null);
    try {
      const res = await api.unloadTTSModel("indic_speak");
      setTtsRuntime(res);
      setNotice({ kind: "ok", text: "Indic-Speak model unloaded from memory." });
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof ApiError ? err.message : "Failed to unload model.",
      });
    } finally {
      setUnloading(false);
    }
  }

  async function renderOneVideo(sceneId: string) {
    setNotice(null);
    try {
      const job = await api.renderScenePreview(sceneId);
      setVideoJobs((prev) => ({ ...prev, [sceneId]: job }));
      setSelectedId(sceneId);
      setNotice({
        kind: "warn",
        text: "Preview render queued. Ensure `python backend/manage.py run_worker` is running.",
      });
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof ApiError ? err.message : "Failed to queue preview render.",
      });
    }
  }

  async function renderAllVideos() {
    setNotice(null);
    try {
      const res = await api.renderAllPreviews(project.id);
      const next = { ...videoJobs };
      for (const j of res.jobs) {
        if (j.scene) next[j.scene] = j;
      }
      setVideoJobs(next);
      setNotice({
        kind: "warn",
        text: `Queued ${res.queued_count} preview render(s). Ensure run_worker is running.`,
      });
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof ApiError ? err.message : "Failed to queue preview renders.",
      });
    }
  }

  async function generateOneAudio(sceneId: string) {
    setNotice(null);
    try {
      const job = await api.generateSceneAudio(sceneId, {
        provider_id: selectedProvider,
        speaker_id: selectedSpeaker || undefined,
      });
      setAudioJobs((prev) => ({ ...prev, [sceneId]: job }));
      setSelectedId(sceneId);
      setNotice({
        kind: "warn",
        text: `Audio generation queued via ${selectedProvider}. Ensure run_worker is running.`,
      });
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof ApiError ? err.message : "Failed to queue audio generation.",
      });
    }
  }

  async function generateAllAudio() {
    setNotice(null);
    try {
      const res = await api.generateAllAudio(project.id, {
        provider_id: selectedProvider,
        speaker_id: selectedSpeaker || undefined,
      });
      const next = { ...audioJobs };
      for (const j of res.jobs) {
        if (j.scene) next[j.scene] = j;
      }
      setAudioJobs(next);
      setNotice({
        kind: "warn",
        text: `Queued ${res.queued_count} audio job(s) via ${selectedProvider}. Ensure run_worker is running.`,
      });
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof ApiError ? err.message : "Failed to queue audio jobs.",
      });
    }
  }

  const selectedScene = scenes.find((s) => s.id === selectedId) ?? null;
  const selectedVJob = selectedScene ? videoJobs[selectedScene.id] : undefined;
  const selectedAJob = selectedScene ? audioJobs[selectedScene.id] : undefined;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Scene Preview & Narration</h2>
            <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 2 }}>
              Manim CE preview (854×480 @ 15fps) · Decoupled TTS WAV (24kHz mono) · Theme:{" "}
              <span className="mono">{project.theme_id}</span>
            </div>
          </div>
          <div className="row-actions">
            <button
              type="button"
              className="btn"
              onClick={generateAllAudio}
              disabled={scenes.length === 0 || !activeTtsStatus?.available}
            >
              <Volume2 size={14} /> Generate All Audio
            </button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={renderAllVideos}
              disabled={scenes.length === 0}
            >
              <Play size={14} /> Render All Previews
            </button>
          </div>
        </div>

        <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "flex-end" }}>
            <div className="field" style={{ minWidth: 230 }}>
              <label className="field-label">TTS Engine</label>
              <select
                className="select"
                value={selectedProvider}
                onChange={(e) => {
                  setSelectedProvider(e.target.value);
                  setSelectedSpeaker("");
                }}
              >
                {ttsProviders.map((p) => (
                  <option key={p.provider_id} value={p.provider_id}>
                    {p.display_name} {p.available ? "" : "(unavailable)"}
                  </option>
                ))}
              </select>
            </div>
            <div className="field" style={{ minWidth: 230 }}>
              <label className="field-label">Speaker / Voice</label>
              {activeTtsStatus?.speakers && activeTtsStatus.speakers.length > 0 ? (
                <select
                  className="select"
                  value={selectedSpeaker}
                  onChange={(e) => setSelectedSpeaker(e.target.value)}
                >
                  <option value="">Provider default</option>
                  {activeTtsStatus.speakers.map((sp) => (
                    <option key={sp.id} value={sp.id}>
                      {sp.label}
                    </option>
                  ))}
                </select>
              ) : (
                <input
                  className="input"
                  value={selectedSpeaker}
                  onChange={(e) => setSelectedSpeaker(e.target.value)}
                  placeholder="Optional voice / speaker ID"
                />
              )}
            </div>
            <span className="field-hint" style={{ paddingBottom: 8 }}>
              {activeTtsStatus?.message}
            </span>
          </div>

          {selectedProvider === "indic_speak" && ttsRuntime && (
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: 12,
                padding: "9px 12px",
                background: "var(--bg-input)",
                border: "1px solid var(--border-subtle)",
                borderRadius: "var(--radius-md)",
                fontSize: 12,
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                <span
                  className={`badge ${
                    ttsRuntime.model_state === "loaded"
                      ? "badge-ok"
                      : ttsRuntime.model_state === "loading" ||
                        ttsRuntime.model_state === "generating" ||
                        ttsRuntime.model_state === "unloading"
                      ? "badge-warn"
                      : ttsRuntime.model_state === "error" || ttsRuntime.model_state === "offline"
                      ? "badge-err"
                      : "badge-neutral"
                  }`}
                >
                  Model: {ttsRuntime.model_state}
                </span>
                {ttsRuntime.device && (
                  <span className="mono" style={{ color: "var(--text-muted)", fontSize: 11.5 }}>
                    {ttsRuntime.device} · {ttsRuntime.dtype ?? "bfloat16"}
                  </span>
                )}
                {ttsRuntime.model_state === "loaded" &&
                  ttsRuntime.idle_seconds_remaining !== null && (
                    <span className="mono" style={{ color: "var(--text-secondary)", fontSize: 11.5 }}>
                      Auto-unload in {formatDuration(ttsRuntime.idle_seconds_remaining)}
                    </span>
                  )}
                {ttsRuntime.model_state === "unloaded" && ttsRuntime.reachable && (
                  <span style={{ color: "var(--text-muted)" }}>
                    Will lazy-load (6.6 GB) on first synthesis request
                  </span>
                )}
                {ttsRuntime.model_state === "offline" && (
                  <span style={{ color: "var(--status-err)" }}>
                    Start services/indicspeak-tts/server.py on port 8890
                  </span>
                )}
                {ttsRuntime.last_error && ttsRuntime.model_state === "error" && (
                  <span className="mono" style={{ color: "var(--status-err)", fontSize: 11.5 }}>
                    {ttsRuntime.last_error}
                  </span>
                )}
              </div>

              {ttsRuntime.model_loaded && (
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={handleUnloadModel}
                  disabled={unloading || ttsRuntime.model_state === "generating"}
                >
                  {unloading ? "Unloading..." : "Unload Model"}
                </button>
              )}
            </div>
          )}

          {activeTtsStatus && !activeTtsStatus.available && (
            <div className="banner banner-warn">
              <strong>{activeTtsStatus.display_name}</strong> is not ready — audio generation is
              disabled until configured (we never fake audio). Switch to <strong>macOS Say</strong>{" "}
              to test immediately or configure your Kokoro endpoint in Settings.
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
            >
              {notice.text}
            </div>
          )}
        </div>
      </div>

      {loading ? (
        <div className="panel panel-body" style={{ color: "var(--text-muted)" }}>
          Loading scenes...
        </div>
      ) : scenes.length === 0 ? (
        <div className="panel empty-state">
          <div className="empty-icon">
            <Film size={18} />
          </div>
          <div className="empty-title">No scenes to preview</div>
          <div className="empty-desc">
            Add or generate scenes in the Storyboard tab first, then preview animations and audio
            here.
          </div>
        </div>
      ) : (
        <div className="split-layout">
          <div className="panel" style={{ alignSelf: "start" }}>
            <div className="panel-header">
              <span className="panel-title">Scenes ({scenes.length})</span>
            </div>
            <div style={{ display: "flex", flexDirection: "column" }}>
              {scenes.map((scene, idx) => {
                const vJob = videoJobs[scene.id];
                const aJob = audioJobs[scene.id];
                const selected = scene.id === selectedId;
                return (
                  <div
                    key={scene.id}
                    onClick={() => setSelectedId(scene.id)}
                    style={{
                      padding: "11px 14px",
                      borderBottom: "1px solid var(--border-subtle)",
                      cursor: "pointer",
                      background: selected ? "var(--accent-soft)" : "transparent",
                      display: "flex",
                      flexDirection: "column",
                      gap: 5,
                    }}
                  >
                    <div style={{ fontWeight: 500, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      {idx + 1}. {scene.title}
                    </div>
                    <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                      <span
                        className={`badge ${
                          vJob?.status === "pending" || vJob?.status === "running"
                            ? "badge-warn"
                            : scene.video_status === "ready"
                            ? "badge-ok"
                            : scene.video_status === "failed"
                            ? "badge-err"
                            : "badge-neutral"
                        }`}
                        style={{ fontSize: 10.5 }}
                      >
                        Video: {vJob?.status === "pending" || vJob?.status === "running" ? vJob.status : scene.video_status}
                      </span>
                      <span
                        className={`badge ${
                          aJob?.status === "pending" || aJob?.status === "running"
                            ? "badge-warn"
                            : scene.audio_status === "ready"
                            ? "badge-ok"
                            : scene.audio_status === "failed" || scene.audio_status === "unavailable"
                            ? "badge-err"
                            : "badge-neutral"
                        }`}
                        style={{ fontSize: 10.5 }}
                      >
                        Audio: {aJob?.status === "pending" || aJob?.status === "running" ? aJob.status : scene.audio_status}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="panel">
            {!selectedScene ? (
              <div className="panel-body" style={{ color: "var(--text-muted)" }}>
                Select a scene to preview video and audio.
              </div>
            ) : (
              <>
                <div className="panel-header">
                  <div>
                    <h3 className="panel-title">{selectedScene.title}</h3>
                    <div className="mono" style={{ fontSize: 11, color: "var(--text-muted)" }}>
                      {selectedScene.template_id} · Est{" "}
                      {formatDuration(selectedScene.estimated_duration_seconds)}
                      {selectedScene.actual_audio_duration_seconds
                        ? ` · Audio ${selectedScene.actual_audio_duration_seconds.toFixed(2)}s`
                        : ""}
                    </div>
                  </div>
                  <div className="row-actions">
                    <button
                      type="button"
                      className="btn btn-sm"
                      onClick={() => generateOneAudio(selectedScene.id)}
                      disabled={
                        !activeTtsStatus?.available ||
                        !selectedScene.narration.trim() ||
                        selectedAJob?.status === "pending" ||
                        selectedAJob?.status === "running"
                      }
                    >
                      <Volume2 size={13} />
                      {selectedScene.audio_file_path ? "Regenerate Audio" : "Generate Audio"}
                    </button>
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={() => renderOneVideo(selectedScene.id)}
                      disabled={
                        selectedVJob?.status === "pending" || selectedVJob?.status === "running"
                      }
                    >
                      <RefreshCw size={13} />
                      {selectedScene.preview_video_path ? "Re-render Video" : "Render Preview"}
                    </button>
                  </div>
                </div>

                <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
                  {selectedVJob?.status === "failed" && selectedVJob.error_message && (
                    <div className="banner banner-err mono" style={{ whiteSpace: "pre-wrap", fontSize: 11.5, display: "block" }}>
                      Video error: {selectedVJob.error_message}
                    </div>
                  )}
                  {selectedAJob?.status === "failed" && selectedAJob.error_message && (
                    <div className="banner banner-err mono" style={{ whiteSpace: "pre-wrap", fontSize: 11.5, display: "block" }}>
                      Audio error: {selectedAJob.error_message}
                    </div>
                  )}

                  {(project.render_engine === "3d" ||
                    selectedScene.template_id.startsWith("voxel_")) && (
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        flexWrap: "wrap",
                        gap: 10,
                        padding: "9px 12px",
                        borderRadius: "var(--radius-md)",
                        background: "var(--bg-input)",
                        border: "1px solid var(--border-subtle)",
                      }}
                    >
                      <div style={{ display: "flex", alignItems: "center", gap: 8, flex: 1, minWidth: 220 }}>
                        <label
                          htmlFor="preview-camera-motion"
                          style={{ fontSize: 12, color: "var(--text-secondary)", whiteSpace: "nowrap" }}
                        >
                          Camera Movement
                        </label>
                        <select
                          id="preview-camera-motion"
                          className="select"
                          style={{ height: 30, fontSize: 12, paddingTop: 2, paddingBottom: 2 }}
                          value={String(selectedScene.visual_config?.camera_motion || "orbit")}
                          disabled={savingCamera}
                          onChange={async (e) => {
                            const nextMotion = e.target.value as CameraMotionPreset;
                            setSavingCamera(true);
                            try {
                              const nextConfig = {
                                ...(selectedScene.visual_config || {}),
                                camera_motion: nextMotion,
                              };
                              const updated = await api.updateScene(selectedScene.id, {
                                visual_config: nextConfig,
                              });
                              setScenes((prev) =>
                                prev.map((s) => (s.id === updated.id ? updated : s))
                              );
                              setPreviewViewMode("live3d");
                              setNotice({
                                kind: "ok",
                                text: `Camera movement set to "${nextMotion}". Click Re-render Video to bake into MP4.`,
                              });
                            } catch (err) {
                              setNotice({
                                kind: "err",
                                text:
                                  err instanceof ApiError
                                    ? err.message
                                    : "Failed to save camera movement.",
                              });
                            } finally {
                              setSavingCamera(false);
                            }
                          }}
                        >
                          {CAMERA_MOTION_OPTIONS.map((opt) => (
                            <option key={opt.id} value={opt.id}>
                              {opt.label}
                            </option>
                          ))}
                        </select>
                      </div>

                      {selectedScene.preview_video_path && (
                        <div className="mode-switch" role="group" aria-label="Preview source">
                          <button
                            type="button"
                            className={`mode-switch-btn${previewViewMode === "live3d" ? " active" : ""}`}
                            onClick={() => setPreviewViewMode("live3d")}
                          >
                            Live 3D
                          </button>
                          <button
                            type="button"
                            className={`mode-switch-btn${previewViewMode === "mp4" ? " active" : ""}`}
                            onClick={() => setPreviewViewMode("mp4")}
                          >
                            Rendered MP4
                          </button>
                        </div>
                      )}
                    </div>
                  )}

                  {selectedScene.preview_video_path &&
                  !(
                    (project.render_engine === "3d" ||
                      selectedScene.template_id.startsWith("voxel_")) &&
                    previewViewMode === "live3d"
                  ) ? (
                    <video
                      key={`${selectedScene.id}-${videoBust[selectedScene.id] ?? selectedScene.updated_at}`}
                      src={api.sceneMediaUrl(
                        selectedScene.id,
                        "preview",
                        videoBust[selectedScene.id] ?? selectedScene.updated_at
                      )}
                      controls
                      preload="metadata"
                      style={{
                        width:
                          project.render_engine === "3d" &&
                          project.export_height > project.export_width
                            ? "min(100%, 340px)"
                            : "100%",
                        alignSelf: "center",
                        aspectRatio:
                          project.export_height > project.export_width ? "9 / 16" : "16 / 9",
                        borderRadius: "var(--radius-md)",
                        background: "#000",
                        border: "1px solid var(--border-subtle)",
                      }}
                    />
                  ) : project.render_engine === "3d" ||
                    selectedScene.template_id.startsWith("voxel_") ? (
                    <ErrorBoundary compact fallbackTitle="WebGL 3D preview encountered an error">
                      <VoxelCanvas
                        templateId={selectedScene.template_id}
                        visualConfig={selectedScene.visual_config}
                        themeId={project.theme_id}
                        durationSeconds={selectedScene.estimated_duration_seconds}
                        aspect={project.export_height > project.export_width ? "9:16" : "16:9"}
                        cameraMotion={
                          (selectedScene.visual_config?.camera_motion as
                            | CameraMotionPreset
                            | undefined) ?? "orbit"
                        }
                      />
                    </ErrorBoundary>
                  ) : (
                    <div
                      style={{
                        width: "100%",
                        aspectRatio: "16 / 9",
                        borderRadius: "var(--radius-md)",
                        background: "var(--bg-input)",
                        border: "1px dashed var(--border-default)",
                        display: "flex",
                        flexDirection: "column",
                        alignItems: "center",
                        justifyContent: "center",
                        gap: 8,
                        color: "var(--text-muted)",
                      }}
                    >
                      <Film size={24} />
                      <span style={{ fontSize: 13 }}>No Manim preview rendered yet</span>
                    </div>
                  )}

                  {/* Narration audio player */}
                  <div
                    style={{
                      background: "var(--bg-input)",
                      border: "1px solid var(--border-subtle)",
                      borderRadius: "var(--radius-md)",
                      padding: 12,
                      display: "flex",
                      flexDirection: "column",
                      gap: 8,
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <span className="field-label">Narration Audio Preview</span>
                      {selectedScene.actual_audio_duration_seconds ? (
                        <span className="mono" style={{ fontSize: 11.5, color: "var(--status-ok)" }}>
                          Measured: {selectedScene.actual_audio_duration_seconds.toFixed(2)}s
                        </span>
                      ) : (
                        <span style={{ fontSize: 11.5, color: "var(--text-muted)" }}>Not generated</span>
                      )}
                    </div>

                    {selectedScene.audio_file_path ? (
                      <audio
                        key={`${selectedScene.id}-audio-${audioBust[selectedScene.id] ?? selectedScene.updated_at}`}
                        src={api.sceneMediaUrl(
                          selectedScene.id,
                          "audio",
                          audioBust[selectedScene.id] ?? selectedScene.updated_at
                        )}
                        controls
                        style={{ width: "100%" }}
                      />
                    ) : (
                      <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                        Click <strong>Generate Audio</strong> to synthesize scene narration WAV.
                      </div>
                    )}

                    <div style={{ fontSize: 12, color: "var(--text-secondary)", paddingTop: 4 }}>
                      {selectedScene.narration || "No narration text."}
                    </div>
                  </div>
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
