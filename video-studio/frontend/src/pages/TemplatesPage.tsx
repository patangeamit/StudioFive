import { useEffect, useMemo, useRef, useState } from "react";
import { Film, Play, RotateCcw, Search } from "lucide-react";
import { ErrorBoundary } from "../components/ErrorBoundary";
import { useStudioMode } from "../context/StudioModeContext";
import { useToast } from "../context/ToastContext";
import { CAMERA_MOTION_OPTIONS } from "../features/engine3d/mountScene";
import type { CameraMotionPreset } from "../features/engine3d/types";
import { VoxelCanvas } from "../features/engine3d/VoxelCanvas";
import { TemplateParamsEditor } from "../features/storyboard/TemplateParamsEditor";
import { api, ApiError } from "../services/api";
import type { TemplateSpec, ThemeDefinition } from "../types/api";

export function TemplatesPage() {
  const { mode, is3D } = useStudioMode();
  const { pushToast } = useToast();
  const [templates, setTemplates] = useState<TemplateSpec[]>([]);
  const [themes, setThemes] = useState<ThemeDefinition[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [selectedTemplateId, setSelectedTemplateId] = useState("");
  const [selectedThemeId, setSelectedThemeId] = useState("three_blue_one_brown_dark");
  const [configDraft, setConfigDraft] = useState<Record<string, unknown>>({});
  const [durationSeconds, setDurationSeconds] = useState(6);
  const [aspect, setAspect] = useState<"9:16" | "16:9">("9:16");
  const [showRawJson, setShowRawJson] = useState(false);
  const [rawJsonDraft, setRawJsonDraft] = useState("");
  const [rawJsonError, setRawJsonError] = useState<string | null>(null);

  const [loading, setLoading] = useState(true);
  const [rendering, setRendering] = useState(false);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [elapsedSeconds, setElapsedSeconds] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [renderError, setRenderError] = useState<string | null>(null);

  const prevUrlRef = useRef<string | null>(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    setRenderError(null);
    setPreviewUrl(null);
    setElapsedSeconds(null);
    setShowRawJson(false);
    setSearchQuery("");
    setCategoryFilter("");
    setAspect(mode === "3d" ? "9:16" : "16:9");

    Promise.all([api.listTemplates(mode), api.listThemes(mode)])
      .then(([tRes, thRes]) => {
        setTemplates(tRes.templates);
        setThemes(thRes.themes);
        if (tRes.templates.length > 0) {
          const first = tRes.templates[0];
          setSelectedTemplateId(first.id);
          const cloned = structuredClone(first.defaults);
          setConfigDraft(cloned);
          setRawJsonDraft(JSON.stringify(cloned, null, 2));
        }
        if (thRes.themes.length > 0) {
          setSelectedThemeId(thRes.themes[0].id);
        }
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));

    return () => {
      if (prevUrlRef.current) URL.revokeObjectURL(prevUrlRef.current);
    };
  }, [mode]);

  const selectedTemplate = templates.find((t) => t.id === selectedTemplateId) ?? null;
  const selectedTheme = themes.find((t) => t.id === selectedThemeId) ?? null;

  const categories = useMemo(
    () => Array.from(new Set(templates.map((t) => t.category))).sort(),
    [templates]
  );

  const filteredTemplates = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return templates.filter((t) => {
      if (categoryFilter && t.category !== categoryFilter) return false;
      if (!q) return true;
      return (
        t.display_name.toLowerCase().includes(q) ||
        t.id.toLowerCase().includes(q) ||
        t.description.toLowerCase().includes(q) ||
        t.category.toLowerCase().includes(q)
      );
    });
  }, [templates, searchQuery, categoryFilter]);

  function selectTemplate(tpl: TemplateSpec) {
    setSelectedTemplateId(tpl.id);
    const cloned = structuredClone(tpl.defaults);
    setConfigDraft(cloned);
    setRawJsonDraft(JSON.stringify(cloned, null, 2));
    setRawJsonError(null);
    setRenderError(null);
  }

  function resetDefaults() {
    if (!selectedTemplate) return;
    const cloned = structuredClone(selectedTemplate.defaults);
    setConfigDraft(cloned);
    setRawJsonDraft(JSON.stringify(cloned, null, 2));
    setRawJsonError(null);
    setRenderError(null);
  }

  function updateConfig(next: Record<string, unknown>) {
    setConfigDraft(next);
    setRawJsonDraft(JSON.stringify(next, null, 2));
    setRawJsonError(null);
  }

  async function handleRender() {
    if (!selectedTemplate) return;
    if (showRawJson && rawJsonError) {
      setRenderError("Fix the JSON syntax error before rendering.");
      return;
    }
    setRendering(true);
    setRenderError(null);
    try {
      const res = await api.previewTemplate(selectedTemplate.id, {
        theme_id: selectedThemeId,
        visual_config: configDraft,
        duration_seconds: durationSeconds,
        aspect,
      });
      if (prevUrlRef.current) URL.revokeObjectURL(prevUrlRef.current);
      prevUrlRef.current = res.blobUrl;
      setPreviewUrl(res.blobUrl);
      setElapsedSeconds(res.elapsedSeconds);
      pushToast(`Rendered ${selectedTemplate.display_name} in ${res.elapsedSeconds.toFixed(1)}s`, "ok");
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : "Failed to render template preview.";
      setRenderError(msg);
      pushToast(msg, "err", 5000);
    } finally {
      setRendering(false);
    }
  }

  return (
    <>
      <header className="page-header">
        <div>
          <h1 className="page-title">
            {is3D ? "3D Voxel Templates & Palettes" : "Templates & Themes"}
          </h1>
          <p className="page-subtitle">
            {is3D
              ? "Interactive Three.js voxel tech explainer scenes — orbit live, switch 9:16 / 16:9, and export MP4."
              : "Browse registered Manim templates (English on-screen text), tweak parameters, and render live previews."}
          </p>
        </div>
        {is3D && (
          <div className="mode-switch" role="group" aria-label="Aspect ratio">
            <button
              type="button"
              className={`mode-switch-btn${aspect === "9:16" ? " active" : ""}`}
              onClick={() => setAspect("9:16")}
            >
              9:16 Vertical
            </button>
            <button
              type="button"
              className={`mode-switch-btn${aspect === "16:9" ? " active" : ""}`}
              onClick={() => setAspect("16:9")}
            >
              16:9 Wide
            </button>
          </div>
        )}
      </header>

      <div className="page-content">
        {error && (
          <div className="banner banner-err" style={{ marginBottom: 16 }}>
            {error}
          </div>
        )}

        {loading ? (
          <div style={{ color: "var(--text-muted)" }}>Loading template registry...</div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>
            {/* Interactive Template Gallery + Live Preview Studio */}
            <div className="split-layout">
              {/* Template list */}
              <div className="panel">
                <div className="panel-header" style={{ flexDirection: "column", alignItems: "stretch", gap: 8 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <h2 className="panel-title">
                      Templates ({filteredTemplates.length}/{templates.length})
                    </h2>
                  </div>
                  <div style={{ position: "relative" }}>
                    <Search
                      size={13}
                      style={{
                        position: "absolute",
                        left: 9,
                        top: "50%",
                        transform: "translateY(-50%)",
                        color: "var(--text-muted)",
                      }}
                    />
                    <input
                      className="input"
                      style={{ paddingLeft: 28, height: 32, fontSize: 12 }}
                      placeholder="Filter templates..."
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                    />
                  </div>
                  {categories.length > 1 && (
                    <select
                      className="select"
                      style={{ height: 30, fontSize: 12 }}
                      value={categoryFilter}
                      onChange={(e) => setCategoryFilter(e.target.value)}
                    >
                      <option value="">All categories</option>
                      {categories.map((cat) => (
                        <option key={cat} value={cat}>
                          {cat}
                        </option>
                      ))}
                    </select>
                  )}
                </div>
                <div style={{ display: "flex", flexDirection: "column", maxHeight: 620, overflowY: "auto" }}>
                  {filteredTemplates.length === 0 ? (
                    <div style={{ padding: 18, fontSize: 12.5, color: "var(--text-muted)", textAlign: "center" }}>
                      No templates match your filter.
                    </div>
                  ) : filteredTemplates.map((tpl) => {
                    const active = tpl.id === selectedTemplateId;
                    return (
                      <button
                        key={tpl.id}
                        type="button"
                        onClick={() => selectTemplate(tpl)}
                        style={{
                          width: "100%",
                          textAlign: "left",
                          padding: "12px 14px",
                          border: "none",
                          borderBottom: "1px solid var(--border-subtle)",
                          background: active ? "var(--accent-soft)" : "transparent",
                          borderLeft: active ? "2px solid var(--accent)" : "2px solid transparent",
                          cursor: "pointer",
                          display: "flex",
                          flexDirection: "column",
                          gap: 4,
                        }}
                      >
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                          <span style={{ fontWeight: 600, fontSize: 13 }}>{tpl.display_name}</span>
                          <span className={`badge ${tpl.implemented ? "badge-ok" : "badge-neutral"}`} style={{ fontSize: 10.5 }}>
                            {tpl.implemented ? "Ready" : `Phase ${tpl.planned_phase}`}
                          </span>
                        </div>
                        <div className="mono" style={{ fontSize: 11, color: "var(--text-muted)" }}>
                          {tpl.id} · {tpl.category}
                        </div>
                        <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                          {tpl.description}
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Preview Studio */}
              <div style={{ display: "flex", flexDirection: "column", gap: 16, minWidth: 0 }}>
                {/* Video Preview Card */}
                <div className="panel">
                  <div className="panel-header">
                    <div>
                      <h2 className="panel-title">
                        {selectedTemplate?.display_name ?? "Template Preview"}
                      </h2>
                      <div className="mono" style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 2 }}>
                        {is3D
                          ? `${aspect === "9:16" ? "540×960" : "960×540"} @ 24fps WebGL`
                          : "854×480 @ 15fps"}{" "}
                        · {selectedTheme?.display_name ?? selectedThemeId}
                        {elapsedSeconds !== null ? ` · rendered in ${elapsedSeconds.toFixed(2)}s` : ""}
                      </div>
                    </div>
                    <div className="row-actions">
                      <button
                        type="button"
                        className="btn btn-sm btn-ghost"
                        onClick={resetDefaults}
                        disabled={!selectedTemplate}
                        title="Reset to template defaults"
                      >
                        <RotateCcw size={13} /> Reset
                      </button>
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={handleRender}
                        disabled={rendering || !selectedTemplate}
                      >
                        <Play size={13} />
                        {rendering ? "Rendering..." : "Render Live Preview"}
                      </button>
                    </div>
                  </div>

                  <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                    {renderError && (
                      <div
                        className="banner banner-err mono"
                        style={{ whiteSpace: "pre-wrap", display: "block", fontSize: 11.5 }}
                      >
                        {renderError}
                      </div>
                    )}

                    {previewUrl ? (
                      <div style={{ display: "flex", flexDirection: "column", gap: 8, alignItems: "center" }}>
                        <video
                          key={previewUrl}
                          src={previewUrl}
                          controls
                          autoPlay
                          loop
                          style={{
                            width: is3D && aspect === "9:16" ? "min(100%, 340px)" : "100%",
                            aspectRatio: aspect === "9:16" ? "9 / 16" : "16 / 9",
                            borderRadius: "var(--radius-md)",
                            background: "#000",
                            border: "1px solid var(--border-subtle)",
                          }}
                        />
                        {is3D && (
                          <button
                            type="button"
                            className="btn btn-ghost btn-sm"
                            onClick={() => setPreviewUrl(null)}
                          >
                            Back to Interactive 3D Viewport
                          </button>
                        )}
                      </div>
                    ) : is3D && selectedTemplate ? (
                      <ErrorBoundary compact fallbackTitle="WebGL 3D preview encountered an error">
                        <VoxelCanvas
                          templateId={selectedTemplate.id}
                          visualConfig={configDraft}
                          themeId={selectedThemeId}
                          durationSeconds={durationSeconds}
                          aspect={aspect}
                          cameraMotion={
                            (configDraft.camera_motion as CameraMotionPreset | undefined) ?? "orbit"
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
                        <span style={{ fontSize: 13 }}>
                          {rendering
                            ? "Rendering Manim preview clip..."
                            : "Click Render Live Preview to test this template and theme"}
                        </span>
                      </div>
                    )}
                  </div>
                </div>

                {/* Parameters Editor */}
                {selectedTemplate && (
                  <div className="panel">
                    <div className="panel-header">
                      <h3 className="panel-title">Template Parameters</h3>
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        onClick={() => setShowRawJson((v) => !v)}
                      >
                        {showRawJson ? "Structured Controls" : "Advanced JSON"}
                      </button>
                    </div>
                    <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
                      <div className="form-grid">
                        <div className="field">
                          <label className="field-label">Visual Theme</label>
                          <select
                            className="select"
                            value={selectedThemeId}
                            onChange={(e) => setSelectedThemeId(e.target.value)}
                          >
                            {themes.map((t) => (
                              <option key={t.id} value={t.id}>
                                {t.display_name}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div className="field">
                          <label className="field-label">Preview Duration (s)</label>
                          <input
                            type="number"
                            min={3}
                            max={30}
                            className="input mono"
                            value={durationSeconds}
                            onChange={(e) =>
                              setDurationSeconds(Math.max(3, Math.min(30, Number(e.target.value) || 6)))
                            }
                          />
                        </div>
                        {is3D && (
                          <div className="field full">
                            <label className="field-label">Camera Movement</label>
                            <select
                              className="select"
                              value={String(configDraft.camera_motion || "orbit")}
                              onChange={(e) =>
                                updateConfig({ ...configDraft, camera_motion: e.target.value })
                              }
                            >
                              {CAMERA_MOTION_OPTIONS.map((opt) => (
                                <option key={opt.id} value={opt.id}>
                                  {opt.label} — {opt.description}
                                </option>
                              ))}
                            </select>
                          </div>
                        )}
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
                                  setConfigDraft(parsed);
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
                          templateId={selectedTemplate.id}
                          config={configDraft}
                          onChange={updateConfig}
                        />
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* Visual Themes Swatch Gallery */}
            <section>
              <h2 style={{ fontSize: 14, fontWeight: 600, marginBottom: 12 }}>
                Visual Themes ({themes.length})
              </h2>
              <div className="card-grid">
                {themes.map((theme) => {
                  const active = theme.id === selectedThemeId;
                  return (
                    <div
                      key={theme.id}
                      className="panel"
                      onClick={() => setSelectedThemeId(theme.id)}
                      style={{
                        cursor: "pointer",
                        borderColor: active ? "var(--accent)" : undefined,
                      }}
                    >
                      <div className="panel-header">
                        <div>
                          <div className="panel-title">{theme.display_name}</div>
                          <div className="mono" style={{ fontSize: 11, color: "var(--text-muted)" }}>
                            {theme.id}
                          </div>
                        </div>
                        {active && <span className="badge badge-accent">Active</span>}
                      </div>
                      <div className="panel-body">
                        <p style={{ color: "var(--text-secondary)", fontSize: 12.5, marginBottom: 14 }}>
                          {theme.description}
                        </p>
                        <div className="swatch-row" style={{ marginBottom: 12 }}>
                          {[
                            { label: "bg", color: theme.background_color },
                            { label: "surface", color: theme.surface_color },
                            { label: "primary", color: theme.primary_color },
                            { label: "secondary", color: theme.secondary_color },
                            { label: "highlight", color: theme.highlight_color },
                          ].map((sw) => (
                            <div
                              key={sw.label}
                              className="swatch"
                              style={{ background: sw.color }}
                              title={`${sw.label}: ${sw.color}`}
                            />
                          ))}
                        </div>
                        <div style={{ fontSize: 11.5, color: "var(--text-muted)" }}>
                          Fonts: <span className="mono">{theme.font_family}</span> /{" "}
                          <span className="mono">{theme.mono_font_family}</span>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>
          </div>
        )}
      </div>
    </>
  );
}
