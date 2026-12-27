export interface ThreeTheme {
  id: string;
  display_name: string;
  description: string;
  engine: string;
  background_color: string;
  surface_color: string;
  border_color: string;
  grid_color: string;
  primary_color: string;
  secondary_color: string;
  accent_color: string;
  highlight_color: string;
  danger_color: string;
  success_color: string;
  text_color: string;
  muted_text_color: string;
}

export type VoxelAccentKey =
  | "primary"
  | "secondary"
  | "accent"
  | "highlight"
  | "success"
  | "danger";

export type CameraMotionPreset =
  | "orbit"
  | "dolly_in"
  | "drift"
  | "crane"
  | "showcase"
  | "static";

export interface OverlayBadge {
  eyebrow?: string;
  title?: string;
  subtitle?: string;
  metric?: string;
  footer?: string;
}

export interface VoxelSceneInstance {
  update(t: number, duration: number): void;
  overlay: OverlayBadge;
  dispose(): void;
}
