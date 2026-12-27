from __future__ import annotations

import json
from apps.projects.models import Project
from apps.scripts.models import ScriptSection
from apps.storyboards.models import StoryboardScene
from core.manim_engine.registry import list_templates
from core.manim_engine.schemas import GeneratedStoryboard, SingleSceneRegeneration
from core.three_engine.registry import list_three_templates


def _template_catalog_text(engine: str = "2d") -> str:
    items = list_three_templates() if engine == "3d" else list_templates()
    catalog = []
    for tpl in items:
        catalog.append(
            {
                "template_id": tpl["id"],
                "description": tpl["description"],
                "visual_config_schema": tpl["parameter_schema"],
            }
        )
    return json.dumps(catalog, indent=2)


def build_storyboard_system_prompt(engine: str = "2d") -> str:
    label = "3D voxel tech explainer" if engine == "3d" else "Manim"
    return (
        f"You are a technical video director converting an approved educational script "
        f"into a structured {label} storyboard.\n"
        "Strict rules:\n"
        "- Choose template_id ONLY from the provided registered template library. Never invent new template IDs.\n"
        "- Populate visual_config strictly according to the chosen template's JSON schema.\n"
        "- On-screen visuals NEVER use Devanagari: title, visual_objective, and ALL strings inside "
        "visual_config MUST be concise English/Latin text.\n"
        "- Only narration uses the project's narration language (Hindi/Hinglish preserving English technical terms).\n"
        "- Keep scene durations realistic (3 to 180 seconds; typically 10 to 35 seconds per visual beat).\n"
        "- Ensure every connection/link from_id and to_id matches a declared node/component id.\n"
        "- Never output Python/JS code or markdown prose outside the requested JSON.\n"
        "- Respond strictly with a single valid JSON object matching the schema."
    )


def build_full_storyboard_prompt(
    project: Project,
    sections: list[ScriptSection],
    extra_instructions: str = "",
) -> str:
    engine = getattr(project, "render_engine", "2d") or "2d"
    script_text = "\n\n".join(
        f"Section {idx + 1}: {s.title} (~{int(s.estimated_duration_seconds)}s)\n"
        f"Narration:\n{s.content}\n"
        f"Key concepts: {', '.join(s.key_concepts) if s.key_concepts else 'none'}"
        for idx, s in enumerate(sections)
    )
    schema_hint = json.dumps(GeneratedStoryboard.model_json_schema(), indent=2)

    return (
        f"Convert the approved script below into an ordered sequence of storyboard scenes.\n\n"
        f"Project title: {project.title}\n"
        f"Render engine: {'3D Voxel Explainer' if engine == '3d' else '2D Manim'}\n"
        f"Narration language: {project.language}\n"
        f"Audience: {project.audience} | Depth: {project.technical_depth}\n"
        f"Visual theme: {project.theme_id}\n"
        f"Target duration: {project.target_duration_seconds}s\n"
        + (f"Extra guidance:\n{extra_instructions.strip()}\n" if extra_instructions.strip() else "")
        + f"\n### APPROVED SCRIPT\n{script_text}\n\n"
        f"### REGISTERED TEMPLATE LIBRARY (use ONLY these template_id values)\n"
        f"{_template_catalog_text(engine)}\n\n"
        f"### OUTPUT JSON SCHEMA\n{schema_hint}"
    )


def build_scene_regen_prompt(
    project: Project,
    target_scene: StoryboardScene,
    all_scenes: list[StoryboardScene],
    extra_instructions: str = "",
) -> str:
    engine = getattr(project, "render_engine", "2d") or "2d"
    outline = "\n".join(
        f"{idx + 1}. [{s.template_id}] {s.title} ({int(s.estimated_duration_seconds)}s)"
        + ("  <-- REGENERATE THIS SCENE" if s.id == target_scene.id else "")
        for idx, s in enumerate(all_scenes)
    )
    schema_hint = json.dumps(SingleSceneRegeneration.model_json_schema(), indent=2)

    return (
        f"Regenerate ONLY the marked storyboard scene while preserving flow with surrounding scenes.\n\n"
        f"Project title: {project.title}\n"
        f"Render engine: {'3D Voxel Explainer' if engine == '3d' else '2D Manim'}\n"
        f"Narration language: {project.language}\n"
        f"Visual theme: {project.theme_id}\n\n"
        f"Current storyboard outline:\n{outline}\n\n"
        f"Existing scene to replace:\n"
        f"Title: {target_scene.title}\n"
        f"Template: {target_scene.template_id}\n"
        f"Narration: {target_scene.narration}\n"
        f"Visual objective: {target_scene.visual_objective}\n"
        f"Visual config: {json.dumps(target_scene.visual_config)}\n\n"
        + (f"User guidance:\n{extra_instructions.strip()}\n\n" if extra_instructions.strip() else "")
        + f"### REGISTERED TEMPLATE LIBRARY\n{_template_catalog_text(engine)}\n\n"
        f"### OUTPUT JSON SCHEMA\n{schema_hint}"
    )
