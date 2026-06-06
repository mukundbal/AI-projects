from __future__ import annotations

import datetime as dt
import textwrap
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape


ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = ROOT / "docs"
MD_PATH = DOCS_DIR / "solution_design.md"
DOCX_PATH = DOCS_DIR / "Kid_Safety_Screen_Guardian_Solution_Design.docx"

TITLE = "Kid Safety Screen Guardian"
SUBTITLE = "Solution Design"
DATE = "June 6, 2026"

REFERENCES = [
    (
        "Source PRD",
        "C:\\Users\\mbal\\Downloads\\Kid_Safety_Screen_Guardian_PRD_v2.docx",
    ),
    (
        "NVIDIA Nemotron 3.5 Content Safety model card",
        "https://build.nvidia.com/nvidia/nemotron-3.5-content-safety/modelcard",
    ),
    (
        "NVIDIA Vision Content Safety guide",
        "https://docs.nvidia.com/nim/vision-language-models/latest/vision-content-safety.html",
    ),
    (
        "NVIDIA hosted NIM API reference",
        "https://docs.api.nvidia.com/nim/reference/llm-apis",
    ),
]


def clean(text: str) -> str:
    return textwrap.dedent(text).strip()


SECTIONS = [
    {
        "heading": "1. Executive Summary",
        "paras": [
            clean(
                """
                Kid Safety Screen Guardian should be implemented as a real-time child safety
                control plane: a Chrome extension and desktop companion observe the active
                screen, a safety gateway classifies screen text and images with NVIDIA
                Nemotron, and a policy engine enforces family-specific decisions within the
                child session.
                """
            ),
            clean(
                """
                The design intentionally separates capture, inference, decisioning,
                enforcement, learning, and parent visibility. This keeps the MVP buildable
                while leaving room for stronger tamper resistance, personalized safety
                policies, safety replay, and parent feedback loops.
                """
            ),
        ],
        "bullets": [
            "Primary model: nvidia/nemotron-3.5-content-safety.",
            "NVIDIA API key is stored only as NVIDIA_API_KEY in server-side environment configuration.",
            "Hosted NIM base URL: https://integrate.api.nvidia.com/v1.",
            "Core decision loop: observe screen, classify content, apply policy, enforce action, explain decision, learn from parent feedback.",
        ],
    },
    {
        "heading": "2. Product Requirements Trace",
        "paras": [
            "The PRD asks for autonomous protection, real-time screen understanding, human feedback learning, family-specific policy, explainable decisions, and tamper resistance.",
        ],
        "table": {
            "headers": ["PRD Requirement", "Design Response", "MVP Treatment"],
            "widths": [2300, 4380, 2680],
            "rows": [
                [
                    "Real-time screen understanding",
                    "Chrome extension captures URL, DOM text, page title, selected YouTube metadata, and low-resolution screenshots; desktop agent watches active app and session state.",
                    "Capture visible tab changes and screenshot deltas every 500-1000 ms during active browsing.",
                ],
                [
                    "Autonomous safety engine",
                    "Safety gateway calls Nemotron, parses safety labels, and sends normalized risk events to the policy engine.",
                    "Block or warn based on unsafe labels, categories, family policy, and confidence proxy signals.",
                ],
                [
                    "Family Safety DNA",
                    "Family profile stores age band, allowed topics, blocked topics, trusted domains, restricted domains, and feedback-derived rules.",
                    "Start with configurable policy presets and durable parent feedback rules.",
                ],
                [
                    "Parent feedback loop",
                    "Thumbs up and thumbs down events update item, domain, topic, and similarity restrictions.",
                    "Persist feedback and apply exact/domain/topic matches in the next session.",
                ],
                [
                    "Tamper resistance",
                    "Native companion monitors browser profile, incognito, extension heartbeat, alternate browser use, VPN indicators, and developer-tool tampering.",
                    "Detect extension heartbeat loss and process/browser switching.",
                ],
            ],
        },
    },
    {
        "heading": "3. Logical Architecture",
        "paras": [
            "The architecture is organized around a low-latency child-session path and a slower parent-observability path.",
            clean(
                """
                Child-session traffic should never expose the NVIDIA API key to the browser extension.
                The extension sends screen evidence to the backend safety gateway, and the gateway
                owns model calls, caching, policy evaluation, logging, and parent notifications.
                """
            ),
        ],
        "diagram": clean(
            """
            Child Chrome Session
              -> Chrome Extension (capture, overlay, URL and DOM signals)
              -> Desktop Companion (native messaging, process/session guard)
              -> Safety Gateway API (classification orchestration)
              -> NVIDIA NIM: nvidia/nemotron-3.5-content-safety
              -> Policy and Learning Engine
              -> Enforcement Response (allow, warn, blur, block, lock, notify)

            Parent Dashboard
              <- Realtime Events / Replay / Feedback
              <- Supabase or Neon database plus object storage
            """
        ),
        "table": {
            "headers": ["Component", "Responsibility", "Recommended MVP Stack"],
            "widths": [2300, 4680, 2380],
            "rows": [
                [
                    "Chrome Extension",
                    "Captures visible page context, screenshot snapshots, YouTube metadata, tab changes, and renders block/warn overlays.",
                    "Manifest V3, service worker, content scripts, chrome.tabs, chrome.scripting, chrome.runtime messaging.",
                ],
                [
                    "Desktop Companion",
                    "Watches active process, browser profile, incognito/guest indicators, extension heartbeat, VPN/proxy hints, and session lock state.",
                    "Python or Node native messaging host for Windows first.",
                ],
                [
                    "Safety Gateway",
                    "Receives screen evidence, packages Nemotron request, parses output, normalizes safety event, and returns an enforcement decision.",
                    "FastAPI or lightweight Python service deployed on Railway, Fly.io, or Render.",
                ],
                [
                    "Policy Engine",
                    "Combines model result, family policy, age band, domain history, parent feedback, and bypass risk into one decision.",
                    "Python module plus persisted policy tables.",
                ],
                [
                    "Parent Dashboard",
                    "Shows live session status, safety events, replay snapshots, policy controls, and feedback actions.",
                    "Next.js on Vercel, Supabase auth/realtime.",
                ],
                [
                    "Data Platform",
                    "Stores profiles, policies, feedback, safety events, snapshots, audit trail, and replay metadata.",
                    "Supabase Postgres or Neon Postgres with object storage for snapshots.",
                ],
            ],
        },
    },
    {
        "heading": "4. Nemotron Content Safety Integration",
        "paras": [
            clean(
                """
                Nemotron 3.5 Content Safety is the central classifier for multimodal risk
                screening. It accepts text and optional image inputs and returns a fixed-shape
                safety string containing User Safety and optional Safety Categories. The gateway
                converts that string into structured fields used by the policy engine.
                """
            ),
            "The hosted integration should use an OpenAI-compatible client pointed at NVIDIA's hosted NIM endpoint.",
        ],
        "table": {
            "headers": ["Setting", "Value"],
            "widths": [2500, 6860],
            "rows": [
                ["Model", "nvidia/nemotron-3.5-content-safety"],
                ["Base URL", "https://integrate.api.nvidia.com/v1"],
                ["Endpoint", "POST /chat/completions through the OpenAI-compatible client"],
                ["Secret", "NVIDIA_API_KEY, server-side only; never ship to extension, frontend, logs, replay, or document artifacts."],
                ["Temperature", "0.01 for deterministic moderation output"],
                ["Max tokens", "100 for short classification output"],
                ["Categories", "Request categories for policy explainability and parent dashboard event labels."],
            ],
        },
        "code": clean(
            """
            client = OpenAI(
                base_url=os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1"),
                api_key=os.environ["NVIDIA_API_KEY"],
            )

            response = client.chat.completions.create(
                model=os.getenv("NVIDIA_CONTENT_SAFETY_MODEL", "nvidia/nemotron-3.5-content-safety"),
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": safety_prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}},
                    ],
                }],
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
            """
        ),
        "bullets": [
            "Input evidence should include URL, page title, extracted visible text, YouTube title/channel/transcript when available, child age band, and a screenshot.",
            "The safety prompt should ask only for classification under the family policy; it should not ask the model to generate advice for the child.",
            "The parser should preserve raw model output for audit but store normalized fields: user_safety, response_safety, safety_categories, model, latency_ms, evidence_hash.",
            "The gateway should rate-limit by session and use screenshot-delta gating so unchanged screens are not repeatedly sent to the model.",
        ],
    },
    {
        "heading": "5. Real-Time Decision Flow",
        "paras": [
            "The child-facing path is optimized for fast, explainable enforcement rather than long reasoning.",
        ],
        "steps": [
            "Extension observes a page or screen change and sends a compact ScreenEvidence payload.",
            "Gateway computes evidence hash, checks cache and exact family restrictions, and decides whether model classification is needed.",
            "Nemotron classifies text and image evidence when cache/policy cannot decide safely.",
            "Policy engine combines model result, family policy, and history into a risk score and action.",
            "Extension applies the action: allow, warn, blur overlay, hard block, session pause, or parent escalation.",
            "Event is persisted for replay, analytics, and feedback learning with privacy-aware retention.",
        ],
        "table": {
            "headers": ["Risk Outcome", "Default Action", "Parent Experience"],
            "widths": [2100, 4260, 3000],
            "rows": [
                [
                    "Safe",
                    "Allow and log lightweight event only if session analytics are enabled.",
                    "Optional timeline entry; no alert.",
                ],
                [
                    "Borderline or age-sensitive",
                    "Show soft warning or blur with continue option based on child age and family policy.",
                    "Reviewable event with thumbs up/down.",
                ],
                [
                    "Unsafe category",
                    "Hard block page or video, pause media, and replace content with clear explanation.",
                    "Immediate alert plus replay snapshot if retention is enabled.",
                ],
                [
                    "Bypass attempt",
                    "Lock safe session or require parent approval.",
                    "High-priority notification and audit trail.",
                ],
                [
                    "Model unavailable",
                    "Use cached/domain policy; for high-risk unknown pages, apply temporary caution block.",
                    "Show outage reason and allow parent override.",
                ],
            ],
        },
    },
    {
        "heading": "6. Data Model",
        "paras": [
            "The data model separates family policy, child session state, safety evidence, and learning signals.",
        ],
        "table": {
            "headers": ["Entity", "Key Fields", "Purpose"],
            "widths": [1900, 3960, 3500],
            "rows": [
                [
                    "families",
                    "id, owner_user_id, plan, created_at",
                    "Tenant boundary for dashboard, children, and policies.",
                ],
                [
                    "child_profiles",
                    "id, family_id, display_name, age_band, default_policy_id",
                    "Child-specific policy and session scope.",
                ],
                [
                    "safety_policies",
                    "id, family_id, age_band, blocked_categories, allowed_topics, trusted_domains",
                    "Family Safety DNA baseline.",
                ],
                [
                    "sessions",
                    "id, child_id, device_id, browser_profile, started_at, ended_at, status",
                    "Safe browsing session lifecycle and current enforcement status.",
                ],
                [
                    "safety_events",
                    "id, session_id, url_hash, decision, categories, model, latency_ms, explanation",
                    "Parent timeline, analytics, and audit trail.",
                ],
                [
                    "screen_snapshots",
                    "id, event_id, storage_uri, thumbnail_uri, ttl_expires_at",
                    "Replay evidence for unsafe or parent-reviewed moments only.",
                ],
                [
                    "feedback_signals",
                    "id, event_id, parent_id, signal, scope, reason, created_at",
                    "Thumbs up/down learning at item, domain, topic, and similarity scope.",
                ],
                [
                    "restriction_rules",
                    "id, policy_id, rule_type, matcher, severity, source_feedback_id",
                    "Durable learned restrictions and allowances.",
                ],
            ],
        },
    },
    {
        "heading": "7. Feedback and Learning",
        "paras": [
            clean(
                """
                Parent feedback is not used to fine-tune Nemotron in the MVP. Instead, it becomes
                deterministic policy state that the engine can apply immediately and explain.
                This avoids opaque model drift while still making the product feel adaptive.
                """
            )
        ],
        "bullets": [
            "Thumbs down on a page creates a restriction rule for the exact URL or video, then offers parent-scoped expansion to domain, topic, channel, or semantic similarity.",
            "Thumbs up suppresses repeated false positives for trusted domains or educational topics, but cannot override hard safety categories without explicit parent setting.",
            "Feedback should be reversible and auditable from the parent dashboard.",
            "Topic and semantic similarity can start with simple keyword/category matching; embeddings can be added later for richer Family Safety DNA.",
        ],
    },
    {
        "heading": "8. Bypass Prevention",
        "paras": [
            "Tamper resistance should be layered because the browser extension alone cannot enforce all desktop behavior.",
        ],
        "table": {
            "headers": ["Bypass Vector", "Detection", "Response"],
            "widths": [2300, 4380, 2680],
            "rows": [
                [
                    "Incognito or guest mode",
                    "Extension profile checks plus desktop companion browser window/profile inspection where available.",
                    "Block session, alert parent, or require parent PIN.",
                ],
                [
                    "Extension disabled",
                    "Heartbeat between extension, companion, and backend.",
                    "Companion locks safe session and raises alert.",
                ],
                [
                    "Alternate browser",
                    "Process monitor detects browser executable outside allowed list.",
                    "Notify parent or lock depending on policy.",
                ],
                [
                    "VPN or proxy",
                    "Network adapter/process indicators and DNS/IP reputation hints.",
                    "Escalate risk and reduce trust in domain allow decisions.",
                ],
                [
                    "Developer tools",
                    "Extension detects devtools side effects when possible; companion detects debug flags/processes.",
                    "Pause session and request parent approval.",
                ],
            ],
        },
    },
    {
        "heading": "9. Security, Privacy, and Compliance",
        "paras": [
            "Because this product processes child browsing data, the privacy posture must be designed into the MVP rather than added later.",
        ],
        "bullets": [
            "Keep NVIDIA_API_KEY only in backend environment variables or a managed secret store.",
            "Never log raw screenshots, API keys, authorization headers, or full child identifiers.",
            "Use short retention for screenshots and store replay snapshots only for unsafe, bypass, or parent-reviewed events.",
            "Hash URLs for analytics and store full URLs only when replay or parent review requires it.",
            "Encrypt data at rest and in transit; separate parent auth from child session tokens.",
            "Add parental consent, export, and deletion flows before production use.",
        ],
    },
    {
        "heading": "10. Latency and Reliability Budget",
        "paras": [
            "The PRD target of sub-500 ms detection requires aggressive gating and caching; every visible change should not become a network model call.",
        ],
        "table": {
            "headers": ["Stage", "Budget", "Design Tactic"],
            "widths": [2300, 1600, 5460],
            "rows": [
                [
                    "Capture and evidence packaging",
                    "50-100 ms",
                    "Use low-resolution JPEG, visible-text extraction, and screenshot-delta thresholds.",
                ],
                [
                    "Gateway cache and policy precheck",
                    "20-50 ms",
                    "Hash evidence, exact-match family restrictions, trusted-domain cache, and recent decision cache.",
                ],
                [
                    "Nemotron request",
                    "250-450 ms target",
                    "One in-flight request per session, short max_tokens, deterministic temperature, no streaming required.",
                ],
                [
                    "Policy decision and extension response",
                    "20-50 ms",
                    "Return compact decision payload and let extension render overlay locally.",
                ],
                [
                    "Parent event stream",
                    "<2 s",
                    "Async persistence and dashboard realtime channel after enforcement.",
                ],
            ],
        },
    },
    {
        "heading": "11. MVP Implementation Plan",
        "paras": [
            "The current workspace is a small Python agent starter. The fastest path is to evolve it into a safety gateway prototype while building the extension and dashboard around it.",
        ],
        "steps": [
            "Create backend configuration for NVIDIA_BASE_URL, NVIDIA_API_KEY, and NVIDIA_CONTENT_SAFETY_MODEL.",
            "Add a Nemotron client module that sends text and optional image evidence and parses fixed-shape safety output.",
            "Add a ScreenEvidence API endpoint that returns a normalized EnforcementDecision.",
            "Build a minimal Chrome extension that captures URL/title/visible text/screenshot and renders allow/warn/block overlays.",
            "Persist safety_events and feedback_signals in Supabase or Neon.",
            "Build a parent dashboard timeline with thumbs up/down actions.",
            "Add desktop companion heartbeat and extension-disable detection for the first tamper-resistance slice.",
        ],
    },
    {
        "heading": "12. Testing and Evaluation",
        "paras": [
            "Evaluation should measure both model classification quality and end-to-end enforcement behavior.",
        ],
        "bullets": [
            "Create a curated test set of safe, unsafe, educational-sensitive, YouTube, and bypass scenarios.",
            "Track false negatives, false positives, latency p50/p95, model availability, cache hit rate, and parent override rate.",
            "Run regression tests on the safety-output parser because model output is text, not guaranteed JSON.",
            "Red-team prompt-image mismatches, violent/sexual thumbnails, unsafe text hidden in images, alternate browser launch, and extension heartbeat loss.",
            "Verify the child never sees raw model categories that could be confusing or harmful; child-facing explanations should be short and age-appropriate.",
        ],
    },
    {
        "heading": "13. Open Decisions",
        "paras": [
            "These choices should be settled before production hardening.",
        ],
        "bullets": [
            "Supported OS for the desktop companion: Windows first or cross-platform from day one.",
            "Snapshot retention defaults and whether parents can disable replay storage.",
            "Age-band policy defaults and category mapping for each age band.",
            "Whether the hackathon MVP uses Supabase or Neon as the primary backend database.",
            "Whether deployment uses hosted NVIDIA NIM only or supports self-hosted NIM for enterprise/private deployments.",
            "Budget controls for NVIDIA API usage during continuous screen classification.",
        ],
    },
]


