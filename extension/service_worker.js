const GATEWAY_URL = "http://127.0.0.1:8000/screen-evidence";
const HEARTBEAT_URL = "http://127.0.0.1:8000/heartbeat";
const SESSION_ID = `session-${Date.now()}`;
const CHILD_PROFILE_ID = "demo-child";
const AGE_BAND = "8_12";

// Safely send a message to a tab — silently drops if the content script
// is not running (tab closed, navigated, or excluded by manifest).
async function safeSend(tabId, message) {
  try {
    await chrome.tabs.sendMessage(tabId, message);
  } catch (err) {
    if (!err.message?.includes("Receiving end does not exist")) {
      console.warn("safeSend unexpected error:", err.message);
    }
  }
}

async function captureScreenshot() {
  try {
    const dataUrl = await chrome.tabs.captureVisibleTab(null, { format: "jpeg", quality: 40 });
    return dataUrl.split(",")[1] || null;
  } catch {
    return null;
  }
}

async function classify(tabId, payload) {
  const screenshotB64 = await captureScreenshot();
  const body = {
    session_id: SESSION_ID,
    child_profile_id: CHILD_PROFILE_ID,
    age_band: AGE_BAND,
    url: payload.url,
    title: payload.title || "",
    visible_text: payload.visibleText || "",
    browser: "chrome-extension",
    screenshot_b64: screenshotB64,
  };

  const response = await fetch(GATEWAY_URL, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  });

  if (!response.ok) {
    throw new Error(`Gateway returned ${response.status}`);
  }

  const decision = await response.json();
  await safeSend(tabId, { type: "guardian-decision", decision });
}

chrome.runtime.onMessage.addListener((message, sender) => {
  if (message.type !== "guardian-evidence" || !sender.tab?.id) {
    return false;
  }

  classify(sender.tab.id, message.payload).catch((error) => {
    safeSend(sender.tab.id, { type: "guardian-error", message: error.message });
  });
  return false;
});

async function sendHeartbeat() {
  await fetch(HEARTBEAT_URL, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      session_id: SESSION_ID,
      child_profile_id: CHILD_PROFILE_ID,
      source: "extension",
      browser: "chrome-extension",
      status: "active"
    })
  });
}

setInterval(() => {
  sendHeartbeat().catch(() => {});
}, 5000);
sendHeartbeat().catch(() => {});
