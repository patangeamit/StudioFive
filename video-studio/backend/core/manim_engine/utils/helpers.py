from __future__ import annotations

import textwrap
from manim import (
    Arrow,
    DOWN,
    LEFT,
    RIGHT,
    RoundedRectangle,
    Text,
    UP,
    VGroup,
    FadeOut,
)
from core.manim_engine.themes.registry import ThemeDefinition

MAX_CONTENT_WIDTH = 12.2
MAX_CONTENT_HEIGHT = 5.4


def safe_wrap(text: str, width: int = 40) -> str:
    cleaned = (text or "").strip()
    if not cleaned:
        return ""
    return "\n".join(textwrap.wrap(cleaned, width=width) or [cleaned])


def make_text(
    content: str,
    theme: ThemeDefinition,
    *,
    font_size: int = 28,
    color: str | None = None,
    weight: str = "NORMAL",
    mono: bool = False,
    line_spacing: float = 1.15,
) -> Text:
    family = theme.mono_font_family if mono else theme.font_family
    return Text(
        content,
        font=family,
        font_size=font_size,
        color=color or theme.text_color,
        weight=weight,
        line_spacing=line_spacing,
    )


def fit_inside(mobject, max_width: float = MAX_CONTENT_WIDTH, max_height: float = MAX_CONTENT_HEIGHT):
    if mobject.width > max_width and mobject.width > 0:
        mobject.scale_to_fit_width(max_width)
    if mobject.height > max_height and mobject.height > 0:
        mobject.scale_to_fit_height(max_height)
    return mobject


def make_scene_header(title: str, theme: ThemeDefinition, *, eyebrow: str = "") -> VGroup:
    items = []
    if eyebrow:
        eye = make_text(
            eyebrow.upper(),
            theme,
            font_size=14,
            color=theme.primary_color,
            weight="BOLD",
        )
        items.append(eye)
    heading = make_text(
        title,
        theme,
        font_size=34,
        color=theme.text_color,
        weight="SEMIBOLD",
    )
    items.append(heading)
    header = VGroup(*items).arrange(DOWN, aligned_edge=LEFT, buff=0.14)
    fit_inside(header, max_width=12.4, max_height=1.2)
    header.to_edge(UP, buff=0.45).to_edge(LEFT, buff=0.75)
    return header


def make_card(
    label: str,
    theme: ThemeDefinition,
    *,
    description: str = "",
    badge: str = "",
    width: float = 2.8,
    height: float = 1.5,
    accent_color: str | None = None,
) -> VGroup:
    stroke_col = accent_color or theme.border_color
    rect = RoundedRectangle(
        width=width,
        height=height,
        corner_radius=0.14,
        fill_color=theme.surface_color,
        fill_opacity=0.96,
        stroke_color=stroke_col,
        stroke_width=theme.stroke_width * 0.75,
    )

    content_items = []
    if badge:
        badge_txt = make_text(
            badge.upper(),
            theme,
            font_size=11,
            color=accent_color or theme.primary_color,
            weight="BOLD",
        )
        content_items.append(badge_txt)

    lbl = make_text(
        safe_wrap(label, width=18),
        theme,
        font_size=22,
        color=theme.text_color,
        weight="SEMIBOLD",
    )
    content_items.append(lbl)

    if description:
        desc = make_text(
            safe_wrap(description, width=22),
            theme,
            font_size=14,
            color=theme.muted_text_color,
        )
        content_items.append(desc)

    group = VGroup(*content_items).arrange(DOWN, buff=0.1)
    fit_inside(group, max_width=width - 0.36, max_height=height - 0.3)
    group.move_to(rect.get_center())
    return VGroup(rect, group)


def make_connector(
    start_mobj,
    end_mobj,
    theme: ThemeDefinition,
    *,
    label: str = "",
    color: str | None = None,
) -> VGroup:
    arrow_color = color or theme.primary_color
    start_pt = start_mobj.get_center()
    end_pt = end_mobj.get_center()
    dx = end_pt[0] - start_pt[0]
    dy = end_pt[1] - start_pt[1]

    if abs(dx) >= abs(dy):
        p1 = start_mobj.get_right() if dx >= 0 else start_mobj.get_left()
        p2 = end_mobj.get_left() if dx >= 0 else end_mobj.get_right()
    else:
        p1 = start_mobj.get_bottom() if dy <= 0 else start_mobj.get_top()
        p2 = end_mobj.get_top() if dy <= 0 else end_mobj.get_bottom()

    arrow = Arrow(
        p1,
        p2,
        buff=0.08,
        color=arrow_color,
        stroke_width=theme.stroke_width * 0.9,
        max_tip_length_to_length_ratio=0.18,
    )
    if not label:
        return VGroup(arrow)

    lbl = make_text(label, theme, font_size=13, color=theme.highlight_color)
    lbl.move_to(arrow.get_center() + UP * 0.24)
    return VGroup(arrow, lbl)


def hold_and_finish(scene, elapsed: float, target_duration: float, mobjects_to_fade=None) -> None:
    outro_time = 0.4 if mobjects_to_fade else 0.0
    remaining = max(0.25, target_duration - elapsed - outro_time)
    scene.wait(remaining)
    if mobjects_to_fade:
        scene.play(*[FadeOut(m) for m in mobjects_to_fade], run_time=outro_time)
