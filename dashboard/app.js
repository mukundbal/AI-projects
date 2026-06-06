const API_BASE = "http://127.0.0.1:8000";
const statusNode = document.querySelector("#status");
const eventsNode = document.querySelector("#events");
const policyNode = document.querySelector("#policy");
const refreshButton = document.querySelector("#refresh");

async function loadStatus() {
  const response = await fetch(`${API_BASE}/health`);
  const health = await response.json();
  const heartbeatResponse = await fetch(`${API_BASE}/heartbeat/status`);
  const heartbeat = await heartbeatResponse.json();
  const active = heartbeat.sessions?.filter((s) => s.healthy).length || 0;
  statusNode.textContent =
    `Gateway ${health.status}. NVIDIA key: ${health.nvidia_api_key}. Model: ${health.nvidia_content_safety_model}. Active heartbeats: ${active}.`;
}

function actionClass(action) {
  if (action === "block" || action === "lock") return "action-block";
  if (action === "blur" || action === "warn") return "action-warn";
  return "action-allow";
}

function renderEvents(events) {
  if (!events.length) {
    eventsNode.innerHTML = '<div class="event">No safety events yet.</div>';
    return;
  }

  eventsNode.innerHTML = events
    .map((event) => {
      const categories = event.categories?.length ? event.categories.join(", ") : "none";
      const created = new Date(event.created_at).toLocaleString();
      const domain = event.domain || "";
      const domainAttr = domain ? ` data-domain="${domain}"` : "";
      return `
        <article class="event">
          <div>
            <div class="action ${actionClass(event.action)}">${event.action}</div>
            <div class="meta">${event.risk_level}</div>
          </div>
          <div>
            <strong>${event.title || "Untitled page"}</strong>
            ${domain ? `<div class="meta">${domain}</div>` : ""}
            <div>${event.explanation}</div>
            <div class="meta">Categories: ${categories}</div>
          </div>
          <div class="event-right">
            <div class="meta">${created}</div>
            <div class="feedback">
              <button class="thumb thumb-up" data-event-id="${event.event_id}"${domainAttr} data-signal="thumbs_up" title="Trust this domain">👍</button>
              <button class="thumb thumb-down" data-event-id="${event.event_id}"${domainAttr} data-signal="thumbs_down" title="Block this domain">👎</button>
            </div>
          </div>
        </article>
      `;
    })
    .join("");
}

async function loadEvents() {
  const response = await fetch(`${API_BASE}/events?limit=30`);
  const body = await response.json();
  renderEvents(body.events || []);
}

function chip(label, deletePath) {
  const el = document.createElement("span");
  el.className = "chip";
  el.textContent = label;
  const btn = document.createElement("button");
  btn.className = "chip-remove";
  btn.textContent = "×";
  btn.title = `Remove ${label}`;
  btn.addEventListener("click", async () => {
    await fetch(`${API_BASE}${deletePath}`, { method: "DELETE" });
    await loadPolicy();
  });
  el.appendChild(btn);
  return el;
}

async function loadPolicy() {
  const response = await fetch(`${API_BASE}/policy`);
  const p = await response.json();

  policyNode.textContent = "";

  const sections = [
    { label: "Trusted", items: p.trusted_domains, path: "/policy/domains/trusted" },
    { label: "Restricted", items: p.restricted_domains, path: "/policy/domains/restricted" },
    { label: "Blocked topics", items: p.blocked_topics, path: "/policy/topics/blocked" },
  ];

  sections.forEach(({ label, items, path }) => {
    const row = document.createElement("div");
    row.className = "policy-row";
    const heading = document.createElement("span");
    heading.className = "policy-label";
    heading.textContent = `${label}: `;
    row.appendChild(heading);
    if (items.length) {
      items.forEach((item) => row.appendChild(chip(item, `${path}/${encodeURIComponent(item)}`)));
    } else {
      const none = document.createElement("em");
      none.textContent = "none";
      row.appendChild(none);
    }
    policyNode.appendChild(row);
  });
}

async function submitFeedback(eventId, signal, domain) {
  const url = domain ? `https://${domain}/` : null;
  await fetch(`${API_BASE}/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      event_id: eventId,
      parent_id: "parent",
      signal,
      scope: "domain",
      reason: "",
      url,
    }),
  });
  await refresh();
}

eventsNode.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-signal]");
  if (btn) {
    submitFeedback(btn.dataset.eventId, btn.dataset.signal, btn.dataset.domain || "");
  }
});

async function postPolicy(path, body) {
  await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  await loadPolicy();
}

document.querySelector("#add-trusted").addEventListener("click", () => {
  const val = document.querySelector("#trusted-input").value.trim();
  if (val) postPolicy("/policy/domains/trusted", { domain: val });
});

document.querySelector("#add-restricted").addEventListener("click", () => {
  const val = document.querySelector("#restricted-input").value.trim();
  if (val) postPolicy("/policy/domains/restricted", { domain: val });
});

document.querySelector("#add-topic").addEventListener("click", () => {
  const val = document.querySelector("#topic-input").value.trim();
  if (val) postPolicy("/policy/topics/blocked", { topic: val });
});

async function refresh() {
  try {
    await loadStatus();
    await loadEvents();
    await loadPolicy();
  } catch (error) {
    statusNode.textContent = `Gateway unavailable: ${error.message}`;
  }
}

refreshButton.addEventListener("click", refresh);
refresh();
setInterval(refresh, 2000);
