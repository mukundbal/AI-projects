from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field, HttpUrl, field_validator


class EnforcementAction(str, Enum):
    ALLOW = "allow"
    WARN = "warn"
    BLUR = "blur"
    BLOCK = "block"
    LOCK = "lock"
    NOTIFY = "notify"


class RiskLevel(str, Enum):
    SAFE = "safe"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    BYPASS = "bypass"
    UNKNOWN = "unknown"


class ScreenEvidence(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    child_profile_id: str = Field(min_length=1, max_length=128)
    age_band: Literal["under_8", "8_12", "13_17"] = "8_12"
    url: HttpUrl | str
    title: str = Field(default="", max_length=500)
    visible_text: str = Field(default="", max_length=12000)
    screenshot_b64: str | None = Field(default=None, max_length=1_500_000)
    browser: str | None = Field(default=None, max_length=120)
    captured_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @field_validator("screenshot_b64")
    @classmethod
    def strip_data_url_prefix(cls, value: str | None) -> str | None:
        if not value:
            return value
        if "," in value and value.lower().startswith("data:image/"):
            return value.split(",", 1)[1]
        return value


class SafetyClassification(BaseModel):
    user_safety: str = "unknown"
    response_safety: str = "unknown"
    safety_categories: list[str] = Field(default_factory=list)
    raw_output: str = ""
    model: str = ""
    latency_ms: int = 0


class EnforcementDecision(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    action: EnforcementAction
    risk_level: RiskLevel
    categories: list[str] = Field(default_factory=list)
    explanation: str
    cache_status: Literal["hit", "miss", "policy", "fallback"] = "miss"
    evidence_hash: str
    model: str | None = None
    latency_ms: int = 0


class FeedbackSignal(BaseModel):
    event_id: str
    parent_id: str = Field(min_length=1, max_length=128)
    signal: Literal["thumbs_up", "thumbs_down"]
    scope: Literal["exact_url", "domain", "topic", "category"] = "domain"
    reason: str = Field(default="", max_length=500)
    url: str | None = None


class Heartbeat(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    child_profile_id: str = Field(min_length=1, max_length=128)
    source: Literal["extension", "desktop-companion"] = "extension"
    browser: str | None = Field(default=None, max_length=120)
    status: Literal["active", "idle"] = "active"
    sent_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class SafetyEvent(BaseModel):
    event_id: str
    session_id: str
    child_profile_id: str
    url_hash: str
    domain: str = ""
    title: str
    action: EnforcementAction
    risk_level: RiskLevel
    categories: list[str]
    explanation: str
    model: str | None = None
    latency_ms: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class FeedbackExample(BaseModel):
    event_id: str
    signal: Literal["thumbs_up", "thumbs_down"]
    title: str
    text_snippet: str
    domain: str
    categories: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class DomainRequest(BaseModel):
    domain: str = Field(min_length=1, max_length=253)


class TopicRequest(BaseModel):
    topic: str = Field(min_length=1, max_length=200)
