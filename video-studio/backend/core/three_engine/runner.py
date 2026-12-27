from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Callable
from .themes import THREE_THEME_REGISTRY
from .schemas import validate_three_template_params

REPO_ROOT = Path(__file__).resolve().parents[3]
THREE_RENDERER_DIR = REPO_ROOT / "services" / "three-renderer"
THREE_RENDER_SCRIPT = THREE_RENDERER_DIR / "render.mjs"
THREE_BUNDLE_HTML = THREE_RENDERER_DIR / "dist" / "render3d.html"

BROWSER_CANDIDATES = [
    os.environ.get("STUDIO_CHROME_PATH", ""),
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
]


def find_headless_browser() -> str | None:
    for candidate in BROWSER_CANDIDATES:
        if candidate and Path(candidate).exists():
            return candidate
    for bin_name in ("microsoft-edge", "google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(bin_name)
        if found:
            return found
    return None


def probe_three_renderer() -> dict:
    node_path = shutil.which("node")
    ffmpeg_path = shutil.which("ffmpeg")
    browser_path = find_headless_browser()
    playwright_ok = (THREE_RENDERER_DIR / "node_modules" / "playwright-core").exists()
    bundle_ready = THREE_BUNDLE_HTML.exists()
    available = bool(
        node_path
        and ffmpeg_path
        and browser_path
        and playwright_ok
        and bundle_ready
        and THREE_RENDER_SCRIPT.exists()
    )
    version = None
    if node_path:
        try:
            proc = subprocess.run(
                [node_path, "--version"],
                capture_output=True,
                text=True,
                timeout=4,
                check=False,
            )
            if proc.returncode == 0:
                version = f"node {proc.stdout.strip()}"
        except (OSError, subprocess.SubprocessError):
            version = None

    return {
        "name": "three_voxel",
        "available": available,
        "path": str(THREE_RENDER_SCRIPT) if THREE_RENDER_SCRIPT.exists() else None,
        "version": version,
        "browser_path": browser_path,
        "bundle_ready": bundle_ready,
        "playwright_installed": playwright_ok,
    }


def render_three_scene_subprocess(
    *,
    template_id: str,
    visual_config: dict,
    theme_id: str,
    output_path: Path,
    duration_seconds: float,
    width: int = 540,
    height: int = 960,
    fps: int = 30,
    quality: str = "preview",
    timeout_seconds: float = 240.0,
    is_cancelled: Callable[[], bool] | None = None,
) -> Path:
    """Render one Three.js voxel 3D scene deterministically via headless Edge + FFmpeg."""
    if theme_id not in THREE_THEME_REGISTRY:
        raise ValueError(f"Unknown 3D theme '{theme_id}'.")
    validated = validate_three_template_params(template_id, visual_config)
    theme = THREE_THEME_REGISTRY[theme_id].to_dict()

    node_path = shutil.which("node")
    if not node_path:
        raise RuntimeError("Node.js is required to run the 3D voxel renderer.")
    browser_path = find_headless_browser()
    if not browser_path:
        raise RuntimeError(
            "No Chromium-compatible browser found (checked Microsoft Edge / Chrome). "
            "Set STUDIO_CHROME_PATH to your browser executable."
        )
    if not THREE_BUNDLE_HTML.exists():
        raise RuntimeError(
            f"3D renderer bundle not built yet ({THREE_BUNDLE_HTML}). "
            "Run `npm --prefix frontend run build:3d`."
        )

    output_path = Path(output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="studio_three_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        spec_file = tmp_path / "render_spec.json"
        log_file = tmp_path / "three_render.log"
        spec_file.write_text(
            json.dumps(
                {
                    "template_id": template_id,
                    "visual_config": validated,
                    "theme": theme,
                    "output_path": str(output_path),
                    "bundle_html": str(THREE_BUNDLE_HTML.resolve()),
                    "browser_path": browser_path,
                    "duration_seconds": max(3.0, float(duration_seconds)),
                    "width": int(width),
                    "height": int(height),
                    "fps": int(fps),
                    "quality": quality,
                }
            ),
            encoding="utf-8",
        )

        with open(log_file, "wb") as log_fh:
            proc = subprocess.Popen(
                [node_path, str(THREE_RENDER_SCRIPT), str(spec_file)],
                cwd=str(THREE_RENDERER_DIR),
                stdout=log_fh,
                stderr=subprocess.STDOUT,
            )
            deadline = time.monotonic() + timeout_seconds
            while proc.poll() is None:
                if is_cancelled and is_cancelled():
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                    raise InterruptedError("3D render cancelled by user.")
                if time.monotonic() > deadline:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                    raise TimeoutError(f"3D render timed out after {int(timeout_seconds)}s.")
                time.sleep(0.25)

        if proc.returncode != 0:
            err_tail = log_file.read_text(encoding="utf-8", errors="replace")[-2000:]
            raise RuntimeError(
                f"3D renderer failed (exit {proc.returncode}):\n{err_tail.strip()}"
            )

    if not output_path.exists() or output_path.stat().st_size == 0:
        raise RuntimeError(f"3D renderer finished without producing output MP4: {output_path}")
    return output_path
