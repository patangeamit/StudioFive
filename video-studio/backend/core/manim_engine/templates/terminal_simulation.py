from __future__ import annotations

from manim import Circle, DOWN, FadeIn, LEFT, RIGHT, RoundedRectangle, UP, VGroup
from core.manim_engine.base import BaseTemplate
from core.manim_engine.utils.helpers import (
    fit_inside,
    hold_and_finish,
    make_scene_header,
    make_text,
)


class TerminalSimulation(BaseTemplate):
    template_id = "terminal_simulation"

    def render(self, scene) -> None:
        theme = self.theme
        cfg = self.scene_config
        title_str = str(cfg.get("title") or "Terminal Session")
        prompt_str = str(cfg.get("prompt") or "$").strip() or "$"
        commands = list(cfg.get("commands") or [])

        header = make_scene_header(title_str, theme, eyebrow="TERMINAL")
        elapsed = 0.0
        scene.play(FadeIn(header, shift=DOWN * 0.15), run_time=0.4)
        elapsed += 0.4

        win_w, win_h = 11.8, 4.9
        window = RoundedRectangle(
            width=win_w,
            height=win_h,
            corner_radius=0.16,
            fill_color=theme.surface_color,
            fill_opacity=0.98,
            stroke_color=theme.border_color,
            stroke_width=theme.stroke_width * 0.75,
        ).shift(DOWN * 0.5)

        titlebar = RoundedRectangle(
            width=win_w,
            height=0.52,
            corner_radius=0.14,
            fill_color=theme.background_color,
            fill_opacity=0.85,
            stroke_color=theme.border_color,
            stroke_width=1.0,
        ).move_to(window.get_top() + DOWN * 0.26)

        dots = VGroup(
            Circle(radius=0.075, fill_color=theme.highlight_color, fill_opacity=0.85, stroke_width=0),
            Circle(radius=0.075, fill_color=theme.secondary_color, fill_opacity=0.85, stroke_width=0),
            Circle(radius=0.075, fill_color=theme.primary_color, fill_opacity=0.85, stroke_width=0),
        ).arrange(RIGHT, buff=0.12).move_to(titlebar.get_left() + RIGHT * 0.55)

        chrome = VGroup(window, titlebar, dots)
        scene.play(FadeIn(chrome), run_time=0.45)
        elapsed += 0.45

        line_groups = []
        for entry in commands:
            cmd_txt = str(entry.get("command") or "").strip()
            out_txt = str(entry.get("output") or "").rstrip()
            prompt_mob = make_text(prompt_str, theme, font_size=16, color=theme.primary_color, mono=True, weight="BOLD")
            cmd_mob = make_text(cmd_txt, theme, font_size=16, color=theme.text_color, mono=True)
            cmd_row = VGroup(prompt_mob, cmd_mob).arrange(RIGHT, buff=0.2)
            block = [cmd_row]
            for raw_line in out_txt.splitlines():
                out_mob = make_text(
                    raw_line if raw_line else " ",
                    theme,
                    font_size=15,
                    color=theme.secondary_color,
                    mono=True,
                )
                block.append(out_mob)
            out_grp = (
                VGroup(*block[1:]).arrange(DOWN, aligned_edge=LEFT, buff=0.09)
                if len(block) > 1
                else None
            )
            line_groups.append((cmd_row, out_grp))

        stacked = VGroup(*[VGroup(c, o).arrange(DOWN, aligned_edge=LEFT, buff=0.1) if o else c for c, o in line_groups])
        stacked.arrange(DOWN, aligned_edge=LEFT, buff=0.34)
        fit_inside(stacked, max_width=win_w - 0.85, max_height=win_h - 1.05)
        stacked.move_to(window.get_center() + DOWN * 0.2).align_to(window, LEFT).shift(RIGHT * 0.42)

        for cmd_row, out_grp in line_groups:
            scene.play(FadeIn(cmd_row, shift=RIGHT * 0.08), run_time=0.45)
            elapsed += 0.45
            if out_grp is not None:
                scene.wait(0.2)
                elapsed += 0.2
                scene.play(FadeIn(out_grp), run_time=0.35)
                elapsed += 0.35

        hold_and_finish(scene, elapsed, self.render_config.target_duration_seconds, [header, chrome, stacked])
