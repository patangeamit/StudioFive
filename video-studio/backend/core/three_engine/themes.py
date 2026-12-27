from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class ThreeThemeDefinition:
    id: str
    display_name: str
    description: str
    engine: str
    background_color: str
    surface_color: str
    border_color: str
    grid_color: str
    primary_color: str
    secondary_color: str
    accent_color: str
    highlight_color: str
    danger_color: str
    success_color: str
    text_color: str
    muted_text_color: str
    font_family: str
    mono_font_family: str
    stroke_width: float
    spacing_unit: float
    animation_speed: float

    def to_dict(self) -> dict:
        return asdict(self)


THREE_THEME_REGISTRY: dict[str, ThreeThemeDefinition] = {
    "cyber_explainer_dark": ThreeThemeDefinition(
        id="cyber_explainer_dark",
        display_name="Cyber Explainer Dark",
        description="Matte #08090C canvas with hot pink headings, golden API labels, purple voxel bots, and cyan telemetry.",
        engine="3d",
        background_color="#08090C",
        surface_color="#161920",
        border_color="#2A2F3A",
        grid_color="#191D26",
        primary_color="#F472B6",
        secondary_color="#8B5CF6",
        accent_color="#38BDF8",
        highlight_color="#FACC15",
        danger_color="#F43F5E",
        success_color="#22C55E",
        text_color="#F8FAFC",
        muted_text_color="#94A3B8",
        font_family="Inter",
        mono_font_family="SF Mono",
        stroke_width=2.0,
        spacing_unit=0.5,
        animation_speed=1.0,
    ),
    "voxel_midnight_blue": ThreeThemeDefinition(
        id="voxel_midnight_blue",
        display_name="Voxel Midnight Blue",
        description="Deep slate navy studio with electric cyan links, emerald data nodes, and crisp warm amber callouts.",
        engine="3d",
        background_color="#070B14",
        surface_color="#111A2B",
        border_color="#24324D",
        grid_color="#162238",
        primary_color="#38BDF8",
        secondary_color="#818CF8",
        accent_color="#2DD4BF",
        highlight_color="#FBBF24",
        danger_color="#FB7185",
        success_color="#34D399",
        text_color="#F1F5F9",
        muted_text_color="#94A3B8",
        font_family="Inter",
        mono_font_family="SF Mono",
        stroke_width=2.0,
        spacing_unit=0.5,
        animation_speed=1.0,
    ),
    "voxel_amber_lab": ThreeThemeDefinition(
        id="voxel_amber_lab",
        display_name="Voxel Amber Lab",
        description="Warm obsidian hardware lab with amber silicon accents, coral error states, and crisp teal pathways.",
        engine="3d",
        background_color="#0D0A09",
        surface_color="#1B1513",
        border_color="#332823",
        grid_color="#241C18",
        primary_color="#F59E0B",
        secondary_color="#FB7185",
        accent_color="#2DD4BF",
        highlight_color="#FDE047",
        danger_color="#EF4444",
        success_color="#4ADE80",
        text_color="#FAF7F5",
        muted_text_color="#A8A29E",
        font_family="Inter",
        mono_font_family="SF Mono",
        stroke_width=2.0,
        spacing_unit=0.5,
        animation_speed=1.0,
    ),
}


def list_three_themes() -> list[dict]:
    return [t.to_dict() for t in THREE_THEME_REGISTRY.values()]
