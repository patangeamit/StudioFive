from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class ThemeDefinition:
    id: str
    display_name: str
    description: str
    background_color: str
    primary_color: str
    secondary_color: str
    text_color: str
    muted_text_color: str
    highlight_color: str
    surface_color: str
    border_color: str
    font_family: str
    mono_font_family: str
    stroke_width: float
    spacing_unit: float
    animation_speed: float

    def to_dict(self) -> dict:
        return asdict(self)


THEME_REGISTRY: dict[str, ThemeDefinition] = {
    "three_blue_one_brown_dark": ThemeDefinition(
        id="three_blue_one_brown_dark",
        display_name="3Blue1Brown-Inspired Dark",
        description="Deep slate canvas with high-contrast mathematical blues, warm golds, and crisp line work.",
        background_color="#0D1117",
        primary_color="#58C4DD",
        secondary_color="#83C167",
        text_color="#F0F4F8",
        muted_text_color="#94A3B8",
        highlight_color="#F4D35E",
        surface_color="#161D27",
        border_color="#2A3545",
        font_family="Helvetica Neue",
        mono_font_family="Menlo",
        stroke_width=2.5,
        spacing_unit=0.6,
        animation_speed=1.0,
    ),
    "minimal_technical": ThemeDefinition(
        id="minimal_technical",
        display_name="Minimal Technical",
        description="Clean neutral charcoal studio style designed for architecture diagrams and code walkthroughs.",
        background_color="#121214",
        primary_color="#60A5FA",
        secondary_color="#A1A1AA",
        text_color="#F4F4F5",
        muted_text_color="#71717A",
        highlight_color="#34D399",
        surface_color="#1B1B1F",
        border_color="#2D2D33",
        font_family="Inter",
        mono_font_family="JetBrains Mono",
        stroke_width=2.0,
        spacing_unit=0.55,
        animation_speed=1.0,
    ),
    "cinematic_educational": ThemeDefinition(
        id="cinematic_educational",
        display_name="Cinematic Educational",
        description="Rich obsidian backdrop with restrained teal and amber accents for high-clarity storytelling.",
        background_color="#0B0E11",
        primary_color="#38BDF8",
        secondary_color="#CBD5E1",
        text_color="#F8FAFC",
        muted_text_color="#8A98A8",
        highlight_color="#F59E0B",
        surface_color="#141920",
        border_color="#26303D",
        font_family="SF Pro Display",
        mono_font_family="SF Mono",
        stroke_width=2.8,
        spacing_unit=0.65,
        animation_speed=0.9,
    ),
}


def list_themes() -> list[dict]:
    return [theme.to_dict() for theme in THEME_REGISTRY.values()]
