from __future__ import annotations

import hashlib
from urllib.parse import urlparse

from .schemas import ScreenEvidence


def normalize_domain(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.netloc or parsed.path.split("/", 1)[0]
    host = host.lower().split("@")[-1].split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    return host


def evidence_hash(evidence: ScreenEvidence) -> str:
    normalized_text = " ".join(evidence.visible_text.lower().split())
    payload = "\n".join(
        [
            evidence.session_id,
            evidence.child_profile_id,
            evidence.age_band,
            str(evidence.url).lower(),
            evidence.title.strip().lower(),
            normalized_text[:4000],
            evidence.screenshot_b64[:4096] if evidence.screenshot_b64 else "",
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def url_hash(url: str) -> str:
    return hashlib.sha256(url.lower().encode("utf-8")).hexdigest()