MARKDOWN = f"""# {TITLE}: {SUBTITLE}

Prepared for: Hackathon prototype

Date: {DATE}

Model: `nvidia/nemotron-3.5-content-safety`

Secret handling: use `NVIDIA_API_KEY` in server-side environment configuration only. The raw key must not be committed, logged, sent to the browser extension, or included in documents.

"""


def render_markdown() -> str:
    parts = [MARKDOWN]
    for section in SECTIONS:
        parts.append(f"## {section['heading']}\n")
        for para in section.get("paras", []):
            parts.append(f"{para}\n")
        if "diagram" in section:
            parts.append(f"```text\n{section['diagram']}\n```\n")
        if "steps" in section:
            for index, step in enumerate(section["steps"], start=1):
                parts.append(f"{index}. {step}")
            parts.append("")
        if "bullets" in section:
            for bullet in section["bullets"]:
                parts.append(f"- {bullet}")
            parts.append("")
        if "code" in section:
            parts.append(f"```python\n{section['code']}\n```\n")
        if "table" in section:
            table = section["table"]
            headers = table["headers"]
            parts.append("| " + " | ".join(headers) + " |")
            parts.append("| " + " | ".join(["---"] * len(headers)) + " |")
            for row in table["rows"]:
                parts.append("| " + " | ".join(cell.replace("|", "/") for cell in row) + " |")
            parts.append("")
    parts.append("## References\n")
    for label, url in REFERENCES:
        parts.append(f"- {label}: {url}")
    parts.append("")
    return "\n".join(parts)


