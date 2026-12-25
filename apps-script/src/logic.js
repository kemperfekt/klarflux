/**
 * Pure functions of the alert export (ADR-0017).
 *
 * No Apps Script services are used here, so the functions can be tested with
 * Node's built-in test runner. In Apps Script all files share one global scope;
 * in Node they are exported as a module.
 */

const RETENTION_DAYS = 3;
const REMEMBER_DAYS = 4;
/** A script property holds at most 9 KB; an entry takes 33 bytes. */
const MAX_REMEMBERED = 260;
const DAY_MS = 24 * 60 * 60 * 1000;
const RUN_START_HOURS = [6, 12, 18];
const DEFAULT_WORKFLOW = "retrieve-postings.yml";

/** Point in time before which buffer files are deleted. */
function retentionCutoff(now, days = RETENTION_DAYS) {
  return new Date(now.getTime() - days * DAY_MS);
}

/** Message IDs that have not been exported yet, in the given order. */
function selectNew(messageIds, exported) {
  return messageIds.filter((id) => !Object.prototype.hasOwnProperty.call(exported, id));
}

/**
 * Forget exported message IDs older than the remembered period.
 * The period is longer than the query window, so no message is exported twice.
 * Only the newest ``max`` are kept: beyond the size limit nothing could be saved
 * and the export would stop, while a message exported twice does no harm.
 */
function pruneExported(exported, now, days = REMEMBER_DAYS, max = MAX_REMEMBERED) {
  const cutoff = now.getTime() - days * DAY_MS;
  const kept = Object.entries(exported)
    .filter(([, exportedAt]) => exportedAt >= cutoff)
    .sort((a, b) => b[1] - a[1])
    .slice(0, max);
  return Object.fromEntries(kept);
}

/** Find the body of a Gmail API message payload: HTML if present, else plain text. */
function findBody(payload, decode) {
  const parts = [];
  const walk = (part) => {
    if (!part) return;
    parts.push(part);
    (part.parts || []).forEach(walk);
  };
  walk(payload);
  for (const mimeType of ["text/html", "text/plain"]) {
    const part = parts.find((p) => p.mimeType === mimeType && p.body && p.body.data);
    if (part) {
      return { mimeType, content: decode(part.body.data) };
    }
  }
  return null;
}

/** Turn Base64 text of any common variant into padded URL-safe Base64. */
function normalizeBase64(text) {
  const safe = String(text).replace(/\s/g, "").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return safe + "=".repeat((4 - (safe.length % 4)) % 4);
}

/** Value of a header, case-insensitive, or null. */
function header(payload, name) {
  const wanted = name.toLowerCase();
  const found = (payload.headers || []).find((h) => h.name.toLowerCase() === wanted);
  return found ? found.value : null;
}

/** The record written to the buffer: only the fields ADR-0017 allows. */
function buildRecord(message, decode) {
  const payload = message.payload || {};
  const body = findBody(payload, decode);
  return {
    message_id: message.id,
    received_at: new Date(Number(message.internalDate)).toISOString(),
    sender: header(payload, "From"),
    subject: header(payload, "Subject"),
    body_type: body ? body.mimeType : null,
    body: body ? body.content : null,
  };
}

/**
 * The start slot that is due, or null (ADR-0037): the export starts the
 * retrieval run at its first run at or after each start hour. A slot is due
 * until a start succeeded, or until the next one replaces it.
 * localDate is "YYYY-MM-DD" and localHour 0-23, both in German time;
 * lastSlot is the slot of the last started run.
 */
function dueRunSlot(localDate, localHour, lastSlot, startHours = RUN_START_HOURS) {
  const passed = startHours.filter((hour) => hour <= localHour);
  if (passed.length === 0) {
    return null;
  }
  const slot = `${localDate}T${String(Math.max(...passed)).padStart(2, "0")}`;
  return slot === lastSlot ? null : slot;
}

/** Request for GitHub's workflow dispatch API; the token stays out of logs. */
function dispatchRequest(repository, workflow, token) {
  return {
    url: `https://api.github.com/repos/${repository}/actions/workflows/${workflow}/dispatches`,
    options: {
      method: "post",
      contentType: "application/json",
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
      },
      payload: JSON.stringify({ ref: "main", inputs: { trigger: "scheduled" } }),
      muteHttpExceptions: true,
    },
  };
}

if (typeof module !== "undefined") {
  module.exports = {
    RETENTION_DAYS,
    REMEMBER_DAYS,
    MAX_REMEMBERED,
    retentionCutoff,
    selectNew,
    pruneExported,
    findBody,
    normalizeBase64,
    header,
    buildRecord,
    RUN_START_HOURS,
    DEFAULT_WORKFLOW,
    dueRunSlot,
    dispatchRequest,
  };
}
