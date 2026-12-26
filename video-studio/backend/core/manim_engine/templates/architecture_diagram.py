from __future__ import annotations

from collections import defaultdict
from manim import DOWN, FadeIn, GrowArrow, RIGHT, UP, VGroup
from core.manim_engine.base import BaseTemplate
from core.manim_engine.utils.helpers import (
    fit_inside,
    hold_and_finish,
    make_card,
    make_connector,
    make_scene_header,
)


class ArchitectureDiagram(BaseTemplate):
    template_id = "architecture_diagram"

    def render(self, scene) -> None:
        theme = self.theme
        cfg = self.scene_config
        title_str = str(cfg.get("title") or "System Architecture")
        components = list(cfg.get("components") or [])
        connections = list(cfg.get("connections") or [])

        header = make_scene_header(title_str, theme, eyebrow="ARCHITECTURE")
        elapsed = 0.0
        scene.play(FadeIn(header, shift=DOWN * 0.15), run_time=0.45)
        elapsed += 0.45

        # Group components into vertical columns ordered by first-seen layer
        layers: dict[str, list[dict]] = defaultdict(list)
        layer_order: list[str] = []
        for comp in components:
            layer_name = str(comp.get("layer") or "service").strip() or "service"
            if layer_name not in layers:
                layer_order.append(layer_name)
            layers[layer_name].append(comp)

        layer_colors = [theme.primary_color, theme.secondary_color, theme.highlight_color]
        columns = []
        card_map = {}

        for l_idx, layer_name in enumerate(layer_order):
            col_cards = []
            accent = layer_colors[l_idx % len(layer_colors)]
            for comp in layers[layer_name]:
                card = make_card(
                    str(comp.get("label") or comp.get("id")),
                    theme,
                    description=str(comp.get("description") or ""),
                    badge=layer_name,
                    width=2.65,
                    height=1.4,
                    accent_color=accent,
                )
                card_map[str(comp["id"])] = card
                col_cards.append(card)
            columns.append(VGroup(*col_cards).arrange(DOWN, buff=0.5))

        diagram = VGroup(*columns).arrange(RIGHT, buff=1.15)
        fit_inside(diagram, max_width=12.4, max_height=5.2)
        diagram.shift(DOWN * 0.45)

        conn_groups = []
        for conn in connections:
            src = card_map.get(str(conn.get("from_id")))
            dst = card_map.get(str(conn.get("to_id")))
            if src is None or dst is None:
                continue
            conn_groups.append(
                make_connector(
                    src,
                    dst,
                    theme,
                    label=str(conn.get("label") or ""),
                    color=theme.primary_color,
                )
            )

        for col in columns:
            scene.play(FadeIn(col, shift=UP * 0.12), run_time=0.55)
            elapsed += 0.55

        for cg in conn_groups:
            if len(cg) == 2:
                scene.play(GrowArrow(cg[0]), FadeIn(cg[1]), run_time=0.4)
            else:
                scene.play(GrowArrow(cg[0]), run_time=0.4)
            elapsed += 0.4

        hold_and_finish(
            scene,
            elapsed,
            self.render_config.target_duration_seconds,
            [header, diagram, *conn_groups],
        )
