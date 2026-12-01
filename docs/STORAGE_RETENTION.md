# Storage retention and test recovery

Implemented 2026-11-25. PostgreSQL and SQLite share the same retention queries.

## Default policy

- Market snapshots: seven days; always preserve the latest timestamp/id per
  asset, including delisted assets. This covers 1h/4h trend and 15m resolution.
- Trader strategy inference: seven days plus the newest result per wallet.
- Resolved Pulse signals and paired results: rolling 30 days, matching the
  scorecard's maximum range. Unresolved signals remain for the resolver.
- Signal evidence: delete only unreferenced records older than seven days.
  All `brief_sessions`, `alerts`, current `market_briefs`, and retained
  `pulse_signals` protect their evidence. Nullable IDs cannot poison the query.
- Never automatically delete published editions, notes, alerts, traders,
  verified liquidation provenance, or any `paper_*` accounting records.
- Existing whale-flow retention (48h) and legacy Pulse count limit still apply.

An hourly worker runs separately from collection, off the event loop. It starts
when background tasks start, including with collectors disabled. Each table gets
at most 20 batches of 500 rows per run. Transactions commit per batch; PostgreSQL
uses a transaction advisory lock, 1s lock timeout and 10s statement timeout.
Failure is logged and retried at the next interval. There is no VACUUM FULL,
TRUNCATE, schema migration, or long blocking startup maintenance in this worker.
`RETENTION_ENABLED=false` disables it. Days below seven are clamped to seven.
Pulse retention is at least the hot retention period.

New evidence bodies use lossless zlib/base64 only when smaller than original
JSON. The evidence ID and digest still refer to original JSON; retrieval checks
the decompressed digest. Existing uncompressed bodies remain readable. Rollback
to code predating this storage codec requires decoding compressed bodies first.
Coin brief GETs reuse a copied result for 60s in a maximum 64-entry cache; force
refresh still works. Its `as_of` remains the actual cached observation time.

## Operator diagnostics / maintenance

Run from backend with the intended DATABASE_URL, without printing its value:

```powershell
python -m scripts.maintain_storage
python -m scripts.maintain_storage --apply
```

Default is read-only: PostgreSQL table/index sizes, estimated live/dead rows,
database size, and exact eligible counts. Preview counts may be expensive on a
large SQLite DB. `--apply` is one bounded retention pass, not an unbounded purge.
The report does not include filesystem/WAL size; inspect volume usage and WAL
separately if relation sizes do not explain disk usage. Retention is not a hard
disk quota: reference-protected publications/accounting still grow. Monitor
usage and run frequency against actual ingestion rate.

## Emergency transient reset (test environment only)

A newly deployed, full DB may have no rows older than seven days. Normal
retention cannot recover that space. Stop ALL API/collector workers first,
including any worker sharing the database, then inspect sizes and preview:

```powershell
python -m scripts.maintain_storage --reset-transient
python -m scripts.maintain_storage --reset-transient --apply
```

The reset discards ALL market snapshots, trader inferences, whale flows, Pulse signals and
results (including recent observations). On PostgreSQL it locks durable
reference tables, keeps their evidence in memory (maximum 64 MiB, aborts before
truncation if exceeded), truncates transient and evidence tables, and restores
protected evidence in the same transaction. This frees table/index/TOAST files
without VACUUM FULL's rewrite space. It does not manually touch pg_wal, and cannot
fix a retained WAL/replication-slot problem. Published editions, alert history,
their evidence, and paper accounting remain intact. SQLite uses deletes and
does not automatically shrink its file. No full-database reset is automatic.

Restart the API/collectors to clear in-memory caches, verify DB writes and volume
usage, and allow at least 4h to rebuild trend history. Historical Pulse results
are lost. Paper balances survive, but forward decisions can pause/wait until
inputs are available. Saved paper decisions contain original observations;
arbitrary raw-history replays are no longer possible after snapshot expiry.

Do not run DELETE/VACUUM FULL against a full volume expecting immediate relief.
Regular DELETE primarily makes pages reusable after vacuum; autovacuum should
remain enabled. WAL and failed-write retry traffic need separate diagnosis.

