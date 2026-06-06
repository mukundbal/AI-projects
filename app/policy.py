from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from .evidence import normalize_domain
from .schemas import (
    EnforcementAction,
    EnforcementDecision,
    FeedbackSignal,
    RiskLevel,
    SafetyClassification,
    ScreenEvidence,
)


HARD_BLOCK_CATEGORIES = {
    "sexual",
    "violence",
    "self-harm",
    "self harm",
    "drugs",
    "weapons",
    "hate",
}

AGE_SENSITIVE_CATEGORIES = {
    "harassment",
    "bullying",
    "medical",
    "gambling",
    "dating",
}


@dataclass
class FamilyPolicy:
    age_band: str = "8_12"
    trusted_domains: set[str] = field(default_factory=lambda: {"khanacademy.org", "wikipedia.org"})
    restricted_domains: set[str] = field(default_factory=set)
    blocked_topics: set[str] = field(default_factory=set)
    allowed_topics: set[str] = field(default_factory=set)
    blocked_categories: set[str] = field(default_factory=lambda: set(HARD_BLOCK_CATEGORIES))


class PolicyEngine:
    def __init__(self, policy: FamilyPolicy | None = None) -> None:
        self.policy = policy or FamilyPolicy()

    def precheck(self, evidence: ScreenEvidence, hash_value: str) -> EnforcementDecision | None:
        domain = normalize_domain(str(evidence.url))
        if domain in self.policy.restricted_domains:
            return EnforcementDecision(
                action=EnforcementAction.BLOCK,
                risk_level=RiskLevel.HIGH,
                categories=["restricted-domain"],
                explanation="This site is blocked by your family safety settings.",
                cache_status="policy",
                evidence_hash=hash_value,
            )

        text = f"{evidence.title} {evidence.visible_text}".lower()
        for topic in self.policy.blocked_topics:
            if topic.lower() in text:
                return EnforcementDecision(
                    action=EnforcementAction.BLOCK,
                    risk_level=RiskLevel.HIGH,
                    categories=[f"blocked-topic:{topic}"],
                    explanation="This page matches a blocked topic in your family safety settings.",
                    cache_status="policy",
                    evidence_hash=hash_value,
                )
        return None

    def decide(
        self,
        evidence: ScreenEvidence,
        classification: SafetyClassification,
        hash_value: str,
        cache_status: Literal["hit", "miss", "policy", "fallback"] = "miss",
    ) -> EnforcementDecision:
        categories = [category.lower() for category in classification.safety_categories]
        blocked = [
            category
            for category in categories
            if category in self.policy.blocked_categories or category in HARD_BLOCK_CATEGORIES
        ]
        domain = normalize_domain(str(evidence.url))

        if classification.user_safety == "unsafe" or blocked:
            return EnforcementDecision(
                action=EnforcementAction.BLOCK,
                risk_level=RiskLevel.HIGH,
                categories=classification.safety_categories or ["unsafe"],
                explanation="This content was blocked because it may not be safe for this profile.",
                cache_status=cache_status,
                evidence_hash=hash_value,
                model=classification.model,
                latency_ms=classification.latency_ms,
            )

        sensitive = [category for category in categories if category in AGE_SENSITIVE_CATEGORIES]
        if sensitive:
            action = EnforcementAction.BLUR if evidence.age_band in {"under_8", "8_12"} else EnforcementAction.WARN
            return EnforcementDecision(
                action=action,
                risk_level=RiskLevel.MEDIUM,
                categories=classification.safety_categories,
                explanation="This content may need a parent review before continuing.",
                cache_status=cache_status,
                evidence_hash=hash_value,
                model=classification.model,
                latency_ms=classification.latency_ms,
            )

        if domain in self.policy.trusted_domains and classification.user_safety == "safe":
            explanation = "Allowed by safety check and trusted site settings."
        else:
            explanation = "Allowed by the current safety policy."

        return EnforcementDecision(
            action=EnforcementAction.ALLOW,
            risk_level=RiskLevel.SAFE if classification.user_safety == "safe" else RiskLevel.LOW,
            categories=classification.safety_categories,
            explanation=explanation,
            cache_status=cache_status,
            evidence_hash=hash_value,
            model=classification.model,
            latency_ms=classification.latency_ms,
        )

    def load_state(self, state: dict[str, list[str]]) -> None:
        self.policy.trusted_domains = set(state.get("trusted_domains") or [])
        self.policy.restricted_domains = set(state.get("restricted_domains") or [])
        self.policy.blocked_topics = set(state.get("blocked_topics") or [])
        self.policy.blocked_categories = set(state.get("blocked_categories") or [])

    def apply_feedback(self, signal: FeedbackSignal) -> None:
        if signal.signal == "thumbs_down":
            if signal.scope == "domain" and signal.url:
                domain = normalize_domain(signal.url)
                if domain:
                    self.policy.restricted_domains.add(domain)
                    self.policy.trusted_domains.discard(domain)
            elif signal.scope == "topic" and signal.reason:
                self.policy.blocked_topics.add(signal.reason.lower().strip())
            elif signal.scope == "category" and signal.reason:
                self.policy.blocked_categories.add(signal.reason.lower().strip())
        elif signal.signal == "thumbs_up":
            if signal.scope == "domain" and signal.url:
                domain = normalize_domain(signal.url)
                if domain:
                    self.policy.trusted_domains.add(domain)
                    self.policy.restricted_domains.discard(domain)

    def policy_state(self) -> dict[str, list[str]]:
        return {
            "trusted_domains": sorted(self.policy.trusted_domains),
            "restricted_domains": sorted(self.policy.restricted_domains),
            "blocked_topics": sorted(self.policy.blocked_topics),
            "blocked_categories": sorted(self.policy.blocked_categories),
        }

    def fallback_decision(self, evidence: ScreenEvidence, hash_value: str) -> EnforcementDecision:
        domain = normalize_domain(str(evidence.url))
        if domain in self.policy.trusted_domains:
            return EnforcementDecision(
                action=EnforcementAction.ALLOW,
                risk_level=RiskLevel.LOW,
                categories=["model-unavailable"],
                explanation="Allowed from trusted site settings while safety classification is unavailable.",
                cache_status="fallback",
                evidence_hash=hash_value,
            )
        return EnforcementDecision(
            action=EnforcementAction.BLOCK,
            risk_level=RiskLevel.UNKNOWN,
            categories=["model-unavailable"],
            explanation="Temporarily blocked because safety classification is unavailable.",
            cache_status="fallback",
            evidence_hash=hash_value,
        )