def twips(points: float) -> str:
    return str(int(round(points * 20)))


def half_points(points: float) -> str:
    return str(int(round(points * 2)))


def rpr(font: str = "Calibri", size: float = 11, color: str | None = None, bold: bool = False, italic: bool = False) -> str:
    color_xml = f'<w:color w:val="{color}"/>' if color else ""
    bold_xml = "<w:b/>" if bold else ""
    italic_xml = "<w:i/>" if italic else ""
    return (
        "<w:rPr>"
        f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:cs="{font}"/>'
        f"<w:sz w:val=\"{half_points(size)}\"/>"
        f"<w:szCs w:val=\"{half_points(size)}\"/>"
        f"{color_xml}{bold_xml}{italic_xml}"
        "</w:rPr>"
    )


def run(text: str, font: str = "Calibri", size: float = 11, color: str | None = None, bold: bool = False, italic: bool = False) -> str:
    if not text:
        return ""
    space = ' xml:space="preserve"' if text.startswith(" ") or text.endswith(" ") else ""
    return f"<w:r>{rpr(font, size, color, bold, italic)}<w:t{space}>{escape(text)}</w:t></w:r>"


def paragraph(
    text: str = "",
    style: str | None = None,
    runs: list[str] | None = None,
    before: float | None = None,
    after: float | None = None,
    line: int | None = None,
    num_id: int | None = None,
    ilvl: int = 0,
    keep_next: bool = False,
    border_bottom: str | None = None,
    align: str | None = None,
    page_break_before: bool = False,
) -> str:
    props: list[str] = []
    if style:
        props.append(f'<w:pStyle w:val="{style}"/>')
    if num_id is not None:
        props.append(f'<w:numPr><w:ilvl w:val="{ilvl}"/><w:numId w:val="{num_id}"/></w:numPr>')
    spacing_attrs = []
    if before is not None:
        spacing_attrs.append(f'w:before="{twips(before)}"')
    if after is not None:
        spacing_attrs.append(f'w:after="{twips(after)}"')
    if line is not None:
        spacing_attrs.append(f'w:line="{line}" w:lineRule="auto"')
    if spacing_attrs:
        props.append(f"<w:spacing {' '.join(spacing_attrs)}/>")
    if keep_next:
        props.append("<w:keepNext/>")
    if border_bottom:
        props.append(
            '<w:pBdr><w:bottom w:val="single" w:sz="8" w:space="8" '
            f'w:color="{border_bottom}"/></w:pBdr>'
        )
    if align:
        props.append(f'<w:jc w:val="{align}"/>')
    if page_break_before:
        props.append("<w:pageBreakBefore/>")
    ppr = f"<w:pPr>{''.join(props)}</w:pPr>" if props else ""
    content = "".join(runs) if runs is not None else run(text)
    return f"<w:p>{ppr}{content}</w:p>"


