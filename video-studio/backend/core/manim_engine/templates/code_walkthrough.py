from __future__ import annotations

from manim import DOWN, FadeIn, FadeOut, LEFT, RIGHT, RoundedRectangle, UP, VGroup
from core.manim_engine.base import BaseTemplate
from core.manim_engine.utils.helpers import (
    fit_inside,
    hold_and_finish,
    make_scene_header,
    make_text,
)


class CodeWalkthrough(BaseTemplate):
    template_id = "code_walkthrough"

    def render(self, scene) -> None:
        theme = self.theme
        cfg = self.scene_config
        title_str = str(cfg.get("title") or "Code Example")
        lang_str = str(cfg.get("language") or "code")
        code_str = str(cfg.get("code") or "")
        highlights = list(cfg.get("highlights") or [])

        header = make_scene_header(title_str, theme, eyebrow=f"CODE · {lang_str.upper()}")
        elapsed = 0.0
        scene.play(FadeIn(header, shift=DOWN * 0.15), run_time=0.4)
        elapsed += 0.4

        raw_lines = code_str.splitlines() or [""]
        num_width = len(str(len(raw_lines)))

        line_groups = []
        for idx, raw_line in enumerate(raw_lines, start=1):
            ln = make_text(
                str(idx).rjust(num_width),
                theme,
                font_size=18,
                color=theme.muted_text_color,
                mono=True,
            )
            code_txt = make_text(
                raw_line if raw_line else " ",
                theme,
                font_size=18,
                color=theme.text_color,
                mono=True,
            )
            row = VGroup(ln, code_txt).arrange(RIGHT, buff=0.35)
            line_groups.append(row)

        code_col = VGroup(*line_groups).arrange(DOWN, aligned_edge=LEFT, buff=0.14)
        panel_w = min(12.2, max(6.8, code_col.width + 1.0))
        panel_h = min(4.9, max(2.2, code_col.height + 0.8))

        panel = RoundedRectangle(
            width=panel_w,
            height=panel_h,
            corner_radius=0.16,
            fill_color=theme.surface_color,
            fill_opacity=0.98,
            stroke_color=theme.border_color,
            stroke_width=theme.stroke_width * 0.75,
        )
        fit_inside(code_col, max_width=panel_w - 0.7, max_height=panel_h - 0.6)
        code_col.move_to(panel.get_center())

        code_container = VGroup(panel, code_col).shift(DOWN * 0.55)
        scene.play(FadeIn(code_container), run_time=0.6)
        elapsed += 0.6

        if highlights:
            available = max(1.0, self.render_config.target_duration_seconds - elapsed - 0.6)
            step_time = max(0.7, available / len(highlights))
            active_box = None
            active_label = None

            for hl in highlights:
                l_start = max(1, min(len(line_groups), int(hl.get("line_start", 1))))
                l_end = max(l_start, min(len(line_groups), int(hl.get("line_end", l_start))))
                slice_grp = VGroup(*line_groups[l_start - 1 : l_end])

                hl_rect = RoundedRectangle(
                    width=panel.width - 0.36,
                    height=slice_grp.height + 0.16,
                    corner_radius=0.08,
                    fill_color=theme.highlight_color,
                    fill_opacity=0.14,
                    stroke_color=theme.highlight_color,
                    stroke_width=1.4,
                )
                hl_rect.move_to([panel.get_center()[0], slice_grp.get_center()[1], 0])

                lbl_str = str(hl.get("label") or "").strip()
                lbl_mob = None
                if lbl_str:
                    lbl_mob = make_text(
                        lbl_str,
                        theme,
                        font_size=16,
                        color=theme.highlight_color,
                        weight="SEMIBOLD",
                    )
                    lbl_mob.next_to(panel, UP, buff=0.18).align_to(panel, RIGHT)

                anims = [FadeIn(hl_rect)]
                if active_box is not None:
                    anims.append(FadeOut(active_box))
                if lbl_mob is not None:
                    anims.append(FadeIn(lbl_mob))
                if active_label is not None:
                    anims.append(FadeOut(active_label))

                scene.play(*anims, run_time=0.35)
                elapsed += 0.35
                wait_slice = max(0.3, step_time - 0.35)
                scene.wait(wait_slice)
                elapsed += wait_slice
                active_box = hl_rect
                active_label = lbl_mob

            fades = [header, code_container]
            if active_box is not None:
                fades.append(active_box)
            if active_label is not None:
                fades.append(active_label)
            hold_and_finish(scene, elapsed, self.render_config.target_duration_seconds, fades)
        else:
            hold_and_finish(
                scene, elapsed, self.render_config.target_duration_seconds, [header, code_container]
            )
