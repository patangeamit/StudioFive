from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from core.manim_engine.themes.registry import ThemeDefinition


@dataclass(frozen=True)
class RenderConfig:
    target_duration_seconds: float = 10.0
    width: int = 854
    height: int = 480
    fps: int = 15
    quality: str = "preview"  # "preview" | "final"


class BaseTemplate(ABC):
    """Base interface for every Manim template registered in TEMPLATE_REGISTRY."""

    template_id: str

    def __init__(
        self,
        *,
        scene_config: dict,
        theme: ThemeDefinition,
        render_config: RenderConfig,
    ) -> None:
        self.scene_config = scene_config
        self.theme = theme
        self.render_config = render_config

    @abstractmethod
    def render(self, scene) -> None:
        """Render this template onto the shared Manim Scene instance."""
