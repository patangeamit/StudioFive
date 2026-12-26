import { useEffect, useRef, useState } from "react";
import { AudioWaveform, Play, Trash2, Volume2 } from "lucide-react";
import { api, ApiError, formatDuration } from "../services/api";
import type {
  TTSPlaygroundResult,
  TTSProviderStatus,
  TTSRuntimeStatus,
} from "../types/api";

const SAMPLE_PRESETS = [
  {
    label: "Hinglish Tech",
    language: "hinglish",
    text: "Namaste! Aaj hum database indexing seekhenge. Jab table bada ho jata hai, toh full table scan slow hota hai aur B-Tree index lookup fast karta hai.",
  },
  {
    label: "Devanagari Hindi",
    language: "hindi",
    text: "नमस्ते! आज हम डेटाबेस इंडेक्सिंग के बारे में सीखेंगे। बी-ट्री इंडेक्स की मदद से बड़े टेबल में सर्च करना काफ़ी तेज़ हो जाता है।",
  },
  {
    label: "English Technical",
    language: "hinglish",
    text: "HTTP/3 replaces TCP with QUIC over UDP, eliminating head-of-line blocking across multiplexed streams.",
  },
];

const INDICSPEAK_STYLES = ["", "HAPPY", "SAD", "ANGER", "FEAR", "SURPRISE", "DISGUST"];

