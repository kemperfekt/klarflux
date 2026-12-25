/**
 * Alert export (ADR-0017): copies new messages from the alert label into the
 * buffer folder and deletes buffer files after the retention period.
 *
 * Script properties:
 *   LABEL      name of the Gmail label with job alerts (set by the candidate)
 *   FOLDER_ID  buffer folder, created by setup()
 *   EXPORTED   JSON map of exported message IDs to export time (managed here)
 *   GITHUB_TOKEN       fine-grained token that may only run workflows in the
 *                      repository (ADR-0037); without it, no run is started
 *   GITHUB_REPOSITORY  owner/name of the repository
 *   GITHUB_WORKFLOW    workflow file, default retrieve-postings.yml
 *   LAST_RUN_START     slot of the last started run, such as 2026-12-22T06
 *                      (managed here)
 *
 * Messages are only read; labels and read status are never changed.
 * Logs contain counts only (P8).
 */

const FOLDER_NAME = "Klarflux alert buffer";

/** Run once by hand: creates the buffer folder and the hourly trigger. */
function setup() {
  const props = PropertiesService.getScriptProperties();
  if (!props.getProperty("LABEL")) {
    throw new Error("Set the script property LABEL first.");
  }
  if (!props.getProperty("FOLDER_ID")) {
    const folder = Drive.Files.create({
      name: FOLDER_NAME,
      mimeType: "application/vnd.google-apps.folder",
    });
    props.setProperty("FOLDER_ID", folder.id);
  }
  ScriptApp.getProjectTriggers()
    .filter((t) => t.getHandlerFunction() === "exportAlerts")
    .forEach((t) => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger("exportAlerts").timeBased().everyHours(1).create();
  exportAlerts();
}

/** Hourly: export new alert messages and delete expired buffer files. */
function exportAlerts() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(30 * 1000)) {
    console.log("alerts.export skipped=locked");
    return;
  }
  try {
    const props = PropertiesService.getScriptProperties();
    const folderId = props.getProperty("FOLDER_ID");
    const labelId = findLabelId(props.getProperty("LABEL"));
    const now = new Date();
    const exported = pruneExported(JSON.parse(props.getProperty("EXPORTED") || "{}"), now);

    const ids = listMessageIds(labelId, RETENTION_DAYS);
    const fresh = selectNew(ids, exported);
    for (const id of fresh) {
      const message = Gmail.Users.Messages.get("me", id, { format: "full" });
      const record = buildRecord(message, decodeBase64Url);
      Drive.Files.create(
        { name: `${id}.json`, parents: [folderId], mimeType: "application/json" },
        Utilities.newBlob(JSON.stringify(record), "application/json"),
      );
      exported[id] = now.getTime();
      props.setProperty("EXPORTED", JSON.stringify(pruneExported(exported, now)));
    }

    const deleted = deleteExpired(folderId, retentionCutoff(now));
    console.log(`alerts.export listed=${ids.length} exported=${fresh.length} deleted=${deleted}`);
    startDueRun(props, now);
  } finally {
    lock.releaseLock();
  }
}

/** Start the retrieval run after an export when a start slot is due (ADR-0037). */
function startDueRun(props, now) {
  const token = props.getProperty("GITHUB_TOKEN");
  const repository = props.getProperty("GITHUB_REPOSITORY");
  if (!token || !repository) {
    return;
  }
  const localDate = Utilities.formatDate(now, "Europe/Berlin", "yyyy-MM-dd");
  const localHour = Number(Utilities.formatDate(now, "Europe/Berlin", "H"));
  const slot = dueRunSlot(localDate, localHour, props.getProperty("LAST_RUN_START"));
  if (!slot) {
    return;
  }
  const workflow = props.getProperty("GITHUB_WORKFLOW") || DEFAULT_WORKFLOW;
  const request = dispatchRequest(repository, workflow, token);
  const status = UrlFetchApp.fetch(request.url, request.options).getResponseCode();
  if (status === 204) {
    props.setProperty("LAST_RUN_START", slot);
  }
  console.log(`run.start status=${status}`);
}

function findLabelId(name) {
  const labels = Gmail.Users.Labels.list("me").labels || [];
  const label = labels.find((l) => l.name === name);
  if (!label) {
    throw new Error("Label not found; check the script property LABEL.");
  }
  return label.id;
}

function listMessageIds(labelId, days) {
  const ids = [];
  let pageToken;
  do {
    const page = Gmail.Users.Messages.list("me", {
      labelIds: [labelId],
      q: `newer_than:${days}d`,
      pageToken,
    });
    (page.messages || []).forEach((m) => ids.push(m.id));
    pageToken = page.nextPageToken;
  } while (pageToken);
  return ids;
}

/** Permanently delete buffer files created before the cutoff; returns the count. */
function deleteExpired(folderId, cutoff) {
  let deleted = 0;
  let pageToken;
  do {
    const page = Drive.Files.list({
      q: `'${folderId}' in parents and createdTime < '${cutoff.toISOString()}'`,
      fields: "nextPageToken, files(id)",
      pageToken,
    });
    for (const file of page.files || []) {
      Drive.Files.remove(file.id);
      deleted += 1;
    }
    pageToken = page.nextPageToken;
  } while (pageToken);
  return deleted;
}

/**
 * Decode a Gmail body. Depending on the service, the data arrives as a byte
 * array or as Base64 text (URL-safe or standard, with or without padding).
 */
function decodeBase64Url(data) {
  if (Array.isArray(data)) {
    return Utilities.newBlob(data).getDataAsString("UTF-8");
  }
  const bytes = Utilities.base64DecodeWebSafe(normalizeBase64(data));
  return Utilities.newBlob(bytes).getDataAsString("UTF-8");
}