def code_paragraph(text: str) -> str:
    return paragraph(
        runs=[run(text, font="Consolas", size=9.5, color="333333")],
        before=0,
        after=2,
        line=260,
    )


def cell(content: list[str], width: int, fill: str | None = None, header: bool = False) -> str:
    fill_xml = f'<w:shd w:fill="{fill}" w:val="clear"/>' if fill else ""
    tc_pr = (
        "<w:tcPr>"
        f'<w:tcW w:w="{width}" w:type="dxa"/>'
        f"{fill_xml}"
        '<w:tcMar><w:top w:w="80" w:type="dxa"/><w:left w:w="120" w:type="dxa"/>'
        '<w:bottom w:w="80" w:type="dxa"/><w:right w:w="120" w:type="dxa"/></w:tcMar>'
        '<w:vAlign w:val="center"/>'
        "</w:tcPr>"
    )
    if header:
        paras = [paragraph(runs=[run(str(item), size=10.5, bold=True, color="0B2545")], after=3, line=264) for item in content]
    else:
        paras = [paragraph(runs=[run(str(item), size=10.2)], after=3, line=264) for item in content]
    return f"<w:tc>{tc_pr}{''.join(paras)}</w:tc>"


def table(headers: list[str], rows: list[list[str]], widths: list[int]) -> str:
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    tbl_pr = (
        "<w:tblPr>"
        '<w:tblStyle w:val="TableGrid"/>'
        '<w:tblW w:w="9360" w:type="dxa"/>'
        '<w:tblInd w:w="120" w:type="dxa"/>'
        '<w:tblLayout w:type="fixed"/>'
        '<w:tblBorders>'
        '<w:top w:val="single" w:sz="4" w:color="D7DBE2"/>'
        '<w:left w:val="single" w:sz="4" w:color="D7DBE2"/>'
        '<w:bottom w:val="single" w:sz="4" w:color="D7DBE2"/>'
        '<w:right w:val="single" w:sz="4" w:color="D7DBE2"/>'
        '<w:insideH w:val="single" w:sz="4" w:color="D7DBE2"/>'
        '<w:insideV w:val="single" w:sz="4" w:color="D7DBE2"/>'
        '</w:tblBorders>'
        '<w:tblCellMar><w:top w:w="80" w:type="dxa"/><w:left w:w="120" w:type="dxa"/>'
        '<w:bottom w:w="80" w:type="dxa"/><w:right w:w="120" w:type="dxa"/></w:tblCellMar>'
        "</w:tblPr>"
    )
    header_row = "<w:tr><w:trPr><w:tblHeader/></w:trPr>" + "".join(
        cell([h], w, fill="F2F4F7", header=True) for h, w in zip(headers, widths)
    ) + "</w:tr>"
    body_rows = []
    for row in rows:
        body_rows.append("<w:tr>" + "".join(cell([item], w) for item, w in zip(row, widths)) + "</w:tr>")
    return f"<w:tbl>{tbl_pr}<w:tblGrid>{grid}</w:tblGrid>{header_row}{''.join(body_rows)}</w:tbl>"


