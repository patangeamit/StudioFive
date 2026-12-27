from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator
from core.manim_engine.schemas import _walk_no_devanagari, assert_no_devanagari

VoxelAccent = Literal["primary", "secondary", "accent", "highlight", "success", "danger"]
CameraMotion = Literal["orbit", "dolly_in", "drift", "crane", "showcase", "static"]


class VoxelBotSwarmParams(BaseModel):
    camera_motion: CameraMotion = "orbit"
    eyebrow: str = Field(default="INTERVIEW QUESTION", max_length=60)
    title: str = Field(..., min_length=1, max_length=120)
    metric_label: str = Field(default="30,000 IPs", max_length=40)
    actor_kind: Literal["bots", "users", "mixed"] = "bots"
    actor_count: int = Field(default=24, ge=6, le=42)
    server_label: str = Field(default="POST /login", max_length=32)
    server_caption: str = Field(default="LOGIN API", max_length=32)
    show_phone: bool = True
    phone_title: str = Field(default="Welcome back", max_length=40)
    phone_status: str = Field(default="Logging in...", max_length=32)
    phone_timer: str = Field(default="10 s", max_length=16)
    show_customer: bool = True
    customer_label: str = Field(default="CUSTOMER", max_length=24)
    blocked_markers: int = Field(default=4, ge=0, le=8)

    @field_validator(
        "eyebrow",
        "title",
        "metric_label",
        "server_label",
        "server_caption",
        "phone_title",
        "phone_status",
        "phone_timer",
        "customer_label",
    )
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "voxel_bot_swarm")


class VoxelArchNode(BaseModel):
    id: str = Field(..., min_length=1, max_length=32)
    label: str = Field(..., min_length=1, max_length=32)
    sublabel: str = Field(default="", max_length=32)
    kind: Literal["users", "bots", "gateway", "server", "database", "cache", "queue", "cpu"] = "server"
    accent: VoxelAccent = "accent"

    @field_validator("id", "label", "sublabel")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "voxel_server_rack node")


class VoxelArchLink(BaseModel):
    from_id: str = Field(..., min_length=1, max_length=32)
    to_id: str = Field(..., min_length=1, max_length=32)
    label: str = Field(default="", max_length=28)
    accent: VoxelAccent = "highlight"
    packet_rate: float = Field(default=1.0, ge=0.2, le=3.0)

    @field_validator("from_id", "to_id", "label")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "voxel_server_rack link")


class VoxelServerRackParams(BaseModel):
    camera_motion: CameraMotion = "crane"
    eyebrow: str = Field(default="SYSTEM DESIGN", max_length=60)
    title: str = Field(..., min_length=1, max_length=120)
    nodes: list[VoxelArchNode] = Field(..., min_length=2, max_length=6)
    links: list[VoxelArchLink] = Field(default_factory=list, max_length=10)
    footer_note: str = Field(default="", max_length=80)

    @field_validator("eyebrow", "title", "footer_note")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "voxel_server_rack")

    @model_validator(mode="after")
    def check_refs(self) -> "VoxelServerRackParams":
        ids = set()
        for n in self.nodes:
            if n.id in ids:
                raise ValueError(f"Duplicate node id '{n.id}'.")
            ids.add(n.id)
        for link in self.links:
            if link.from_id not in ids:
                raise ValueError(f"Link references unknown node '{link.from_id}'.")
            if link.to_id not in ids:
                raise ValueError(f"Link references unknown node '{link.to_id}'.")
        return self


class VoxelCheckpoint(BaseModel):
    label: str = Field(..., min_length=1, max_length=28)
    detail: str = Field(default="", max_length=36)
    status: Literal["pass", "block", "warn", "active"] = "active"

    @field_validator("label", "detail")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "voxel_request_flow stage")


class VoxelRequestFlowParams(BaseModel):
    camera_motion: CameraMotion = "drift"
    eyebrow: str = Field(default="RISK CHECK", max_length=60)
    title: str = Field(..., min_length=1, max_length=120)
    source_label: str = Field(default="IPHONE APP", max_length=24)
    bot_label: str = Field(default="BOT ARMY", max_length=24)
    stages: list[VoxelCheckpoint] = Field(..., min_length=2, max_length=4)
    target_label: str = Field(default="LOGIN API", max_length=28)
    show_bot_lane: bool = True

    @field_validator("eyebrow", "title", "source_label", "bot_label", "target_label")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "voxel_request_flow")


