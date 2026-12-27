from __future__ import annotations

import re
from typing import Literal
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")


def assert_no_devanagari(value: str, field_name: str = "field") -> str:
    if _DEVANAGARI_RE.search(value):
        raise ValueError(
            f"{field_name} must use English/Latin text only (no Devanagari on video)."
        )
    return value


def _walk_no_devanagari(obj, path: str = "visual_config") -> None:
    if isinstance(obj, str):
        assert_no_devanagari(obj, path)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _walk_no_devanagari(item, f"{path}[{idx}]")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _walk_no_devanagari(v, f"{path}.{k}")


class TitleAnimationParams(BaseModel):
    title: str = Field(..., min_length=1, max_length=140)
    subtitle: str = Field(default="", max_length=240)
    eyebrow: str = Field(default="", max_length=80)

    @field_validator("title", "subtitle", "eyebrow")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "title_animation text")


class FlowNode(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    label: str = Field(..., min_length=1, max_length=80)
    description: str = Field(default="", max_length=160)

    @field_validator("id", "label", "description")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "flow_diagram node")


class FlowDiagramParams(BaseModel):
    title: str = Field(..., min_length=1, max_length=140)
    direction: Literal["horizontal", "vertical"] = "horizontal"
    nodes: list[FlowNode] = Field(..., min_length=2, max_length=8)

    @field_validator("title")
    @classmethod
    def check_title(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "flow_diagram.title")

    @model_validator(mode="after")
    def check_unique_ids(self) -> "FlowDiagramParams":
        seen = set()
        for node in self.nodes:
            if node.id in seen:
                raise ValueError(f"Duplicate flow node id '{node.id}'.")
            seen.add(node.id)
        return self


class ArchitectureComponent(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    label: str = Field(..., min_length=1, max_length=80)
    layer: str = Field(default="service", max_length=40)
    description: str = Field(default="", max_length=140)

    @field_validator("id", "label", "layer", "description")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "architecture_diagram component")


class ArchitectureConnection(BaseModel):
    from_id: str = Field(..., min_length=1, max_length=64)
    to_id: str = Field(..., min_length=1, max_length=64)
    label: str = Field(default="", max_length=60)

    @field_validator("from_id", "to_id", "label")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "architecture_diagram connection")


class ArchitectureDiagramParams(BaseModel):
    title: str = Field(..., min_length=1, max_length=140)
    components: list[ArchitectureComponent] = Field(..., min_length=2, max_length=12)
    connections: list[ArchitectureConnection] = Field(default_factory=list, max_length=20)

    @field_validator("title")
    @classmethod
    def check_title(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "architecture_diagram.title")

    @model_validator(mode="after")
    def check_references(self) -> "ArchitectureDiagramParams":
        ids = set()
        for comp in self.components:
            if comp.id in ids:
                raise ValueError(f"Duplicate architecture component id '{comp.id}'.")
            ids.add(comp.id)
        for conn in self.connections:
            if conn.from_id not in ids:
                raise ValueError(
                    f"Connection references unknown source component '{conn.from_id}'."
                )
            if conn.to_id not in ids:
                raise ValueError(
                    f"Connection references unknown target component '{conn.to_id}'."
                )
        return self


class CodeHighlight(BaseModel):
    line_start: int = Field(..., ge=1, le=500)
    line_end: int = Field(..., ge=1, le=500)
    label: str = Field(default="", max_length=140)

    @field_validator("label")
    @classmethod
    def check_label(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "code_walkthrough highlight")

    @model_validator(mode="after")
    def check_range(self) -> "CodeHighlight":
        if self.line_end < self.line_start:
            raise ValueError("line_end must be greater than or equal to line_start.")
        return self


class CodeWalkthroughParams(BaseModel):
    title: str = Field(..., min_length=1, max_length=140)
    language: str = Field(default="python", min_length=1, max_length=32)
    code: str = Field(..., min_length=1, max_length=4000)
    highlights: list[CodeHighlight] = Field(default_factory=list, max_length=12)

    @field_validator("title", "language", "code")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value, "code_walkthrough")


class StepItem(BaseModel):
    title: str = Field(..., min_length=1, max_length=100)
    detail: str = Field(default="", max_length=220)

    @field_validator("title", "detail")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "step_by_step item")


class StepByStepParams(BaseModel):
    title: str = Field(..., min_length=1, max_length=140)
    steps: list[StepItem] = Field(..., min_length=1, max_length=8)

    @field_validator("title")
    @classmethod
    def check_title(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "step_by_step.title")


ColorSlot = Literal["primary", "secondary", "highlight"]


# --- New Template Schemas (7 additions) ---

