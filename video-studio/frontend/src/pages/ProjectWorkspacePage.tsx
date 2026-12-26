import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Pencil, Trash2 } from "lucide-react";
import { ConfirmModal } from "../components/ConfirmModal";
import { ProjectFormModal } from "../components/ProjectFormModal";
import { StatusBadge } from "../components/StatusBadge";
import { ExportStage } from "../features/rendering/ExportStage";
import { PreviewStage } from "../features/rendering/PreviewStage";
import { ScriptEditor } from "../features/script-editor/ScriptEditor";
import { StoryboardEditor } from "../features/storyboard/StoryboardEditor";
import { api, formatDuration } from "../services/api";
import type { Project, ProjectStage } from "../types/api";

const STAGES: { id: ProjectStage; label: string; phase: number; summary: string }[] = [
  {
    id: "script",
    label: "Script",
    phase: 2,
    summary:
      "AI script generation (Ollama / OpenAI), section editing, reordering, and human approval will live here in Phase 2.",
  },
  {
    id: "storyboard",
    label: "Storyboard",
    phase: 3,
    summary:
      "Pydantic-validated scene generation, drag-and-drop scene cards, template selection, and structured visual parameter editing arrive in Phase 3.",
  },
  {
    id: "preview",
    label: "Preview",
    phase: 4,
    summary:
      "Subprocess Manim template rendering (English-only visuals) and decoupled TTS narration preview (Hindi/Hinglish) arrive in Phases 4 and 5.",
  },
  {
    id: "export",
    label: "Export",
    phase: 6,
    summary:
      "Synchronized horizontal timeline, persistent worker queue, FFmpeg format-checked re-encoding/concatenation, and final MP4 export arrive in Phase 6.",
  },
];

export function ProjectWorkspacePage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [project, setProject] = useState<Project | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [editOpen, setEditOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleteBusy, setDeleteBusy] = useState(false);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    api
      .getProject(id)
      .then((proj) => {
        setProject(proj);
        setError(null);
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  }, [id]);

  async function selectStage(stage: ProjectStage) {
    if (!project || project.current_stage === stage) return;
    try {
      const updated = await api.updateProject(project.id, {
        title: project.title,
        current_stage: stage,
      });
      setProject(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update stage.");
    }
  }

  async function handleDelete() {
    if (!project) return;
    setDeleteBusy(true);
    try {
      await api.deleteProject(project.id);
      navigate("/projects");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete project.");
      setDeleteBusy(false);
    }
  }

  if (loading) {
    return (
      <div className="page-content" style={{ color: "var(--text-muted)" }}>
        Loading project workspace...
      </div>
    );
  }

  if (error && !project) {
    return (
      <div className="page-content">
        <div className="banner banner-err">{error}</div>
        <Link to="/projects" className="btn" style={{ marginTop: 14 }}>
          <ArrowLeft size={14} /> Back to Projects
        </Link>
      </div>
    );
  }

  if (!project) return null;

  return (
    <>
      <header className="page-header">
        <div style={{ minWidth: 0 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 4 }}>
            <Link
              to="/projects"
              style={{ color: "var(--text-muted)", display: "inline-flex", alignItems: "center" }}
              title="Back to Projects"
            >
              <ArrowLeft size={16} />
            </Link>
            <h1 className="page-title" style={{ overflow: "hidden", textOverflow: "ellipsis" }}>
              {project.title}
            </h1>
            <StatusBadge status={project.status} />
          </div>
          <p className="page-subtitle">
            {formatDuration(project.target_duration_seconds)} · {project.language} narration ·
            English visuals · {project.export_width}×{project.export_height}@{project.export_fps}
          </p>
        </div>
        <div className="row-actions">
          <button className="btn" onClick={() => setEditOpen(true)}>
            <Pencil size={14} />
            Project Settings
          </button>
          <button className="btn btn-danger" onClick={() => setDeleteOpen(true)}>
            <Trash2 size={14} />
          </button>
        </div>
      </header>

      <nav className="stage-bar" aria-label="Workspace stages">
        {STAGES.map((stage, idx) => (
          <button
            key={stage.id}
            type="button"
            className={`stage-tab${project.current_stage === stage.id ? " active" : ""}`}
            onClick={() => selectStage(stage.id)}
          >
            <span className="stage-step">{idx + 1}</span>
            {stage.label}
          </button>
        ))}
      </nav>

      <div className="page-content">
        {error && (
          <div className="banner banner-err" style={{ marginBottom: 16 }}>
            {error}
          </div>
        )}

        <div
          style={{
            display: "grid",
            gridTemplateColumns:
              project.current_stage === "script"
                ? "minmax(0, 1fr) 320px"
                : "minmax(0, 1fr)",
            gap: 18,
            minWidth: 0,
          }}
        >
          {project.current_stage === "script" ? (
            <ScriptEditor project={project} onProjectUpdated={setProject} />
          ) : project.current_stage === "storyboard" ? (
            <StoryboardEditor project={project} onProjectUpdated={setProject} />
          ) : project.current_stage === "preview" ? (
            <PreviewStage project={project} />
          ) : (
            <ExportStage project={project} onProjectUpdated={setProject} />
          )}

          {project.current_stage === "script" && (
          <aside className="panel">
            <div className="panel-header">
              <h2 className="panel-title">Project Brief</h2>
            </div>
            <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div>
                <div className="field-label">Audience</div>
                <div style={{ color: "var(--text-primary)" }}>{project.audience || "—"}</div>
              </div>
              <div>
                <div className="field-label">Technical Depth</div>
                <div style={{ textTransform: "capitalize" }}>{project.technical_depth}</div>
              </div>
              <div>
                <div className="field-label">Visual Theme</div>
                <div className="mono" style={{ fontSize: 12 }}>{project.theme_id}</div>
              </div>
              <div>
                <div className="field-label">TTS Provider</div>
                <div className="mono" style={{ fontSize: 12 }}>{project.tts_provider_id}</div>
              </div>
              <div>
                <div className="field-label">Speaker</div>
                <div style={{ color: "var(--text-secondary)" }}>
                  {project.speaker_id || "Not selected"}
                </div>
              </div>
              <div>
                <div className="field-label">Description</div>
                <div style={{ color: "var(--text-secondary)", fontSize: 12.5 }}>
                  {project.description || "No description provided."}
                </div>
              </div>
              {project.additional_instructions && (
                <div>
                  <div className="field-label">Instructions</div>
                  <div style={{ color: "var(--text-secondary)", fontSize: 12.5 }}>
                    {project.additional_instructions}
                  </div>
                </div>
              )}
            </div>
          </aside>
          )}
        </div>
      </div>

      <ProjectFormModal
        open={editOpen}
        initial={project}
        onClose={() => setEditOpen(false)}
        onSaved={(updated) => setProject(updated)}
      />

      <ConfirmModal
        open={deleteOpen}
        title="Delete Project"
        description={`Delete "${project.title}" and remove its local workspace directory?`}
        confirmLabel="Delete Project"
        busy={deleteBusy}
        onCancel={() => setDeleteOpen(false)}
        onConfirm={handleDelete}
      />
    </>
  );
}