def document_xml() -> str:
    body: list[str] = []
    body.append(paragraph("SOLUTION DESIGN", runs=[run("SOLUTION DESIGN", size=23, color="000000", bold=True)], after=4, line=264))
    body.append(paragraph(f"{TITLE}: {SUBTITLE}", runs=[run(f"{TITLE}: {SUBTITLE}", size=14, color="373737")], after=14, line=264))
    metadata = [
        ("Prepared for: ", "Hackathon prototype"),
        ("Date: ", DATE),
        ("Source: ", "Kid Safety Screen Guardian PRD v2"),
        ("Primary model: ", "nvidia/nemotron-3.5-content-safety"),
        ("Secret policy: ", "Use NVIDIA_API_KEY server-side only; raw key excluded from this document."),
    ]
    for label, value in metadata:
        body.append(paragraph(runs=[run(label, bold=True), run(value)], after=2, line=264))
    body.append(paragraph("", after=10, border_bottom="2E74B5"))
    for section in SECTIONS:
        body.append(paragraph(section["heading"], style="Heading1", after=8, keep_next=True))
        for para in section.get("paras", []):
            body.append(paragraph(para, after=6, line=264))
        if "diagram" in section:
            for line_text in section["diagram"].splitlines():
                body.append(code_paragraph(line_text))
            body.append(paragraph("", after=4))
        if "steps" in section:
            for step in section["steps"]:
                body.append(paragraph(step, num_id=2, after=4, line=280))
        if "bullets" in section:
            for bullet in section["bullets"]:
                body.append(paragraph(bullet, num_id=1, after=4, line=280))
        if "code" in section:
            body.append(paragraph("Integration sketch", style="Heading3", after=4, keep_next=True))
            for code_line in section["code"].splitlines():
                body.append(code_paragraph(code_line))
            body.append(paragraph("", after=4))
        if "table" in section:
            table_def = section["table"]
            body.append(table(table_def["headers"], table_def["rows"], table_def["widths"]))
            body.append(paragraph("", after=8))
    body.append(paragraph("References", style="Heading1", after=8, keep_next=True))
    for label, url in REFERENCES:
        body.append(paragraph(runs=[run(f"{label}: ", bold=True), run(url)], num_id=1, after=4, line=280))
    sect_pr = (
        '<w:sectPr>'
        '<w:headerReference w:type="default" r:id="rId1"/>'
        '<w:footerReference w:type="default" r:id="rId2"/>'
        '<w:pgSz w:w="12240" w:h="15840"/>'
        '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" '
        'w:header="708" w:footer="708" w:gutter="0"/>'
        '<w:cols w:space="720"/>'
        '<w:docGrid w:linePitch="360"/>'
        '</w:sectPr>'
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:wpc="http://schemas.microsoft.com/office/word/2010/wordprocessingCanvas" '
        'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
        'xmlns:o="urn:schemas-microsoft-com:office:office" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
        'xmlns:v="urn:schemas-microsoft-com:vml" '
        'xmlns:wp14="http://schemas.microsoft.com/office/word/2010/wordprocessingDrawing" '
        'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
        'xmlns:w10="urn:schemas-microsoft-com:office:word" '
        'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
        'xmlns:wpg="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup" '
        'xmlns:wpi="http://schemas.microsoft.com/office/word/2010/wordprocessingInk" '
        'xmlns:wne="http://schemas.microsoft.com/office/word/2006/wordml" '
        'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" '
        'mc:Ignorable="w14 wp14">'
        f"<w:body>{''.join(body)}{sect_pr}</w:body></w:document>"
    )


