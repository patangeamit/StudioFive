from __future__ import annotations

from manim import Create, DOWN, FadeIn, Line, UP, VGroup, Write
from core.manim_engine.base import BaseTemplate
from core.manim_engine.utils.helpers import fit_inside, hold_and_finish, make_text, safe_wrap


class TitleAnimation(BaseTemplate):
    template_id = "title_animation"

    def render(self, scene) -> None:
        theme = self.theme
        cfg = self.scene_config
        title_str = str(cfg.get("title") or "Untitled Lesson")
        subtitle_str = str(cfg.get("subtitle") or "")
        eyebrow_str = str(cfg.get("eyebrow") or "")

        items = []
        elapsed = 0.0

        if eyebrow_str:
            eyebrow = make_text(
                eyebrow_str.upper(),
                theme,
                font_size=18,
                color=theme.primary_color,
                weight="BOLD",
            )
            items.append(eyebrow)

        title = make_text(
            safe_wrap(title_str, width=28),
            theme,
            font_size=54,
            color=theme.text_color,
            weight="BOLD",
        )
        items.append(title)

        accent_line = Line(
            [-2.2, 0, 0],
            [2.2, 0, 0],
            color=theme.highlight_color,
            stroke_width=theme.stroke_width * 1.1,
        )
        items.append(accent_line)

        if subtitle_str:
            subtitle = make_text(
                safe_wrap(subtitle_str, width=48),
                theme,
                font_size=26,
                color=theme.muted_text_color,
            )
            items.append(subtitle)

        group = VGroup(*items).arrange(DOWN, buff=0.35)
        fit_inside(group, max_width=12.0, max_height=5.8)
        group.move_to([0, 0, 0])

        if eyebrow_str:
            scene.play(FadeIn(eyebrow, shift=UP * 0.2), run_time=0.45)
            elapsed += 0.45

        scene.play(Write(title), run_time=0.9)
        elapsed += 0.9

        scene.play(Create(accent_line), run_time=0.45)
        elapsed += 0.45

        if subtitle_str:
            scene.play(FadeIn(subtitle, shift=UP * 0.15), run_time=0.55)
            elapsed += 0.55

        hold_and_finish(scene, elapsed, self.render_config.target_duration_seconds, [group])
