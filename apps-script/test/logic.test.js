const test = require("node:test");
const assert = require("node:assert/strict");
const logic = require("../src/logic.js");

const NOW = new Date("2026-11-25T12:00:00Z");
const DAY = 24 * 60 * 60 * 1000;
const decode = (data) => Buffer.from(data, "base64url").toString("utf8");
const encode = (text) => Buffer.from(text, "utf8").toString("base64url");

test("retention cutoff is three days before now", () => {
  assert.equal(logic.retentionCutoff(NOW).toISOString(), "2026-11-22T12:00:00.000Z");
});

test("only messages not exported yet are selected, in order", () => {
  assert.deepEqual(logic.selectNew(["a", "b", "c"], { b: 1 }), ["a", "c"]);
});

test("remembered IDs outlive the query window", () => {
  assert.ok(logic.REMEMBER_DAYS > logic.RETENTION_DAYS);
});

test("old exported IDs are forgotten, recent ones kept", () => {
  const exported = { old: NOW.getTime() - 8 * DAY, recent: NOW.getTime() - 6 * DAY };
  assert.deepEqual(Object.keys(logic.pruneExported(exported, NOW)), ["recent"]);
});

test("HTML body is preferred over plain text, also in nested parts", () => {
  const payload = {
    mimeType: "multipart/mixed",
    parts: [
      {
        mimeType: "multipart/alternative",
        parts: [
          { mimeType: "text/plain", body: { data: encode("plain") } },
          { mimeType: "text/html", body: { data: encode("<p>Größe</p>") } },
        ],
      },
    ],
  };
  assert.deepEqual(logic.findBody(payload, decode), {
    mimeType: "text/html",
    content: "<p>Größe</p>",
  });
});

test("plain text is used when there is no HTML", () => {
  const payload = { mimeType: "text/plain", body: { data: encode("plain") } };
  assert.equal(logic.findBody(payload, decode).content, "plain");
});

test("a message without body yields null", () => {
  assert.equal(logic.findBody({ mimeType: "multipart/mixed", parts: [] }, decode), null);
});

test("record contains only the allowed fields", () => {
  const message = {
    id: "m1",
    internalDate: String(NOW.getTime()),
    payload: {
      mimeType: "text/html",
      headers: [
        { name: "from", value: "Alerts <alerts@portal.example.com>" },
        { name: "Subject", value: "3 new jobs" },
        { name: "To", value: "mara@example.com" },
      ],
      body: { data: encode("<p>jobs</p>") },
    },
  };
  assert.deepEqual(logic.buildRecord(message, decode), {
    message_id: "m1",
    received_at: "2026-11-25T12:00:00.000Z",
    sender: "Alerts <alerts@portal.example.com>",
    subject: "3 new jobs",
    body_type: "text/html",
    body: "<p>jobs</p>",
  });
});

test("Base64 variants are normalised to padded URL-safe Base64", () => {
  const text = "Größe ✓ <a href=\"https://jobs.example.com/?a=1&b=2\">";
  const standard = Buffer.from(text, "utf8").toString("base64");
  const urlSafe = Buffer.from(text, "utf8").toString("base64url");
  for (const variant of [standard, urlSafe, urlSafe.replace(/=+$/, ""), `${standard}\n`]) {
    const normalised = logic.normalizeBase64(variant);
    assert.equal(normalised.length % 4, 0);
    assert.doesNotMatch(normalised, /[+/]/);
    assert.equal(Buffer.from(normalised, "base64url").toString("utf8"), text);
  }
});

test("the daily run starts at the first export from 07:00, once per day", () => {
  assert.equal(logic.shouldStartRun("2026-11-30", 6, "2026-11-29"), false);
  assert.equal(logic.shouldStartRun("2026-11-30", 7, "2026-11-29"), true);
  assert.equal(logic.shouldStartRun("2026-11-30", 8, "2026-11-30"), false);
  assert.equal(logic.shouldStartRun("2026-11-30", 15, undefined), true);
});

test("the dispatch request runs the workflow on main as a scheduled run", () => {
  const request = logic.dispatchRequest("owner/repo", logic.DEFAULT_WORKFLOW, "t0ken");
  assert.equal(
    request.url,
    "https://api.github.com/repos/owner/repo/actions/workflows/retrieve-postings.yml/dispatches",
  );
  assert.equal(request.options.method, "post");
  assert.equal(request.options.headers.Authorization, "Bearer t0ken");
  assert.deepEqual(JSON.parse(request.options.payload), {
    ref: "main",
    inputs: { trigger: "scheduled" },
  });
});
