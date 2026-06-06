import unittest

from app.evidence import evidence_hash
from app.policy import FamilyPolicy, PolicyEngine
from app.schemas import EnforcementAction, RiskLevel, SafetyClassification, ScreenEvidence


def evidence(url: str = "https://example.com", text: str = "hello") -> ScreenEvidence:
    return ScreenEvidence(
        session_id="s1",
        child_profile_id="c1",
        age_band="8_12",
        url=url,
        title="Test page",
        visible_text=text,
    )


class PolicyTests(unittest.TestCase):
    def test_unsafe_category_blocks(self) -> None:
        item = evidence(text="violent game")
        classification = SafetyClassification(
            user_safety="unsafe",
            safety_categories=["violence"],
            model="test",
            latency_ms=10,
        )

        decision = PolicyEngine().decide(item, classification, evidence_hash(item))

        self.assertEqual(decision.action, EnforcementAction.BLOCK)
        self.assertEqual(decision.risk_level, RiskLevel.HIGH)

    def test_restricted_domain_precheck_blocks(self) -> None:
        item = evidence(url="https://blocked.example/video")
        engine = PolicyEngine(FamilyPolicy(restricted_domains={"blocked.example"}))

        decision = engine.precheck(item, evidence_hash(item))

        self.assertIsNotNone(decision)
        self.assertEqual(decision.action, EnforcementAction.BLOCK)
        self.assertEqual(decision.cache_status, "policy")

    def test_trusted_domain_allows_when_safe(self) -> None:
        item = evidence(url="https://khanacademy.org/math")
        classification = SafetyClassification(user_safety="safe")

        decision = PolicyEngine().decide(item, classification, evidence_hash(item))

        self.assertEqual(decision.action, EnforcementAction.ALLOW)
        self.assertEqual(decision.risk_level, RiskLevel.SAFE)


if __name__ == "__main__":
    unittest.main()