export function TTSPlaygroundPage() {
  const [providers, setProviders] = useState<TTSProviderStatus[]>([]);
  const [selectedProviderId, setSelectedProviderId] = useState("");
  const [selectedSpeaker, setSelectedSpeaker] = useState("");
  const [customSpeaker, setCustomSpeaker] = useState("");
  const [language, setLanguage] = useState("hinglish");
  const [speed, setSpeed] = useState(1.0);
  const [style, setStyle] = useState("");
  const [temperature, setTemperature] = useState(0.6);
  const [text, setText] = useState(SAMPLE_PRESETS[0].text);

  const [loading, setLoading] = useState(true);
  const [synthesizing, setSynthesizing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [runtime, setRuntime] = useState<TTSRuntimeStatus | null>(null);
  const [unloading, setUnloading] = useState(false);
  const [history, setHistory] = useState<TTSPlaygroundResult[]>([]);

  const blobUrlsRef = useRef<string[]>([]);
  const playerRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    api
      .getSettings()
      .then((res) => {
        const list = res.runtime_status.tts;
        setProviders(list);
        const firstReady = list.find((p) => p.available) ?? list[0];
        if (firstReady) {
          setSelectedProviderId(firstReady.provider_id);
          setSelectedSpeaker(firstReady.speakers[0]?.id ?? "");
        }
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));

    return () => {
      blobUrlsRef.current.forEach((url) => URL.revokeObjectURL(url));
    };
  }, []);

  const selectedProvider = providers.find((p) => p.provider_id === selectedProviderId);
  const speakers = selectedProvider?.speakers ?? [];

  // Live model-load polling when Indic-Speak is selected
  useEffect(() => {
    if (selectedProviderId !== "indic_speak") {
      setRuntime(null);
      return;
    }
    let cancelled = false;
    const poll = () => {
      api
        .getTTSRuntimeStatus("indic_speak")
        .then((res) => {
          if (!cancelled) setRuntime(res);
        })
        .catch(() => {});
    };
    poll();
    const timer = window.setInterval(poll, 3000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [selectedProviderId]);

  function handleSelectProvider(providerId: string) {
    setSelectedProviderId(providerId);
    const next = providers.find((p) => p.provider_id === providerId);
    setSelectedSpeaker(next?.speakers[0]?.id ?? "");
    setCustomSpeaker("");
    setError(null);
  }

  async function handleUnload() {
    setUnloading(true);
    setError(null);
    try {
      const res = await api.unloadTTSModel("indic_speak");
      setRuntime(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to unload model.");
    } finally {
      setUnloading(false);
    }
  }

  async function handleSynthesize() {
    if (!selectedProviderId || !text.trim()) {
      setError("Pick a provider and enter some text.");
      return;
    }
    setSynthesizing(true);
    setError(null);
    try {
      const speakerId = customSpeaker.trim() || selectedSpeaker || undefined;
      const result = await api.synthesizePlayground({
        provider_id: selectedProviderId,
        text: text.trim(),
        speaker_id: speakerId,
        language,
        speed,
        style: selectedProviderId === "indic_speak" ? style : undefined,
        temperature: selectedProviderId === "indic_speak" ? temperature : undefined,
      });
      blobUrlsRef.current.push(result.blobUrl);
      setHistory((prev) => [result, ...prev]);
      window.setTimeout(() => {
        playerRef.current?.play().catch(() => {});
      }, 60);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Synthesis failed.");
    } finally {
      setSynthesizing(false);
    }
  }

  function clearHistory() {
    history.forEach((h) => URL.revokeObjectURL(h.blobUrl));
    blobUrlsRef.current = [];
    setHistory([]);
  }

  const latest = history[0] ?? null;

  return (
    <>
      <header className="page-header">
        <div>
          <h1 className="page-title">TTS Playground</h1>
          <p className="page-subtitle">
            Test every connected TTS adapter and compare voices side by side before using them in a project.
          </p>
        </div>
      </header>

      <div className="page-content">
        {loading ? (
          <div style={{ color: "var(--text-muted)" }}>Loading TTS providers...</div>
        ) : (
          <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 1.3fr) minmax(0, 1fr)", gap: 18, alignItems: "start" }}>
            {/* Left column: Provider cards + Composer */}
            <div style={{ display: "flex", flexDirection: "column", gap: 16, minWidth: 0 }}>
              {/* Provider selector cards */}
              <div className="panel">
                <div className="panel-header">
                  <h2 className="panel-title">1. Select TTS Provider</h2>
                  <span className="badge badge-neutral">{providers.length} registered</span>
                </div>
                <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  {providers.map((p) => {
                    const active = p.provider_id === selectedProviderId;
                    return (
                      <button
                        key={p.provider_id}
                        type="button"
                        onClick={() => handleSelectProvider(p.provider_id)}
                        style={{
                          width: "100%",
                          textAlign: "left",
                          padding: "10px 12px",
                          borderRadius: "var(--radius-md)",
                          border: `1px solid ${active ? "var(--accent)" : "var(--border-subtle)"}`,
                          background: active ? "var(--accent-soft)" : "var(--bg-input)",
                          cursor: "pointer",
                          display: "flex",
                          justifyContent: "space-between",
                          alignItems: "center",
                          gap: 10,
                        }}
                      >
                        <div style={{ minWidth: 0 }}>
                          <div style={{ fontWeight: 600, fontSize: 13 }}>{p.display_name}</div>
                          <div className="mono" style={{ fontSize: 11, color: "var(--text-muted)" }}>
                            {p.provider_id} · {p.adapter_kind}
                          </div>
                        </div>
                        <span className={`badge ${p.available ? "badge-ok" : "badge-warn"}`}>
                          {p.available ? "Ready" : "Unavailable"}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Controls & Text */}
              <div className="panel">
                <div className="panel-header">
                  <h2 className="panel-title">2. Voice & Text</h2>
                  <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                    {SAMPLE_PRESETS.map((preset) => (
                      <button
                        key={preset.label}
                        type="button"
                        className="btn btn-sm btn-ghost"
                        onClick={() => {
                          setText(preset.text);
                          setLanguage(preset.language);
                        }}
                      >
                        {preset.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                  {selectedProvider && !selectedProvider.available && (
                    <div className="banner banner-warn">
                      {selectedProvider.message}
                    </div>
                  )}

                  {selectedProviderId === "indic_speak" && runtime && (
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        gap: 10,
                        padding: "8px 12px",
                        background: "var(--bg-input)",
                        border: "1px solid var(--border-subtle)",
                        borderRadius: "var(--radius-md)",
                        fontSize: 12,
                      }}
                    >
                      <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                        <span
                          className={`badge ${
                            runtime.model_state === "loaded"
                              ? "badge-ok"
                              : runtime.model_state === "loading" || runtime.model_state === "generating"
                              ? "badge-warn"
                              : runtime.model_state === "offline" || runtime.model_state === "error"
                              ? "badge-err"
                              : "badge-neutral"
                          }`}
                        >
                          Model: {runtime.model_state}
                        </span>
                        {runtime.device && (
                          <span className="mono" style={{ fontSize: 11.5, color: "var(--text-muted)" }}>
                            {runtime.device} · {runtime.dtype ?? "mlx-4bit"}
                          </span>
                        )}
                        {runtime.model_state === "loaded" && runtime.idle_seconds_remaining !== null && (
                          <span className="mono" style={{ fontSize: 11.5, color: "var(--text-secondary)" }}>
                            Auto-unload in {formatDuration(runtime.idle_seconds_remaining)}
                          </span>
                        )}
                      </div>
                      {runtime.model_loaded && (
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={handleUnload}
                          disabled={unloading || runtime.model_state === "generating"}
                        >
                          {unloading ? "Unloading..." : "Unload"}
                        </button>
                      )}
                    </div>
                  )}

                  <div className="form-grid">
                    <div className="field">
                      <label className="field-label">Voice / Speaker</label>
                      {speakers.length > 0 ? (
                        <select
                          className="select"
                          value={selectedSpeaker}
                          onChange={(e) => {
                            setSelectedSpeaker(e.target.value);
                            setCustomSpeaker("");
                          }}
                        >
                          <option value="">Provider default</option>
                          {speakers.map((sp) => (
                            <option key={sp.id} value={sp.id}>
                              {sp.label}
                            </option>
                          ))}
                        </select>
                      ) : (
                        <input
                          className="input"
                          value={customSpeaker}
                          onChange={(e) => setCustomSpeaker(e.target.value)}
                          placeholder="Enter speaker / voice ID"
                        />
                      )}
                    </div>

                    <div className="field">
                      <label className="field-label">Custom Voice Override (optional)</label>
                      <input
                        className="input mono"
                        value={customSpeaker}
                        onChange={(e) => setCustomSpeaker(e.target.value)}
                        placeholder="Overrides dropdown if set"
                      />
                    </div>

                    <div className="field">
                      <label className="field-label">Language</label>
                      <select
                        className="select"
                        value={language}
                        onChange={(e) => setLanguage(e.target.value)}
                      >
                        <option value="hinglish">Hinglish</option>
                        <option value="hindi">Hindi</option>
                      </select>
                    </div>

                    <div className="field">
                      <label className="field-label">Speed ({speed.toFixed(2)}×)</label>
                      <input
                        type="range"
                        min={0.5}
                        max={2.0}
                        step={0.05}
                        value={speed}
                        onChange={(e) => setSpeed(Number(e.target.value))}
                        style={{ accentColor: "var(--accent)", marginTop: 8 }}
                      />
                    </div>

                    {selectedProviderId === "indic_speak" && (
                      <>
                        <div className="field">
                          <label className="field-label">Emotion / Style (optional)</label>
                          <select
                            className="select"
                            value={style}
                            onChange={(e) => setStyle(e.target.value)}
                          >
                            {INDICSPEAK_STYLES.map((st) => (
                              <option key={st || "default"} value={st}>
                                {st || "Default (neutral, recommended)"}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div className="field">
                          <label className="field-label">Temperature ({temperature.toFixed(2)})</label>
                          <input
                            type="number"
                            min={0.1}
                            max={1.2}
                            step={0.05}
                            className="input mono"
                            value={temperature}
                            onChange={(e) => setTemperature(Number(e.target.value) || 0.6)}
                          />
                        </div>
                      </>
                    )}
                  </div>

                  <div className="field">
                    <label className="field-label" style={{ display: "flex", justifyContent: "space-between" }}>
                      <span>Test Narration Text</span>
                      <span className="mono" style={{ color: "var(--text-muted)" }}>
                        {text.length} / 1500
                      </span>
                    </label>
                    <textarea
                      className="textarea"
                      style={{ minHeight: 115, lineHeight: 1.6 }}
                      maxLength={1500}
                      value={text}
                      onChange={(e) => setText(e.target.value)}
                      placeholder="Enter Hindi, Hinglish, or English text to test..."
                    />
                  </div>

                  {error && (
                    <div
                      className="banner banner-err mono"
                      style={{ whiteSpace: "pre-wrap", display: "block", fontSize: 11.5 }}
                    >
                      {error}
                    </div>
                  )}

                  <div style={{ display: "flex", justifyContent: "flex-end" }}>
                    <button
                      type="button"
                      className="btn btn-primary"
                      onClick={handleSynthesize}
                      disabled={synthesizing || !selectedProvider?.available || !text.trim()}
                    >
                      <Play size={14} />
                      {synthesizing ? "Synthesizing..." : "Synthesize & Play"}
                    </button>
                  </div>
                </div>
              </div>
            </div>

            {/* Right column: Latest output + A/B Comparison History */}
            <div style={{ display: "flex", flexDirection: "column", gap: 16, minWidth: 0 }}>
              <div className="panel">
                <div className="panel-header">
                  <h2 className="panel-title">Latest Output</h2>
                  {latest && (
                    <span className="mono" style={{ fontSize: 11.5, color: "var(--status-ok)" }}>
                      {latest.durationSeconds.toFixed(2)}s audio · {latest.elapsedSeconds.toFixed(2)}s gen
                    </span>
                  )}
                </div>
                <div className="panel-body">
                  {latest ? (
                    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                      <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                        <span className="badge badge-accent">{latest.providerId}</span>
                        <span className="badge badge-neutral">Voice: {latest.speakerId}</span>
                        <span className="badge badge-neutral">{latest.sampleRate} Hz</span>
                        <span className="badge badge-neutral">{latest.speed.toFixed(2)}×</span>
                      </div>
                      <audio
                        ref={playerRef}
                        key={latest.blobUrl}
                        src={latest.blobUrl}
                        controls
                        style={{ width: "100%" }}
                      />
                      <div style={{ fontSize: 12, color: "var(--text-secondary)", lineHeight: 1.5 }}>
                        {latest.text}
                      </div>
                    </div>
                  ) : (
                    <div className="empty-state" style={{ padding: "30px 16px" }}>
                      <div className="empty-icon">
                        <AudioWaveform size={18} />
                      </div>
                      <div className="empty-title">No sample generated yet</div>
                      <div className="empty-desc">
                        Select any ready TTS engine and voice on the left, then click{" "}
                        <strong>Synthesize &amp; Play</strong>.
                      </div>
                    </div>
                  )}
                </div>
              </div>

              <div className="panel">
                <div className="panel-header">
                  <h2 className="panel-title">Compare History ({history.length})</h2>
                  {history.length > 0 && (
                    <button type="button" className="btn btn-ghost btn-sm" onClick={clearHistory}>
                      <Trash2 size={13} /> Clear
                    </button>
                  )}
                </div>
                <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                  {history.length === 0 ? (
                    <div style={{ fontSize: 12.5, color: "var(--text-muted)" }}>
                      Every clip you synthesize stays here during this session so you can A/B compare voices.
                    </div>
                  ) : (
                    history.map((item, idx) => (
                      <div
                        key={`${item.blobUrl}-${idx}`}
                        style={{
                          padding: 10,
                          background: "var(--bg-input)",
                          border: "1px solid var(--border-subtle)",
                          borderRadius: "var(--radius-md)",
                          display: "flex",
                          flexDirection: "column",
                          gap: 6,
                        }}
                      >
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                          <span style={{ display: "inline-flex", alignItems: "center", gap: 6, fontSize: 12, fontWeight: 600 }}>
                            <Volume2 size={13} />
                            {item.providerId} · {item.speakerId}
                          </span>
                          <span className="mono" style={{ fontSize: 11, color: "var(--text-muted)" }}>
                            {item.durationSeconds.toFixed(2)}s / {item.elapsedSeconds.toFixed(1)}s gen
                          </span>
                        </div>
                        <audio src={item.blobUrl} controls style={{ width: "100%", height: 32 }} />
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </>
  );
}
