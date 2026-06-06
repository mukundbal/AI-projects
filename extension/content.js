if (location.hostname === "127.0.0.1" || location.hostname === "localhost") {
  // Never classify the local gateway or dashboard — stop here.
  throw new Error("Screen Guardian: skipping localhost");
}

let lastFingerprint = "";
let overlay;

function visibleText() {
  const text = document.body?.innerText || "";
  return text.replace(/\s+/g, " ").trim().slice(0, 9000);
}

function fingerprint(payload) {
  return `${payload.url}|${payload.title}|${payload.visibleText.slice(0, 2000)}`;
}

function sendEvidence() {
  const payload = {
    url: location.href,
    title: document.title,
    visibleText: visibleText()
  };
  const current = fingerprint(payload);
  if (current === lastFingerprint) {
    return;
  }
  lastFingerprint = current;
  chrome.runtime.sendMessage({ type: "guardian-evidence", payload });
}

function ensureOverlay() {
  if (overlay) {
    return overlay;
  }
  overlay = document.createElement("div");
  overlay.id = "kid-safety-screen-guardian-overlay";
  overlay.style.cssText = [
    "position:fixed",
    "inset:0",
    "z-index:2147483647",
    "display:none",
    "align-items:center",
    "justify-content:center",
    "padding:32px",
    "font-family:Arial,sans-serif",
    "background:rgba(16,20,24,0.92)",
    "color:white",
    "text-align:center"
  ].join(";");
  document.documentElement.appendChild(overlay);
  return overlay;
}

function renderDecision(decision) {
  const node = ensureOverlay();
  if (decision.action === "allow" || decision.action === "notify") {
    node.style.display = "none";
    document.documentElement.style.filter = "";
    return;
  }

  if (decision.action === "blur" || decision.action === "warn") {
    document.documentElement.style.filter = "blur(8px)";
  }

  node.textContent = "";
  const container = document.createElement("div");
  container.style.cssText = "max-width:520px";

  const heading = document.createElement("h1");
  heading.style.cssText = "margin:0 0 12px;font-size:28px";
  heading.textContent = "Safety pause";

  const explanationEl = document.createElement("p");
  explanationEl.style.cssText = "margin:0 0 20px;font-size:18px;line-height:1.4";
  explanationEl.textContent = decision.explanation;

  const metaEl = document.createElement("p");
  metaEl.style.cssText = "margin:0;font-size:13px;opacity:.8";
  metaEl.textContent = `Action: ${decision.action} | Risk: ${decision.risk_level}`;

  container.append(heading, explanationEl, metaEl);
  node.appendChild(container);
  node.style.display = "flex";
}

chrome.runtime.onMessage.addListener((message) => {
  if (message.type === "guardian-decision") {
    renderDecision(message.decision);
  }
  if (message.type === "guardian-error") {
    renderDecision({
      action: "warn",
      risk_level: "unknown",
      explanation: "Safety gateway is unavailable right now."
    });
  }
});

sendEvidence();
setInterval(sendEvidence, 1000);
