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


class SummaryScene(BaseTemplate):
    template_id = "summary_scene"

    def render(self, scene) -> None:
        theme = self.theme
        cfg = self.scene_config
        title_str = str(cfg.get("title") or "Key Takeaways")
        subtitle_str = str(cfg.get("subtitle") or "").strip()
        takeaways = list(cfg.get("takeaways") or [])
        cta_str = str(cfg.get("cta") or "").strip()

        header = make_scene_header(title_str, theme, eyebrow="SUMMARY")
        elapsed = 0.0
        scene.play(FadeIn(header, shift=DOWN * 0.15), run_time=0.4)
        elapsed += 0.4

        all_mobs = [header]
        if subtitle_str:
            sub = make_text(subtitle_str, theme, font_size=20, color=theme.muted_text_color)
            sub.next_to(header, DOWN, buff=0.18).align_to(header, LEFT)
            scene.play(FadeIn(sub), run_time=0.35)
            elapsed += 0.35
            all_mobs.append(sub)

        cards = []
        accents = [theme.primary_color, theme.secondary_color, theme.highlight_color]
        for idx, item in enumerate(takeaways):
            accent = accents[idx % len(accents)]
            bar = RoundedRectangle(
                width=0.1,
                height=0.82,
                corner_radius=0.05,
                fill_color=accent,
                fill_opacity=1.0,
                stroke_width=0,
            )
            t_title = make_text(
                safe_wrap(str(item.get("title") or f"Point {idx + 1}"), width=30),
                theme,
                font_size=22,
                color=theme.text_color,
                weight="SEMIBOLD",
            )
            t_detail = str(item.get("detail") or "").strip()
            txt_items = [t_title]
            if t_detail:
                txt_items.append(
                    make_text(
                        safe_wrap(t_detail, width=54),
                        theme,
                        font_size=15,
                        color=theme.muted_text_color,
                    )
                )
            txt_col = VGroup(*txt_items).arrange(DOWN, aligned_edge=LEFT, buff=0.06)
            inner = VGroup(bar, txt_col).arrange(RIGHT, buff=0.28)
            bg = RoundedRectangle(
                width=max(10.2, inner.width + 0.65),
                height=max(1.0, inner.height + 0.32),
                corner_radius=0.12,
                fill_color=theme.surface_color,
                fill_opacity=0.95,
                stroke_color=theme.border_color,
                stroke_width=1.4,
            )
            inner.move_to(bg.get_center()).align_to(bg, LEFT).shift(RIGHT * 0.25)
            cards.append(VGroup(bg, inner))

        col = VGroup(*cards).arrange(DOWN, buff=0.22)
        fit_inside(col, max_width=12.0, max_height=4.0)
        col.shift(DOWN * (0.45 if subtitle_str else 0.35))

        for card in cards:
            scene.play(FadeIn(card, shift=UP * 0.12), run_time=0.45)
            elapsed += 0.45
        all_mobs.append(col)

        if cta_str:
            cta = make_text(cta_str, theme, font_size=18, color=theme.highlight_color, weight="SEMIBOLD")
            fit_inside(cta, max_width=11.0, max_height=0.55)
            cta.to_edge(DOWN, buff=0.45)
            scene.play(FadeIn(cta, shift=UP * 0.1), run_time=0.4)
            elapsed += 0.4
            all_mobs.append(cta)

        hold_and_finish(scene, elapsed, self.render_config.target_duration_seconds, all_mobs)
