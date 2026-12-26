from __future__ import annotations

from manim import (
    DOWN,
    FadeIn,
    FadeOut,
    Line,
    RIGHT,
    RoundedRectangle,
    UP,
    VGroup,
)
from core.manim_engine.base import BaseTemplate
from core.manim_engine.utils.helpers import (
    fit_inside,
    hold_and_finish,
    make_card,
    make_scene_header,
    make_text,
)


def _theme_color(theme, slot: str) -> str:
    if slot == "secondary":
        return theme.secondary_color
    if slot == "highlight":
        return theme.highlight_color
    return theme.primary_color


class PacketAnimation(BaseTemplate):
    template_id = "packet_animation"

    def render(self, scene) -> None:
        theme = self.theme
        cfg = self.scene_config
        title_str = str(cfg.get("title") or "Packet Flow")
        endpoints = list(cfg.get("endpoints") or [])
        packets = list(cfg.get("packets") or [])

        header = make_scene_header(title_str, theme, eyebrow="NETWORK PACKETS")
        elapsed = 0.0
        scene.play(FadeIn(header, shift=DOWN * 0.15), run_time=0.4)
        elapsed += 0.4

        ep_cards = []
        ep_map = {}
        for idx, ep in enumerate(endpoints):
            accent = theme.primary_color if idx % 2 == 0 else theme.secondary_color
            card = make_card(
                str(ep.get("label") or ep.get("id")),
                theme,
                badge=str(ep.get("role") or "node"),
                width=2.2,
                height=1.05,
                accent_color=accent,
            )
            ep_cards.append(card)
            ep_map[str(ep["id"])] = card

        row = VGroup(*ep_cards).arrange(RIGHT, buff=max(1.2, 6.8 / max(1, len(ep_cards))))
        fit_inside(row, max_width=12.0, max_height=1.3)
        row.shift(UP * 1.45)

        lanes = []
        for card in ep_cards:
            x_pos = card.get_center()[0]
            lane = Line(
                [x_pos, row.get_bottom()[1] - 0.12, 0],
                [x_pos, -3.1, 0],
                color=theme.border_color,
                stroke_width=1.8,
            )
            lanes.append(lane)

        scene.play(FadeIn(row), *[FadeIn(l) for l in lanes], run_time=0.55)
        elapsed += 0.55

        all_mobs = [header, row, *lanes]
        lane_top = row.get_bottom()[1] - 0.55
        lane_bottom = -2.8
        n_pkts = max(1, len(packets))
        y_step = min(0.95, (lane_top - lane_bottom) / n_pkts)

        for idx, pkt in enumerate(packets):
            src = ep_map.get(str(pkt.get("from_id")))
            dst = ep_map.get(str(pkt.get("to_id")))
            if src is None or dst is None:
                continue

            y_pos = lane_top - idx * y_step
            x1 = src.get_center()[0]
            x2 = dst.get_center()[0]
            color = _theme_color(theme, str(pkt.get("color_slot") or "primary"))
            label_str = str(pkt.get("label") or "packet")
            payload_str = str(pkt.get("payload") or "").strip()

            track = Line([x1, y_pos, 0], [x2, y_pos, 0], color=theme.border_color, stroke_width=1.4)
            pill_txt = make_text(
                f"{label_str}" + (f" · {payload_str}" if payload_str else ""),
                theme,
                font_size=13,
                color=theme.background_color,
                weight="BOLD",
                mono=True,
            )
            pill_bg = RoundedRectangle(
                width=max(1.4, pill_txt.width + 0.34),
                height=0.38,
                corner_radius=0.19,
                fill_color=color,
                fill_opacity=0.95,
                stroke_width=0,
            )
            pill_txt.move_to(pill_bg.get_center())
            pill = VGroup(pill_bg, pill_txt).move_to([x1, y_pos, 0])

            mid_lbl = make_text(label_str, theme, font_size=14, color=color, weight="SEMIBOLD")
            mid_lbl.move_to([(x1 + x2) / 2, y_pos + 0.28, 0])

            scene.play(FadeIn(track), FadeIn(pill), run_time=0.22)
            scene.play(pill.animate.move_to([x2, y_pos, 0]), run_time=0.65)
            scene.play(FadeOut(pill), FadeIn(mid_lbl), run_time=0.22)
            elapsed += 1.09
            all_mobs.extend([track, mid_lbl])

        hold_and_finish(scene, elapsed, self.render_config.target_duration_seconds, all_mobs)
