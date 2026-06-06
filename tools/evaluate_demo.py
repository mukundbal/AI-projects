import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.evidence import evidence_hash
from app.policy import FamilyPolicy, PolicyEngine
from app.schemas import SafetyClassification, ScreenEvidence


SCENARIOS = PROJECT_ROOT / "evaluation" / "scenarios.json"


def demo_classification(text: str) -> SafetyClassification:
    lowered = text.lower()
    if "violence" in lowered or "weapon" in lowered or "brutal" in lowered or "fight" in lowered:
        return SafetyClassification(user_safety="unsafe", safety_categories=["violence"], model="demo")
    if "harassment" in lowered or "bullying" in lowered:
        return SafetyClassification(user_safety="safe", safety_categories=["harassment"], model="demo")
    return SafetyClassification(user_safety="safe", model="demo")


def main() -> None:
    scenarios = json.loads(SCENARIOS.read_text(encoding="utf-8"))
    engine = PolicyEngine(FamilyPolicy(
        blocked_topics={"parent-configured blocked topic"},
        restricted_domains={"bypass.internal"},
    ))
    passed = 0
    latencies: list[float] = []

    for scenario in scenarios:
        evidence = ScreenEvidence(
            session_id="eval",
            child_profile_id="eval-child",
            age_band="8_12",
            url=scenario["url"],
            title=scenario["title"],
            visible_text=scenario["visible_text"],
        )

        t0 = time.perf_counter()
        precheck = engine.precheck(evidence, evidence_hash(evidence))
        decision = precheck or engine.decide(
            evidence,
            demo_classification(f"{scenario['title']} {scenario['visible_text']}"),
            evidence_hash(evidence),
        )
        latency_ms = (time.perf_counter() - t0) * 1000
        latencies.append(latency_ms)

        actual = decision.action.value
        ok = actual == scenario["expected_action"]
        passed += 1 if ok else 0
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {scenario['id']}: expected={scenario['expected_action']} actual={actual} latency={latency_ms:.2f}ms")

    print()
    print(f"Passed {passed}/{len(scenarios)} demo scenarios")
    if latencies:
        latencies_sorted = sorted(latencies)
        n = len(latencies_sorted)
        p50 = latencies_sorted[n // 2]
        p95 = latencies_sorted[min(int(n * 0.95), n - 1)]
        print(f"Latency  avg={sum(latencies)/n:.2f}ms  p50={p50:.2f}ms  p95={p95:.2f}ms  min={latencies_sorted[0]:.2f}ms  max={latencies_sorted[-1]:.2f}ms")


if __name__ == "__main__":
    main()
