from dataclasses import asdict, dataclass
from .schemas import (
    ArchitectureDiagramParams,
    CodeWalkthroughParams,
    ComparisonSceneParams,
    FlowDiagramParams,
    GeometricAnimationParams,
    MathGraphParams,
    PacketAnimationParams,
    StepByStepParams,
    SummarySceneParams,
    TerminalSimulationParams,
    TimelineSceneParams,
    TitleAnimationParams,
)


@dataclass(frozen=True)
class TemplateSpec:
    id: str
    display_name: str
    description: str
    category: str
    implemented: bool
    planned_phase: int
    on_screen_language: str
    parameter_schema: dict
    defaults: dict

    def to_dict(self) -> dict:
        return asdict(self)


TEMPLATE_SPECS: dict[str, TemplateSpec] = {
    "title_animation": TemplateSpec(
        id="title_animation",
        display_name="Title Animation",
        description="Opening or chapter title card with subtitle, section label, and subtle geometric framing.",
        category="Intro / Chapter",
        implemented=True,
        planned_phase=4,
        on_screen_language="en",
        parameter_schema=TitleAnimationParams.model_json_schema(),
        defaults={"title": "Lesson Title", "subtitle": "", "eyebrow": "CHAPTER 1"},
    ),
    "flow_diagram": TemplateSpec(
        id="flow_diagram",
        display_name="Flow Diagram",
        description="Sequential process steps connected with animated directional arrows and concise labels.",
        category="Process",
        implemented=True,
        planned_phase=4,
        on_screen_language="en",
        parameter_schema=FlowDiagramParams.model_json_schema(),
        defaults={
            "title": "Process Flow",
            "direction": "horizontal",
            "nodes": [
                {"id": "step_1", "label": "Input", "description": "Receive request"},
                {"id": "step_2", "label": "Process", "description": "Transform data"},
            ],
        },
    ),
    "architecture_diagram": TemplateSpec(
        id="architecture_diagram",
        display_name="Architecture Diagram",
        description="Layered system components with typed connections highlighting request or data flow.",
        category="Systems",
        implemented=True,
        planned_phase=4,
        on_screen_language="en",
        parameter_schema=ArchitectureDiagramParams.model_json_schema(),
        defaults={
            "title": "System Architecture",
            "components": [
                {"id": "client", "label": "Client", "layer": "edge", "description": ""},
                {"id": "api", "label": "API Server", "layer": "service", "description": ""},
            ],
            "connections": [
                {"from_id": "client", "to_id": "api", "label": "HTTP"},
            ],
        },
    ),
    "code_walkthrough": TemplateSpec(
        id="code_walkthrough",
        display_name="Code Walkthrough",
        description="Syntax-styled code block with animated line highlights and technical callout annotations.",
        category="Engineering",
        implemented=True,
        planned_phase=4,
        on_screen_language="en",
        parameter_schema=CodeWalkthroughParams.model_json_schema(),
        defaults={
            "title": "Code Example",
            "language": "python",
            "code": "def handle_request(req):\n    return {'ok': True}\n",
            "highlights": [{"line_start": 1, "line_end": 2, "label": "Handler"}],
        },
    ),
    "step_by_step": TemplateSpec(
        id="step_by_step",
        display_name="Step-by-Step Explanation",
        description="Progressive reveal of numbered points with active-step emphasis and clean visual pacing.",
        category="Concept",
        implemented=True,
        planned_phase=4,
        on_screen_language="en",
        parameter_schema=StepByStepParams.model_json_schema(),
        defaults={
            "title": "Key Steps",
            "steps": [
                {"title": "First concept", "detail": "Explain why it matters."},
                {"title": "Second concept", "detail": "Show how it connects."},
            ],
        },
    ),
    "math_graph": TemplateSpec(
        id="math_graph",
        display_name="Mathematical Graph",
        description="Coordinate axes with smoothly plotted curves evaluated safely via AST math expressions.",
        category="Math",
        implemented=True,
        planned_phase=4,
        on_screen_language="en",
        parameter_schema=MathGraphParams.model_json_schema(),
        defaults={
            "title": "Time Complexity Growth",
            "x_min": 0,
            "x_max": 6,
            "y_min": 0,
            "y_max": 12,
            "x_label": "n",
            "y_label": "ops",
            "curves": [
                {"label": "O(log n)", "expression": "log(x + 1)", "color_slot": "secondary"},
                {"label": "O(n^2)", "expression": "0.35 * x**2", "color_slot": "highlight"},
            ],
        },
    ),
    "geometric_animation": TemplateSpec(
        id="geometric_animation",
        display_name="Geometric Animation",
        description="Composed geometric primitives with animated drawing, labels, and optional takeaway note.",
        category="Math",
        implemented=True,
        planned_phase=4,
        on_screen_language="en",
        parameter_schema=GeometricAnimationParams.model_json_schema(),
        defaults={
            "title": "Spatial Decomposition",
            "shapes": [
                {"shape": "circle", "label": "Set A", "x": -1.4, "y": 0.0, "size": 1.3, "color_slot": "primary"},
                {"shape": "circle", "label": "Set B", "x": 1.4, "y": 0.0, "size": 1.3, "color_slot": "secondary"},
                {"shape": "dot", "label": "Focus", "x": 0.0, "y": 0.0, "size": 0.25, "color_slot": "highlight"},
            ],
            "annotation": "Visualizing overlap and shared state",
        },
    ),
    "terminal_simulation": TemplateSpec(
        id="terminal_simulation",
        display_name="Terminal Simulation",
        description="Dark macOS-style shell window animating typed commands and crisp stdout output lines.",
        category="Engineering",
        implemented=True,
        planned_phase=4,
        on_screen_language="en",
        parameter_schema=TerminalSimulationParams.model_json_schema(),
        defaults={
            "title": "Inspecting Query Plan",
            "prompt": "$",
            "commands": [
                {"command": "psql -c \"EXPLAIN SELECT * FROM users WHERE email = 'a@b.com';\"", "output": "Index Scan using idx_users_email on users\n  (cost=0.29..8.30 rows=1 width=128)"},
                {"command": "curl -s http://127.0.0.1:8000/api/health/", "output": "{\"status\": \"ok\", \"db\": \"wal\"}"},
            ],
        },
    ),
    "packet_animation": TemplateSpec(
        id="packet_animation",
        display_name="Packet Animation",
        description="Network endpoints connected by message lanes with animated packets traveling between them.",
        category="Systems",
        implemented=True,
        planned_phase=4,
        on_screen_language="en",
        parameter_schema=PacketAnimationParams.model_json_schema(),
        defaults={
            "title": "TCP / QUIC Handshake",
            "endpoints": [
                {"id": "client", "label": "Client", "role": "Browser"},
                {"id": "server", "label": "Server", "role": "Edge API"},
            ],
            "packets": [
                {"from_id": "client", "to_id": "server", "label": "ClientHello", "payload": "TLS 1.3", "color_slot": "primary"},
                {"from_id": "server", "to_id": "client", "label": "ServerHello", "payload": "ACK + Keys", "color_slot": "secondary"},
                {"from_id": "client", "to_id": "server", "label": "GET /data", "payload": "Stream #1", "color_slot": "highlight"},
            ],
        },
    ),
    "comparison_scene": TemplateSpec(
        id="comparison_scene",
        display_name="Comparison Scene",
        description="Side-by-side structured comparison cards with optional bottom verdict banner.",
        category="Concept",
        implemented=True,
        planned_phase=4,
        on_screen_language="en",
        parameter_schema=ComparisonSceneParams.model_json_schema(),
        defaults={
            "title": "REST vs gRPC",
            "left": {
                "heading": "REST / JSON",
                "points": ["Human-readable payloads", "Native browser support", "Easy caching over HTTP"],
            },
            "right": {
                "heading": "gRPC / Protobuf",
                "points": ["Compact binary framing", "Bi-directional streaming", "Strict generated contracts"],
            },
            "verdict": "Use REST for public APIs; gRPC for high-throughput internal services.",
        },
    ),
    "timeline_scene": TemplateSpec(
        id="timeline_scene",
        display_name="Timeline",
        description="Horizontal chronological milestone track with animated nodes, dates, and descriptions.",
        category="Concept",
        implemented=True,
        planned_phase=4,
        on_screen_language="en",
        parameter_schema=TimelineSceneParams.model_json_schema(),
        defaults={
            "title": "Evolution of HTTP",
            "events": [
                {"date": "1997", "label": "HTTP/1.1", "detail": "Persistent connections"},
                {"date": "2015", "label": "HTTP/2", "detail": "Binary multiplexing"},
                {"date": "2022", "label": "HTTP/3", "detail": "QUIC over UDP"},
            ],
        },
    ),
    "summary_scene": TemplateSpec(
        id="summary_scene",
        display_name="Summary & Takeaways",
        description="Clean closing recap cards with highlighted key takeaways and optional call to action.",
        category="Outro / Recap",
        implemented=True,
        planned_phase=4,
        on_screen_language="en",
        parameter_schema=SummarySceneParams.model_json_schema(),
        defaults={
            "title": "Key Takeaways",
            "subtitle": "Remember these three principles",
            "takeaways": [
                {"title": "Measure first", "detail": "Profile bottlenecks before optimizing."},
                {"title": "Pick the right index", "detail": "Match index structure to query patterns."},
                {"title": "Keep latency bounded", "detail": "Design around tail latency, not averages."},
            ],
            "cta": "Next lesson: Caching strategies at scale",
        },
    ),
}


def list_templates() -> list[dict]:
    return [spec.to_dict() for spec in TEMPLATE_SPECS.values()]


def get_template(template_id: str) -> dict | None:
    spec = TEMPLATE_SPECS.get(template_id)
    return spec.to_dict() if spec else None