class MathCurve(BaseModel):
    label: str = Field(..., min_length=1, max_length=60)
    expression: str = Field(..., min_length=1, max_length=80)
    color_slot: ColorSlot = "primary"

    @field_validator("label", "expression")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "math_graph curve")


class MathGraphParams(BaseModel):
    title: str = Field(..., min_length=1, max_length=140)
    x_min: float = -4.0
    x_max: float = 4.0
    y_min: float = -3.0
    y_max: float = 5.0
    x_label: str = Field(default="x", max_length=32)
    y_label: str = Field(default="f(x)", max_length=32)
    curves: list[MathCurve] = Field(..., min_length=1, max_length=4)

    @field_validator("title", "x_label", "y_label")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "math_graph")

    @model_validator(mode="after")
    def check_ranges(self) -> "MathGraphParams":
        if self.x_max <= self.x_min:
            raise ValueError("x_max must be greater than x_min.")
        if self.y_max <= self.y_min:
            raise ValueError("y_max must be greater than y_min.")
        return self


class GeometricShapeItem(BaseModel):
    shape: Literal["circle", "square", "rectangle", "triangle", "dot"] = "circle"
    label: str = Field(default="", max_length=40)
    x: float = Field(default=0.0, ge=-5.5, le=5.5)
    y: float = Field(default=0.0, ge=-2.5, le=2.5)
    size: float = Field(default=1.2, ge=0.15, le=3.5)
    color_slot: ColorSlot = "primary"

    @field_validator("label")
    @classmethod
    def check_label(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "geometric_animation shape")


class GeometricAnimationParams(BaseModel):
    title: str = Field(..., min_length=1, max_length=140)
    shapes: list[GeometricShapeItem] = Field(..., min_length=1, max_length=8)
    annotation: str = Field(default="", max_length=160)

    @field_validator("title", "annotation")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "geometric_animation")


class TerminalCommand(BaseModel):
    command: str = Field(..., min_length=1, max_length=160)
    output: str = Field(default="", max_length=600)

    @field_validator("command", "output")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value, "terminal_simulation")


class TerminalSimulationParams(BaseModel):
    title: str = Field(..., min_length=1, max_length=140)
    prompt: str = Field(default="$", max_length=32)
    commands: list[TerminalCommand] = Field(..., min_length=1, max_length=8)

    @field_validator("title", "prompt")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "terminal_simulation")


class PacketEndpoint(BaseModel):
    id: str = Field(..., min_length=1, max_length=40)
    label: str = Field(..., min_length=1, max_length=40)
    role: str = Field(default="node", max_length=30)

    @field_validator("id", "label", "role")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "packet_animation endpoint")


class PacketEvent(BaseModel):
    from_id: str = Field(..., min_length=1, max_length=40)
    to_id: str = Field(..., min_length=1, max_length=40)
    label: str = Field(..., min_length=1, max_length=48)
    payload: str = Field(default="", max_length=64)
    color_slot: ColorSlot = "primary"

    @field_validator("from_id", "to_id", "label", "payload")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "packet_animation packet")


class PacketAnimationParams(BaseModel):
    title: str = Field(..., min_length=1, max_length=140)
    endpoints: list[PacketEndpoint] = Field(..., min_length=2, max_length=5)
    packets: list[PacketEvent] = Field(..., min_length=1, max_length=10)

    @field_validator("title")
    @classmethod
    def check_title(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "packet_animation.title")

    @model_validator(mode="after")
    def check_refs(self) -> "PacketAnimationParams":
        ids = set()
        for ep in self.endpoints:
            if ep.id in ids:
                raise ValueError(f"Duplicate endpoint id '{ep.id}'.")
            ids.add(ep.id)
        for pkt in self.packets:
            if pkt.from_id not in ids:
                raise ValueError(f"Packet references unknown endpoint '{pkt.from_id}'.")
            if pkt.to_id not in ids:
                raise ValueError(f"Packet references unknown endpoint '{pkt.to_id}'.")
        return self


class ComparisonColumn(BaseModel):
    heading: str = Field(..., min_length=1, max_length=80)
    points: list[str] = Field(..., min_length=1, max_length=6)

    @field_validator("heading")
    @classmethod
    def check_heading(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "comparison_scene heading")

    @field_validator("points")
    @classmethod
    def check_points(cls, items: list[str]) -> list[str]:
        cleaned = [assert_no_devanagari(p.strip(), "comparison_scene point") for p in items if p.strip()]
        if not cleaned:
            raise ValueError("Comparison column must have at least one non-empty point.")
        return cleaned


