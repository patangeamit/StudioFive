import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Film, Plus } from "lucide-react";
import { ProjectFormModal } from "../components/ProjectFormModal";
import { StatusBadge } from "../components/StatusBadge";
import { useStudioMode } from "../context/StudioModeContext";
import { api, formatDuration, formatRelativeDate } from "../services/api";
import type { HealthResponse, Project } from "../types/api";

export function DashboardPage() {
  const navigate = useNavigate();
  const { mode, is3D } = useStudioMode();
  const [projects, setProjects] = useState<Project[]>([]);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [createOpen, setCreateOpen] = useState(false);

  useEffect(() => {
    setLoading(true);
    Promise.all([api.listProjects({ engine: mode }), api.getHealth()])
      .then(([projList, healthRes]) => {
        setProjects(projList);
        setHealth(healthRes);
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  }, [mode]);

  const recent = projects.slice(0, 6);
  const completedCount = projects.filter((p) => p.status === "completed").length;
  const activeJobs = projects.reduce((acc, p) => acc + p.active_job_count, 0);
  const totalScenes = projects.reduce((acc, p) => acc + p.scene_count, 0);

  return (
    <>
      <header className="page-header">
        <div>
          <h1 className="page-title">{is3D ? "3D Voxel Dashboard" : "Dashboard"}</h1>
          <p className="page-subtitle">
            {is3D
              ? "Dark-canvas isometric voxel tech explainers (9:16 vertical or 16:9 widescreen)."
              : "Local educational video production workspace and recent projects."}
          </p>
        </div>
        <button className="btn btn-primary" onClick={() => setCreateOpen(true)}>
          <Plus size={15} />
          {is3D ? "New 3D Project" : "New Project"}
        </button>
      </header>

      <div className="page-content">
        {error && (
          <div className="banner banner-err" style={{ marginBottom: 18 }}>
            Could not load dashboard data: {error}
          </div>
        )}

        <div className="stats-grid">
          <div className="stat-card">
            <div className="stat-label">Projects</div>
            <div className="stat-value">{loading ? "—" : projects.length}</div>
            <div className="stat-meta">{completedCount} completed</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Total Scenes</div>
            <div className="stat-value">{loading ? "—" : totalScenes}</div>
            <div className="stat-meta">Across all projects</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Active Jobs</div>
            <div className="stat-value">{loading ? "—" : activeJobs}</div>
            <div className="stat-meta">Pending or running</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">{is3D ? "3D Engine" : "Media Engine"}</div>
            <div className="stat-value" style={{ fontSize: 16, marginTop: 8 }}>
              {is3D
                ? health?.media_tools.three_voxel?.available
                  ? "Voxel 3D Ready"
                  : "Bundle Pending"
                : health?.media_tools.ffmpeg.available
                  ? "FFmpeg Ready"
                  : "Check Tools"}
            </div>
            <div className="stat-meta">
              {is3D
                ? "Three.js + headless Edge"
                : health?.media_tools.manim.available
                  ? "Manim installed"
                  : "Manim missing"}
            </div>
          </div>
        </div>

        <section className="panel">
          <div className="panel-header">
            <h2 className="panel-title">Recent Projects</h2>
            <Link to="/projects" className="btn btn-ghost btn-sm">
              View all <ArrowRight size={14} />
            </Link>
          </div>

          {loading ? (
            <div className="panel-body" style={{ color: "var(--text-muted)" }}>
              Loading projects...
            </div>
          ) : recent.length === 0 ? (
            <div className="empty-state">
              <div className="empty-icon">
                <Film size={18} />
              </div>
              <div className="empty-title">No video projects yet</div>
              <div className="empty-desc">
                Create your first project to configure target duration, Hinglish/Hindi narration,
                visual theme, and TTS adapter settings.
              </div>
              <button
                className="btn btn-primary"
                style={{ marginTop: 6 }}
                onClick={() => setCreateOpen(true)}
              >
                <Plus size={15} />
                Create Project
              </button>
            </div>
          ) : (
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th>Title</th>
                    <th>Status</th>
                    <th>Stage</th>
                    <th>Language</th>
                    <th>Duration</th>
                    <th>Last Modified</th>
                  </tr>
                </thead>
                <tbody>
                  {recent.map((project) => (
                    <tr key={project.id}>
                      <td>
                        <Link
                          to={`/projects/${project.id}`}
                          style={{ fontWeight: 500, color: "var(--text-primary)" }}
                        >
                          {project.title}
                        </Link>
                        {project.description && (
                          <div
                            style={{
                              fontSize: 12,
                              color: "var(--text-muted)",
                              maxWidth: 420,
                              whiteSpace: "nowrap",
                              overflow: "hidden",
                              textOverflow: "ellipsis",
                            }}
                          >
                            {project.description}
                          </div>
                        )}
                      </td>
                      <td>
                        <StatusBadge status={project.status} />
                      </td>
                      <td style={{ textTransform: "capitalize", color: "var(--text-secondary)" }}>
                        {project.current_stage}
                      </td>
                      <td style={{ textTransform: "capitalize", color: "var(--text-secondary)" }}>
                        {project.language}
                      </td>
                      <td className="mono" style={{ fontSize: 12.5 }}>
                        {formatDuration(project.target_duration_seconds)}
                      </td>
                      <td style={{ color: "var(--text-muted)", fontSize: 12.5 }}>
                        {formatRelativeDate(project.updated_at)}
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
    </>
  );
}