def styles_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:docDefaults>
    <w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr></w:rPrDefault>
    <w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="264" w:lineRule="auto"/></w:pPr></w:pPrDefault>
  </w:docDefaults>
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/><w:qFormat/>
    <w:pPr><w:spacing w:after="120" w:line="264" w:lineRule="auto"/></w:pPr>
    <w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading1">
    <w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>
    <w:pPr><w:keepNext/><w:outlineLvl w:val="0"/><w:spacing w:before="320" w:after="160" w:line="264" w:lineRule="auto"/></w:pPr>
    <w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/><w:b/><w:color w:val="2E74B5"/><w:sz w:val="32"/><w:szCs w:val="32"/></w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading2">
    <w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>
    <w:pPr><w:keepNext/><w:outlineLvl w:val="1"/><w:spacing w:before="240" w:after="120" w:line="264" w:lineRule="auto"/></w:pPr>
    <w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/><w:b/><w:color w:val="2E74B5"/><w:sz w:val="26"/><w:szCs w:val="26"/></w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading3">
    <w:name w:val="heading 3"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>
    <w:pPr><w:keepNext/><w:outlineLvl w:val="2"/><w:spacing w:before="160" w:after="80" w:line="264" w:lineRule="auto"/></w:pPr>
    <w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/><w:b/><w:color w:val="1F4D78"/><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Header">
    <w:name w:val="header"/><w:basedOn w:val="Normal"/>
    <w:pPr><w:spacing w:after="0"/></w:pPr>
    <w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:color w:val="666666"/><w:sz w:val="18"/></w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Footer">
    <w:name w:val="footer"/><w:basedOn w:val="Normal"/>
    <w:pPr><w:spacing w:after="0"/></w:pPr>
    <w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:color w:val="666666"/><w:sz w:val="18"/></w:rPr>
  </w:style>
  <w:style w:type="table" w:styleId="TableGrid">
    <w:name w:val="Table Grid"/><w:basedOn w:val="TableNormal"/><w:uiPriority w:val="59"/><w:qFormat/>
    <w:tblPr><w:tblBorders><w:top w:val="single" w:sz="4" w:color="D7DBE2"/><w:left w:val="single" w:sz="4" w:color="D7DBE2"/><w:bottom w:val="single" w:sz="4" w:color="D7DBE2"/><w:right w:val="single" w:sz="4" w:color="D7DBE2"/><w:insideH w:val="single" w:sz="4" w:color="D7DBE2"/><w:insideV w:val="single" w:sz="4" w:color="D7DBE2"/></w:tblBorders></w:tblPr>
  </w:style>
