import { useEffect, useState, type FormEvent } from "react";
import { X } from "lucide-react";
import { api, ApiError } from "../services/api";
import type {
  Project,
  ProjectInput,
  ProjectLanguage,
  TechnicalDepth,
  ThemeDefinition,
} from "../types/api";

interface ProjectFormModalProps {
  open: boolean;
  onClose: () => void;
  onSaved: (project: Project) => void;
  initial?: Project | null;
}

export function ProjectFormModal({
  open,
  onClose,
  onSaved,
  initial,
}: ProjectFormModalProps) {
  const [themes, setThemes] = useState<ThemeDefinition[]>([]);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [language, setLanguage] = useState<ProjectLanguage>("hinglish");
  const [durationMinutes, setDurationMinutes] = useState(5);
  const [audience, setAudience] = useState("Developers & learners");
  const [technicalDepth, setTechnicalDepth] =
    useState<TechnicalDepth>("intermediate");
  const [themeId, setThemeId] = useState("three_blue_one_brown_dark");
  const [ttsProviderId, setTtsProviderId] = useState("indic_speak");
  const [speakerId, setSpeakerId] = useState("");
  const [additionalInstructions, setAdditionalInstructions] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    api
      .listThemes()
      .then((res) => setThemes(res.themes))
      .catch(() => setThemes([]));

    if (initial) {
      setTitle(initial.title);
      setDescription(initial.description);
      setLanguage(initial.language);
      setDurationMinutes(Math.max(1, Math.round(initial.target_duration_seconds / 60)));
      setAudience(initial.audience);
      setTechnicalDepth(initial.technical_depth);
      setThemeId(initial.theme_id);
      setTtsProviderId(initial.tts_provider_id);
      setSpeakerId(initial.speaker_id);
      setAdditionalInstructions(initial.additional_instructions);
    } else {
      setTitle("");
      setDescription("");
      setLanguage("hinglish");
      setDurationMinutes(5);
      setAudience("Developers & learners");
      setTechnicalDepth("intermediate");
      setThemeId("three_blue_one_brown_dark");
      setTtsProviderId("indic_speak");
      setSpeakerId("");
      setAdditionalInstructions("");
    }
    setError(null);
  }, [open, initial]);

  if (!open) return null;

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!title.trim()) {
      setError("Please enter a video title.");
      return;
    }
    setSubmitting(true);
    setError(null);

    const payload: ProjectInput = {
      title: title.trim(),
      description: description.trim(),
      language,
      target_duration_seconds: Math.min(7200, Math.max(30, durationMinutes * 60)),
      audience: audience.trim(),
      technical_depth: technicalDepth,
      theme_id: themeId,
      tts_provider_id: ttsProviderId,
      speaker_id: speakerId.trim(),
      additional_instructions: additionalInstructions.trim(),
    };

    try {
      const saved = initial
        ? await api.updateProject(initial.id, payload)
        : await api.createProject(payload);
      onSaved(saved);
      onClose();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save project.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true">
      <div className="modal">
        <div className="modal-header">
          <h2 className="modal-title">
            {initial ? "Edit Project Settings" : "Create New Video Project"}
          </h2>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={onClose}
            aria-label="Close"
          >
            <X size={16} />
          </button>
        </div>

        <form onSubmit={handleSubmit} style={{ display: "contents" }}>
          <div className="modal-body">
            {error && (
              <div className="banner banner-err" style={{ marginBottom: 14 }}>
                {error}
              </div>
            )}

            <div className="form-grid">
              <div className="field full">
                <label className="field-label" htmlFor="proj-title">
                  Video Title *
                </label>
                <input
                  id="proj-title"
                  className="input"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. How Database Indexing Works Under the Hood"
                  autoFocus
                  required
                />
              </div>

              <div className="field full">
                <label className="field-label" htmlFor="proj-desc">
                  Description / Topic Context
                </label>
                <textarea
                  id="proj-desc"
                  className="textarea"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Key concepts, scope, and examples to cover..."
                />
              </div>

              <div className="field">
                <label className="field-label" htmlFor="proj-duration">
                  Target Duration (minutes)
                </label>
                <input
                  id="proj-duration"
                  type="number"
                  min={1}
                  max={120}
                  className="input"
                  value={durationMinutes}
                  onChange={(e) => setDurationMinutes(Number(e.target.value) || 1)}
                />
              </div>

              <div className="field">
                <label className="field-label" htmlFor="proj-lang">
                  Narration Language
                </label>
                <select
                  id="proj-lang"
                  className="select"
                  value={language}
                  onChange={(e) => setLanguage(e.target.value as ProjectLanguage)}
                >
                  <option value="hinglish">Hinglish (English tech terms)</option>
                  <option value="hindi">Hindi</option>
                </select>
                <span className="field-hint">On-screen Manim visuals stay English-only.</span>
              </div>

              <div className="field">
                <label className="field-label" htmlFor="proj-audience">
                  Target Audience
                </label>
                <input
                  id="proj-audience"
                  className="input"
                  value={audience}
                  onChange={(e) => setAudience(e.target.value)}
                />
              </div>

              <div className="field">
                <label className="field-label" htmlFor="proj-depth">
                  Technical Depth
                </label>
                <select
                  id="proj-depth"
                  className="select"
                  value={technicalDepth}
                  onChange={(e) => setTechnicalDepth(e.target.value as TechnicalDepth)}
                >
                  <option value="beginner">Beginner</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="advanced">Advanced</option>
                </select>
              </div>

              <div className="field">
                <label className="field-label" htmlFor="proj-theme">
                  Visual Theme
                </label>
                <select
                  id="proj-theme"
                  className="select"
                  value={themeId}
                  onChange={(e) => setThemeId(e.target.value)}
                >
                  {themes.length > 0 ? (
                    themes.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.display_name}
                      </option>
                    ))
                  ) : (
                    <>
                      <option value="three_blue_one_brown_dark">
                        3Blue1Brown-Inspired Dark
                      </option>
                      <option value="minimal_technical">Minimal Technical</option>
                      <option value="cinematic_educational">Cinematic Educational</option>
                    </>
                  )}
                </select>
              </div>

              <div className="field">
                <label className="field-label" htmlFor="proj-tts">
                  TTS Provider Adapter
                </label>
                <select
                  id="proj-tts"
                  className="select"
                  value={ttsProviderId}
                  onChange={(e) => setTtsProviderId(e.target.value)}
                >
                  <option value="macos_say">macOS Say (Local Testing)</option>
                  <option value="kokoro_http">Kokoro (HTTP Endpoint)</option>
                  <option value="indic_speak">Indic-Speak (boundary)</option>
                  <option value="http_tts">External HTTP TTS Service</option>
                  <option value="cli_tts">Local CLI TTS Engine</option>
                </select>
              </div>

              <div className="field full">
                <label className="field-label" htmlFor="proj-speaker">
                  Narration Speaker (optional)
                </label>
                <input
                  id="proj-speaker"
                  className="input"
                  value={speakerId}
                  onChange={(e) => setSpeakerId(e.target.value)}
                  placeholder="Configured once your TTS engine exposes speakers"
                />
              </div>

              <div className="field full">
                <label className="field-label" htmlFor="proj-notes">
                  Additional Instructions
                </label>
                <textarea
                  id="proj-notes"
                  className="textarea"
                  value={additionalInstructions}
                  onChange={(e) => setAdditionalInstructions(e.target.value)}
                  placeholder="Tone, pacing, visual preferences, or concepts to avoid..."
                />
              </div>
            </div>
          </div>

          <div className="modal-footer">
            <button type="button" className="btn" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? "Saving..." : initial ? "Save Changes" : "Create Project"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
