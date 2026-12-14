import { test } from "node:test";
import assert from "node:assert/strict";
import { isPublicWebPath, publicTelegramUrl, takePublicRead } from "../src/lib/public-web.ts";

test("anonymous access is limited to selected pages and public recaps", () => {
  for (const path of ["/", "/alerts", "/alerts/digest/2026-12-14-asia", "/briefs/methodology", "/api/pipeline/status"]) {
    assert.equal(isPublicWebPath(path), true, path);
  }
  for (const path of ["/alerts/private", "/evidence/secret", "/performance", "/scorecard", "/api/beta/visits", "/api/v2/pipeline/run"]) {
    assert.equal(isPublicWebPath(path), false, path);
  }
});

test("public reads have bounded per-client budgets and reset at the next minute", () => {
  for (let i = 0; i < 90; i++) assert.equal(takePublicRead("192.0.2.2", 61_000), 0);
  assert.equal(takePublicRead("192.0.2.2", 61_000), 59);
  assert.equal(takePublicRead("192.0.2.3", 61_000), 0);
  assert.equal(takePublicRead("192.0.2.2", 120_000), 0);
});

test("the public join link excludes private invites and unexpected destinations", () => {
  assert.equal(publicTelegramUrl("https://t.me/hyperpulse_sample"), "https://t.me/hyperpulse_sample");
  for (const url of ["https://t.me/+abc123", "https://t.me/joinchat/secret", "https://t.me/joinchat",
    "http://t.me/hyperpulse_sample", "https://t.me.other.example/hyperpulse_sample", "https://t.me/foo_bot?start=token"]) {
    assert.equal(publicTelegramUrl(url), undefined, url);
  }
});
