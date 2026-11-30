/**
 * Pure functions of the alert export (ADR-0017).
 *
 * No Apps Script services are used here, so the functions can be tested with
 * Node's built-in test runner. In Apps Script all files share one global scope;
 * in Node they are exported as a module.
 */

const RETENTION_DAYS = 3;
const REMEMBER_DAYS = 7;
const DAY_MS = 24 * 60 * 60 * 1000;
const RUN_START_HOUR = 7;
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
 */
function pruneExported(exported, now, days = REMEMBER_DAYS) {
  const cutoff = now.getTime() - days * DAY_MS;
  const kept = {};
  for (const [id, exportedAt] of Object.entries(exported)) {
    if (exportedAt >= cutoff) {
      kept[id] = exportedAt;
    }
  }
  return kept;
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
 * Whether the export should start the daily retrieval run (ADR-0026): once per
 * local day, at the first export at or after the start hour.
 * localDate is "YYYY-MM-DD" and localHour 0-23, both in German time.
 */
function shouldStartRun(localDate, localHour, lastStartDate, startHour = RUN_START_HOUR) {
  return localHour >= startHour && localDate !== lastStartDate;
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
    retentionCutoff,
    selectNew,
    pruneExported,
    findBody,
    normalizeBase64,
    header,
    buildRecord,
    RUN_START_HOUR,
    DEFAULT_WORKFLOW,
    shouldStartRun,
    dispatchRequest,
  };
}
