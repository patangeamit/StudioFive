from .architecture_diagram import ArchitectureDiagram
from .code_walkthrough import CodeWalkthrough
from .comparison_scene import ComparisonScene
from .flow_diagram import FlowDiagram
from .geometric_animation import GeometricAnimation
from .math_graph import MathGraph
from .packet_animation import PacketAnimation
from .step_by_step import StepByStep
from .summary_scene import SummaryScene
from .terminal_simulation import TerminalSimulation
from .timeline_scene import TimelineScene
from .title_animation import TitleAnimation

TEMPLATE_REGISTRY = {
    "title_animation": TitleAnimation,
    "flow_diagram": FlowDiagram,
    "architecture_diagram": ArchitectureDiagram,
    "code_walkthrough": CodeWalkthrough,
    "step_by_step": StepByStep,
    "math_graph": MathGraph,
    "geometric_animation": GeometricAnimation,
    "terminal_simulation": TerminalSimulation,
    "packet_animation": PacketAnimation,
    "comparison_scene": ComparisonScene,
    "timeline_scene": TimelineScene,
    "summary_scene": SummaryScene,
}

__all__ = [
    "ArchitectureDiagram",
    "CodeWalkthrough",
    "ComparisonScene",
    "FlowDiagram",
    "GeometricAnimation",
    "MathGraph",
    "PacketAnimation",
    "StepByStep",
    "SummaryScene",
    "TEMPLATE_REGISTRY",
    "TerminalSimulation",
    "TimelineScene",
    "TitleAnimation",
]