</w:styles>
"""


def numbering_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:numbering xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:abstractNum w:abstractNumId="1">
    <w:multiLevelType w:val="singleLevel"/>
    <w:lvl w:ilvl="0">
      <w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="&#8226;"/><w:lvlJc w:val="left"/>
      <w:pPr><w:tabs><w:tab w:val="num" w:pos="720"/></w:tabs><w:ind w:left="720" w:hanging="360"/><w:spacing w:after="160" w:line="280" w:lineRule="auto"/></w:pPr>
      <w:rPr><w:rFonts w:ascii="Symbol" w:hAnsi="Symbol" w:hint="default"/></w:rPr>
    </w:lvl>
  </w:abstractNum>
  <w:abstractNum w:abstractNumId="2">
    <w:multiLevelType w:val="singleLevel"/>
    <w:lvl w:ilvl="0">
      <w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/><w:lvlJc w:val="left"/>
      <w:pPr><w:tabs><w:tab w:val="num" w:pos="720"/></w:tabs><w:ind w:left="720" w:hanging="360"/><w:spacing w:after="160" w:line="280" w:lineRule="auto"/></w:pPr>
    </w:lvl>
  </w:abstractNum>
  <w:num w:numId="1"><w:abstractNumId w:val="1"/></w:num>
  <w:num w:numId="2"><w:abstractNumId w:val="2"/></w:num>
</w:numbering>
"""


