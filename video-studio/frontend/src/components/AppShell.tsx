import { useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  AudioWaveform,
  Clapperboard,
  FolderKanban,
  LayoutDashboard,
  Layers,
  Settings,
} from "lucide-react";
import { api } from "../services/api";
import type { HealthResponse } from "../types/api";

export function AppShell() {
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
            <span className="brand-sub">Local Production · Phase 1</span>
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
                {health?.media_tools?.manim?.available ? "ready" : "phase 4"}
              </span>
            </div>
          </div>
        </div>
      </aside>

      <main className="main-area">
        <Outlet />
      </main>
    </div>
  );
}
