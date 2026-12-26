import { useCallback, useEffect, useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  Check,
  CheckCircle2,
  ClipboardCopy,
  FileJson,
  Plus,
  RefreshCw,
  Save,
  Sparkles,
  Trash2,
} from "lucide-react";
import { ConfirmModal } from "../../components/ConfirmModal";
import { api, ApiError, formatDuration } from "../../services/api";
import type { GenerationJob, Project, ScriptSection } from "../../types/api";

interface ScriptEditorProps {
  project: Project;
  onProjectUpdated: (project: Project) => void;
}

function splitCommaList(raw: string): string[] {
  return raw
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

export function ScriptEditor({ project, onProjectUpdated }: ScriptEditorProps) {
  const [sections, setSections] = useState<ScriptSection[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [instructions, setInstructions] = useState("");
  const [activeJob, setActiveJob] = useState<GenerationJob | null>(null);
  const [activeProviderId, setActiveProviderId] = useState<string>("");
  const [notice, setNotice] = useState<{ kind: "ok" | "err" | "warn"; text: string } | null>(null);
  const [confirmOverwriteOpen, setConfirmOverwriteOpen] = useState(false);

  // Manual copy/paste workflow state
  const [manualTargetSectionId, setManualTargetSectionId] = useState<string>("");
  const [manualPrompt, setManualPrompt] = useState("");
  const [manualPromptLoading, setManualPromptLoading] = useState(false);
  const [manualCopied, setManualCopied] = useState(false);
  const [manualJsonInput, setManualJsonInput] = useState("");
  const [manualImporting, setManualImporting] = useState(false);
  const [manualError, setManualError] = useState<string | null>(null);
  const [confirmManualOverwriteOpen, setConfirmManualOverwriteOpen] = useState(false);

  const isManualMode = activeProviderId === "manual";

  const loadScript = useCallback(async () => {
    try {
      const res = await api.getScript(project.id);
      setSections(res.sections);
      setDirty(false);
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof Error ? err.message : "Failed to load script.",
      });
    } finally {
      setLoading(false);
    }
  }, [project.id]);

  const loadActiveProvider = useCallback(async () => {
    try {
      const settings = await api.getSettings();
      const active = settings.providers.find((p) => p.category === "llm" && p.is_active);
      setActiveProviderId(active?.provider_id ?? "");
    } catch {
      setActiveProviderId("");
    }
  }, []);

  const checkExistingJobs = useCallback(async () => {
    try {
      const jobs = await api.listProjectJobs(project.id);
      const latestScriptJob = jobs.find((j) => j.job_type === "script_generation");
      if (latestScriptJob) {
        setActiveJob(latestScriptJob);
      }
    } catch {
      // non-fatal
    }
  }, [project.id]);

  useEffect(() => {
    setLoading(true);
    loadScript();
    loadActiveProvider();
    checkExistingJobs();
  }, [loadScript, loadActiveProvider, checkExistingJobs]);

  // Poll while an automated script generation job is pending or running
  useEffect(() => {
    if (!activeJob || (activeJob.status !== "pending" && activeJob.status !== "running")) {
      return;
    }
    const timer = window.setInterval(async () => {
      try {
        const updated = await api.getJob(activeJob.id);
        setActiveJob(updated);
        if (updated.status === "completed") {
          await loadScript();
          const refreshedProject = await api.getProject(project.id);
          onProjectUpdated(refreshedProject);
          setNotice({
            kind: "ok",
            text:
              updated.result?.mode === "section"
                ? "Section regenerated."
                : "Script generated. Review and edit before approving.",
          });
        } else if (updated.status === "failed") {
          setNotice({
            kind: "err",
            text: updated.error_message || "Script generation failed.",
          });
        }
      } catch {
        // retry next tick
      }
    }, 1500);

    return () => window.clearInterval(timer);
  }, [activeJob, loadScript, onProjectUpdated, project.id]);

  const isGenerating =
    activeJob?.status === "pending" || activeJob?.status === "running";

  const totalDuration = sections.reduce(
    (sum, s) => sum + (Number(s.estimated_duration_seconds) || 0),
    0
  );

  function updateSection(idx: number, patch: Partial<ScriptSection>) {
    setSections((prev) =>
      prev.map((sec, i) => (i === idx ? { ...sec, ...patch } : sec))
    );
    setDirty(true);
  }

  function addSection() {
    setSections((prev) => [
      ...prev,
      {
        title: `New Section ${prev.length + 1}`,
        content: "",
        estimated_duration_seconds: 30,
        key_concepts: [],
        explanation_objectives: [],
        position: prev.length,
      },
    ]);
    setDirty(true);
  }

  function deleteSection(idx: number) {
    setSections((prev) =>
      prev.filter((_, i) => i !== idx).map((s, i) => ({ ...s, position: i }))
    );
    setDirty(true);
  }

  function moveSection(idx: number, dir: -1 | 1) {
    const nextIdx = idx + dir;
    if (nextIdx < 0 || nextIdx >= sections.length) return;
    setSections((prev) => {
      const copy = [...prev];
      const [item] = copy.splice(idx, 1);
      copy.splice(nextIdx, 0, item);
      return copy.map((s, i) => ({ ...s, position: i }));
    });
    setDirty(true);
  }

  async function saveSections() {
    setSaving(true);
    setNotice(null);
    try {
      const payload = sections.map((s, i) => ({
        ...s,
        position: i,
        estimated_duration_seconds: Math.max(5, Number(s.estimated_duration_seconds) || 30),
      }));
      const res = await api.saveScript(project.id, payload);
      setSections(res.sections);
      setDirty(false);
      const refreshed = await api.getProject(project.id);
      onProjectUpdated(refreshed);
      setNotice({ kind: "ok", text: "Script saved." });
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof ApiError ? err.message : "Failed to save script.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function triggerGenerate(options: {
    sectionId?: string;
    confirmOverwrite?: boolean;
  }) {
    setNotice(null);
    try {
      const job = await api.generateScript(project.id, {
        section_id: options.sectionId,
        instructions: instructions.trim() || undefined,
        confirm_overwrite: options.confirmOverwrite,
      });
      setActiveJob(job);
      setConfirmOverwriteOpen(false);
      setNotice({
        kind: "warn",
        text: "Job queued. Make sure the background worker is running (`python backend/manage.py run_worker`).",
      });
    } catch (err) {
      if (err instanceof ApiError && err.status === 409 && !options.sectionId) {
        setConfirmOverwriteOpen(true);
        return;
      }
      setNotice({
        kind: "err",
        text: err instanceof ApiError ? err.message : "Failed to queue generation job.",
      });
    }
  }

  async function buildManualPrompt(overrideSectionId?: string) {
    const targetId = overrideSectionId !== undefined ? overrideSectionId : manualTargetSectionId;
    if (overrideSectionId !== undefined) {
      setManualTargetSectionId(overrideSectionId);
    }
    setManualPromptLoading(true);
    setManualCopied(false);
    setNotice(null);
    try {
      const res = await api.getManualScriptPrompt(project.id, {
        section_id: targetId || undefined,
        instructions: instructions.trim() || undefined,
      });
      setManualPrompt(res.combined_prompt);
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof ApiError ? err.message : "Failed to build prompt.",
      });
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
        text: "Clipboard access failed. Select the text inside the prompt box and copy manually.",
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
      const res = await api.importManualScript(project.id, {
        raw_response: manualJsonInput,
        section_id: manualTargetSectionId || undefined,
        confirm_overwrite: confirmOverwrite,
      });
      setSections(res.sections);
      setDirty(false);
      setManualJsonInput("");
      setManualError(null);
      setConfirmManualOverwriteOpen(false);
      const refreshed = await api.getProject(project.id);
      onProjectUpdated(refreshed);
      setNotice({
        kind: "ok",
        text: manualTargetSectionId
          ? "Section JSON validated and imported."
          : `Script JSON validated and imported (${res.section_count} sections).`,
      });
    } catch (err) {
      if (err instanceof ApiError && err.status === 409 && !manualTargetSectionId) {
        setConfirmManualOverwriteOpen(true);
        return;
      }
      const message =
        err instanceof ApiError ? err.message : "Failed to import pasted JSON.";
      setManualError(message);
    } finally {
      setManualImporting(false);
    }
  }

  async function handleApprove() {
    if (dirty) {
      await saveSections();
    }
    setNotice(null);
    try {
      await api.approveScript(project.id);
      const refreshed = await api.getProject(project.id);
      onProjectUpdated(refreshed);
      setNotice({
        kind: "ok",
        text: "Script approved. Ready for Storyboard (Phase 3).",
      });
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof ApiError ? err.message : "Failed to approve script.",
      });
    }
  }

  async function handleCancelJob() {
    if (!activeJob) return;
    try {
      const cancelled = await api.cancelJob(activeJob.id);
      setActiveJob(cancelled);
      setNotice({ kind: "warn", text: "Job cancelled." });
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof Error ? err.message : "Failed to cancel job.",
      });
    }
  }

  async function handleRetryJob() {
    if (!activeJob) return;
    try {
      const retried = await api.retryJob(activeJob.id);
      setActiveJob(retried);
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof Error ? err.message : "Failed to retry job.",
      });
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {/* Main toolbar */}
      <div className="panel">
        <div className="panel-header">
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <h2 className="panel-title">Script Editor</h2>
              {activeProviderId && (
                <span className={`badge ${isManualMode ? "badge-accent" : "badge-neutral"}`}>
                  LLM: {activeProviderId}
                </span>
              )}
            </div>
            <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 2 }}>
              {sections.length} section{sections.length === 1 ? "" : "s"} · Total{" "}
              <span className="mono">{formatDuration(totalDuration)}</span> / Target{" "}
              <span className="mono">{formatDuration(project.target_duration_seconds)}</span>
              {dirty && (
                <span style={{ color: "var(--status-warn)", marginLeft: 8 }}>
                  • Unsaved edits
                </span>
              )}
            </div>
          </div>
          <div className="row-actions">
            <button
              type="button"
              className="btn"
              onClick={addSection}
              disabled={isGenerating}
            >
              <Plus size={14} /> Add Section
            </button>
            <button
              type="button"
              className="btn"
              onClick={saveSections}
              disabled={saving || !dirty}
            >
              <Save size={14} /> {saving ? "Saving..." : "Save"}
            </button>
            {!isManualMode && (
              <button
                type="button"
                className="btn btn-primary"
                onClick={() =>
                  sections.length > 0
                    ? setConfirmOverwriteOpen(true)
                    : triggerGenerate({})
                }
                disabled={isGenerating}
              >
                <Sparkles size={14} />
                {isGenerating
                  ? "Generating..."
                  : sections.length > 0
                  ? "Regenerate Script"
                  : "Generate Script"}
              </button>
            )}
            <button
              type="button"
              className="btn"
              onClick={handleApprove}
              disabled={sections.length === 0 || isGenerating}
              title="Approve script for storyboard generation"
            >
              <CheckCircle2 size={14} />
              Approve
            </button>
          </div>
        </div>

        <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div className="field">
            <label className="field-label" htmlFor="script-instructions">
              Generation Guidance (optional)
            </label>
            <input
              id="script-instructions"
              className="input"
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
              placeholder="e.g. Start with a concrete production bug, explain B-trees simply, keep Hinglish crisp..."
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
                Latest job: <strong className="mono">{activeJob.status}</strong>{" "}
                ({activeJob.progress}%)
                {activeJob.payload?.model_name
                  ? ` · ${String(activeJob.payload.provider_id)}/${String(activeJob.payload.model_name)}`
                  : ""}
                {activeJob.error_message ? ` — ${activeJob.error_message}` : ""}
              </span>
              <span className="row-actions">
                {isGenerating && (
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={handleCancelJob}
                  >
                    Cancel
                  </button>
                )}
                {(activeJob.status === "failed" || activeJob.status === "cancelled") && (
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={handleRetryJob}
                  >
                    Retry
                  </button>
                )}
              </span>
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

      {/* Manual LLM Copy / Paste Panel */}
      {isManualMode && (
        <div className="panel">
          <div className="panel-header">
            <div>
              <h3 className="panel-title">Manual LLM Mode (Copy Prompt & Paste JSON)</h3>
              <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 2 }}>
                Generate the exact system + task prompt, run it in any LLM chat, and paste the
                JSON reply below. Pasted JSON is validated against the same Pydantic schema.
              </div>
            </div>
            <span className="badge badge-ok">Zero API Cost</span>
          </div>

          <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
            <div style={{ display: "flex", gap: 10, alignItems: "flex-end", flexWrap: "wrap" }}>
              <div className="field" style={{ minWidth: 260, flex: 1 }}>
                <label className="field-label" htmlFor="manual-target">
                  Target Scope
                </label>
                <select
                  id="manual-target"
                  className="select"
                  value={manualTargetSectionId}
                  onChange={(e) => {
                    setManualTargetSectionId(e.target.value);
                    setManualPrompt("");
                  }}
                >
                  <option value="">Full script (all sections)</option>
                  {sections
                    .filter((s) => Boolean(s.id))
                    .map((s, idx) => (
                      <option key={s.id} value={s.id}>
                        Single section #{idx + 1}: {s.title}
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
              <div className="field">
                <label className="field-label" htmlFor="manual-prompt-box">
                  1. Prompt to Copy (System Instructions + Input + JSON Schema)
                </label>
                <textarea
                  id="manual-prompt-box"
                  className="textarea mono"
                  style={{ minHeight: 160, fontSize: 11.5, lineHeight: 1.5 }}
                  value={manualPrompt}
                  readOnly
                />
              </div>
            )}

            <div className="field">
              <label className="field-label" htmlFor="manual-json-box">
                2. Paste LLM JSON Response
              </label>
              <textarea
                id="manual-json-box"
                className="textarea mono"
                style={{ minHeight: 150, fontSize: 12, lineHeight: 1.5 }}
                value={manualJsonInput}
                onChange={(e) => {
                  setManualJsonInput(e.target.value);
                  if (manualError) setManualError(null);
                }}
                placeholder='Paste raw JSON (markdown ```json fences, &#x20;, and stray \ escapes are cleaned automatically)...'
              />
            </div>

            {manualError && (
              <div
                className="banner banner-err mono"
                role="alert"
                style={{
                  whiteSpace: "pre-wrap",
                  fontSize: 11.5,
                  lineHeight: 1.55,
                  overflowX: "auto",
                  display: "block",
                }}
              >
                {manualError}
              </div>
            )}

            <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
              <button
                type="button"
                className="btn btn-ghost"
                onClick={() => {
                  setManualJsonInput("");
                  setManualError(null);
                }}
                disabled={!manualJsonInput && !manualError}
              >
                Clear
              </button>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() =>
                  !manualTargetSectionId && sections.length > 0
                    ? setConfirmManualOverwriteOpen(true)
                    : importManualResponse(false)
                }
                disabled={manualImporting || !manualJsonInput.trim()}
              >
                <FileJson size={14} />
                {manualImporting
                  ? "Validating..."
                  : manualTargetSectionId
                  ? "Validate & Replace Section"
                  : "Validate & Import Script"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Sections list */}
      {loading ? (
        <div className="panel panel-body" style={{ color: "var(--text-muted)" }}>
          Loading script sections...
        </div>
      ) : sections.length === 0 ? (
        <div className="panel empty-state">
          <div className="empty-icon">
            <Sparkles size={18} />
          </div>
          <div className="empty-title">No script sections yet</div>
          <div className="empty-desc">
            {isManualMode
              ? "Click Build Prompt above, copy it into your preferred LLM, and paste the JSON response back to populate your script."
              : "Configure your active LLM provider (Gemini, Ollama, OpenAI, or Manual) in Settings, then click Generate Script or add sections manually."}
          </div>
        </div>
      ) : (
        sections.map((section, idx) => (
          <div key={section.id ?? `new-${idx}`} className="panel">
            <div className="panel-header">
              <div style={{ display: "flex", alignItems: "center", gap: 10, flex: 1, minWidth: 0 }}>
                <span className="stage-step">{idx + 1}</span>
                <input
                  className="input"
                  style={{ maxWidth: 420, fontWeight: 600 }}
                  value={section.title}
                  onChange={(e) => updateSection(idx, { title: e.target.value })}
                  placeholder="Section title (English)"
                />
              </div>
              <div className="row-actions">
                <input
                  type="number"
                  min={5}
                  max={900}
                  className="input mono"
                  style={{ width: 82, textAlign: "right" }}
                  value={section.estimated_duration_seconds}
                  onChange={(e) =>
                    updateSection(idx, {
                      estimated_duration_seconds: Number(e.target.value) || 30,
                    })
                  }
                  title="Estimated duration (seconds)"
                />
                <span style={{ fontSize: 12, color: "var(--text-muted)" }}>s</span>
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={() => moveSection(idx, -1)}
                  disabled={idx === 0}
                  title="Move up"
                >
                  <ArrowUp size={14} />
                </button>
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={() => moveSection(idx, 1)}
                  disabled={idx === sections.length - 1}
                  title="Move down"
                >
                  <ArrowDown size={14} />
                </button>
                {section.id && (
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    onClick={() =>
                      isManualMode
                        ? buildManualPrompt(section.id)
                        : triggerGenerate({ sectionId: section.id })
                    }
                    disabled={isGenerating}
                    title={
                      isManualMode
                        ? "Build manual prompt for this section"
                        : "Regenerate this section"
                    }
                  >
                    <RefreshCw size={14} />
                  </button>
                )}
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={() => deleteSection(idx)}
                  style={{ color: "var(--status-err)" }}
                  title="Delete section"
                >
                  <Trash2 size={14} />
                </button>
              </div>
            </div>

            <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div className="field">
                <label className="field-label">
                  Narration ({project.language})
                </label>
                <textarea
                  className="textarea"
                  style={{ minHeight: 110, lineHeight: 1.6 }}
                  value={section.content}
                  onChange={(e) => updateSection(idx, { content: e.target.value })}
                  placeholder="Spoken narration text..."
                />
              </div>

              <div className="form-grid">
                <div className="field">
                  <label className="field-label">Key Concepts (comma-separated, English)</label>
                  <input
                    className="input"
                    value={section.key_concepts.join(", ")}
                    onChange={(e) =>
                      updateSection(idx, { key_concepts: splitCommaList(e.target.value) })
                    }
                    placeholder="event loop, multiplexing, latency"
                  />
                </div>
                <div className="field">
                  <label className="field-label">
                    Explanation Objectives (comma-separated, English)
                  </label>
                  <input
                    className="input"
                    value={section.explanation_objectives.join(", ")}
                    onChange={(e) =>
                      updateSection(idx, {
                        explanation_objectives: splitCommaList(e.target.value),
                      })
                    }
                    placeholder="Explain how non-blocking I/O scales"
                  />
                </div>
              </div>
            </div>
          </div>
        ))
      )}

      <ConfirmModal
        open={confirmOverwriteOpen}
        title="Regenerate Entire Script?"
        description="Regenerating the full script will replace your current sections and any unsaved edits. Continue?"
        confirmLabel="Replace & Regenerate"
        onCancel={() => setConfirmOverwriteOpen(false)}
        onConfirm={() => triggerGenerate({ confirmOverwrite: true })}
      />

      <ConfirmModal
        open={confirmManualOverwriteOpen}
        title="Replace Existing Script?"
        description="Importing a full script from pasted JSON will replace your current sections and any unsaved edits. Continue?"
        confirmLabel="Replace & Import"
        busy={manualImporting}
        onCancel={() => setConfirmManualOverwriteOpen(false)}
        onConfirm={() => importManualResponse(true)}
      />
    </div>
  );
}
