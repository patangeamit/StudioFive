from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _cli_render(spec_path: Path) -> None:
    """Entrypoint executed inside a fresh subprocess to render one Manim scene."""
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    # Late imports so the Django backend never imports Manim unless rendering
    from manim import Scene, config
    from core.manim_engine.base import RenderConfig
    from core.manim_engine.schemas import validate_template_params
    from core.manim_engine.templates import TEMPLATE_REGISTRY
    from core.manim_engine.themes.registry import THEME_REGISTRY

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    template_id = str(spec["template_id"])
    theme_id = str(spec["theme_id"])
    scene_config = validate_template_params(template_id, spec["visual_config"])
    theme = THEME_REGISTRY.get(theme_id)
    if theme is None:
        raise ValueError(f"Unknown theme '{theme_id}'.")

    template_cls = TEMPLATE_REGISTRY.get(template_id)
    if template_cls is None:
        raise ValueError(f"Template '{template_id}' is not registered in TEMPLATE_REGISTRY.")

    output_mp4 = Path(spec["output_path"]).resolve()
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    media_dir = Path(spec["media_dir"]).resolve()
    media_dir.mkdir(parents=True, exist_ok=True)

    render_cfg = RenderConfig(
        target_duration_seconds=max(3.0, float(spec.get("duration_seconds", 10.0))),
        width=int(spec.get("width", 854)),
        height=int(spec.get("height", 480)),
        fps=int(spec.get("fps", 15)),
        quality=str(spec.get("quality", "preview")),
    )

    config.media_dir = str(media_dir)
    config.video_dir = str(output_mp4.parent)
    config.output_file = output_mp4.stem
    config.format = "mp4"
    config.pixel_width = render_cfg.width
    config.pixel_height = render_cfg.height
    config.frame_rate = render_cfg.fps
    config.background_color = theme.background_color
    config.disable_caching = True
    config.flush_cache = True
    config.progress_bar = "none"
    config.verbosity = "WARNING"

    class StudioTemplateScene(Scene):
        def construct(self):
            self.camera.background_color = theme.background_color
            tpl = template_cls(
                scene_config=scene_config,
                theme=theme,
                render_config=render_cfg,
            )
            tpl.render(self)

    scene_instance = StudioTemplateScene()
    scene_instance.render()

    # Locate the produced MP4 (Manim writes to output_file.mp4 under video_dir)
    expected = output_mp4.parent / f"{output_mp4.stem}.mp4"
    if not expected.exists() or expected.stat().st_size == 0:
        raise RuntimeError(f"Manim completed without creating expected output file: {expected}")


def render_scene_subprocess(
    *,
    template_id: str,
    visual_config: dict,
    theme_id: str,
    output_path: Path,
    duration_seconds: float,
    width: int = 854,
    height: int = 480,
    fps: int = 15,
    quality: str = "preview",
    timeout_seconds: float = 180.0,
    is_cancelled: Callable[[], bool] | None = None,
) -> Path:
    """Run Manim inside an isolated subprocess (no shell=True) with timeout & cancellation."""
    output_path = Path(output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="studio_manim_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        spec_file = tmp_path / "render_spec.json"
        media_dir = tmp_path / "media"
        spec_file.write_text(
            json.dumps(
                {
                    "template_id": template_id,
                    "visual_config": visual_config,
                    "theme_id": theme_id,
                    "output_path": str(output_path),
                    "media_dir": str(media_dir),
                    "duration_seconds": duration_seconds,
                    "width": width,
                    "height": height,
                    "fps": fps,
                    "quality": quality,
                }
            ),
            encoding="utf-8",
        )

        env = os.environ.copy()
        env["PYTHONPATH"] = str(BACKEND_DIR) + (
            os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
        )

        log_file = tmp_path / "manim.log"
        with open(log_file, "w+", encoding="utf-8") as log_fh:
            proc = subprocess.Popen(
                [sys.executable, str(Path(__file__).resolve()), str(spec_file)],
                stdout=log_fh,
                stderr=subprocess.STDOUT,
                text=True,
                env=env,
            )

            deadline = time.monotonic() + timeout_seconds
            while proc.poll() is None:
                if is_cancelled and is_cancelled():
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                    raise InterruptedError("Manim render cancelled by user.")
                if time.monotonic() > deadline:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                    log_fh.seek(0)
                    err_tail = log_fh.read()[-1500:]
                    raise TimeoutError(
                        f"Manim render timed out after {int(timeout_seconds)}s.\n{err_tail}"
                    )
                time.sleep(0.25)

            log_fh.seek(0)
            combined_log = log_fh.read()

        if proc.returncode != 0:
            err_tail = combined_log.strip()[-1500:]
            raise RuntimeError(f"Manim exited with code {proc.returncode}:\n{err_tail}")

    if not output_path.exists() or output_path.stat().st_size == 0:
        raise RuntimeError(f"Rendered video file is missing or empty: {output_path}")

    return output_path


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python runner.py <render_spec.json>")
    _cli_render(Path(sys.argv[1]))