class ComparisonSceneParams(BaseModel):
    title: str = Field(..., min_length=1, max_length=140)
    left: ComparisonColumn
    right: ComparisonColumn
    verdict: str = Field(default="", max_length=160)

    @field_validator("title", "verdict")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "comparison_scene")


class TimelineEvent(BaseModel):
    date: str = Field(..., min_length=1, max_length=32)
    label: str = Field(..., min_length=1, max_length=60)
    detail: str = Field(default="", max_length=120)

    @field_validator("date", "label", "detail")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "timeline_scene event")


class TimelineSceneParams(BaseModel):
    title: str = Field(..., min_length=1, max_length=140)
    events: list[TimelineEvent] = Field(..., min_length=2, max_length=7)

    @field_validator("title")
    @classmethod
    def check_title(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "timeline_scene.title")


class SummaryTakeaway(BaseModel):
    title: str = Field(..., min_length=1, max_length=80)
    detail: str = Field(default="", max_length=180)

    @field_validator("title", "detail")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "summary_scene takeaway")


class SummarySceneParams(BaseModel):
    title: str = Field(..., min_length=1, max_length=140)
    subtitle: str = Field(default="", max_length=180)
    takeaways: list[SummaryTakeaway] = Field(..., min_length=1, max_length=6)
    cta: str = Field(default="", max_length=120)

    @field_validator("title", "subtitle", "cta")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "summary_scene")


TEMPLATE_PARAM_MODELS: dict[str, type[BaseModel]] = {
    "title_animation": TitleAnimationParams,
    "flow_diagram": FlowDiagramParams,
    "architecture_diagram": ArchitectureDiagramParams,
    "code_walkthrough": CodeWalkthroughParams,
    "step_by_step": StepByStepParams,
    "math_graph": MathGraphParams,
    "geometric_animation": GeometricAnimationParams,
    "terminal_simulation": TerminalSimulationParams,
    "packet_animation": PacketAnimationParams,
    "comparison_scene": ComparisonSceneParams,
    "timeline_scene": TimelineSceneParams,
    "summary_scene": SummarySceneParams,
}


def validate_template_params(template_id: str, params: dict) -> dict:
    if template_id not in TEMPLATE_PARAM_MODELS:
        from core.three_engine.schemas import (
            THREE_TEMPLATE_PARAM_MODELS,
            validate_three_template_params,
        )

        if template_id in THREE_TEMPLATE_PARAM_MODELS:
            return validate_three_template_params(template_id, params)
        allowed = sorted(set(TEMPLATE_PARAM_MODELS.keys()) | set(THREE_TEMPLATE_PARAM_MODELS.keys()))
        raise ValueError(
            f"Unknown template_id '{template_id}'. "
            f"Allowed templates: {', '.join(allowed)}."
        )
    if not isinstance(params, dict):
        raise ValueError("visual_config must be a JSON object.")
    _walk_no_devanagari(params)
    model_cls = TEMPLATE_PARAM_MODELS[template_id]
    try:
        validated = model_cls.model_validate(params)
    except ValidationError as exc:
        messages = []
        for err in exc.errors()[:6]:
            loc = ".".join(str(x) for x in err.get("loc", ())) or "visual_config"
            messages.append(f"{loc}: {err.get('msg')}")
        raise ValueError(f"Invalid parameters for '{template_id}': " + "; ".join(messages)) from exc
    return validated.model_dump()


class TransitionConfig(BaseModel):
    type: Literal["fade", "cut", "slide"] = "fade"
    duration_seconds: float = Field(default=0.4, ge=0.0, le=3.0)


class GeneratedStoryboardScene(BaseModel):
    scene_key: str = Field(default="", max_length=64)
    title: str = Field(..., min_length=2, max_length=240)
    narration: str = Field(..., min_length=10)
    visual_objective: str = Field(..., min_length=5, max_length=600)
    template_id: str
    visual_config: dict = Field(default_factory=dict)
    estimated_duration_seconds: float = Field(..., ge=3.0, le=180.0)
    transition: TransitionConfig = Field(default_factory=TransitionConfig)

    @field_validator("title", "visual_objective")
    @classmethod
    def check_english_on_screen(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty.")
        return assert_no_devanagari(cleaned, "on-screen field")

    @field_validator("narration")
    @classmethod
    def strip_narration(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Narration cannot be empty.")
        return cleaned

    @model_validator(mode="after")
    def validate_template_and_config(self) -> "GeneratedStoryboardScene":
        self.visual_config = validate_template_params(self.template_id, self.visual_config)
        return self


class GeneratedStoryboard(BaseModel):
    scenes: list[GeneratedStoryboardScene] = Field(..., min_length=1, max_length=60)


class SingleSceneRegeneration(BaseModel):
    scene: GeneratedStoryboardScene
