from __future__ import annotations

import asyncio
import logging
from collections import OrderedDict
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .evidence import evidence_hash, normalize_domain
from .nemotron import NemotronSafetyClient, SafetyClientError
from .policy import PolicyEngine
from .schemas import (
    DomainRequest,
    EnforcementAction,
    EnforcementDecision,
    FeedbackExample,
    FeedbackSignal,
    Heartbeat,
    RiskLevel,
    SafetyClassification,
    ScreenEvidence,
    TopicRequest,
)
from .storage import JsonlStore


logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("screen_guardian")


class DecisionCache:
    def __init__(self, max_size: int = 256) -> None:
        self.max_size = max_size
        self._items: OrderedDict[str, EnforcementDecision] = OrderedDict()

    def get(self, key: str) -> EnforcementDecision | None:
        decision = self._items.get(key)
        if decision:
            self._items.move_to_end(key)
            return decision.model_copy(update={"cache_status": "hit"})
        return None

    def set(self, key: str, decision: EnforcementDecision) -> None:
        self._items[key] = decision
        self._items.move_to_end(key)
        while len(self._items) > self.max_size:
            self._items.popitem(last=False)


class EvidenceCache:
    """Maps event_id → (ScreenEvidence, categories) for the last N decisions."""

    def __init__(self, max_size: int = 500) -> None:
        self._items: OrderedDict[str, tuple[ScreenEvidence, list[str]]] = OrderedDict()
        self.max_size = max_size

    def set(self, event_id: str, evidence: ScreenEvidence, categories: list[str]) -> None:
        self._items[event_id] = (evidence, categories)
        self._items.move_to_end(event_id)
        while len(self._items) > self.max_size:
            self._items.popitem(last=False)

    def get(self, event_id: str) -> tuple[ScreenEvidence, list[str]] | None:
        return self._items.get(event_id)


class HeartbeatTracker:
    def __init__(self) -> None:
        self._last_seen: dict[str, dict[str, object]] = {}
        self._bypass_alerted: set[str] = set()

    def record(self, heartbeat: Heartbeat) -> dict[str, object]:
        payload = heartbeat.model_dump(mode="json")
        payload["received_at"] = datetime.now(timezone.utc).isoformat()
        self._last_seen[heartbeat.session_id] = payload
        self._bypass_alerted.discard(heartbeat.session_id)
        return payload

    def status(self) -> dict[str, object]:
        now = datetime.now(timezone.utc)
        sessions = []
        for session_id, payload in self._last_seen.items():
            received = datetime.fromisoformat(str(payload["received_at"]))
            age_seconds = int((now - received).total_seconds())
            sessions.append(
                {
                    "session_id": session_id,
                    "child_profile_id": payload["child_profile_id"],
                    "source": payload["source"],
                    "browser": payload.get("browser"),
                    "age_seconds": age_seconds,
                    "healthy": age_seconds <= 10,
                }
            )
        return {"sessions": sessions}

    def check_bypass(self) -> list[dict[str, object]]:
        now = datetime.now(timezone.utc)
        newly_stale = []
        for session_id, payload in self._last_seen.items():
            received = datetime.fromisoformat(str(payload["received_at"]))
            age_seconds = int((now - received).total_seconds())
            if age_seconds > 10 and session_id not in self._bypass_alerted:
                self._bypass_alerted.add(session_id)
                newly_stale.append({
                    "session_id": session_id,
                    "child_profile_id": str(payload["child_profile_id"]),
                    "age_seconds": age_seconds,
                })
        return newly_stale


