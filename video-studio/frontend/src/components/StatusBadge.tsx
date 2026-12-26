import type { ProjectStatus } from "../types/api";

const STATUS_META: Record<ProjectStatus, { label: string; cls: string }> = {
  draft: { label: "Draft", cls: "badge-neutral" },
  script_ready: { label: "Script Ready", cls: "badge-accent" },
  storyboard_ready: { label: "Storyboard Ready", cls: "badge-accent" },
  rendering: { label: "Rendering", cls: "badge-warn" },
  completed: { label: "Completed", cls: "badge-ok" },
  failed: { label: "Failed", cls: "badge-err" },
};

export function StatusBadge({ status }: { status: ProjectStatus }) {
  const meta = STATUS_META[status] ?? { label: status, cls: "badge-neutral" };
  return <span className={`badge ${meta.cls}`}>{meta.label}</span>;
}
