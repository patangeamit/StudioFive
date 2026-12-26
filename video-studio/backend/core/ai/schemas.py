from pydantic import BaseModel, Field, field_validator


class GeneratedScriptSection(BaseModel):
    title: str = Field(..., min_length=2, max_length=240)
    content: str = Field(
        ...,
        min_length=20,
        description="Spoken narration text for this section in the requested language.",
    )
    estimated_duration_seconds: float = Field(..., ge=5.0, le=900.0)
    key_concepts: list[str] = Field(default_factory=list, max_length=12)
    explanation_objectives: list[str] = Field(default_factory=list, max_length=8)

    @field_validator("title", "content")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("key_concepts", "explanation_objectives")
    @classmethod
    def clean_string_list(cls, items: list[str]) -> list[str]:
        return [item.strip() for item in items if isinstance(item, str) and item.strip()]


class GeneratedScript(BaseModel):
    sections: list[GeneratedScriptSection] = Field(..., min_length=1, max_length=30)


class SingleSectionRegeneration(BaseModel):
    section: GeneratedScriptSection
