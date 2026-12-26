from __future__ import annotations

from manim import DOWN, FadeIn, LEFT, RIGHT, RoundedRectangle, UP, VGroup
from core.manim_engine.base import BaseTemplate
from core.manim_engine.utils.helpers import (
    fit_inside,
    hold_and_finish,
    make_scene_header,
    make_text,
    safe_wrap,
)


class ComparisonScene(BaseTemplate):
    template_id = "comparison_scene"

    def _build_column(self, col_data: dict, accent: str) -> VGroup:
        theme = self.theme
        heading_str = str(col_data.get("heading") or "Option")
        points = list(col_data.get("points") or [])

        card_w, card_h = 5.65, 4.15
        bg = RoundedRectangle(
            width=card_w,
            height=card_h,
            corner_radius=0.16,
            fill_color=theme.surface_color,
            fill_opacity=0.96,
            stroke_color=accent,
            stroke_width=theme.stroke_width * 0.85,
        )
        head = make_text(heading_str, theme, font_size=26, color=accent, weight="BOLD")
        items = [head]
        for pt in points:
            bullet = make_text(
                f"•  {safe_wrap(str(pt), width=36)}",
                theme,
                font_size=18,
                color=theme.text_color,
            )
            items.append(bullet)

        inner = VGroup(*items).arrange(DOWN, aligned_edge=LEFT, buff=0.28)
        fit_inside(inner, max_width=card_w - 0.7, max_height=card_h - 0.6)
        inner.move_to(bg.get_center()).align_to(bg, LEFT).shift(RIGHT * 0.35).align_to(bg, UP).shift(DOWN * 0.38)
        return VGroup(bg, inner)

    def render(self, scene) -> None:
        theme = self.theme
        cfg = self.scene_config
        title_str = str(cfg.get("title") or "Comparison")
        left_data = dict(cfg.get("left") or {})
        right_data = dict(cfg.get("right") or {})
        verdict_str = str(cfg.get("verdict") or "").strip()

        header = make_scene_header(title_str, theme, eyebrow="COMPARISON")
        elapsed = 0.0
        scene.play(FadeIn(header, shift=DOWN * 0.15), run_time=0.4)
        elapsed += 0.4

        left_col = self._build_column(left_data, theme.primary_color)
        right_col = self._build_column(right_data, theme.highlight_color)
        pair = VGroup(left_col, right_col).arrange(RIGHT, buff=0.75)
        fit_inside(pair, max_width=12.2, max_height=4.3)
        pair.shift(DOWN * (0.25 if verdict_str else 0.5))

        scene.play(FadeIn(left_col, shift=RIGHT * 0.2), run_time=0.55)
        elapsed += 0.55
        scene.play(FadeIn(right_col, shift=LEFT * 0.2), run_time=0.55)
        elapsed += 0.55

        all_mobs = [header, pair]
        if verdict_str:
            v_txt = make_text(
                safe_wrap(verdict_str, width=78),
                theme,
                font_size=17,
                color=theme.secondary_color,
                weight="SEMIBOLD",
            )
            v_bg = RoundedRectangle(
                width=min(12.2, v_txt.width + 0.7),
                height=max(0.62, v_txt.height + 0.26),
                corner_radius=0.12,
                fill_color=theme.surface_color,
                fill_opacity=0.95,
                stroke_color=theme.secondary_color,
                stroke_width=1.4,
            )
            v_txt.move_to(v_bg.get_center())
            verdict = VGroup(v_bg, v_txt).to_edge(DOWN, buff=0.42)
            scene.play(FadeIn(verdict, shift=UP * 0.12), run_time=0.45)
            elapsed += 0.45
            all_mobs.append(verdict)

        hold_and_finish(scene, elapsed, self.render_config.target_duration_seconds, all_mobs)
