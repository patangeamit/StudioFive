import { useCallback, useEffect, useState } from "react";
import {
  DndContext,
  PointerSensor,
  closestCenter,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core";
import {
  SortableContext,
  arrayMove,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import {
  Check,
  CheckCircle2,
  ClipboardCopy,
  FileJson,
  Plus,
  Save,
  Sparkles,
} from "lucide-react";
import { ConfirmModal } from "../../components/ConfirmModal";
import { CAMERA_MOTION_OPTIONS } from "../engine3d/mountScene";
import { api, ApiError, formatDuration } from "../../services/api";
import type {
  GenerationJob,
  Project,
  StoryboardScene,
  TemplateSpec,
  TransitionConfig,
} from "../../types/api";
import { SceneCard } from "./SceneCard";
import { TemplateParamsEditor } from "./TemplateParamsEditor";

interface StoryboardEditorProps {
  project: Project;
  onProjectUpdated: (project: Project) => void;
}

export function StoryboardEditor({ project, onProjectUpdated }: StoryboardEditorProps) {
  const [scenes, setScenes] = useState<StoryboardScene[]>([]);
  const [templates, setTemplates] = useState<TemplateSpec[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [draft, setDraft] = useState<StoryboardScene | null>(null);
  const [draftDirty, setDraftDirty] = useState(false);
  const [showRawJson, setShowRawJson] = useState(false);
  const [rawJsonDraft, setRawJsonDraft] = useState("");
  const [rawJsonError, setRawJsonError] = useState<string | null>(null);

  const [loading, setLoading] = useState(true);
  const [savingScene, setSavingScene] = useState(false);
  const [instructions, setInstructions] = useState("");
  const [activeProviderId, setActiveProviderId] = useState("");
  const [activeJob, setActiveJob] = useState<GenerationJob | null>(null);
  const [notice, setNotice] = useState<{ kind: "ok" | "err" | "warn"; text: string } | null>(null);
  const [confirmOverwriteOpen, setConfirmOverwriteOpen] = useState(false);

  // Manual copy/paste state
  const [manualTargetSceneId, setManualTargetSceneId] = useState("");
  const [manualPrompt, setManualPrompt] = useState("");
  const [manualPromptLoading, setManualPromptLoading] = useState(false);
  const [manualCopied, setManualCopied] = useState(false);
  const [manualJsonInput, setManualJsonInput] = useState("");
  const [manualImporting, setManualImporting] = useState(false);
  const [manualError, setManualError] = useState<string | null>(null);
  const [confirmManualOverwriteOpen, setConfirmManualOverwriteOpen] = useState(false);

  const isManualMode = activeProviderId === "manual";
  const isGenerating =
    activeJob?.status === "pending" || activeJob?.status === "running";

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } })
  );

  const loadStoryboard = useCallback(async () => {
    try {
      const res = await api.getStoryboard(project.id);
      setScenes(res.scenes);
      setSelectedId((prev) => {
        if (prev && res.scenes.some((s) => s.id === prev)) return prev;
        return res.scenes[0]?.id ?? null;
      });
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof Error ? err.message : "Failed to load storyboard.",
      });
    } finally {
      setLoading(false);
    }
  }, [project.id]);

  useEffect(() => {
    setLoading(true);
    loadStoryboard();
    api
      .listTemplates(project.render_engine === "3d" ? "3d" : "2d")
      .then((res) => setTemplates(res.templates))
      .catch(() => setTemplates([]));
    api
      .getSettings()
      .then((res) => {
        const active = res.providers.find((p) => p.category === "llm" && p.is_active);
        setActiveProviderId(active?.provider_id ?? "");
      })
      .catch(() => setActiveProviderId(""));
    api
      .listProjectJobs(project.id)
      .then((jobs) => {
        const latest = jobs.find((j) => j.job_type === "storyboard_generation");
        if (latest) setActiveJob(latest);
      })
      .catch(() => {});
  }, [loadStoryboard, project.id]);

  // Keep editable draft synced with selected scene
  useEffect(() => {
    const selected = scenes.find((s) => s.id === selectedId) ?? null;
    setDraft(selected ? structuredClone(selected) : null);
    setRawJsonDraft(selected ? JSON.stringify(selected.visual_config, null, 2) : "");
    setRawJsonError(null);
    setDraftDirty(false);
  }, [selectedId, scenes]);

  // Poll automated storyboard jobs
  useEffect(() => {
    if (!activeJob || (activeJob.status !== "pending" && activeJob.status !== "running")) {
      return;
    }
    const timer = window.setInterval(async () => {
      try {
        const updated = await api.getJob(activeJob.id);
        setActiveJob(updated);
        if (updated.status === "completed") {
          await loadStoryboard();
          const refreshed = await api.getProject(project.id);
          onProjectUpdated(refreshed);
          setNotice({
            kind: "ok",
            text:
              updated.result?.mode === "scene"
                ? "Scene regenerated."
                : "Storyboard generated. Review scenes and edit before approving.",
          });
        } else if (updated.status === "failed") {
          setNotice({
            kind: "err",
            text: updated.error_message || "Storyboard generation failed.",
          });
        }
      } catch {
        // retry next tick
      }
    }, 1500);
    return () => window.clearInterval(timer);
  }, [activeJob, loadStoryboard, onProjectUpdated, project.id]);

  const totalDuration = scenes.reduce(
    (sum, s) => sum + (Number(s.estimated_duration_seconds) || 0),
    0
  );

  function templateLabel(id: string): string {
    return templates.find((t) => t.id === id)?.display_name ?? id;
  }

  function patchDraft(patch: Partial<StoryboardScene>) {
    setDraft((prev) => {
      if (!prev) return prev;
      const next = { ...prev, ...patch };
      if (patch.visual_config) {
        setRawJsonDraft(JSON.stringify(patch.visual_config, null, 2));
        setRawJsonError(null);
      }
      return next;
    });
    setDraftDirty(true);
  }

  function handleTemplateChange(newTemplateId: string) {
    if (!draft) return;
    const spec = templates.find((t) => t.id === newTemplateId);
    const defaults = spec ? structuredClone(spec.defaults) : {};
    patchDraft({ template_id: newTemplateId, visual_config: defaults });
  }

  async function saveSelectedScene() {
    if (!draft) return;
    if (showRawJson && rawJsonError) {
      setNotice({ kind: "err", text: "Fix the Advanced JSON error before saving." });
      return;
    }
    setSavingScene(true);
    setNotice(null);
    try {
      const updated = await api.updateScene(draft.id, {
        title: draft.title,
        narration: draft.narration,
        visual_objective: draft.visual_objective,
        template_id: draft.template_id,
        visual_config: draft.visual_config,
        transition_config: draft.transition_config,
        estimated_duration_seconds: Number(draft.estimated_duration_seconds) || 15,
      });
      setScenes((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
      setDraftDirty(false);
      setNotice({ kind: "ok", text: `Saved scene "${updated.title}".` });
    } catch (err) {
      const detailText =
        err instanceof ApiError && err.details ? `\n${JSON.stringify(err.details, null, 2)}` : "";
      setNotice({
        kind: "err",
        text: (err instanceof Error ? err.message : "Failed to save scene.") + detailText,
      });
    } finally {
      setSavingScene(false);
    }
  }

  async function handleAddScene() {
    setNotice(null);
    try {
      const created = await api.createScene(project.id, {
        title: `Scene ${scenes.length + 1}`,
        template_id: "title_animation",
        narration: "",
        visual_objective: "Describe what the viewer should see.",
        estimated_duration_seconds: 15,
      });
      setScenes((prev) => [...prev, created]);
      setSelectedId(created.id);
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof Error ? err.message : "Failed to add scene.",
      });
    }
  }

  async function handleDuplicateScene(sceneId: string) {
    try {
      await api.duplicateScene(sceneId);
      await loadStoryboard();
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof Error ? err.message : "Failed to duplicate scene.",
      });
    }
  }

  async function handleDeleteScene(sceneId: string) {
    try {
      await api.deleteScene(sceneId);
      await loadStoryboard();
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof Error ? err.message : "Failed to delete scene.",
      });
    }
  }

  async function handleDragEnd(event: DragEndEvent) {
    const { active, over } = event;
    if (!over || active.id === over.id) return;
    const oldIndex = scenes.findIndex((s) => s.id === active.id);
    const newIndex = scenes.findIndex((s) => s.id === over.id);
    if (oldIndex === -1 || newIndex === -1) return;

    const reordered = arrayMove(scenes, oldIndex, newIndex).map((s, idx) => ({
      ...s,
      position: idx,
    }));
    setScenes(reordered);
    try {
      await api.reorderStoryboard(
        project.id,
        reordered.map((s) => s.id)
      );
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof Error ? err.message : "Failed to persist scene order.",
      });
      loadStoryboard();
    }
  }

  async function triggerGenerate(options: {
    sceneId?: string;
    confirmOverwrite?: boolean;
  }) {
    setNotice(null);
    try {
      const job = await api.generateStoryboard(project.id, {
        scene_id: options.sceneId,
        instructions: instructions.trim() || undefined,
        confirm_overwrite: options.confirmOverwrite,
      });
      setActiveJob(job);
      setConfirmOverwriteOpen(false);
      setNotice({
        kind: "warn",
        text: "Storyboard job queued. Make sure `python backend/manage.py run_worker` is running.",
      });
    } catch (err) {
      if (err instanceof ApiError && err.status === 409 && !options.sceneId) {
        setConfirmOverwriteOpen(true);
        return;
      }
      setNotice({
        kind: "err",
        text: err instanceof ApiError ? err.message : "Failed to queue storyboard job.",
      });
    }
  }

  async function buildManualPrompt(overrideSceneId?: string) {
    const targetId = overrideSceneId !== undefined ? overrideSceneId : manualTargetSceneId;
    if (overrideSceneId !== undefined) setManualTargetSceneId(overrideSceneId);
    setManualPromptLoading(true);
    setManualCopied(false);
    setManualError(null);
    try {
      const res = await api.getManualStoryboardPrompt(project.id, {
        scene_id: targetId || undefined,
        instructions: instructions.trim() || undefined,
      });
      setManualPrompt(res.combined_prompt);
    } catch (err) {
      setManualError(err instanceof ApiError ? err.message : "Failed to build prompt.");
    } finally {
      setManualPromptLoading(false);
    }
  }

  async function copyManualPrompt() {
    if (!manualPrompt) return;
    try {
      await navigator.clipboard.writeText(manualPrompt);
      setManualCopied(true);
      window.setTimeout(() => setManualCopied(false), 2000);
    } catch {
      setNotice({
        kind: "warn",
        text: "Clipboard access failed. Select the prompt text and copy manually.",
      });
    }
  }

  async function importManualResponse(confirmOverwrite = false) {
    if (!manualJsonInput.trim()) {
      setManualError("Paste the LLM JSON response before importing.");
      return;
    }
    setManualImporting(true);
    setManualError(null);
    setNotice(null);
    try {
      const res = await api.importManualStoryboard(project.id, {
        raw_response: manualJsonInput,
        scene_id: manualTargetSceneId || undefined,
        confirm_overwrite: confirmOverwrite,
      });
      setScenes(res.scenes);
      setSelectedId(manualTargetSceneId || res.scenes[0]?.id || null);
      setManualJsonInput("");
      setConfirmManualOverwriteOpen(false);
      setNotice({
        kind: "ok",
        text: manualTargetSceneId
          ? "Scene JSON validated and imported."
          : `Storyboard JSON validated and imported (${res.scene_count} scenes).`,
      });
    } catch (err) {
      if (err instanceof ApiError && err.status === 409 && !manualTargetSceneId) {
        setConfirmManualOverwriteOpen(true);
        return;
      }
      setManualError(
        err instanceof ApiError ? err.message : "Failed to import storyboard JSON."
      );
    } finally {
      setManualImporting(false);
    }
  }

  async function handleApprove() {
    if (draftDirty) {
      await saveSelectedScene();
    }
    try {
      await api.approveStoryboard(project.id);
      const refreshed = await api.getProject(project.id);
      onProjectUpdated(refreshed);
      setNotice({
        kind: "ok",
        text: "Storyboard approved. Ready for Manim previews (Phase 4).",
      });
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof ApiError ? err.message : "Failed to approve storyboard.",
      });
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {/* Toolbar */}
      <div className="panel">
        <div className="panel-header">
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <h2 className="panel-title">Storyboard Editor</h2>
              {activeProviderId && (
                <span className={`badge ${isManualMode ? "badge-accent" : "badge-neutral"}`}>
                  LLM: {activeProviderId}
                </span>
              )}
            </div>
            <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 2 }}>
              {scenes.length} scene{scenes.length === 1 ? "" : "s"} · Est. total{" "}
              <span className="mono">{formatDuration(totalDuration)}</span> · Drag cards to reorder
            </div>
          </div>
          <div className="row-actions">
            <button type="button" className="btn" onClick={handleAddScene} disabled={isGenerating}>
              <Plus size={14} /> Add Scene
            </button>
            {!isManualMode && (
              <button
                type="button"
                className="btn btn-primary"
                onClick={() =>
                  scenes.length > 0 ? setConfirmOverwriteOpen(true) : triggerGenerate({})
                }
                disabled={isGenerating}
              >
                <Sparkles size={14} />
                {isGenerating
                  ? "Generating..."
                  : scenes.length > 0
                  ? "Regenerate Storyboard"
                  : "Generate Storyboard"}
              </button>
            )}
            <button
              type="button"
              className="btn"
              onClick={handleApprove}
              disabled={scenes.length === 0 || isGenerating}
            >
              <CheckCircle2 size={14} /> Approve
            </button>
          </div>
        </div>

        <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div className="field">
            <label className="field-label" htmlFor="sb-instructions">
              Visual Direction Notes (optional)
            </label>
            <input
              id="sb-instructions"
              className="input"
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
              placeholder="e.g. Prefer architecture_diagram for request flow, keep scenes under 25s..."
            />
          </div>

          {!isManualMode && activeJob && (
            <div
              className={`banner ${
                activeJob.status === "failed"
                  ? "banner-err"
                  : activeJob.status === "completed"
                  ? "banner-ok"
                  : "banner-warn"
              }`}
              style={{ justifyContent: "space-between" }}
            >
              <span>
                Latest job: <strong className="mono">{activeJob.status}</strong> ({activeJob.progress}%)
                {activeJob.error_message ? ` — ${activeJob.error_message}` : ""}
              </span>
              {(activeJob.status === "failed" || activeJob.status === "cancelled") && (
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => api.retryJob(activeJob.id).then(setActiveJob)}
                >
                  Retry
                </button>
              )}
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
              style={{ whiteSpace: "pre-wrap" }}
            >
              {notice.text}
            </div>
          )}
        </div>
      </div>

      {/* Manual LLM panel */}
      {isManualMode && (
        <div className="panel">
          <div className="panel-header">
            <div>
              <h3 className="panel-title">Manual LLM Mode (Copy Prompt & Paste JSON)</h3>
              <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 2 }}>
                Includes the authoritative template library and JSON schemas. Pasted output is
                sanitized (<code>&amp;#x20;</code> &amp; stray <code>\</code> removed) and validated.
              </div>
            </div>
            <span className="badge badge-ok">Zero API Cost</span>
          </div>

          <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
            <div style={{ display: "flex", gap: 10, alignItems: "flex-end", flexWrap: "wrap" }}>
              <div className="field" style={{ flex: 1, minWidth: 240 }}>
                <label className="field-label">Target Scope</label>
                <select
                  className="select"
                  value={manualTargetSceneId}
                  onChange={(e) => {
                    setManualTargetSceneId(e.target.value);
                    setManualPrompt("");
                  }}
                >
                  <option value="">Full storyboard (from script)</option>
                  {scenes.map((sc, idx) => (
                    <option key={sc.id} value={sc.id}>
                      Single scene #{idx + 1}: {sc.title}
                    </option>
                  ))}
                </select>
              </div>
              <button
                type="button"
                className="btn"
                onClick={() => buildManualPrompt()}
                disabled={manualPromptLoading}
              >
                <Sparkles size={14} />
                {manualPromptLoading ? "Building..." : "Build Prompt"}
              </button>
              <button
                type="button"
                className="btn"
                onClick={copyManualPrompt}
                disabled={!manualPrompt}
              >
                {manualCopied ? <Check size={14} /> : <ClipboardCopy size={14} />}
                {manualCopied ? "Copied" : "Copy Prompt"}
              </button>
            </div>

            {manualPrompt && (
              <textarea
                className="textarea mono"
                style={{ minHeight: 150, fontSize: 11.5 }}
                value={manualPrompt}
                readOnly
              />
            )}

            <textarea
              className="textarea mono"
              style={{ minHeight: 130, fontSize: 12 }}
              value={manualJsonInput}
              onChange={(e) => {
                setManualJsonInput(e.target.value);
                if (manualError) setManualError(null);
              }}
              placeholder="Paste storyboard JSON response..."
            />

            {manualError && (
              <div
                className="banner banner-err mono"
                role="alert"
                style={{ whiteSpace: "pre-wrap", fontSize: 11.5, display: "block" }}
              >
                {manualError}
              </div>
            )}

            <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() =>
                  !manualTargetSceneId && scenes.length > 0
                    ? setConfirmManualOverwriteOpen(true)
                    : importManualResponse(false)
                }
                disabled={manualImporting || !manualJsonInput.trim()}
              >
                <FileJson size={14} />
                {manualImporting
                  ? "Validating..."
                  : manualTargetSceneId
                  ? "Validate & Replace Scene"
                  : "Validate & Import Storyboard"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Scene Cards + Scene Inspector */}
      {loading ? (
        <div className="panel panel-body" style={{ color: "var(--text-muted)" }}>
          Loading storyboard scenes...
        </div>
      ) : (
        <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 1fr) minmax(0, 1.1fr)", gap: 16 }}>
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {scenes.length === 0 ? (
              <div className="panel empty-state">
                <div className="empty-icon">
                  <Sparkles size={18} />
                </div>
                <div className="empty-title">No scenes yet</div>
                <div className="empty-desc">
                  Generate a storyboard from your approved script (or use Manual Copy/Paste), or
                  click <strong>Add Scene</strong> to build scenes manually.
                </div>
              </div>
            ) : (
              <DndContext
                sensors={sensors}
                collisionDetection={closestCenter}
                onDragEnd={handleDragEnd}
              >
                <SortableContext
                  items={scenes.map((s) => s.id)}
                  strategy={verticalListSortingStrategy}
                >
                  {scenes.map((scene, idx) => (
                    <SceneCard
                      key={scene.id}
                      scene={scene}
                      index={idx}
                      selected={scene.id === selectedId}
                      templateLabel={templateLabel(scene.template_id)}
                      isBusy={isGenerating}
                      onSelect={() => setSelectedId(scene.id)}
                      onDuplicate={() => handleDuplicateScene(scene.id)}
                      onDelete={() => handleDeleteScene(scene.id)}
                      onRegenerate={() =>
                        isManualMode
                          ? buildManualPrompt(scene.id)
                          : triggerGenerate({ sceneId: scene.id })
                      }
                    />
                  ))}
                </SortableContext>
              </DndContext>
            )}
          </div>

          {/* Inspector panel */}
          <div className="panel" style={{ alignSelf: "start" }}>
            {!draft ? (
              <div className="panel-body" style={{ color: "var(--text-muted)" }}>
                Select a scene card to edit narration, template, and structured visual parameters.
              </div>
            ) : (
              <>
                <div className="panel-header">
                  <div>
                    <h3 className="panel-title">Scene Inspector</h3>
                    <div className="mono" style={{ fontSize: 11, color: "var(--text-muted)" }}>
                      {draft.id.slice(0, 8)} {draftDirty ? "· unsaved" : ""}
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={saveSelectedScene}
                    disabled={savingScene || !draftDirty}
                  >
                    <Save size={13} /> {savingScene ? "Saving..." : "Save Scene"}
                  </button>
                </div>

                <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                  <div className="field">
                    <label className="field-label">Scene Title (English only)</label>
                    <input
                      className="input"
                      value={draft.title}
                      onChange={(e) => patchDraft({ title: e.target.value })}
                    />
                  </div>

                  <div className="field">
                    <label className="field-label">Narration ({project.language})</label>
                    <textarea
                      className="textarea"
                      style={{ minHeight: 88 }}
                      value={draft.narration}
                      onChange={(e) => patchDraft({ narration: e.target.value })}
                    />
                  </div>

                  <div className="field">
                    <label className="field-label">Visual Objective (English only)</label>
                    <textarea
                      className="textarea"
                      style={{ minHeight: 58 }}
                      value={draft.visual_objective}
                      onChange={(e) => patchDraft({ visual_objective: e.target.value })}
                    />
                  </div>

                  <div className="form-grid">
                    <div className="field">
                      <label className="field-label">
                        {project.render_engine === "3d" ? "3D Voxel Template" : "Manim Template"}
                      </label>
                      <select
                        className="select"
                        value={draft.template_id}
                        onChange={(e) => handleTemplateChange(e.target.value)}
                      >
                        {templates.map((tpl) => (
                          <option key={tpl.id} value={tpl.id}>
                            {tpl.display_name}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="field">
                      <label className="field-label">Est. Duration (s)</label>
                      <input
                        type="number"
                        min={3}
                        max={180}
                        className="input mono"
                        value={draft.estimated_duration_seconds}
                        onChange={(e) =>
                          patchDraft({
                            estimated_duration_seconds: Number(e.target.value) || 15,
                          })
                        }
                      />
                    </div>
                  </div>

                  {(project.render_engine === "3d" || draft.template_id.startsWith("voxel_")) && (
                    <div className="field">
                      <label className="field-label">Camera Movement Preset</label>
                      <select
                        className="select"
                        value={String(draft.visual_config?.camera_motion || "orbit")}
                        onChange={(e) => {
                          const nextConfig = {
                            ...(draft.visual_config || {}),
                            camera_motion: e.target.value,
                          };
                          patchDraft({ visual_config: nextConfig });
                          setRawJsonDraft(JSON.stringify(nextConfig, null, 2));
                        }}
                      >
                        {CAMERA_MOTION_OPTIONS.map((opt) => (
                          <option key={opt.id} value={opt.id}>
                            {opt.label} — {opt.description}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}

                  <div className="form-grid">
                    <div className="field">
                      <label className="field-label">Transition</label>
                      <select
                        className="select"
                        value={draft.transition_config?.type ?? "fade"}
                        onChange={(e) =>
                          patchDraft({
                            transition_config: {
                              type: e.target.value as TransitionConfig["type"],
                              duration_seconds: draft.transition_config?.duration_seconds ?? 0.4,
                            },
                          })
                        }
                      >
                        <option value="fade">Fade</option>
                        <option value="cut">Cut</option>
                        <option value="slide">Slide</option>
                      </select>
                    </div>
                    <div className="field">
                      <label className="field-label">Transition Length (s)</label>
                      <input
                        type="number"
                        step="0.1"
                        min="0"
                        max="3"
                        className="input mono"
                        value={draft.transition_config?.duration_seconds ?? 0.4}
                        onChange={(e) =>
                          patchDraft({
                            transition_config: {
                              type: draft.transition_config?.type ?? "fade",
                              duration_seconds: Number(e.target.value) || 0,
                            },
                          })
                        }
                      />
                    </div>
                  </div>

                  <div
                    style={{
                      borderTop: "1px solid var(--border-subtle)",
                      paddingTop: 12,
                    }}
                  >
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        marginBottom: 10,
                      }}
                    >
                      <span className="panel-title" style={{ fontSize: 12.5 }}>
                        Template Parameters
                      </span>
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        onClick={() => setShowRawJson((v) => !v)}
                      >
                        {showRawJson ? "Structured Controls" : "Advanced JSON"}
                      </button>
                    </div>

                    {showRawJson ? (
                      <div className="field">
                        <textarea
                          className="textarea mono"
                          style={{ minHeight: 170, fontSize: 11.5 }}
                          value={rawJsonDraft}
                          onChange={(e) => {
                            const txt = e.target.value;
                            setRawJsonDraft(txt);
                            try {
                              const parsed = JSON.parse(txt);
                              if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
                                setRawJsonError("Must be a JSON object.");
                              } else {
                                setRawJsonError(null);
                                setDraft((prev) =>
                                  prev ? { ...prev, visual_config: parsed } : prev
                                );
                                setDraftDirty(true);
                              }
                            } catch (parseErr) {
                              setRawJsonError(
                                parseErr instanceof Error ? parseErr.message : "Invalid JSON"
                              );
                            }
                          }}
                        />
                        {rawJsonError && (
                          <span style={{ color: "var(--status-err)", fontSize: 11.5 }}>
                            {rawJsonError}
                          </span>
                        )}
                      </div>
                    ) : (
                      <TemplateParamsEditor
                        templateId={draft.template_id}
                        config={draft.visual_config}
                        onChange={(next) => patchDraft({ visual_config: next })}
                      />
                    )}
                  </div>

                  <div
                    style={{
                      borderTop: "1px solid var(--border-subtle)",
                      paddingTop: 10,
                      display: "flex",
                      justifyContent: "space-between",
                      fontSize: 11.5,
                      color: "var(--text-muted)",
                    }}
                  >
                    <span>Manim preview unlocks in Phase 4</span>
                    <span>TTS audio preview unlocks in Phase 5</span>
                  </div>
                </div>
              </>
            )}
          </div>
        </div>
      )}

      <ConfirmModal
        open={confirmOverwriteOpen}
        title="Regenerate Entire Storyboard?"
        description="Regenerating the storyboard will replace all existing scene cards and manual edits. Continue?"
        confirmLabel="Replace & Regenerate"
        onCancel={() => setConfirmOverwriteOpen(false)}
        onConfirm={() => triggerGenerate({ confirmOverwrite: true })}
      />

      <ConfirmModal
        open={confirmManualOverwriteOpen}
        title="Replace Existing Storyboard?"
        description="Importing a full storyboard from pasted JSON will replace all current scenes. Continue?"
        confirmLabel="Replace & Import"
        busy={manualImporting}
        onCancel={() => setConfirmManualOverwriteOpen(false)}
        onConfirm={() => importManualResponse(true)}
      />
    </div>
  );
}
