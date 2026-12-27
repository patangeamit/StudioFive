export type RenderEngine = "2d" | "3d";
export type ProjectLanguage = "hindi" | "hinglish";
export type TechnicalDepth = "beginner" | "intermediate" | "advanced";
export type ProjectStage = "script" | "storyboard" | "preview" | "export";
export type ProjectStatus =
  | "draft"
  | "script_ready"
  | "storyboard_ready"
  | "rendering"
  | "completed"
  | "failed";

export interface Project {
  id: string;
  title: string;
  description: string;
  render_engine: RenderEngine;
  language: ProjectLanguage;
  target_duration_seconds: number;
  audience: string;
  technical_depth: TechnicalDepth;
  theme_id: string;
  tts_provider_id: string;
  speaker_id: string;
  additional_instructions: string;
  export_width: number;
  export_height: number;
  export_fps: number;
  status: ProjectStatus;
  current_stage: ProjectStage;
  script_section_count: number;
  scene_count: number;
  active_job_count: number;
  created_at: string;
  updated_at: string;
}

export interface ProjectInput {
  title: string;
  description?: string;
  render_engine?: RenderEngine;
  language?: ProjectLanguage;
  target_duration_seconds?: number;
  audience?: string;
  technical_depth?: TechnicalDepth;
  theme_id?: string;
  tts_provider_id?: string;
  speaker_id?: string;
  additional_instructions?: string;
  export_width?: number;
  export_height?: number;
  export_fps?: number;
  current_stage?: ProjectStage;
}

export interface BinaryStatus {
  name: string;
  available: boolean;
  path: string | null;
  version: string | null;
}

export interface LLMProviderStatus {
  provider_id: string;
  display_name: string;
  available: boolean;
  configured: boolean;
  message: string;
  requires_api_key: boolean;
  api_key_env_var: string | null;
  endpoint_url: string | null;
}

export interface TTSProviderStatus {
  provider_id: string;
  display_name: string;
  adapter_kind: "in_process" | "http_service" | "cli_subprocess" | "cloud_api";
  available: boolean;
  configured: boolean;
  message: string;
  supports_languages: string[];
  speakers: { id: string; label: string; language: string; description: string }[];
  endpoint_env_var: string | null;
  api_key_env_var: string | null;
}

export interface HealthResponse {
  status: string;
  phase: number;
  database: {
    vendor: string;
    journal_mode?: string;
    busy_timeout_ms?: number;
    synchronous?: number;
  };
  media_tools: {
    ffmpeg: BinaryStatus;
    ffprobe: BinaryStatus;
    manim: BinaryStatus;
    three_voxel?: BinaryStatus & {
      browser_path?: string | null;
      bundle_ready?: boolean;
      playwright_installed?: boolean;
    };
  };
  llm_providers: LLMProviderStatus[];
  tts_providers: TTSProviderStatus[];
}

export interface ProviderConfiguration {
  id: string;
  category: "llm" | "tts";
  provider_id: string;
  display_name: string;
  is_active: boolean;
  model_name: string;
  endpoint_url: string;
  default_speaker: string;
  api_key_env_var: string;
  api_key_configured: boolean;
  settings: Record<string, unknown>;
  updated_at: string;
}

export interface SettingsResponse {
  providers: ProviderConfiguration[];
  runtime_status: {
    llm: LLMProviderStatus[];
    tts: TTSProviderStatus[];
  };
  export_defaults: {
    width: number;
    height: number;
    fps: number;
    on_screen_language: string;
    narration_languages: string[];
  };
}

export interface TemplateSpec {
  id: string;
  display_name: string;
  description: string;
  category: string;
  implemented: boolean;
  planned_phase: number;
  on_screen_language: string;
  parameter_schema: {
    type: string;
    required?: string[];
    properties?: Record<string, { type?: string; title?: string; enum?: string[] }>;
  };
  defaults: Record<string, unknown>;
}

export interface ThemeDefinition {
  id: string;
  display_name: string;
  description: string;
  background_color: string;
  primary_color: string;
  secondary_color: string;
  text_color: string;
  muted_text_color: string;
  highlight_color: string;
  surface_color: string;
  border_color: string;
  font_family: string;
  mono_font_family: string;
  stroke_width: number;
  spacing_unit: number;
  animation_speed: number;
}

export interface ScriptSection {
  id?: string;
  title: string;
  content: string;
  key_concepts: string[];
  explanation_objectives: string[];
  position: number;
  estimated_duration_seconds: number;
  created_at?: string;
  updated_at?: string;
}

export interface ProjectScriptResponse {
  project_id: string;
  project_status: ProjectStatus;
  section_count: number;
  total_duration_seconds: number;
  sections: ScriptSection[];
}

export type JobStatus = "pending" | "running" | "completed" | "failed" | "cancelled";

export interface GenerationJob {
  id: string;
  project: string;
  scene: string | null;
  job_type: string;
  status: JobStatus;
  progress: number;
  payload: Record<string, unknown>;
  result: Record<string, unknown>;
  error_message: string;
  attempt_count: number;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface ManualPromptResponse {
  mode: "full" | "section" | "scene";
  section_id: string | null;
  scene_id?: string | null;
  system_prompt: string;
  user_prompt: string;
  combined_prompt: string;
}

export type AssetStatus = "pending" | "ready" | "generating" | "failed" | "unavailable";

export interface TransitionConfig {
  type: "fade" | "cut" | "slide";
  duration_seconds: number;
}

export interface StoryboardScene {
  id: string;
  project: string;
  script_section: string | null;
  title: string;
  narration: string;
  visual_objective: string;
  template_id: string;
  visual_config: Record<string, unknown>;
  transition_config: TransitionConfig;
  position: number;
  estimated_duration_seconds: number;
  actual_audio_duration_seconds: number | null;
  audio_file_path: string;
  preview_video_path: string;
  video_file_path: string;
  audio_status: AssetStatus;
  video_status: AssetStatus;
  created_at: string;
  updated_at: string;
}

export interface ProjectStoryboardResponse {
  project_id: string;
  project_status: ProjectStatus;
  scene_count: number;
  total_duration_seconds: number;
  scenes: StoryboardScene[];
}

export interface ExportStatusResponse {
  project_id: string;
  available: boolean;
  video_url: string | null;
  download_url: string | null;
  metadata: {
    export_file_path: string;
    size_bytes: number;
    duration_seconds: number;
    width: number;
    height: number;
    fps: number;
    quality: string;
    padding_seconds: number;
    scene_count: number;
    scenes: {
      scene_id: string;
      title: string;
      audio_duration_seconds: number;
      segment_duration_seconds: number;
    }[];
  } | null;
  latest_job: GenerationJob | null;
}

export interface TTSRuntimeStatus {
  provider_id: string;
  reachable: boolean;
  model_state:
    | "unloaded"
    | "loading"
    | "loaded"
    | "generating"
    | "unloading"
    | "offline"
    | "unconfigured"
    | "ready"
    | "error"
    | string;
  model_loaded: boolean;
  idle_seconds_remaining: number | null;
  idle_timeout_seconds: number | null;
  device: string | null;
  dtype?: string | null;
  last_error: string | null;
}

export interface TTSPlaygroundResult {
  blobUrl: string;
  providerId: string;
  speakerId: string;
  durationSeconds: number;
  elapsedSeconds: number;
  sampleRate: number;
  text: string;
  style?: string;
  speed: number;
  createdAt: string;
}