## Verification

`tests/test_retention.py` exercises cutoff boundaries, delisted asset preservation,
latest inference preservation, every evidence reference, pending/resolved Pulse
lifecycle, batch limits, lossless legacy/compressed retrieval and corruption,
coin GET reuse, and transient reset preserving durable records. Tests use a
temporary SQLite DB and isolated PostgreSQL schemas when
`RETENTION_TEST_POSTGRES_URL` is supplied. PostgreSQL CI runs both variants.


## 2026-12-02 KST: disk-full recovery and bounded evidence

Production recovery was explicitly approved by the owner, including replacement
of the full PGDATA directory with a validated cleaned copy. No paid capacity
increase was performed. This is an incident procedure, not an automatic reset.

Measured cause:

- Active `postgres-recovery-20261126` volume: 5,000 MB provisioned, filesystem
  100% full with zero available blocks. The detached `postgres-volume` was also
  full; its warning is separate from the active DB.
- Postgres repeatedly failed its recovery checkpoint with `No space left on
  device`; application queries failed with `database system is in recovery mode`.
- `signal_evidence`: 3,991 MiB total, 2,062 rows with 3,841 MiB stored bodies.
  Their timestamps spanned approximately 36 hours (Nov 26–27 UTC). Whale flows
  occupied 358 MiB / 1,447,688 rows; market snapshots occupied only 80 MiB.
- Every evidence context copied an entire raw hour of whale-flow rows. Repeated
  snapshots duplicated megabytes of identical history. Paper decisions also
  repeated the full hour/universe for each asset. Compression alone did not
  solve this. Seven-day age retention could not prevent a database filling in
  about a day and a half, and failed once the database could no longer recover.

Recovery performed:

1. Paused API/collectors and original Postgres processes. Preserved the original
   persistent cluster while creating an isolated copy on the existing container
   filesystem; started it with Unix socket only on port 55432.
2. Preserved evidence referenced by alerts, brief sessions and current briefs;
   reset authorized test snapshots/inference/Pulse/whale flows and orphan evidence.
   All remaining tables, including paper accounting, were retained.
3. Cleaned DB size was approximately 60 MiB. A custom-format dump was restored
   into a separate validation DB. Counts matched: three brief sessions, four
   referenced evidence records and twelve paper decisions.
4. Replaced persistent PGDATA with the stopped, validated cleaned copy. Retained
   `/var/lib/postgresql/data/recovery-backup-20261202.dump` on the persistent
   volume with owner-only access. Dump checksum:
   `3e2c4e5af2f58f1b2fb264a95c7d1002cc941a970ac6ac9a772c6fbe6b03ae18`.
5. Restarted Postgres and API. DB queries succeeded; filesystem measured about
   197 MiB used / 4.3 GiB available (5%); public brief pages rendered again.
   Railway still reported approximately 4,997 MB allocated after cleanup.
   Do not assume this is a delayed metric: Railway's storage-layer allocation
   can remain higher than guest filesystem usage after deletion. Check both
   `df` and Railway metrics; restarting Postgres does not reset allocation.

Prevention in code:

- Evidence format v2 keeps at most 100 recent raw flow observations, plus exact
  whole-window net totals grouped by wallet/asset (maximum 2,000 groups, with
  explicit truncation metadata). Window boundaries exclude future observations.
  The web evidence page labels the limited preview and shows the group totals.
- `EVIDENCE_MAX_STORED_BYTES=262144` limits each new stored/compressed evidence
  body to 256 KiB. Oversized records fail before insert; callers keep existing
  fail-closed/stale behavior. Do not truncate emitted decisions to satisfy the
  limit. Historical larger evidence remains readable with its original hash.
- Paper decisions retain only the positions, three market observations and
  top-five net-flow inputs actually used for that asset. Trading rules, config
  hash and existing ledger are unchanged. Legacy saved decision inputs are not
  rewritten.
- Cached market briefs return before rebuilding evidence context. Coin brief
  cache, original observation times and immutable published editions remain.