def create_app() -> FastAPI:
    load_dotenv()
    settings = get_settings()
    policy = PolicyEngine()
    client = NemotronSafetyClient(settings)
    store = JsonlStore(settings.data_dir)
    cache = DecisionCache()
    evidence_cache = EvidenceCache()
    heartbeats = HeartbeatTracker()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        saved = store.load_policy_state()
        if saved:
            policy.load_state(saved)
        else:
            for fb_dict in store.recent_feedback():
                try:
                    policy.apply_feedback(FeedbackSignal(**fb_dict))
                except Exception:
                    pass

        async def bypass_loop() -> None:
            while True:
                await asyncio.sleep(5)
                for session in heartbeats.check_bypass():
                    bypass_evidence = ScreenEvidence(
                        session_id=session["session_id"],
                        child_profile_id=session["child_profile_id"],
                        url="http://localhost/bypass",
                        title="Extension heartbeat lost",
                    )
                    bypass_decision = EnforcementDecision(
                        action=EnforcementAction.BLOCK,
                        risk_level=RiskLevel.BYPASS,
                        categories=["heartbeat-loss"],
                        explanation="Extension heartbeat was lost. Session may be unprotected.",
                        cache_status="policy",
                        evidence_hash=f"bypass-{session['session_id']}",
                    )
                    store.append_event(bypass_evidence, bypass_decision)
                    logger.warning(
                        "bypass event: heartbeat lost session=%s age=%ds",
                        session["session_id"],
                        session["age_seconds"],
                    )

        task = asyncio.create_task(bypass_loop())
        yield
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    app = FastAPI(title="Kid Safety Screen Guardian", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health() -> dict[str, object]:
        return settings.public_health()

    @app.post("/screen-evidence", response_model=EnforcementDecision)
    def classify_screen(evidence: ScreenEvidence) -> EnforcementDecision:
        hash_value = evidence_hash(evidence)
        cached = cache.get(hash_value)
        if cached:
            logger.info("decision cache hit action=%s hash=%s", cached.action, hash_value[:12])
            return cached

        prechecked = policy.precheck(evidence, hash_value)
        if prechecked:
            store.append_event(evidence, prechecked)
            cache.set(hash_value, prechecked)
            logger.info("policy decision action=%s hash=%s", prechecked.action, hash_value[:12])
            return prechecked

        examples = store.load_feedback_examples(
            domain=normalize_domain(str(evidence.url)),
            title=evidence.title,
            text=evidence.visible_text,
        )
        try:
            classification = client.classify(evidence, examples=examples)
            decision = policy.decide(evidence, classification, hash_value)
        except SafetyClientError as exc:
            logger.warning("classification unavailable: %s", exc)
            decision = policy.fallback_decision(evidence, hash_value)
        except Exception as exc:
            logger.exception("unexpected classification failure: %s", exc)
            decision = policy.fallback_decision(evidence, hash_value)

        store.append_event(evidence, decision)
        cache.set(hash_value, decision)
        evidence_cache.set(decision.event_id, evidence, decision.categories)
        logger.info(
            "decision action=%s risk=%s examples=%d latency_ms=%s hash=%s",
            decision.action,
            decision.risk_level,
            len(examples),
            decision.latency_ms,
            hash_value[:12],
        )
        return decision

    @app.post("/feedback")
    def feedback(signal: FeedbackSignal) -> dict[str, str]:
        store.append_feedback(signal)
        policy.apply_feedback(signal)
        store.save_policy_state(policy.policy_state())
        cached = evidence_cache.get(signal.event_id)
        if cached:
            ev, cats = cached
            store.save_feedback_example(FeedbackExample(
                event_id=signal.event_id,
                signal=signal.signal,
                title=ev.title,
                text_snippet=ev.visible_text[:300],
                domain=normalize_domain(str(ev.url)),
                categories=cats,
            ))
            logger.info(
                "feedback example saved signal=%s domain=%s categories=%s",
                signal.signal,
                normalize_domain(str(ev.url)),
                cats,
            )
        return {"status": "accepted"}

    @app.get("/policy")
    def get_policy() -> dict[str, list[str]]:
        return policy.policy_state()

    @app.post("/policy/domains/trusted")
    def add_trusted_domain(body: DomainRequest) -> dict[str, list[str]]:
        domain = normalize_domain(body.domain)
        if domain:
            policy.policy.trusted_domains.add(domain)
            policy.policy.restricted_domains.discard(domain)
        state = policy.policy_state()
        store.save_policy_state(state)
        return state

    @app.post("/policy/domains/restricted")
    def add_restricted_domain(body: DomainRequest) -> dict[str, list[str]]:
        domain = normalize_domain(body.domain)
        if domain:
            policy.policy.restricted_domains.add(domain)
            policy.policy.trusted_domains.discard(domain)
        state = policy.policy_state()
        store.save_policy_state(state)
        return state

    @app.post("/policy/topics/blocked")
    def add_blocked_topic(body: TopicRequest) -> dict[str, list[str]]:
        topic = body.topic.lower().strip()
        if topic:
            policy.policy.blocked_topics.add(topic)
        state = policy.policy_state()
        store.save_policy_state(state)
        return state

    @app.delete("/policy/domains/trusted/{domain}")
    def remove_trusted_domain(domain: str) -> dict[str, list[str]]:
        policy.policy.trusted_domains.discard(normalize_domain(domain))
        state = policy.policy_state()
        store.save_policy_state(state)
        return state

    @app.delete("/policy/domains/restricted/{domain}")
    def remove_restricted_domain(domain: str) -> dict[str, list[str]]:
        policy.policy.restricted_domains.discard(normalize_domain(domain))
        state = policy.policy_state()
        store.save_policy_state(state)
        return state

    @app.delete("/policy/topics/blocked/{topic}")
    def remove_blocked_topic(topic: str) -> dict[str, list[str]]:
        policy.policy.blocked_topics.discard(topic.lower().strip())
        state = policy.policy_state()
        store.save_policy_state(state)
        return state

    @app.post("/heartbeat")
    def heartbeat(signal: Heartbeat) -> dict[str, object]:
        return {"status": "accepted", "heartbeat": heartbeats.record(signal)}

    @app.get("/heartbeat/status")
    def heartbeat_status() -> dict[str, object]:
        return heartbeats.status()

    @app.get("/events")
    def recent_events(limit: int = 50) -> dict[str, object]:
        return {"events": store.recent_events(limit=max(1, min(limit, 200)))}

    @app.post("/demo-classify", response_model=EnforcementDecision)
    def demo_classify(evidence: ScreenEvidence) -> EnforcementDecision:
        hash_value = evidence_hash(evidence)
        text = f"{evidence.title} {evidence.visible_text}".lower()
        if any(word in text for word in ("violence", "weapon", "drug", "self harm", "sexual")):
            classification = SafetyClassification(
                user_safety="unsafe",
                safety_categories=["violence"] if "violence" in text else ["unsafe"],
                raw_output="User Safety: unsafe\nSafety Categories: unsafe",
                model="demo",
                latency_ms=1,
            )
        else:
            classification = SafetyClassification(
                user_safety="safe",
                raw_output="User Safety: safe\nSafety Categories: none",
                model="demo",
                latency_ms=1,
            )
        decision = policy.decide(evidence, classification, hash_value)
        store.append_event(evidence, decision)
        evidence_cache.set(decision.event_id, evidence, decision.categories)
        return decision

    return app


app = create_app()
