import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { FolderKanban, Pencil, Plus, Search, Trash2 } from "lucide-react";
import { ConfirmModal } from "../components/ConfirmModal";
import { ProjectFormModal } from "../components/ProjectFormModal";
import { StatusBadge } from "../components/StatusBadge";
import { useStudioMode } from "../context/StudioModeContext";
import { api, formatDuration, formatRelativeDate } from "../services/api";
import type { Project } from "../types/api";

export function ProjectsPage() {
  const navigate = useNavigate();
  const { mode, is3D } = useStudioMode();
  const [projects, setProjects] = useState<Project[]>([]);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [showAllEngines, setShowAllEngines] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [createOpen, setCreateOpen] = useState(false);
  const [editing, setEditing] = useState<Project | null>(null);
  const [deleting, setDeleting] = useState<Project | null>(null);
  const [deleteBusy, setDeleteBusy] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    api
      .listProjects({
        q: query.trim() || undefined,
        status: statusFilter || undefined,
        engine: showAllEngines ? undefined : mode,
      })
      .then((list) => {
        setProjects(list);
        setError(null);
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  }, [query, statusFilter, mode, showAllEngines]);

  useEffect(() => {
    const timer = window.setTimeout(load, 150);
    return () => window.clearTimeout(timer);
  }, [load]);

  async function confirmDelete() {
    if (!deleting) return;
    setDeleteBusy(true);
    try {
      await api.deleteProject(deleting.id);
      setDeleting(null);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete project.");
    } finally {
      setDeleteBusy(false);
    }
  }

  return (
    <>
      <header className="page-header">
        <div>
          <h1 className="page-title">Projects</h1>
          <p className="page-subtitle">
            Manage educational video projects, presets, and production stages.
          </p>
        </div>
        <button className="btn btn-primary" onClick={() => setCreateOpen(true)}>
          <Plus size={15} />
          New Project
        </button>
      </header>

      <div className="page-content">
        <div
          style={{
            display: "flex",
            gap: 10,
            marginBottom: 16,
            flexWrap: "wrap",
          }}
        >
          <div style={{ position: "relative", flex: 1, minWidth: 240, maxWidth: 420 }}>
            <Search
              size={14}
              style={{
                position: "absolute",
                left: 10,
                top: "50%",
                transform: "translateY(-50%)",
                color: "var(--text-muted)",
              }}
            />
            <input
              className="input"
              style={{ paddingLeft: 32 }}
              placeholder="Search projects by title or description..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>

          <select
            className="select"
            style={{ width: 190 }}
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All statuses</option>
            <option value="draft">Draft</option>
            <option value="script_ready">Script Ready</option>
            <option value="storyboard_ready">Storyboard Ready</option>
            <option value="rendering">Rendering</option>
            <option value="completed">Completed</option>
            <option value="failed">Failed</option>
          </select>

          <button
            type="button"
            className={`btn btn-sm${showAllEngines ? " btn-primary" : ""}`}
            onClick={() => setShowAllEngines((v) => !v)}
          >
            {showAllEngines ? "Showing 2D + 3D" : `Showing ${is3D ? "3D" : "2D"} only`}
          </button>
        </div>

        {error && (
          <div className="banner banner-err" style={{ marginBottom: 14 }}>
            {error}
          </div>
        )}

        <section className="panel">
          {loading ? (
            <div className="panel-body" style={{ color: "var(--text-muted)" }}>
              Loading projects...
            </div>
          ) : projects.length === 0 ? (
            <div className="empty-state">
              <div className="empty-icon">
                <FolderKanban size={18} />
              </div>
              <div className="empty-title">No matching projects</div>
              <div className="empty-desc">
                {query || statusFilter
                  ? "Adjust your search or status filter to see more projects."
                  : "Create a project to begin building scripts, storyboards, and Manim animations."}
              </div>
            </div>
          ) : (
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th>Project</th>
                    <th>Status</th>
                    <th>Duration</th>
                    <th>Language</th>
                    <th>Export</th>
                    <th>Updated</th>
                    <th style={{ textAlign: "right" }}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {projects.map((p) => (
                    <tr key={p.id}>
                      <td>
                        <Link
                          to={`/projects/${p.id}`}
                          style={{ fontWeight: 500, color: "var(--text-primary)" }}
                        >
                          {p.title}
                        </Link>
                        <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                          {p.audience} · {p.technical_depth}
                        </div>
                      </td>
                      <td>
                        <StatusBadge status={p.status} />
                      </td>
                      <td className="mono" style={{ fontSize: 12.5 }}>
                        {formatDuration(p.target_duration_seconds)}
                      </td>
                      <td style={{ textTransform: "capitalize", color: "var(--text-secondary)" }}>
                        {p.language}
                      </td>
                      <td className="mono" style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                        {p.export_width}×{p.export_height}@{p.export_fps}
                      </td>
                      <td style={{ fontSize: 12.5, color: "var(--text-muted)" }}>
                        {formatRelativeDate(p.updated_at)}
                      </td>
                      <td>
                        <div className="row-actions" style={{ justifyContent: "flex-end" }}>
                          <button
                            className="btn btn-ghost btn-sm"
                            onClick={() => setEditing(p)}
                            title="Edit project"
                          >
                            <Pencil size={14} />
                          </button>
                          <button
                            className="btn btn-ghost btn-sm"
                            onClick={() => setDeleting(p)}
                            title="Delete project"
                            style={{ color: "var(--status-err)" }}
                          >
                            <Trash2 size={14} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>

      <ProjectFormModal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        onSaved={(project) => navigate(`/projects/${project.id}`)}
      />

      <ProjectFormModal
        open={Boolean(editing)}
        initial={editing}
        onClose={() => setEditing(null)}
        onSaved={() => load()}
      />

      <ConfirmModal
        open={Boolean(deleting)}
        title="Delete Project"
        description={`Delete "${deleting?.title}" and its local storage directory? This cannot be undone.`}
        confirmLabel="Delete Project"
        busy={deleteBusy}
        onCancel={() => setDeleting(null)}
        onConfirm={confirmDelete}
      />
    </>
  );
}