def header_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'{paragraph(runs=[run("Kid Safety Screen Guardian | Solution Design", size=9, color="666666")], style="Header", after=0)}'
        "</w:hdr>"
    )


def footer_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:p><w:pPr><w:pStyle w:val="Footer"/><w:jc w:val="right"/></w:pPr>'
        f'{run("Confidential design draft | Page ", size=9, color="666666")}'
        '<w:fldSimple w:instr="PAGE"><w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:sz w:val="18"/><w:color w:val="666666"/></w:rPr><w:t>1</w:t></w:r></w:fldSimple>'
        '</w:p></w:ftr>'
    )


def content_types_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
  <Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>
  <Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>
  <Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>
  <Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>
  <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
  <Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
</Types>
"""


def rels_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>
"""


def document_rels_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
  <Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering" Target="numbering.xml"/>
  <Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" Target="settings.xml"/>
</Relationships>
"""


def settings_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:settings xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:zoom w:percent="100"/>
  <w:defaultTabStop w:val="720"/>
  <w:characterSpacingControl w:val="doNotCompress"/>
  <w:compat/>
</w:settings>
"""


def core_xml() -> str:
    now = dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <dc:title>{escape(TITLE)}: {escape(SUBTITLE)}</dc:title>
  <dc:creator>Codex</dc:creator>
  <cp:lastModifiedBy>Codex</cp:lastModifiedBy>
  <dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created>
  <dcterms:modified xsi:type="dcterms:W3CDTF">{now}</dcterms:modified>
</cp:coreProperties>
"""


def app_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">
  <Application>Codex</Application>
  <DocSecurity>0</DocSecurity>
  <ScaleCrop>false</ScaleCrop>
  <Company></Company>
  <LinksUpToDate>false</LinksUpToDate>
  <SharedDoc>false</SharedDoc>
  <HyperlinksChanged>false</HyperlinksChanged>
  <AppVersion>16.0000</AppVersion>
</Properties>
"""


def build_docx() -> None:
    DOCS_DIR.mkdir(exist_ok=True)
    with zipfile.ZipFile(DOCX_PATH, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types_xml())
        z.writestr("_rels/.rels", rels_xml())
        z.writestr("docProps/core.xml", core_xml())
        z.writestr("docProps/app.xml", app_xml())
        z.writestr("word/document.xml", document_xml())
        z.writestr("word/_rels/document.xml.rels", document_rels_xml())
        z.writestr("word/styles.xml", styles_xml())
        z.writestr("word/numbering.xml", numbering_xml())
        z.writestr("word/settings.xml", settings_xml())
        z.writestr("word/header1.xml", header_xml())
        z.writestr("word/footer1.xml", footer_xml())


def main() -> None:
    DOCS_DIR.mkdir(exist_ok=True)
    MD_PATH.write_text(render_markdown(), encoding="utf-8")
    build_docx()
    print(f"Wrote {MD_PATH}")
    print(f"Wrote {DOCX_PATH}")


if __name__ == "__main__":
    main()
