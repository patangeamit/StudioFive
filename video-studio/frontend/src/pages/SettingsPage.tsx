import { useEffect, useState } from "react";
import { PlugZap, Save } from "lucide-react";
import { api, ApiError } from "../services/api";
import type {
  LLMProviderStatus,
  ProviderConfiguration,
  TTSProviderStatus,
} from "../types/api";

export function SettingsPage() {
  const [configs, setConfigs] = useState<ProviderConfiguration[]>([]);
  const [llmStatus, setLlmStatus] = useState<LLMProviderStatus[]>([]);
  const [ttsStatus, setTtsStatus] = useState<TTSProviderStatus[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testingId, setTestingId] = useState<string | null>(null);
  const [testResults, setTestResults] = useState<
    Record<string, { ok: boolean; message: string }>
  >({});
  const [notice, setNotice] = useState<{ kind: "ok" | "err"; text: string } | null>(null);

  useEffect(() => {
    api
      .getSettings()
      .then((res) => {
        setConfigs(res.providers);
        setLlmStatus(res.runtime_status.llm);
        setTtsStatus(res.runtime_status.tts);
      })
      .catch((err: Error) => setNotice({ kind: "err", text: err.message }))
      .finally(() => setLoading(false));
  }, []);

  function updateField(
    category: "llm" | "tts",
    providerId: string,
    patch: Partial<ProviderConfiguration>
  ) {
    setConfigs((prev) =>
      prev.map((cfg) => {
        if (cfg.category === category && cfg.provider_id === providerId) {
          return { ...cfg, ...patch };
        }
        if (patch.is_active && cfg.category === category) {
          return { ...cfg, is_active: false };
        }
        return cfg;
      })
    );
  }

  function updateNestedSetting(
    category: "llm" | "tts",
    providerId: string,
    key: string,
    value: unknown
  ) {
    setConfigs((prev) =>
      prev.map((cfg) =>
        cfg.category === category && cfg.provider_id === providerId
          ? { ...cfg, settings: { ...cfg.settings, [key]: value } }
          : cfg
      )
    );
  }

  async function saveAll() {
    setSaving(true);
    setNotice(null);
    try {
      const payload = configs.map((c) => ({
        category: c.category,
        provider_id: c.provider_id,
        is_active: c.is_active,
        model_name: c.model_name,
        endpoint_url: c.endpoint_url,
        default_speaker: c.default_speaker,
        settings: c.settings,
      }));
      const res = await api.updateSettings(payload);
      setConfigs(res.providers);
      setNotice({ kind: "ok", text: "Provider settings saved." });
    } catch (err) {
      setNotice({
        kind: "err",
        text: err instanceof ApiError ? err.message : "Failed to save settings.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleTestLLM(cfg: ProviderConfiguration) {
    setTestingId(cfg.provider_id);
    setTestResults((prev) => {
      const next = { ...prev };
      delete next[cfg.provider_id];
      return next;
    });
    try {
      const res = await api.testLLMConnection({
        provider_id: cfg.provider_id,
        model_name: cfg.model_name,
        endpoint_url: cfg.endpoint_url,
      });
      setTestResults((prev) => ({
        ...prev,
        [cfg.provider_id]: {
          ok: true,
          message: `Connected (${res.model_name}): ${res.reply}`,
        },
      }));
    } catch (err) {
      setTestResults((prev) => ({
        ...prev,
        [cfg.provider_id]: {
          ok: false,
          message: err instanceof ApiError ? err.message : "Connection test failed.",
        },
      }));
    } finally {
      setTestingId(null);
    }
  }

  const llmConfigs = configs.filter((c) => c.category === "llm");
  const ttsConfigs = configs.filter((c) => c.category === "tts");

  return (
    <>
      <header className="page-header">
        <div>
          <h1 className="page-title">Settings</h1>
          <p className="page-subtitle">
            Non-secret LLM and decoupled TTS adapter configuration. API keys stay in{" "}
            <code className="mono">.env</code>.
          </p>
        </div>
        <button className="btn btn-primary" onClick={saveAll} disabled={saving || loading}>
          <Save size={15} />
          {saving ? "Saving..." : "Save Settings"}
        </button>
      </header>

      <div className="page-content">
        {notice && (
          <div
            className={`banner ${notice.kind === "ok" ? "banner-ok" : "banner-err"}`}
            style={{ marginBottom: 16 }}
          >
            {notice.text}
          </div>
        )}

        {loading ? (
          <div style={{ color: "var(--text-muted)" }}>Loading provider configurations...</div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 24 }}>
            <section>
              <h2 style={{ fontSize: 14, fontWeight: 600, marginBottom: 12 }}>
                LLM Providers
              </h2>
              <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                {llmConfigs.map((cfg) => {
                  const status = llmStatus.find((s) => s.provider_id === cfg.provider_id);
                  const temp = Number(cfg.settings.temperature ?? 0.4);
                  return (
                    <div key={cfg.id} className="panel">
                      <div className="panel-header">
                        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                          <input
                            type="radio"
                            name="active-llm"
                            checked={cfg.is_active}
                            onChange={() =>
                              updateField("llm", cfg.provider_id, { is_active: true })
                            }
                          />
                          <div>
                            <div className="panel-title">{cfg.display_name}</div>
                            <div className="mono" style={{ fontSize: 11, color: "var(--text-muted)" }}>
                              {cfg.provider_id}
                            </div>
                          </div>
                        </div>
                        <div style={{ display: "flex", gap: 6 }}>
                          {cfg.api_key_env_var && (
                            <span
                              className={`badge ${
                                cfg.api_key_configured ? "badge-ok" : "badge-warn"
                              }`}
                            >
                              {cfg.api_key_env_var}:{" "}
                              {cfg.api_key_configured ? "set" : "missing in .env"}
                            </span>
                          )}
                          <span
                            className={`badge ${status?.available ? "badge-ok" : "badge-neutral"}`}
                          >
                            {status?.available ? "Detected" : "Not detected"}
                          </span>
                        </div>
                      </div>
                      <div className="panel-body">
                        {cfg.provider_id === "manual" ? (
                          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                            <span className="field-hint">{status?.message}</span>
                            <span className="field-hint">
                              No API key, endpoint, or model name required. When active, the
                              Script Editor displays a Copy Prompt / Paste JSON panel.
                            </span>
                          </div>
                        ) : (
                          <div className="form-grid">
                            <div className="field">
                              <label className="field-label">Model Name</label>
                              <input
                                className="input mono"
                                value={cfg.model_name}
                                onChange={(e) =>
                                  updateField("llm", cfg.provider_id, {
                                    model_name: e.target.value,
                                  })
                                }
                                placeholder="Enter model name (never hardcoded)"
                              />
                            </div>
                            <div className="field">
                              <label className="field-label">API Endpoint</label>
                              <input
                                className="input mono"
                                value={cfg.endpoint_url}
                                onChange={(e) =>
                                  updateField("llm", cfg.provider_id, {
                                    endpoint_url: e.target.value,
                                  })
                                }
                              />
                            </div>
                            <div className="field">
                              <label className="field-label">Temperature</label>
                              <input
                                type="number"
                                step="0.05"
                                min="0"
                                max="2"
                                className="input"
                                value={temp}
                                onChange={(e) =>
                                  updateNestedSetting(
                                    "llm",
                                    cfg.provider_id,
                                    "temperature",
                                    Number(e.target.value)
                                  )
                                }
                              />
                            </div>
                            <div className="field" style={{ justifyContent: "center" }}>
                              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                                <button
                                  type="button"
                                  className="btn btn-sm"
                                  onClick={() => handleTestLLM(cfg)}
                                  disabled={testingId === cfg.provider_id}
                                >
                                  <PlugZap size={13} />
                                  {testingId === cfg.provider_id ? "Testing..." : "Test Connection"}
                                </button>
                              </div>
                              <span className="field-hint">{status?.message}</span>
                            </div>
                            {testResults[cfg.provider_id] && (
                              <div className="field full">
                                <div
                                  className={`banner ${
                                    testResults[cfg.provider_id].ok ? "banner-ok" : "banner-err"
                                  }`}
                                >
                                  {testResults[cfg.provider_id].message}
                                </div>
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>

            <section>
              <h2 style={{ fontSize: 14, fontWeight: 600, marginBottom: 12 }}>
                TTS Adapters (Decoupled Boundary)
              </h2>
              <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                {ttsConfigs.map((cfg) => {
                  const status = ttsStatus.find((s) => s.provider_id === cfg.provider_id);
                  return (
                    <div key={cfg.id} className="panel">
                      <div className="panel-header">
                        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                          <input
                            type="radio"
                            name="active-tts"
                            checked={cfg.is_active}
                            onChange={() =>
                              updateField("tts", cfg.provider_id, { is_active: true })
                            }
                          />
                          <div>
                            <div className="panel-title">{cfg.display_name}</div>
                            <div className="mono" style={{ fontSize: 11, color: "var(--text-muted)" }}>
                              {cfg.provider_id} · adapter: {status?.adapter_kind ?? "—"}
                            </div>
                          </div>
                        </div>
                        <span className={`badge ${status?.available ? "badge-ok" : "badge-warn"}`}>
                          {status?.available ? "Ready" : "Not configured"}
                        </span>
                      </div>
                      <div className="panel-body">
                        <div className="form-grid">
                          {cfg.provider_id !== "macos_say" && (
                            <div className="field">
                              <label className="field-label">Service Endpoint</label>
                              <input
                                className="input mono"
                                value={cfg.endpoint_url}
                                onChange={(e) =>
                                  updateField("tts", cfg.provider_id, {
                                    endpoint_url: e.target.value,
                                  })
                                }
                                placeholder={
                                  cfg.provider_id === "indic_speak"
                                    ? "http://127.0.0.1:8890"
                                    : "http://127.0.0.1:8880"
                                }
                              />
                            </div>
                          )}
                          {cfg.provider_id === "indic_speak" && (
                            <>
                              <div className="field">
                                <label className="field-label">Style Tag</label>
                                <input
                                  className="input"
                                  value={String(cfg.settings.style ?? "educational lecture")}
                                  onChange={(e) =>
                                    updateNestedSetting("tts", cfg.provider_id, "style", e.target.value)
                                  }
                                  placeholder="educational lecture"
                                />
                              </div>
                              <div className="field">
                                <label className="field-label">Temperature</label>
                                <input
                                  type="number"
                                  step="0.05"
                                  min="0"
                                  max="1.5"
                                  className="input mono"
                                  value={Number(cfg.settings.temperature ?? 0.6)}
                                  onChange={(e) =>
                                    updateNestedSetting(
                                      "tts",
                                      cfg.provider_id,
                                      "temperature",
                                      Number(e.target.value)
                                    )
                                  }
                                />
                              </div>
                            </>
                          )}
                          {cfg.provider_id === "kokoro_http" && (
                            <div className="field">
                              <label className="field-label">Model Name</label>
                              <input
                                className="input mono"
                                value={cfg.model_name}
                                onChange={(e) =>
                                  updateField("tts", cfg.provider_id, {
                                    model_name: e.target.value,
                                  })
                                }
                                placeholder="kokoro"
                              />
                            </div>
                          )}
                          <div className="field">
                            <label className="field-label">Default Speaker / Voice</label>
                            {status?.speakers && status.speakers.length > 0 ? (
                              <select
                                className="select"
                                value={cfg.default_speaker}
                                onChange={(e) =>
                                  updateField("tts", cfg.provider_id, {
                                    default_speaker: e.target.value,
                                  })
                                }
                              >
                                <option value="">System default</option>
                                {status.speakers.map((sp) => (
                                  <option key={sp.id} value={sp.id}>
                                    {sp.label}
                                  </option>
                                ))}
                              </select>
                            ) : (
                              <input
                                className="input"
                                value={cfg.default_speaker}
                                onChange={(e) =>
                                  updateField("tts", cfg.provider_id, {
                                    default_speaker: e.target.value,
                                  })
                                }
                                placeholder="e.g. af_heart or speaker ID"
                              />
                            )}
                          </div>
                          <div className="field full">
                            <span className="field-hint">{status?.message}</span>
                          </div>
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