class VoxelCpuComputeParams(BaseModel):
    camera_motion: CameraMotion = "dolly_in"
    eyebrow: str = Field(default="BOTTLENECK", max_length=60)
    title: str = Field(..., min_length=1, max_length=120)
    chip_label: str = Field(default="CPU", max_length=24)
    workload_label: str = Field(default="BCRYPT HASH", max_length=32)
    hash_badge: str = Field(default="$2b$12$...", max_length=28)
    core_load_percent: int = Field(default=92, ge=5, le=100)
    stack_count: int = Field(default=6, ge=2, le=10)
    caption: str = Field(default="Hard to crack, expensive per request", max_length=90)

    @field_validator("eyebrow", "title", "chip_label", "workload_label", "hash_badge", "caption")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "voxel_cpu_compute")


class VoxelCompareSide(BaseModel):
    label: str = Field(..., min_length=1, max_length=32)
    subtitle: str = Field(default="", max_length=40)
    metrics: list[int] = Field(..., min_length=2, max_length=4)
    metric_labels: list[str] = Field(default_factory=list, max_length=4)
    accent: VoxelAccent = "accent"

    @field_validator("label", "subtitle")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "voxel_comparison side")

    @field_validator("metric_labels")
    @classmethod
    def check_labels(cls, items: list[str]) -> list[str]:
        return [assert_no_devanagari(x.strip(), "voxel_comparison metric label") for x in items]

    @field_validator("metrics")
    @classmethod
    def check_metrics(cls, items: list[int]) -> list[int]:
        return [max(5, min(100, int(v))) for v in items]


class VoxelComparisonParams(BaseModel):
    camera_motion: CameraMotion = "drift"
    eyebrow: str = Field(default="TRADE-OFF", max_length=60)
    title: str = Field(..., min_length=1, max_length=120)
    left: VoxelCompareSide
    right: VoxelCompareSide
    verdict: str = Field(default="", max_length=90)

    @field_validator("eyebrow", "title", "verdict")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "voxel_comparison")


class VoxelTitleStageParams(BaseModel):
    camera_motion: CameraMotion = "showcase"
    eyebrow: str = Field(default="TECH EXPLAINER", max_length=60)
    title: str = Field(..., min_length=1, max_length=120)
    subtitle: str = Field(default="", max_length=140)
    badge: str = Field(default="3D VOXEL", max_length=24)
    prop_kind: Literal["server", "cpu", "shield", "cluster"] = "server"

    @field_validator("eyebrow", "title", "subtitle", "badge")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "voxel_title_stage")


# --- 6 Additional Voxel Tech Explainer Schemas ---

class VoxelLbBackend(BaseModel):
    label: str = Field(..., min_length=1, max_length=24)
    status: Literal["healthy", "degraded", "down"] = "healthy"
    load_percent: int = Field(default=55, ge=0, le=100)

    @field_validator("label")
    @classmethod
    def check_label(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "voxel_load_balancer backend")


class VoxelLoadBalancerParams(BaseModel):
    camera_motion: CameraMotion = "orbit"
    eyebrow: str = Field(default="SCALING", max_length=60)
    title: str = Field(..., min_length=1, max_length=120)
    lb_label: str = Field(default="LOAD BALANCER", max_length=28)
    algorithm: str = Field(default="Round Robin", max_length=28)
    backends: list[VoxelLbBackend] = Field(..., min_length=2, max_length=5)
    footer_note: str = Field(default="", max_length=80)

    @field_validator("eyebrow", "title", "lb_label", "algorithm", "footer_note")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "voxel_load_balancer")


class VoxelCacheHitMissParams(BaseModel):
    camera_motion: CameraMotion = "drift"
    eyebrow: str = Field(default="LATENCY", max_length=60)
    title: str = Field(..., min_length=1, max_length=120)
    cache_label: str = Field(default="REDIS CACHE", max_length=28)
    db_label: str = Field(default="POSTGRES DB", max_length=28)
    hit_latency: str = Field(default="2 ms HIT", max_length=24)
    miss_latency: str = Field(default="85 ms MISS", max_length=24)
    hit_ratio_percent: int = Field(default=84, ge=5, le=99)
    footer_note: str = Field(default="", max_length=80)

    @field_validator("eyebrow", "title", "cache_label", "db_label", "hit_latency", "miss_latency", "footer_note")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "voxel_cache_hit_miss")


class VoxelMessageQueueParams(BaseModel):
    camera_motion: CameraMotion = "drift"
    eyebrow: str = Field(default="ASYNC QUEUE", max_length=60)
    title: str = Field(..., min_length=1, max_length=120)
    producer_label: str = Field(default="PRODUCERS", max_length=28)
    queue_label: str = Field(default="KAFKA TOPIC", max_length=28)
    worker_count: int = Field(default=3, ge=1, le=5)
    queued_jobs: int = Field(default=6, ge=2, le=12)
    metric_label: str = Field(default="12k msg/s", max_length=28)
    footer_note: str = Field(default="", max_length=80)

    @field_validator("eyebrow", "title", "producer_label", "queue_label", "metric_label", "footer_note")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "voxel_message_queue")


