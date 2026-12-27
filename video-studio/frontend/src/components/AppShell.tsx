import { useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  AudioWaveform,
  Box,
  Clapperboard,
  FolderKanban,
  LayoutDashboard,
  Layers,
  Settings,
  Square,
} from "lucide-react";
import { useStudioMode } from "../context/StudioModeContext";
import { useToast } from "../context/ToastContext";
import { ErrorBoundary } from "./ErrorBoundary";
import { api } from "../services/api";
import type { HealthResponse } from "../types/api";

export function AppShell() {
  const { mode, setMode, is3D } = useStudioMode();
  const { pushToast } = useToast();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState(false);

  useEffect(() => {
    let active = true;
    const check = () => {
      api
        .getHealth()
        .then((res) => {
          if (active) {
            setHealth(res);
            setHealthError(false);
          }
        })
        .catch(() => {
          if (active) {
            setHealthError(true);
          }
        });
    };
    check();
    const timer = window.setInterval(check, 20000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  const dbMode = health?.database?.journal_mode?.toUpperCase();

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-brand">
          <div className="brand-mark">
            <Clapperboard size={15} />
          </div>
          <div className="brand-text">
            <span className="brand-title">Video Studio</span>
            <span className="brand-sub">
              {is3D ? "3D Voxel · Tech Explainers" : "2D Manim · Local Studio"}
            </span>
          </div>
        </div>

        <nav className="sidebar-nav" aria-label="Primary navigation">
          <NavLink
            to="/"
            end
            className={({ isActive }) => `nav-item${isActive ? " active" : ""}`}
          >
            <LayoutDashboard size={16} />
            Dashboard
          </NavLink>
          <NavLink
            to="/projects"
            className={({ isActive }) => `nav-item${isActive ? " active" : ""}`}
          >
            <FolderKanban size={16} />
            Projects
          </NavLink>
          <NavLink
            to="/templates"
            className={({ isActive }) => `nav-item${isActive ? " active" : ""}`}
          >
            <Layers size={16} />
            Templates
          </NavLink>
          <NavLink
            to="/playground"
            className={({ isActive }) => `nav-item${isActive ? " active" : ""}`}
          >
            <AudioWaveform size={16} />
            TTS Playground
          </NavLink>
          <NavLink
            to="/settings"
            className={({ isActive }) => `nav-item${isActive ? " active" : ""}`}
          >
            <Settings size={16} />
            Settings
          </NavLink>
        </nav>

        <div className="sidebar-footer">
          <div className="health-panel">
            <div className="health-row">
              <span>
                <span
                  className={`health-dot ${healthError ? "err" : health ? "ok" : "warn"}`}
                />
                Backend API
              </span>
              <span className="mono">{healthError ? "offline" : health ? "online" : "..."}</span>
            </div>
            <div className="health-row">
              <span>
                <span
                  className={`health-dot ${
                    health?.database?.vendor === "sqlite" && dbMode === "WAL"
                      ? "ok"
                      : "warn"
                  }`}
                />
                SQLite
              </span>
              <span className="mono">{dbMode || "—"}</span>
            </div>
            <div className="health-row">
              <span>
                <span
                  className={`health-dot ${
                    health?.media_tools?.ffmpeg?.available ? "ok" : "err"
                  }`}
                />
                FFmpeg
              </span>
              <span className="mono">
                {health?.media_tools?.ffmpeg?.available ? "ready" : "missing"}
              </span>
            </div>
            <div className="health-row">
              <span>
                <span
                  className={`health-dot ${
                    health?.media_tools?.manim?.available ? "ok" : "warn"
                  }`}
                />
                Manim
              </span>
              <span className="mono">
                {health?.media_tools?.manim?.available ? "ready" : "missing"}
              </span>
            </div>
            <div className="health-row">
              <span>
                <span
                  className={`health-dot ${
                    health?.media_tools?.three_voxel?.available ? "ok" : "warn"
                  }`}
                />
                3D Voxel
              </span>
              <span className="mono">
                {health?.media_tools?.three_voxel?.available ? "ready" : "build"}
              </span>
            </div>
          </div>
        </div>
      </aside>

      <main className="main-area">
        <div className="studio-topbar" role="banner">
          <div className="topbar-left">
            <span className="topbar-mode-label">
              {is3D ? <Box size={15} /> : <Square size={14} />}
              {is3D ? "3D Voxel Explainer Studio" : "2D Manim Explainer Studio"}
            </span>
            <span className="topbar-mode-pill">{is3D ? "3D Mode" : "2D Mode"}</span>
          </div>

          <div className="mode-switch" role="group" aria-label="Render engine mode">
            <button
              type="button"
              className={`mode-switch-btn${mode === "2d" ? " active" : ""}`}
              onClick={() => {
                if (mode !== "2d") {
                  setMode("2d");
                  pushToast("Switched to 2D Manim Studio", "info", 2200);
                }
              }}
              aria-pressed={mode === "2d"}
            >
              <Square size={12} />
              2D Manim
            </button>
            <button
              type="button"
              className={`mode-switch-btn${mode === "3d" ? " active" : ""}`}
              onClick={() => {
                if (mode !== "3d") {
                  setMode("3d");
                  pushToast("Switched to 3D Voxel Studio", "info", 2200);
                }
              }}
              aria-pressed={mode === "3d"}
            >
              <Box size={13} />
              3D Voxel
            </button>
          </div>
        </div>

        <ErrorBoundary fallbackTitle="This view encountered an unexpected error">
          <Outlet />
        </ErrorBoundary>
      </main>
    </div>
  );
}
