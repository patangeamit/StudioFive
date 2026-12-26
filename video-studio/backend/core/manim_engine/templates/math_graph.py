from __future__ import annotations

import ast
import math
import operator
from manim import Axes, Create, DOWN, FadeIn, LEFT, RIGHT, UP, VGroup
from core.manim_engine.base import BaseTemplate
from core.manim_engine.utils.helpers import (
    fit_inside,
    hold_and_finish,
    make_scene_header,
    make_text,
)

_SAFE_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}
_SAFE_UNARY = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}
_SAFE_FUNCS = {
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "exp": math.exp,
    "log": math.log,
    "sqrt": math.sqrt,
    "abs": abs,
}
_SAFE_CONSTS = {"pi": math.pi, "e": math.e}


def _safe_eval_expr(expr: str, x_val: float) -> float:
    """Safely evaluate a math expression using a strict AST whitelist (never eval())."""
    tree = ast.parse(expr.replace("^", "**"), mode="eval")

    def _eval(node):
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id == "x":
                return x_val
            if node.id in _SAFE_CONSTS:
                return _SAFE_CONSTS[node.id]
            raise ValueError(f"Unsupported identifier '{node.id}' in expression.")
        if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_BINOPS:
            return _SAFE_BINOPS[type(node.op)](_eval(node.left), _eval(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_UNARY:
            return _SAFE_UNARY[type(node.op)](_eval(node.operand))
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in _SAFE_FUNCS
            and len(node.args) == 1
        ):
            return float(_SAFE_FUNCS[node.func.id](_eval(node.args[0])))
        raise ValueError(f"Unsupported syntax in math expression: {expr!r}")

    return float(_eval(tree))


def _theme_color(theme, slot: str) -> str:
    if slot == "secondary":
        return theme.secondary_color
    if slot == "highlight":
        return theme.highlight_color
    return theme.primary_color


class MathGraph(BaseTemplate):
    template_id = "math_graph"

    def render(self, scene) -> None:
        theme = self.theme
        cfg = self.scene_config
        title_str = str(cfg.get("title") or "Mathematical Graph")
        x_min, x_max = float(cfg.get("x_min", -4)), float(cfg.get("x_max", 4))
        y_min, y_max = float(cfg.get("y_min", -3)), float(cfg.get("y_max", 5))
        x_label_str = str(cfg.get("x_label") or "x")
        y_label_str = str(cfg.get("y_label") or "f(x)")
        curves = list(cfg.get("curves") or [])

        header = make_scene_header(title_str, theme, eyebrow="MATH GRAPH")
        elapsed = 0.0
        scene.play(FadeIn(header, shift=DOWN * 0.15), run_time=0.4)
        elapsed += 0.4

        x_step = max(0.5, round((x_max - x_min) / 6, 1))
        y_step = max(0.5, round((y_max - y_min) / 5, 1))
        axes = Axes(
            x_range=[x_min, x_max, x_step],
            y_range=[y_min, y_max, y_step],
            x_length=9.2,
            y_length=4.5,
            axis_config={
                "color": theme.muted_text_color,
                "stroke_width": theme.stroke_width * 0.7,
                "include_tip": True,
                "tip_length": 0.18,
            },
        )
        axes.shift(DOWN * 0.55 + LEFT * 0.4)

        x_lbl = make_text(x_label_str, theme, font_size=18, color=theme.text_color)
        x_lbl.next_to(axes.x_axis, RIGHT, buff=0.18)
        y_lbl = make_text(y_label_str, theme, font_size=18, color=theme.text_color)
        y_lbl.next_to(axes.y_axis, UP, buff=0.18)

        scene.play(Create(axes), FadeIn(x_lbl), FadeIn(y_lbl), run_time=0.65)
        elapsed += 0.65

        legend_items = []
        plotted = []
        eps = max(1e-3, (x_max - x_min) * 0.005)
        for curve in curves:
            expr = str(curve.get("expression") or "x")
            label = str(curve.get("label") or expr)
            color = _theme_color(theme, str(curve.get("color_slot") or "primary"))

            def _make_fn(e_str: str):
                def _fn(x: float) -> float:
                    val = _safe_eval_expr(e_str, float(x))
                    return max(y_min - 0.5, min(y_max + 0.5, val))
                return _fn

            try:
                graph = axes.plot(
                    _make_fn(expr),
                    x_range=[x_min + eps, x_max - eps],
                    color=color,
                    stroke_width=theme.stroke_width * 1.2,
                )
            except Exception:
                continue

            plotted.append(graph)
            lbl_mob = make_text(f"— {label}", theme, font_size=16, color=color, weight="SEMIBOLD")
            legend_items.append(lbl_mob)
            scene.play(Create(graph), run_time=0.7)
            elapsed += 0.7

        all_mobs = [header, axes, x_lbl, y_lbl, *plotted]
        if legend_items:
            legend = VGroup(*legend_items).arrange(DOWN, aligned_edge=LEFT, buff=0.18)
            fit_inside(legend, max_width=2.6, max_height=3.0)
            legend.to_edge(RIGHT, buff=0.65).shift(UP * 0.6)
            scene.play(FadeIn(legend), run_time=0.35)
            elapsed += 0.35
            all_mobs.append(legend)

        hold_and_finish(scene, elapsed, self.render_config.target_duration_seconds, all_mobs)
