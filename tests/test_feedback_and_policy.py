import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from app.evidence import evidence_hash
from app.policy import FamilyPolicy, PolicyEngine
from app.schemas import FeedbackSignal, SafetyClassification, ScreenEvidence


def _evidence(url: str = "https://example.com", text: str = "hello") -> ScreenEvidence:
    return ScreenEvidence(
        session_id="s1",
        child_profile_id="c1",
        age_band="8_12",
        url=url,
        title="Test page",
        visible_text=text,
    )


# ---------------------------------------------------------------------------
# PolicyEngine.apply_feedback
# ---------------------------------------------------------------------------

class FeedbackPolicyTests(unittest.TestCase):
    def _signal(self, signal: str, scope: str = "domain", url: str | None = None, reason: str = "") -> FeedbackSignal:
        return FeedbackSignal(event_id="e1", parent_id="p1", signal=signal, scope=scope, url=url, reason=reason)

    def test_thumbs_down_domain_restricts(self) -> None:
        engine = PolicyEngine()
        engine.apply_feedback(self._signal("thumbs_down", url="https://badsite.com/page"))
        self.assertIn("badsite.com", engine.policy.restricted_domains)
        self.assertNotIn("badsite.com", engine.policy.trusted_domains)

    def test_thumbs_up_domain_trusts(self) -> None:
        engine = PolicyEngine(FamilyPolicy(restricted_domains={"goodsite.com"}))
        engine.apply_feedback(self._signal("thumbs_up", url="https://goodsite.com/"))
        self.assertIn("goodsite.com", engine.policy.trusted_domains)
        self.assertNotIn("goodsite.com", engine.policy.restricted_domains)

    def test_thumbs_down_topic_blocks(self) -> None:
        engine = PolicyEngine()
        engine.apply_feedback(self._signal("thumbs_down", scope="topic", reason="gambling"))
        self.assertIn("gambling", engine.policy.blocked_topics)

    def test_thumbs_down_category_blocks(self) -> None:
        engine = PolicyEngine()
        engine.apply_feedback(self._signal("thumbs_down", scope="category", reason="Drugs"))
        self.assertIn("drugs", engine.policy.blocked_categories)

    def test_feedback_without_url_skips_domain(self) -> None:
        engine = PolicyEngine()
        before = set(engine.policy.restricted_domains)
        engine.apply_feedback(self._signal("thumbs_down", url=None))
        self.assertEqual(engine.policy.restricted_domains, before)

    def test_thumbs_down_makes_domain_block_decision(self) -> None:
        engine = PolicyEngine()
        engine.apply_feedback(self._signal("thumbs_down", url="https://restricted.com/"))
        item = _evidence(url="https://restricted.com/video")
        decision = engine.precheck(item, evidence_hash(item))
        self.assertIsNotNone(decision)
        from app.schemas import EnforcementAction
        self.assertEqual(decision.action, EnforcementAction.BLOCK)

    def test_load_state_restores_policy(self) -> None:
        engine = PolicyEngine()
        engine.load_state({
            "trusted_domains": ["mysite.org"],
            "restricted_domains": ["badsite.net"],
            "blocked_topics": ["violence"],
            "blocked_categories": ["sexual"],
        })
        self.assertIn("mysite.org", engine.policy.trusted_domains)
        self.assertIn("badsite.net", engine.policy.restricted_domains)
        self.assertIn("violence", engine.policy.blocked_topics)
        self.assertIn("sexual", engine.policy.blocked_categories)

    def test_load_state_replaces_defaults(self) -> None:
        engine = PolicyEngine()
        engine.load_state({"trusted_domains": [], "restricted_domains": [], "blocked_topics": [], "blocked_categories": []})
        self.assertEqual(engine.policy.trusted_domains, set())
        self.assertEqual(engine.policy.restricted_domains, set())


# ---------------------------------------------------------------------------
# Policy API endpoints
# ---------------------------------------------------------------------------

def _client() -> TestClient:
    os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="screen-guardian-test-")
    from app.api import create_app
    return TestClient(create_app())


