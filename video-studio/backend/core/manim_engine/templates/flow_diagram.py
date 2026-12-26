from __future__ import annotations

from manim import DOWN, FadeIn, GrowArrow, RIGHT, UP, VGroup
from core.manim_engine.base import BaseTemplate
from core.manim_engine.utils.helpers import (
    fit_inside,
    hold_and_finish,
    make_card,
    make_connector,
    make_scene_header,
)


class FlowDiagram(BaseTemplate):
    template_id = "flow_diagram"

    def render(self, scene) -> None:
        theme = self.theme
        cfg = self.scene_config
        title_str = str(cfg.get("title") or "Process Flow")
        direction = str(cfg.get("direction") or "horizontal")
        nodes = list(cfg.get("nodes") or [])

        header = make_scene_header(title_str, theme, eyebrow="FLOW DIAGRAM")
        elapsed = 0.0
        scene.play(FadeIn(header, shift=DOWN * 0.15), run_time=0.45)
        elapsed += 0.45

        cards = []
        for idx, node in enumerate(nodes):
            accent = theme.primary_color if idx % 2 == 0 else theme.secondary_color
            card = make_card(
                str(node.get("label") or f"Step {idx + 1}"),
                theme,
                description=str(node.get("description") or ""),
                badge=f"{idx + 1}",
                width=2.8 if direction == "horizontal" else 6.0,
                height=1.65 if direction == "horizontal" else 1.15,
                accent_color=accent,
            )
            cards.append(card)

        arrange_dir = RIGHT if direction == "horizontal" else DOWN
        buff = 0.85 if direction == "horizontal" else 0.65
        node_group = VGroup(*cards).arrange(arrange_dir, buff=buff)
        fit_inside(node_group, max_width=12.4, max_height=5.0)
        node_group.shift(DOWN * 0.45)

        connectors = []
        for i in range(len(cards) - 1):
            connectors.append(make_connector(cards[i], cards[i + 1], theme))

        all_mobs = [header, node_group, *connectors]
        per_step = max(
            0.35,
            min(0.9, (self.render_config.target_duration_seconds - 1.5) / max(1, len(cards))),
        )
        for idx, card in enumerate(cards):
            scene.play(FadeIn(card, shift=UP * 0.12), run_time=per_step)
            elapsed += per_step
            if idx < len(connectors):
                scene.play(GrowArrow(connectors[idx][0]), run_time=0.35)
                elapsed += 0.35

        hold_and_finish(scene, elapsed, self.render_config.target_duration_seconds, all_mobs)
