from __future__ import annotations

from manim import Circle, DOWN, FadeIn, LEFT, RIGHT, RoundedRectangle, UP, VGroup
from core.manim_engine.base import BaseTemplate
from core.manim_engine.utils.helpers import (
    fit_inside,
    hold_and_finish,
    make_scene_header,
    make_text,
    safe_wrap,
)


class StepByStep(BaseTemplate):
    template_id = "step_by_step"

    def render(self, scene) -> None:
        theme = self.theme
        cfg = self.scene_config
        title_str = str(cfg.get("title") or "Key Steps")
        steps = list(cfg.get("steps") or [])

        header = make_scene_header(title_str, theme, eyebrow="STEP BY STEP")
        elapsed = 0.0
        scene.play(FadeIn(header, shift=DOWN * 0.15), run_time=0.4)
        elapsed += 0.4

        rows = []
        for idx, step in enumerate(steps, start=1):
            badge_circle = Circle(
                radius=0.28,
                fill_color=theme.primary_color,
                fill_opacity=0.18,
                stroke_color=theme.primary_color,
                stroke_width=2.0,
            )
            num_txt = make_text(
                str(idx),
                theme,
                font_size=18,
                color=theme.primary_color,
                weight="BOLD",
                mono=True,
            ).move_to(badge_circle.get_center())
            badge = VGroup(badge_circle, num_txt)

            s_title = make_text(
                safe_wrap(str(step.get("title") or f"Step {idx}"), width=46),
                theme,
                font_size=24,
                color=theme.text_color,
                weight="SEMIBOLD",
            )
            detail_str = str(step.get("detail") or "").strip()
            text_items = [s_title]
            if detail_str:
                text_items.append(
                    make_text(
                        safe_wrap(detail_str, width=68),
                        theme,
                        font_size=16,
                        color=theme.muted_text_color,
                    )
                )
            text_col = VGroup(*text_items).arrange(DOWN, aligned_edge=LEFT, buff=0.08)
            inner = VGroup(badge, text_col).arrange(RIGHT, buff=0.35)

            card_bg = RoundedRectangle(
                width=max(9.8, inner.width + 0.7),
                height=max(0.95, inner.height + 0.34),
                corner_radius=0.12,
                fill_color=theme.surface_color,
                fill_opacity=0.92,
                stroke_color=theme.border_color,
                stroke_width=theme.stroke_width * 0.65,
            )
            inner.move_to(card_bg.get_center()).align_to(card_bg, LEFT).shift(RIGHT * 0.32)
            rows.append(VGroup(card_bg, inner))

        list_grp = VGroup(*rows).arrange(DOWN, aligned_edge=LEFT, buff=0.24)
        fit_inside(list_grp, max_width=12.2, max_height=5.2)
        list_grp.shift(DOWN * 0.5)

        per_item = max(
            0.45,
            min(1.5, (self.render_config.target_duration_seconds - 1.2) / max(1, len(rows))),
        )
        for row in rows:
            scene.play(FadeIn(row, shift=UP * 0.12), run_time=0.4)
            elapsed += 0.4
            wait_step = max(0.15, per_item - 0.4)
            scene.wait(wait_step)
            elapsed += wait_step

        hold_and_finish(scene, elapsed, self.render_config.target_duration_seconds, [header, list_grp])