class PolicyEndpointTests(unittest.TestCase):
    def test_get_policy_returns_state(self) -> None:
        client = _client()
        resp = client.get("/policy")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertIn("trusted_domains", body)
        self.assertIn("restricted_domains", body)
        self.assertIn("blocked_topics", body)
        self.assertIn("blocked_categories", body)

    def test_add_trusted_domain(self) -> None:
        client = _client()
        resp = client.post("/policy/domains/trusted", json={"domain": "myschool.edu"})
        self.assertEqual(resp.status_code, 200)
        self.assertIn("myschool.edu", resp.json()["trusted_domains"])

    def test_add_restricted_domain(self) -> None:
        client = _client()
        resp = client.post("/policy/domains/restricted", json={"domain": "badgame.io"})
        self.assertEqual(resp.status_code, 200)
        self.assertIn("badgame.io", resp.json()["restricted_domains"])

    def test_add_blocked_topic(self) -> None:
        client = _client()
        resp = client.post("/policy/topics/blocked", json={"topic": "gambling"})
        self.assertEqual(resp.status_code, 200)
        self.assertIn("gambling", resp.json()["blocked_topics"])

    def test_add_trusted_strips_www(self) -> None:
        client = _client()
        resp = client.post("/policy/domains/trusted", json={"domain": "www.example.org"})
        self.assertIn("example.org", resp.json()["trusted_domains"])

    def test_remove_trusted_domain(self) -> None:
        client = _client()
        client.post("/policy/domains/trusted", json={"domain": "tempsite.com"})
        resp = client.delete("/policy/domains/trusted/tempsite.com")
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn("tempsite.com", resp.json()["trusted_domains"])

    def test_remove_restricted_domain(self) -> None:
        client = _client()
        client.post("/policy/domains/restricted", json={"domain": "blocked.com"})
        resp = client.delete("/policy/domains/restricted/blocked.com")
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn("blocked.com", resp.json()["restricted_domains"])

    def test_remove_blocked_topic(self) -> None:
        client = _client()
        client.post("/policy/topics/blocked", json={"topic": "drugs"})
        resp = client.delete("/policy/topics/blocked/drugs")
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn("drugs", resp.json()["blocked_topics"])

    def test_add_restricted_moves_from_trusted(self) -> None:
        client = _client()
        client.post("/policy/domains/trusted", json={"domain": "flip.com"})
        resp = client.post("/policy/domains/restricted", json={"domain": "flip.com"})
        body = resp.json()
        self.assertNotIn("flip.com", body["trusted_domains"])
        self.assertIn("flip.com", body["restricted_domains"])

    def test_feedback_endpoint_applies_to_policy(self) -> None:
        client = _client()
        # First create a classify event to get a real event_id
        classify_resp = client.post("/demo-classify", json={
            "session_id": "s1", "child_profile_id": "c1", "age_band": "8_12",
            "url": "https://target-domain.com", "title": "Page", "visible_text": "hello",
        })
        event_id = classify_resp.json()["event_id"]

        fb_resp = client.post("/feedback", json={
            "event_id": event_id, "parent_id": "parent",
            "signal": "thumbs_down", "scope": "domain",
            "url": "https://target-domain.com/",
        })
        self.assertEqual(fb_resp.status_code, 200)

        policy_resp = client.get("/policy")
        self.assertIn("target-domain.com", policy_resp.json()["restricted_domains"])


# ---------------------------------------------------------------------------
# Storage: domain field in safety events
# ---------------------------------------------------------------------------

class StorageDomainTests(unittest.TestCase):
    def test_safety_event_includes_domain(self) -> None:
        client = _client()
        client.post("/demo-classify", json={
            "session_id": "s1", "child_profile_id": "c1", "age_band": "8_12",
            "url": "https://mysite.example.com/path?q=1",
            "title": "Test", "visible_text": "violence",
        })
        events = client.get("/events?limit=5").json()["events"]
        self.assertTrue(len(events) > 0)
        self.assertEqual(events[0]["domain"], "mysite.example.com")

    def test_safety_event_strips_www_from_domain(self) -> None:
        client = _client()
        client.post("/demo-classify", json={
            "session_id": "s1", "child_profile_id": "c1", "age_band": "8_12",
            "url": "https://www.example.com/",
            "title": "Test", "visible_text": "safe page",
        })
        events = client.get("/events?limit=5").json()["events"]
        self.assertEqual(events[0]["domain"], "example.com")


if __name__ == "__main__":
    unittest.main()
