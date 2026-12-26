from pathlib import Path
from django.conf import settings


class PathTraversalError(ValueError):
    """Raised when a resolved storage path escapes the allowed project directory."""


def resolve_storage_path(*parts: str, project_id: str | None = None) -> Path:
    """Safely resolve a path strictly inside STUDIO_STORAGE_DIR (or a project subdir)."""
    base = Path(settings.STUDIO_STORAGE_DIR).resolve()
    if project_id is not None:
        if "/" in project_id or "\\" in project_id or ".." in project_id:
            raise PathTraversalError("Invalid project identifier")
        base = (base / str(project_id)).resolve()

    candidate = base.joinpath(*parts).resolve()
    try:
        candidate.relative_to(base)
    except ValueError as exc:
        raise PathTraversalError("Path escapes allowed storage boundary") from exc

    return candidate
