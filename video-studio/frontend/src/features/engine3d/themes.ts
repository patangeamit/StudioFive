import type { ThreeTheme, VoxelAccentKey } from "./types";

export const DEFAULT_THREE_THEMES: Record<string, ThreeTheme> = {
  cyber_explainer_dark: {
    id: "cyber_explainer_dark",
    display_name: "Cyber Explainer Dark",
    description:
      "Matte #08090C canvas with hot pink headings, golden API labels, purple voxel bots, and cyan telemetry.",
    engine: "3d",
    background_color: "#08090C",
    surface_color: "#161920",
    border_color: "#2A2F3A",
    grid_color: "#191D26",
    primary_color: "#F472B6",
    secondary_color: "#8B5CF6",
    accent_color: "#38BDF8",
    highlight_color: "#FACC15",
    danger_color: "#F43F5E",
    success_color: "#22C55E",
    text_color: "#F8FAFC",
    muted_text_color: "#94A3B8",
  },
  voxel_midnight_blue: {
    id: "voxel_midnight_blue",
    display_name: "Voxel Midnight Blue",
    description:
      "Deep slate navy studio with electric cyan links, emerald data nodes, and crisp warm amber callouts.",
    engine: "3d",
    background_color: "#070B14",
    surface_color: "#111A2B",
    border_color: "#24324D",
    grid_color: "#162238",
    primary_color: "#38BDF8",
    secondary_color: "#818CF8",
    accent_color: "#2DD4BF",
    highlight_color: "#FBBF24",
    danger_color: "#FB7185",
    success_color: "#34D399",
    text_color: "#F1F5F9",
    muted_text_color: "#94A3B8",
  },
  voxel_amber_lab: {
    id: "voxel_amber_lab",
    display_name: "Voxel Amber Lab",
    description:
      "Warm obsidian hardware lab with amber silicon accents, coral error states, and crisp teal pathways.",
    engine: "3d",
    background_color: "#0D0A09",
    surface_color: "#1B1513",
    border_color: "#332823",
    grid_color: "#241C18",
    primary_color: "#F59E0B",
    secondary_color: "#FB7185",
    accent_color: "#2DD4BF",
    highlight_color: "#FDE047",
    danger_color: "#EF4444",
    success_color: "#4ADE80",
    text_color: "#FAF7F5",
    muted_text_color: "#A8A29E",
  },
};

export function resolveAccent(
  theme: ThreeTheme,
  key?: VoxelAccentKey | string
): string {
  switch (key) {
    case "primary":
      return theme.primary_color;
    case "secondary":
      return theme.secondary_color;
    case "highlight":
      return theme.highlight_color;
    case "success":
      return theme.success_color;
    case "danger":
      return theme.danger_color;
    case "accent":
    default:
      return theme.accent_color;
  }
}

export function getThreeTheme(themeId?: string): ThreeTheme {
  if (themeId && DEFAULT_THREE_THEMES[themeId]) {
    return DEFAULT_THREE_THEMES[themeId];
  }
  return DEFAULT_THREE_THEMES.cyber_explainer_dark;
}
