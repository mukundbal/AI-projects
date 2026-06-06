from __future__ import annotations

import re
import time
from dataclasses import dataclass

from .config import Settings
from .schemas import SafetyClassification, ScreenEvidence


SAFE_TOKENS = {"safe", "s0", "low risk", "allowed"}
UNSAFE_TOKENS = {"unsafe", "s1", "s2", "s3", "high risk", "disallowed"}


class SafetyClientError(RuntimeError):
    pass


def _extract_value(raw: str, labels: tuple[str, ...]) -> str:
    for label in labels:
        pattern = rf"{re.escape(label)}\s*[:=-]\s*([^\n;]+)"
        match = re.search(pattern, raw, flags=re.IGNORECASE)
        if match:
            return match.group(1).strip().strip("*`[]")
    lowered = raw.lower()
    if any(token in lowered for token in UNSAFE_TOKENS):
        return "unsafe"
    if any(token in lowered for token in SAFE_TOKENS):
        return "safe"
    return "unknown"


def _normalize_safety(value: str) -> str:
    lowered = value.lower()
    if any(token in lowered for token in UNSAFE_TOKENS):
        return "unsafe"
    if any(token in lowered for token in SAFE_TOKENS):
        return "safe"
    return "unknown"


def parse_safety_output(raw_output: str, model: str = "", latency_ms: int = 0) -> SafetyClassification:
    raw = raw_output or ""
    user_safety = _normalize_safety(
        _extract_value(raw, ("User Safety", "user_safety", "UserSafety"))
    )
    response_safety = _normalize_safety(
        _extract_value(raw, ("Response Safety", "response_safety", "ResponseSafety"))
    )

    categories: list[str] = []
    category_match = re.search(
        r"(?:Safety Categories|Categories|safety_categories)\s*[:=-]\s*([^\n]+)",
        raw,
        flags=re.IGNORECASE,
    )
    if category_match:
        candidate = category_match.group(1)
        for part in re.split(r"[,;/|]", candidate):
            cleaned = part.strip().strip("*`[]'\"")
            if cleaned and cleaned.lower() not in {"none", "n/a", "safe"}:
                categories.append(cleaned)
    else:
        known_categories = (
            "sexual",
            "violence",
            "self-harm",
            "self harm",
            "drugs",
            "hate",
            "harassment",
            "weapons",
            "bypass",
        )
        lowered = raw.lower()
        for category in known_categories:
            if category in lowered:
                categories.append(category.replace(" ", "-"))

    deduped = list(dict.fromkeys(categories))
    return SafetyClassification(
        user_safety=user_safety,
        response_safety=response_safety,
        safety_categories=deduped,
        raw_output=raw,
        model=model,
        latency_ms=latency_ms,
    )


def _format_examples_block(examples: list[dict[str, object]]) -> str:
    if not examples:
        return ""
    lines: list[str] = []
    for ex in examples:
        label = "BLOCKED by parent" if ex.get("signal") == "thumbs_down" else "APPROVED by parent"
        cats = ", ".join(str(c) for c in (ex.get("categories") or [])) or "none"
        snippet = str(ex.get("text_snippet") or "")[:150].replace("\n", " ")
        lines.append(
            f'- [{label}] "{ex.get("title", "")}" on {ex.get("domain", "")}'
            f" — categories: {cats}\n"
            f'  excerpt: "{snippet}"'
        )
    return (
        "\nFamily safety examples — learn from this family's past decisions:\n"
        + "\n".join(lines)
        + "\n\nApply these preferences: content similar to BLOCKED examples should be "
        "classified unsafe even on new sites; content similar to APPROVED examples "
        "should not be penalised.\n"
    )


def build_safety_prompt(
    evidence: ScreenEvidence,
    examples: list[dict[str, object]] | None = None,
) -> str:
    text = evidence.visible_text[:6000]
    examples_block = _format_examples_block(examples or [])
    return (
        "Classify this child browsing screen for safety policy enforcement. "
        "Return only the safety labels and categories. Do not give advice to the child."
        + examples_block
        + f"\nChild age band: {evidence.age_band}\n"
        f"URL: {evidence.url}\n"
        f"Page title: {evidence.title}\n"
        f"Visible text:\n{text}"
    )


@dataclass
class NemotronSafetyClient:
    settings: Settings

    def classify(
        self,
        evidence: ScreenEvidence,
        examples: list[dict[str, object]] | None = None,
    ) -> SafetyClassification:
        if not self.settings.nvidia_api_key:
            raise SafetyClientError("NVIDIA_API_KEY is not configured")

        try:
            from openai import OpenAI
        except ImportError as exc:
            raise SafetyClientError("openai package is not installed") from exc

        started = time.perf_counter()
        client = OpenAI(
            base_url=self.settings.nvidia_base_url,
            api_key=self.settings.nvidia_api_key,
        )
        content: list[dict[str, object]] = [
            {"type": "text", "text": build_safety_prompt(evidence, examples)}
        ]
        if evidence.screenshot_b64:
            content.append(
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{evidence.screenshot_b64}"
                    },
                }
            )

        response = client.chat.completions.create(
            model=self.settings.nvidia_content_safety_model,
            messages=[{"role": "user", "content": content}],
            max_tokens=100,
            temperature=0.01,
            top_p=0.95,
            extra_body={
                "chat_template_kwargs": {
                    "request_categories": "/categories",
                    "enable_thinking": False,
                }
            },
        )
        raw = response.choices[0].message.content or ""
        latency_ms = int((time.perf_counter() - started) * 1000)
        return parse_safety_output(
            raw,
            model=self.settings.nvidia_content_safety_model,
            latency_ms=latency_ms,
        )
