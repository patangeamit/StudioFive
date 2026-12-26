from __future__ import annotations

from manim import (
    Circle,
    Create,
    DOWN,
    Dot,
    FadeIn,
    Rectangle,
    Square,
    Triangle,
    UP,
    VGroup,
)
from core.manim_engine.base import BaseTemplate
from core.manim_engine.utils.helpers import (
    fit_inside,
    hold_and_finish,
    make_scene_header,
    make_text,
)


def _theme_color(theme, slot: str) -> str:
    if slot == "secondary":
        return theme.secondary_color
    if slot == "highlight":
        return theme.highlight_color
    return theme.primary_color


class GeometricAnimation(BaseTemplate):
    template_id = "geometric_animation"

    def render(self, scene) -> None:
        theme = self.theme
        cfg = self.scene_config
        title_str = str(cfg.get("title") or "Geometry")
        shapes = list(cfg.get("shapes") or [])
        annotation_str = str(cfg.get("annotation") or "").strip()

        header = make_scene_header(title_str, theme, eyebrow="GEOMETRY")
        elapsed = 0.0
        scene.play(FadeIn(header, shift=DOWN * 0.15), run_time=0.4)
        elapsed += 0.4

        built = []
        for item in shapes:
            kind = str(item.get("shape") or "circle")
            size = float(item.get("size", 1.2))
            x = float(item.get("x", 0.0))
            y = float(item.get("y", 0.0)) - 0.35
            label_str = str(item.get("label") or "").strip()
            color = _theme_color(theme, str(item.get("color_slot") or "primary"))

            if kind == "square":
                mob = Square(side_length=size, color=color, fill_color=color, fill_opacity=0.14, stroke_width=theme.stroke_width)
            elif kind == "rectangle":
                mob = Rectangle(width=size * 1.6, height=size, color=color, fill_color=color, fill_opacity=0.14, stroke_width=theme.stroke_width)
            elif kind == "triangle":
                mob = Triangle(color=color, fill_color=color, fill_opacity=0.14, stroke_width=theme.stroke_width).scale(size * 0.7)
            elif kind == "dot":
                mob = Dot(radius=min(0.35, max(0.1, size * 0.5)), color=color)
            else:
                mob = Circle(radius=size * 0.7, color=color, fill_color=color, fill_opacity=0.14, stroke_width=theme.stroke_width)

            mob.move_to([x, y, 0])
            grp = VGroup(mob)
            if label_str:
                lbl = make_text(label_str, theme, font_size=18, color=theme.text_color, weight="SEMIBOLD")
                if kind == "dot":
                    lbl.next_to(mob, UP, buff=0.18)
                else:
                    fit_inside(lbl, max_width=max(0.8, mob.width - 0.25), max_height=0.55)
                    lbl.move_to(mob.get_center())
                grp.add(lbl)
            built.append((mob, grp))

        all_mobs = [header]
        for mob, grp in built:
            if len(grp) == 2:
                scene.play(Create(mob), FadeIn(grp[1]), run_time=0.5)
            else:
                scene.play(Create(mob), run_time=0.45)
            elapsed += 0.5
            all_mobs.append(grp)

        if annotation_str:
            note = make_text(annotation_str, theme, font_size=18, color=theme.muted_text_color)
            fit_inside(note, max_width=11.5, max_height=0.6)
            note.to_edge(DOWN, buff=0.5)
            scene.play(FadeIn(note, shift=UP * 0.12), run_time=0.4)
            elapsed += 0.4
            all_mobs.append(note)

        hold_and_finish(scene, elapsed, self.render_config.target_duration_seconds, all_mobs)
