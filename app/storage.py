from __future__ import annotations

import json
from itertools import zip_longest
from pathlib import Path
from threading import Lock

from .evidence import normalize_domain, url_hash
from .schemas import EnforcementDecision, FeedbackExample, FeedbackSignal, SafetyEvent, ScreenEvidence


class JsonlStore:
    def __init__(self, data_dir: str) -> None:
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.events_file = self.data_dir / "safety_events.jsonl"
        self.feedback_file = self.data_dir / "feedback_signals.jsonl"
        self.feedback_examples_file = self.data_dir / "feedback_examples.jsonl"
        self.policy_file = self.data_dir / "policy_state.json"
        self._lock = Lock()

    def append_event(self, evidence: ScreenEvidence, decision: EnforcementDecision) -> SafetyEvent:
        event = SafetyEvent(
            event_id=decision.event_id,
            session_id=evidence.session_id,
            child_profile_id=evidence.child_profile_id,
            url_hash=url_hash(str(evidence.url)),
            domain=normalize_domain(str(evidence.url)),
            title=evidence.title,
            action=decision.action,
            risk_level=decision.risk_level,
            categories=decision.categories,
            explanation=decision.explanation,
            model=decision.model,
            latency_ms=decision.latency_ms,
        )
        self._append(self.events_file, event.model_dump(mode="json"))
        return event

    def append_feedback(self, feedback: FeedbackSignal) -> None:
        self._append(self.feedback_file, feedback.model_dump(mode="json"))

    def recent_events(self, limit: int = 50) -> list[dict[str, object]]:
        if not self.events_file.exists():
            return []
        lines = self.events_file.read_text(encoding="utf-8").splitlines()
        events = [json.loads(line) for line in lines[-limit:] if line.strip()]
        return list(reversed(events))

    def recent_feedback(self, limit: int = 500) -> list[dict[str, object]]:
        if not self.feedback_file.exists():
            return []
        lines = self.feedback_file.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines[-limit:] if line.strip()]

    def save_feedback_example(self, example: FeedbackExample) -> None:
        self._append(self.feedback_examples_file, example.model_dump(mode="json"))

    def load_feedback_examples(
        self,
        domain: str,
        title: str,
        text: str,
        limit: int = 8,
    ) -> list[dict[str, object]]:
        if not self.feedback_examples_file.exists():
            return []
        lines = self.feedback_examples_file.read_text(encoding="utf-8").splitlines()
        all_examples: list[dict[str, object]] = [
            json.loads(line) for line in lines if line.strip()
        ]
        if not all_examples:
            return []

        haystack = f"{title} {text}".lower()[:3000]

        def score(ex: dict[str, object]) -> float:
            s = 0.0
            if ex.get("domain") == domain:
                s += 5.0
            for cat in (ex.get("categories") or []):
                if str(cat).lower() in haystack:
                    s += 2.0
            for word in str(ex.get("title", "")).lower().split():
                if len(word) > 4 and word in haystack:
                    s += 1.0
            for word in str(ex.get("text_snippet", "")).lower().split()[:30]:
                if len(word) > 5 and word in haystack:
                    s += 0.5
            return s

        downs = sorted(
            [e for e in all_examples if e.get("signal") == "thumbs_down"],
            key=score, reverse=True,
        )
        ups = sorted(
            [e for e in all_examples if e.get("signal") == "thumbs_up"],
            key=score, reverse=True,
        )
        merged: list[dict[str, object]] = []
        for d, u in zip_longest(downs[: limit // 2], ups[: limit // 2]):
            if d is not None:
                merged.append(d)
            if u is not None:
                merged.append(u)
        return merged[:limit]

    def save_policy_state(self, state: dict[str, list[str]]) -> None:
        with self._lock:
            self.policy_file.write_text(json.dumps(state, indent=2), encoding="utf-8")

    def load_policy_state(self) -> dict[str, list[str]] | None:
        if not self.policy_file.exists():
            return None
        try:
            return json.loads(self.policy_file.read_text(encoding="utf-8"))
        except Exception:
            return None

    def _append(self, path: Path, payload: dict[str, object]) -> None:
        with self._lock:
            with path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(payload, separators=(",", ":")) + "\n")
