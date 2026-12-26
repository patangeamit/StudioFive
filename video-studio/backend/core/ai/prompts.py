from __future__ import annotations

import json
from apps.projects.models import Project
from apps.scripts.models import ScriptSection
from .schemas import GeneratedScript, SingleSectionRegeneration


def _language_guidance(language: str) -> str:
    if language == "hindi":
        return (
            "Write narration in clear, natural conversational Hindi (Devanagari is fine for "
            "narration), preserving standard English technical terms (API, HTTP, latency, "
            "database index, thread, etc.) where appropriate. Keep ALL section titles, "
            "key_concepts, and explanation_objectives in concise English because on-screen "
            "Manim visuals are English-only."
        )
    return (
        "Write narration in natural Hinglish (Roman script mixing Hindi and English, the way "
        "Indian software engineers explain concepts verbally), preserving English technical "
        "terminology naturally. Keep ALL section titles, key_concepts, and "
        "explanation_objectives in concise English because on-screen Manim visuals are "
        "English-only."
    )


def build_script_system_prompt() -> str:
    return (
        "You are a senior technical educator and scriptwriter creating tightly paced "
        "educational videos.\n"
        "Rules:\n"
        "- No fluff, no fake enthusiasm, no generic 'welcome back to my channel' intros.\n"
        "- Be technically accurate, structured, and easy to follow visually.\n"
        "- On-screen visuals will NEVER use Devanagari; titles, key_concepts, and "
        "explanation_objectives MUST be in English.\n"
        "- Never output Python code, Manim code, or markdown outside the requested JSON.\n"
        "- Respond strictly with a single valid JSON object matching the requested schema."
    )


def build_full_script_prompt(project: Project, extra_instructions: str = "") -> str:
    target_minutes = round(project.target_duration_seconds / 60, 1)
    schema_hint = json.dumps(GeneratedScript.model_json_schema(), indent=2)

    combined_notes = "\n".join(
        part.strip()
        for part in [project.additional_instructions, extra_instructions]
        if part and part.strip()
    )

    return (
        f"Create a complete educational video script divided into logical sections.\n\n"
        f"Title: {project.title}\n"
        f"Topic context: {project.description or 'Cover core mechanics clearly.'}\n"
        f"Target total duration: {project.target_duration_seconds} seconds (~{target_minutes} min)\n"
        f"Audience: {project.audience}\n"
        f"Technical depth: {project.technical_depth}\n"
        f"Narration language: {project.language}\n"
        f"Language rules: {_language_guidance(project.language)}\n"
        + (f"Additional instructions:\n{combined_notes}\n" if combined_notes else "")
        + f"\nThe sum of estimated_duration_seconds across sections should be close to "
        f"{project.target_duration_seconds} seconds.\n\n"
        f"Return ONLY valid JSON conforming to this JSON Schema:\n{schema_hint}"
    )


def build_section_regen_prompt(
    project: Project,
    target_section: ScriptSection,
    all_sections: list[ScriptSection],
    extra_instructions: str = "",
) -> str:
    outline = "\n".join(
        f"{idx + 1}. {sec.title} ({int(sec.estimated_duration_seconds)}s)"
        + ("  <-- REGENERATE THIS SECTION" if sec.id == target_section.id else "")
        for idx, sec in enumerate(all_sections)
    )
    schema_hint = json.dumps(SingleSectionRegeneration.model_json_schema(), indent=2)

    return (
        f"Regenerate ONLY the marked section of this educational video script while keeping "
        f"continuity with the surrounding outline.\n\n"
        f"Project title: {project.title}\n"
        f"Audience: {project.audience} | Depth: {project.technical_depth}\n"
        f"Narration language: {project.language}\n"
        f"Language rules: {_language_guidance(project.language)}\n\n"
        f"Current outline:\n{outline}\n\n"
        f"Existing section to replace:\n"
        f"Title: {target_section.title}\n"
        f"Estimated duration: {target_section.estimated_duration_seconds}s\n"
        f"Previous narration:\n{target_section.content}\n\n"
        + (f"User guidance:\n{extra_instructions.strip()}\n\n" if extra_instructions.strip() else "")
        + f"Return ONLY valid JSON conforming to this JSON Schema:\n{schema_hint}"
    )


def build_repair_prompt(original_prompt: str, invalid_output: str, error_summary: str) -> str:
    return (
        f"Your previous output failed JSON/schema validation.\n\n"
        f"Validation errors:\n{error_summary}\n\n"
        f"Previous output:\n{invalid_output[:4000]}\n\n"
        f"Fix ALL errors and return ONLY the corrected valid JSON object matching the schema "
        f"from the original task below:\n\n{original_prompt}"
    )