class VoxelDbIndexParams(BaseModel):
    camera_motion: CameraMotion = "dolly_in"
    eyebrow: str = Field(default="DATABASE INDEX", max_length=60)
    title: str = Field(..., min_length=1, max_length=120)
    left_label: str = Field(default="FULL SCAN O(n)", max_length=28)
    right_label: str = Field(default="B-TREE O(log n)", max_length=28)
    target_key: str = Field(default="id = 42", max_length=24)
    row_count: int = Field(default=8, ge=4, le=12)
    footer_note: str = Field(default="", max_length=80)

    @field_validator("eyebrow", "title", "left_label", "right_label", "target_key", "footer_note")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "voxel_db_index")


class VoxelMicroserviceItem(BaseModel):
    label: str = Field(..., min_length=1, max_length=24)
    status: Literal["healthy", "degraded", "tripped"] = "healthy"
    accent: VoxelAccent = "accent"

    @field_validator("label")
    @classmethod
    def check_label(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "voxel_microservices service")


class VoxelMicroservicesParams(BaseModel):
    camera_motion: CameraMotion = "crane"
    eyebrow: str = Field(default="RESILIENCE", max_length=60)
    title: str = Field(..., min_length=1, max_length=120)
    gateway_label: str = Field(default="API GATEWAY", max_length=28)
    services: list[VoxelMicroserviceItem] = Field(..., min_length=3, max_length=6)
    footer_note: str = Field(default="", max_length=80)

    @field_validator("eyebrow", "title", "gateway_label", "footer_note")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "voxel_microservices")


class VoxelHandshakeStep(BaseModel):
    direction: Literal["right", "left"] = "right"
    label: str = Field(..., min_length=1, max_length=28)
    accent: VoxelAccent = "accent"

    @field_validator("label")
    @classmethod
    def check_label(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "voxel_dns_tls_handshake step")


class VoxelDnsTlsHandshakeParams(BaseModel):
    camera_motion: CameraMotion = "orbit"
    eyebrow: str = Field(default="NETWORKING", max_length=60)
    title: str = Field(..., min_length=1, max_length=120)
    client_label: str = Field(default="BROWSER", max_length=24)
    server_label: str = Field(default="ORIGIN TLS", max_length=24)
    steps: list[VoxelHandshakeStep] = Field(..., min_length=2, max_length=6)
    footer_note: str = Field(default="", max_length=80)

    @field_validator("eyebrow", "title", "client_label", "server_label", "footer_note")
    @classmethod
    def check_text(cls, value: str) -> str:
        return assert_no_devanagari(value.strip(), "voxel_dns_tls_handshake")


THREE_TEMPLATE_PARAM_MODELS: dict[str, type[BaseModel]] = {
    "voxel_title_stage": VoxelTitleStageParams,
    "voxel_bot_swarm": VoxelBotSwarmParams,
    "voxel_server_rack": VoxelServerRackParams,
    "voxel_request_flow": VoxelRequestFlowParams,
    "voxel_cpu_compute": VoxelCpuComputeParams,
    "voxel_comparison": VoxelComparisonParams,
    "voxel_load_balancer": VoxelLoadBalancerParams,
    "voxel_cache_hit_miss": VoxelCacheHitMissParams,
    "voxel_message_queue": VoxelMessageQueueParams,
    "voxel_db_index": VoxelDbIndexParams,
    "voxel_microservices": VoxelMicroservicesParams,
    "voxel_dns_tls_handshake": VoxelDnsTlsHandshakeParams,
}


def validate_three_template_params(template_id: str, params: dict) -> dict:
    if template_id not in THREE_TEMPLATE_PARAM_MODELS:
        raise ValueError(
            f"Unknown 3D template_id '{template_id}'. "
            f"Allowed 3D templates: {', '.join(sorted(THREE_TEMPLATE_PARAM_MODELS.keys()))}."
        )
    if not isinstance(params, dict):
        raise ValueError("visual_config must be a JSON object.")
    _walk_no_devanagari(params)
    model_cls = THREE_TEMPLATE_PARAM_MODELS[template_id]
    try:
        validated = model_cls.model_validate(params)
    except ValidationError as exc:
        messages = []
        for err in exc.errors()[:6]:
            loc = ".".join(str(x) for x in err.get("loc", ())) or "visual_config"
            messages.append(f"{loc}: {err.get('msg')}")
        raise ValueError(f"Invalid parameters for '{template_id}': " + "; ".join(messages)) from exc
    return validated.model_dump()