- Retention periods are unchanged: hot snapshots/inference seven days, raw
  whale flows 48h, resolved Pulse results 30 days. Referenced publications/alert
  evidence and paper records have no automatic expiry. These are logical
  policies, not a guaranteed physical capacity or historical replay promise.

After deployment, sample new evidence body sizes and database/volume growth.
A daily growth projection must use measured bytes, not row count alone. A
capacity alert and write-backpressure system are still separate future work;
this change is not a claim that storage can never fill. Do not delete `pg_wal`
files manually or remove the preserved backup/old volume without an explicit
retention/backup decision.

## 2026-12-02 KST: clean-volume migration without capacity expansion

The owner authorized a same-capacity volume migration through Railway MCP.
The operational mount and internal Postgres endpoint are unchanged.

- Old volume: `postgres-recovery-20261126`
  (`3fd75a43-f9ad-4227-bd7a-7bc77390f9da`), 5,000 MB; Railway reported
  4,996.56 MB while the guest filesystem used approximately 212 MB.
- New active volume: `postgres-clean-20261202`
  (`a94adead-b2ec-4c64-898c-03476db71d2a`), also 5,000 MB, region `iad`,
  mounted on the existing Postgres service at `/var/lib/postgresql/data`.
- A temporary Postgres 18 service restored a custom-format dump over Railway's
  private network. No public DB endpoint or local backup export was used.
- The first comparison detected one additional liquidation-coverage row.
  Backend process suspension alone was not a sufficient write barrier.
  The source database was then placed in default transaction read-only mode,
  existing connections were terminated, and a fresh dump was restored.
  Counts and ordered row-content hashes matched across all 27 public tables
  before switching the volume. Three brief sessions and twelve paper decisions
  were retained. The new database's default transaction read-only setting is off.
- The old mount was detached and the verified new mount moved to Postgres in
  one reviewed staged environment change. Backend containers were restarted;
  the temporary migration service was removed after the switch.
- A fresh owner-only backup is stored on the new active volume:
  `/var/lib/postgresql/data/volume-migration-20261202.dump` (38,221,694 bytes),
  SHA-256 `e257b6f80e242c6e802a54e021a353c170a5f83345bfa23e91eae1cd7d023c96`.
  This on-volume backup is not independent disaster recovery.
- After cutover, Railway reported 133.24 MB allocated (an initial sample,
  not a long-term growth estimate); `df` reported 280 MB used, approximately
  4.3 GiB free. A temporary 8 KiB insert succeeded and was rolled back.
- Authenticated frontend requests to `/`, `/rankings`, `/liquidations` and
  `/briefs` all returned 200 without the market-data-unavailable message.
  Pipeline status returned 200 with live market/trader/whale data and 10/10
  watched-liquidation coverage. Readiness returned 503 with database `ok`:
  the separate market-wide liquidation collector remains unavailable.
  Existing OpenAI 429 and paper-funding warnings remain unresolved; Telegram
  was not configured in the production pipeline and no test message was sent.
- All three production services were Online with no pending changes after
  removing the temporary service. Automatic approval review initially rejected
  old-volume deletion because explicit approval for permanent removal was
  missing. The owner subsequently approved deletion of the named recovery
  volume, and Railway MCP accepted the deletion request. CLI verification
  shows `postgres-recovery-20261126` detached and `isPendingDeletion: true`,
  with scheduled removal at `2026-12-03T17:22:58.272Z` (Dec 4, 02:22 KST).
  It may remain visible during Railway's deletion grace period; it is not an
  active operational mount. The even older detached `postgres-volume` was
  already pending deletion before this switch. Only `postgres-clean-20261202`
  remains an active volume, still 5,000 MB. No further migration cleanup action
  is pending; physical removal by the platform has not yet completed.

Do not treat the deletion-pending old volume as a durable rollback copy.
Recover from the new volume's retained dump if needed, testing the restore
before cutover and reconciling data collected since the backup. If the old
volume is explicitly restored during the platform's grace period, its database
was intentionally left read-only; reset `default_transaction_read_only` using
a writable maintenance connection only after reconciling the pre-cutover data.

Railway explains its allocated-block metric and fresh-volume reset here:
https://station.railway.com/questions/inaccurate-data-please-help-7f9bc79e
