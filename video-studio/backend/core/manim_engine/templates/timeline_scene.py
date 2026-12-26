from __future__ import annotations

from manim import Create, DOWN, Dot, FadeIn, Line, UP, VGroup
from core.manim_engine.base import BaseTemplate
from core.manim_engine.utils.helpers import (
    fit_inside,
    hold_and_finish,
    make_scene_header,
    make_text,
    safe_wrap,
)


class TimelineScene(BaseTemplate):
    template_id = "timeline_scene"

    def render(self, scene) -> None:
        theme = self.theme
        cfg = self.scene_config
        title_str = str(cfg.get("title") or "Timeline")
        events = list(cfg.get("events") or [])

        header = make_scene_header(title_str, theme, eyebrow="TIMELINE")
        elapsed = 0.0
        scene.play(FadeIn(header, shift=DOWN * 0.15), run_time=0.4)
        elapsed += 0.4

        axis_y = -0.35
        axis_line = Line([-5.4, axis_y, 0], [5.4, axis_y, 0], color=theme.border_color, stroke_width=theme.stroke_width * 1.1)
        scene.play(Create(axis_line), run_time=0.55)
        elapsed += 0.55

        n = max(2, len(events))
        span = 9.4
        start_x = -span / 2
        step_x = span / (n - 1)

        all_mobs = [header, axis_line]
        for idx, ev in enumerate(events):
            x = start_x + idx * step_x
            above = idx % 2 == 0
            accent = theme.primary_color if above else theme.highlight_color

            dot = Dot(point=[x, axis_y, 0], radius=0.14, color=accent)
            stem = Line(
                [x, axis_y, 0],
                [x, axis_y + (0.75 if above else -0.75), 0],
                color=accent,
                stroke_width=1.8,
            )

            date_txt = make_text(str(ev.get("date") or ""), theme, font_size=16, color=accent, weight="BOLD", mono=True)
            lbl_txt = make_text(safe_wrap(str(ev.get("label") or ""), width=18), theme, font_size=18, color=theme.text_color, weight="SEMIBOLD")
            detail_str = str(ev.get("detail") or "").strip()
            parts = [date_txt, lbl_txt]
            if detail_str:
                parts.append(make_text(safe_wrap(detail_str, width=20), theme, font_size=13, color=theme.muted_text_color))

            card_txt = VGroup(*parts).arrange(DOWN, buff=0.08)
            fit_inside(card_txt, max_width=2.6, max_height=1.5)
            card_txt.next_to(stem, UP if above else DOWN, buff=0.18)

            ev_grp = VGroup(stem, dot, card_txt)
            scene.play(FadeIn(ev_grp, shift=(UP if above else DOWN) * 0.12), run_time=0.5)
            elapsed += 0.5
            all_mobs.append(ev_grp)

        hold_and_finish(scene, elapsed, self.render_config.target_duration_seconds, all_mobs)
