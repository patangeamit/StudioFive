import type {
  ExportStatusResponse,
  GenerationJob,
  HealthResponse,
  ManualPromptResponse,
  Project,
  ProjectInput,
  ProjectScriptResponse,
  ProjectStoryboardResponse,
  ProviderConfiguration,
  ScriptSection,
  SettingsResponse,
  StoryboardScene,
  TTSPlaygroundResult,
  TTSRuntimeStatus,
  TemplateSpec,
  ThemeDefinition,
} from "../types/api";

export class ApiError extends Error {
  status: number;
  details?: unknown;

  constructor(message: string, status: number, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const text = await response.text();
  const data = text ? JSON.parse(text) : null;

  if (!response.ok) {
    const errObj = data?.error;
    throw new ApiError(
      errObj?.message || `Request failed (${response.status})`,
      response.status,
      errObj?.details
    );
  }

  return data as T;
}

export const api = {
  getHealth(): Promise<HealthResponse> {
    return request<HealthResponse>("/api/health/");
  },

  listProjects(params?: { q?: string; status?: string; engine?: "2d" | "3d" }): Promise<Project[]> {
    const query = new URLSearchParams();
    if (params?.q) query.set("q", params.q);
    if (params?.status) query.set("status", params.status);
    if (params?.engine) query.set("engine", params.engine);
    const qs = query.toString();
    return request<Project[]>(`/api/projects/${qs ? `?${qs}` : ""}`);
  },

  getProject(id: string): Promise<Project> {
    return request<Project>(`/api/projects/${id}/`);
  },

  createProject(payload: ProjectInput): Promise<Project> {
    return request<Project>("/api/projects/", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  updateProject(id: string, payload: ProjectInput): Promise<Project> {
    return request<Project>(`/api/projects/${id}/`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },

  deleteProject(id: string): Promise<void> {
    return request<void>(`/api/projects/${id}/`, {
      method: "DELETE",
    });
  },

  listTemplates(engine?: "2d" | "3d" | "all"): Promise<{ templates: TemplateSpec[] }> {
    const qs = engine ? `?engine=${engine}` : "";
    return request<{ templates: TemplateSpec[] }>(`/api/templates/${qs}`);
  },

  listThemes(engine?: "2d" | "3d" | "all"): Promise<{ themes: ThemeDefinition[] }> {
    const qs = engine ? `?engine=${engine}` : "";
    return request<{ themes: ThemeDefinition[] }>(`/api/themes/${qs}`);
  },

  async previewTemplate(
    templateId: string,
    payload: {
      theme_id: string;
      visual_config: Record<string, unknown>;
      duration_seconds: number;
      aspect?: "9:16" | "16:9";
    }
  ): Promise<{ blobUrl: string; elapsedSeconds: number }> {
    const response = await fetch(`/api/templates/${templateId}/preview/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      let message = `Request failed (${response.status})`;
      try {
        const errData = await response.json();
        message = errData?.error?.message || message;
      } catch {
        // ignore parse failure
      }
      throw new ApiError(message, response.status);
    }
    const blob = await response.blob();
    return {
      blobUrl: URL.createObjectURL(blob),
      elapsedSeconds: Number(response.headers.get("X-Render-Elapsed-Seconds") || "0"),
    };
  },

  getSettings(): Promise<SettingsResponse> {
    return request<SettingsResponse>("/api/settings/");
  },

  updateSettings(
    providers: Partial<ProviderConfiguration>[]
  ): Promise<{ providers: ProviderConfiguration[]; updated_count: number }> {
    return request("/api/settings/", {
      method: "PATCH",
      body: JSON.stringify({ providers }),
    });
  },

  testLLMConnection(payload: {
    provider_id: string;
    model_name?: string;
    endpoint_url?: string;
  }): Promise<{ ok: boolean; provider_id: string; model_name: string; reply: string }> {
    return request("/api/settings/test-llm/", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getScript(projectId: string): Promise<ProjectScriptResponse> {
    return request<ProjectScriptResponse>(`/api/projects/${projectId}/script/`);
  },

  saveScript(
    projectId: string,
    sections: ScriptSection[]
  ): Promise<ProjectScriptResponse> {
    return request<ProjectScriptResponse>(`/api/projects/${projectId}/script/`, {
      method: "PATCH",
      body: JSON.stringify({ sections }),
    });
  },

  generateScript(
    projectId: string,
    payload: {
      provider_id?: string;
      section_id?: string;
      instructions?: string;
      confirm_overwrite?: boolean;
    }
  ): Promise<GenerationJob> {
    return request<GenerationJob>(`/api/projects/${projectId}/generate-script/`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  approveScript(
    projectId: string
  ): Promise<{ project_id: string; status: string; current_stage: string }> {
    return request(`/api/projects/${projectId}/approve-script/`, {
      method: "POST",
    });
  },

  getManualScriptPrompt(
    projectId: string,
    payload: { section_id?: string; instructions?: string }
  ): Promise<ManualPromptResponse> {
    return request<ManualPromptResponse>(
      `/api/projects/${projectId}/script/manual-prompt/`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  importManualScript(
    projectId: string,
    payload: {
      raw_response: string;
      section_id?: string;
      confirm_overwrite?: boolean;
    }
  ): Promise<ProjectScriptResponse> {
    return request<ProjectScriptResponse>(
      `/api/projects/${projectId}/script/manual-import/`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  getStoryboard(projectId: string): Promise<ProjectStoryboardResponse> {
    return request<ProjectStoryboardResponse>(`/api/projects/${projectId}/storyboard/`);
  },

  reorderStoryboard(
    projectId: string,
    sceneIds: string[]
  ): Promise<ProjectStoryboardResponse> {
    return request<ProjectStoryboardResponse>(`/api/projects/${projectId}/storyboard/`, {
      method: "PATCH",
      body: JSON.stringify({ scene_ids: sceneIds }),
    });
  },

  createScene(
    projectId: string,
    payload: Partial<StoryboardScene>
  ): Promise<StoryboardScene> {
    return request<StoryboardScene>(`/api/projects/${projectId}/scenes/`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  updateScene(
    sceneId: string,
    payload: Partial<StoryboardScene>
  ): Promise<StoryboardScene> {
    return request<StoryboardScene>(`/api/scenes/${sceneId}/`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },

  deleteScene(sceneId: string): Promise<void> {
    return request<void>(`/api/scenes/${sceneId}/`, {
      method: "DELETE",
    });
  },

  duplicateScene(sceneId: string): Promise<StoryboardScene> {
    return request<StoryboardScene>(`/api/scenes/${sceneId}/duplicate/`, {
      method: "POST",
    });
  },

  generateStoryboard(
    projectId: string,
    payload: {
      provider_id?: string;
      scene_id?: string;
      instructions?: string;
      confirm_overwrite?: boolean;
    }
  ): Promise<GenerationJob> {
    return request<GenerationJob>(`/api/projects/${projectId}/generate-storyboard/`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getManualStoryboardPrompt(
    projectId: string,
    payload: { scene_id?: string; instructions?: string }
  ): Promise<ManualPromptResponse> {
    return request<ManualPromptResponse>(
      `/api/projects/${projectId}/storyboard/manual-prompt/`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  importManualStoryboard(
    projectId: string,
    payload: {
      raw_response: string;
      scene_id?: string;
      confirm_overwrite?: boolean;
    }
  ): Promise<ProjectStoryboardResponse> {
    return request<ProjectStoryboardResponse>(
      `/api/projects/${projectId}/storyboard/manual-import/`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  approveStoryboard(
    projectId: string
  ): Promise<{ project_id: string; status: string; current_stage: string }> {
    return request(`/api/projects/${projectId}/approve-storyboard/`, {
      method: "POST",
    });
  },

  renderScenePreview(sceneId: string): Promise<GenerationJob> {
    return request<GenerationJob>(`/api/scenes/${sceneId}/preview/`, {
      method: "POST",
    });
  },

  renderAllPreviews(projectId: string): Promise<{
    queued_count: number;
    skipped_count: number;
    jobs: GenerationJob[];
  }> {
    return request(`/api/projects/${projectId}/preview-all/`, {
      method: "POST",
    });
  },

  sceneMediaUrl(sceneId: string, kind: "preview" | "video" | "audio", bust?: string): string {
    const qs = bust ? `?v=${encodeURIComponent(bust)}` : "";
    return `/api/scenes/${sceneId}/media/${kind}/${qs}`;
  },

  generateSceneAudio(
    sceneId: string,
    payload?: { provider_id?: string; speaker_id?: string }
  ): Promise<GenerationJob> {
    return request<GenerationJob>(`/api/scenes/${sceneId}/generate-audio/`, {
      method: "POST",
      body: JSON.stringify(payload ?? {}),
    });
  },

  generateAllAudio(
    projectId: string,
    payload?: { provider_id?: string; speaker_id?: string }
  ): Promise<{
    queued_count: number;
    skipped_count: number;
    jobs: GenerationJob[];
  }> {
    return request(`/api/projects/${projectId}/generate-all-audio/`, {
      method: "POST",
      body: JSON.stringify(payload ?? {}),
    });
  },

  listTTSSpeakers(providerId: string): Promise<{
    provider_id: string;
    speakers: { id: string; label: string; language: string; description: string }[];
  }> {
    return request(`/api/tts/providers/${providerId}/speakers/`);
  },

  getTTSRuntimeStatus(providerId: string): Promise<TTSRuntimeStatus> {
    return request<TTSRuntimeStatus>(`/api/tts/providers/${providerId}/runtime/`);
  },

  unloadTTSModel(providerId: string): Promise<TTSRuntimeStatus & { unloaded: boolean }> {
    return request(`/api/tts/providers/${providerId}/unload/`, {
      method: "POST",
    });
  },

  async synthesizePlayground(payload: {
    provider_id: string;
    text: string;
    speaker_id?: string;
    language?: string;
    speed?: number;
    style?: string;
    temperature?: number;
    top_p?: number;
  }): Promise<TTSPlaygroundResult> {
    const response = await fetch("/api/tts/playground/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    if (!response.ok) {
      let message = `Request failed (${response.status})`;
      try {
        const errData = await response.json();
        message = errData?.error?.message || message;
      } catch {
        // ignore parse failure
      }
      throw new ApiError(message, response.status);
    }

    const blob = await response.blob();
    const blobUrl = URL.createObjectURL(blob);
    return {
      blobUrl,
      providerId: response.headers.get("X-Provider-Id") || payload.provider_id,
      speakerId: response.headers.get("X-Speaker-Id") || payload.speaker_id || "default",
      durationSeconds: Number(response.headers.get("X-Audio-Duration-Seconds") || "0"),
      elapsedSeconds: Number(response.headers.get("X-Elapsed-Seconds") || "0"),
      sampleRate: Number(response.headers.get("X-Sample-Rate") || "24000"),
      text: payload.text,
      style: payload.style,
      speed: payload.speed ?? 1.0,
      createdAt: new Date().toLocaleTimeString(),
    };
  },

  startFinalRender(
    projectId: string,
    payload: {
      quality: "final" | "draft";
      padding_seconds: number;
      tts_provider_id?: string;
      speaker_id?: string;
    }
  ): Promise<GenerationJob> {
    return request<GenerationJob>(`/api/projects/${projectId}/render/`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getExportStatus(projectId: string): Promise<ExportStatusResponse> {
    return request<ExportStatusResponse>(`/api/projects/${projectId}/export/`);
  },

  listProjectJobs(projectId: string): Promise<GenerationJob[]> {
    return request<GenerationJob[]>(`/api/projects/${projectId}/jobs/`);
  },

  getJob(jobId: string): Promise<GenerationJob> {
    return request<GenerationJob>(`/api/jobs/${jobId}/`);
  },

  cancelJob(jobId: string): Promise<GenerationJob> {
    return request<GenerationJob>(`/api/jobs/${jobId}/cancel/`, {
      method: "POST",
    });
  },

  retryJob(jobId: string): Promise<GenerationJob> {
    return request<GenerationJob>(`/api/jobs/${jobId}/retry/`, {
      method: "POST",
    });
  },
};

export function formatDuration(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const rem = Math.round(seconds % 60);
  if (mins === 0) return `${rem}s`;
  if (rem === 0) return `${mins}m`;
  return `${mins}m ${rem}s`;
}

export function formatRelativeDate(iso: string): string {
  const date = new Date(iso);
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
