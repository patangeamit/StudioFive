import { useSortable } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { Copy, GripVertical, RefreshCw, Trash2 } from "lucide-react";
import { formatDuration } from "../../services/api";
import type { StoryboardScene } from "../../types/api";

interface SceneCardProps {
  scene: StoryboardScene;
  index: number;
  selected: boolean;
  templateLabel: string;
  isBusy: boolean;
  onSelect: () => void;
  onDuplicate: () => void;
  onDelete: () => void;
  onRegenerate: () => void;
}

function assetBadgeClass(status: string): string {
  if (status === "ready") return "badge-ok";
  if (status === "generating") return "badge-warn";
  if (status === "failed") return "badge-err";
  return "badge-neutral";
}

export function SceneCard({
  scene,
  index,
  selected,
  templateLabel,
  isBusy,
  onSelect,
  onDuplicate,
  onDelete,
  onRegenerate,
}: SceneCardProps) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } =
    useSortable({ id: scene.id });

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
    opacity: isDragging ? 0.65 : 1,
    borderColor: selected ? "var(--accent)" : undefined,
    background: selected ? "rgba(90, 166, 245, 0.06)" : undefined,
  };

  return (
    <div
      ref={setNodeRef}
      style={{
        ...style,
        border: "1px solid var(--border-subtle)",
        borderRadius: "var(--radius-lg)",
        padding: 12,
        cursor: "pointer",
        display: "flex",
        flexDirection: "column",
        gap: 8,
        transition: "border-color 120ms ease, background 120ms ease",
      }}
      onClick={onSelect}
    >
      <div style={{ display: "flex", alignItems: "flex-start", gap: 8 }}>
        <button
          type="button"
          className="btn btn-ghost btn-sm"
          style={{ padding: "2px 4px", cursor: "grab", color: "var(--text-muted)" }}
          {...attributes}
          {...listeners}
          onClick={(e) => e.stopPropagation()}
          title="Drag to reorder"
        >
          <GripVertical size={15} />
        </button>

        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <span className="stage-step">{index + 1}</span>
            <span
              style={{
                fontWeight: 600,
                fontSize: 13.5,
                overflow: "hidden",
                textOverflow: "ellipsis",
                whiteSpace: "nowrap",
              }}
            >
              {scene.title}
            </span>
          </div>
          <div
            style={{
              fontSize: 12,
              color: "var(--text-muted)",
              marginTop: 4,
              display: "-webkit-box",
              WebkitLineClamp: 2,
              WebkitBoxOrient: "vertical",
              overflow: "hidden",
            }}
          >
            {scene.narration || "No narration yet."}
          </div>
        </div>

        <span className="mono" style={{ fontSize: 11.5, color: "var(--text-secondary)" }}>
          {formatDuration(scene.estimated_duration_seconds)}
        </span>
      </div>

      {/* Visual placeholder bar */}
      <div
        style={{
          background: "var(--bg-input)",
          border: "1px dashed var(--border-default)",
          borderRadius: "var(--radius-sm)",
          padding: "7px 10px",
          fontSize: 11.5,
          color: "var(--text-secondary)",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 8,
        }}
      >
        <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
          {scene.visual_objective || "Visual preview renders in Phase 4."}
        </span>
        <span className="badge badge-accent" style={{ fontSize: 10.5 }}>
          {templateLabel}
        </span>
      </div>

      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div style={{ display: "flex", gap: 6 }}>
          <span className={`badge ${assetBadgeClass(scene.audio_status)}`} style={{ fontSize: 10.5 }}>
            Audio: {scene.audio_status}
          </span>
          <span className={`badge ${assetBadgeClass(scene.video_status)}`} style={{ fontSize: 10.5 }}>
            Video: {scene.video_status}
          </span>
        </div>

        <div className="row-actions" onClick={(e) => e.stopPropagation()}>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={onRegenerate}
            disabled={isBusy}
            title="Regenerate this scene"
          >
            <RefreshCw size={13} />
          </button>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={onDuplicate}
            title="Duplicate scene"
          >
            <Copy size={13} />
          </button>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={onDelete}
            style={{ color: "var(--status-err)" }}
            title="Delete scene"
          >
            <Trash2 size={13} />
          </button>
        </div>
      </div>
    </div>
  );
}
