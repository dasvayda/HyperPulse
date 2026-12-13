# HyperPulse Deployment Runbook

The current Beta deployment uses **Railway Next.js + one always-on FastAPI process +
persistent PostgreSQL** in the Itaewon workspace. Docker Compose and a split
Vercel frontend remain alternative deployment paths.

## Railway deployment (2026-11-24 KST)

- Project `practical-success`, production environment, repository `dasvayda/HyperPulse`, branch `main`.
- `Frontend` builds from `/frontend` with its Dockerfile, Node 24, port 3000,
  and `node server.js`. Health check uses the public `/briefs/methodology` page.
- `HyperPulse` builds from `/backend`, runs one Uvicorn worker on port 8000,
  has sleeping disabled and zero deployment overlap, and probes `/health/live`.
  This public endpoint exposes only process liveness. `/health`, readiness,
  data APIs and operator APIs retain their respective access controls.
- `Postgres` uses the Railway PostgreSQL template and a persistent volume.
  Backend `DATABASE_URL` references `${{Postgres.DATABASE_URL}}` on the private network.
  This is a new cloud database. Existing local SQLite history was not imported.
- Frontend URL `https://frontend-production-bbc292b8.up.railway.app`;
  backend URL `https://hyperpulse-production.up.railway.app`.
  Frontend `API_URL` points to the backend. Both services use the frontend URL
  for `PUBLIC_APP_URL`, and backend CORS uses that exact HTTPS origin.
- Beta login username is `beta`. The generated password is stored in
  `Frontend` → Variables → `BETA_ACCESS_PASSWORD`. Service/evidence tokens are
  shared only between the two application services. Operator access uses a
  separate backend token. Credentials are not stored in this repository.
- Initial settings used `AI_PROVIDER=heuristic`. On 2026-11-24 KST the owner
  approved copying the OpenAI settings to the backend; `AI_PROVIDER=openai`
  was deployed and a fresh `source=llm` brief was verified. Current settings
  use `CACHE_BACKEND=memory`, `ALERTS_ENABLED=false`, and `BETA_METRICS_ENABLED=false`.
  Configure Telegram credentials and approve live sends before enabling delivery.
- Market, trader and whale collection are enabled with 100 tracked wallets.
  `/health/ready` reports degraded while the existing verified liquidation
  feed remains unavailable. Check the individual collector states and do not
  infer full readiness from Railway's process liveness check.
- HTTP smoke covers anonymous rejection on the private app/API, authenticated
  Home, Insights, Whale Alerts, Alerts, public briefs, sitemap and the web API
  proxy. DB readiness is checked through `/health/ready`. Backups, a restore
  drill, custom domain, external alert delivery and long-duration cloud
  observation remain follow-up operations.

## Default route — Vercel and a native Python service

1. Choose a backend host that does not sleep and can maintain outbound HTTPS
   and WebSocket connections. Deploy the tested Git revision in a Python
   virtualenv with `pip install -r requirements.txt` from `backend/`. Run
   `uvicorn app.main:app --host 127.0.0.1 --port 8100 --workers 1` behind an
   HTTPS reverse proxy on that host, supervised by its service manager. Do not
   use `--reload`. Provide an equivalent bind/port configuration if the host
   manages TLS and supervision. Stop the old collector before starting a
   replacement; do not run two collectors against the same live channel.
2. Set the backend's `DATABASE_URL` to persistent PostgreSQL and keep credentials
   on the host. Verify schema compatibility, backup/restore and rollback in an
   isolated environment before connecting production data. Configure
   `ENVIRONMENT=production`, `API_DOCS_ENABLED=false`, a private
   `PIPELINE_RUN_TOKEN`, and exact HTTPS origins in `CORS_ORIGINS`.
   CORS is not access control: verify the Beta access gate on both frontend and
   directly reachable API before granting invites.
3. Import the Git repository in Vercel with [Root Directory](https://vercel.com/docs/monorepos)
   set to `frontend` and the Next.js preset. Use the normal Next.js build,
   not static export or a Docker image. In Vercel's
   [environment settings](https://vercel.com/docs/environment-variables), set
   server-side `API_URL` to the HTTPS backend for the relevant environment.
   Use isolated API/data and no live alert sends in Preview. If using the
   evidence page, set the matching `EVIDENCE_ACCESS_TOKEN` on both servers,
   never in a `NEXT_PUBLIC_*` variable. Set backend `PUBLIC_APP_URL` to the
   stable frontend URL for Telegram deep links. Do not put DB, Telegram bot,
   or AI credentials on the frontend.
4. Set `CACHE_BACKEND=memory` on the single-worker Beta host. This disables
   Redis connections and reports `cache.status=memory` without a CLI warning.
   The default `CACHE_BACKEND=redis` retains reconnect and fallback behavior;
   removing `REDIS_URL` alone does not disable Redis.
5. Check `/health`, `/health/ready`, and `python -m app.ops_check --base-url <API_ORIGIN>`.
   Verify Home, Insights, evidence and Alerts on Preview, plus fresh collector
   timestamps, restart recovery and the Telegram links. Keep unverified
   liquidation inputs and Paper Portfolio safeguards in place. Do not force a
   pipeline run as a smoke test. Record frontend deployment ID and backend SHA.
6. Roll back the [Vercel deployment](https://vercel.com/docs/deployments/rollback-production-deployment)
   and backend revision independently, checking API/schema compatibility.
   Verify readiness and data freshness after restart. A frontend rollback
   does not restore PostgreSQL data or revert backend code.

### Vercel handoff checklist (before importing)

- [ ] Have a tested backend HTTPS origin ready. Vercel cannot reach the local
  `127.0.0.1:8100` fallback; do not point Preview at the production database or
  the live Telegram bot.
- [ ] In the Vercel project select `frontend`, Next.js, and Node 24 (matching CI).
  Confirm environment scopes before the first deployment.
- [ ] Preview and Production: set `API_URL`, `BETA_ACCESS_ENABLED=true`,
  `BETA_ACCESS_PASSWORD` and the corresponding server-only `BETA_API_TOKEN`.
  Add `EVIDENCE_ACCESS_TOKEN` only where evidence is provisioned; evidence
  still requires its separate access policy. Only set the public Telegram
  URL when it is intended to be disclosed to everyone who can load the app.
- [ ] On the API host set `CACHE_BACKEND=memory`, one worker, the exact allowed
  HTTPS origins, the matching Beta service token and a separate operator token.
  Keep `VERIFIED_LIQUIDATIONS_ENABLED=false` until source validation passes.
- [ ] After deployment: anonymous Home and `/api/pipeline/status` return 401;
  the direct API also rejects requests without its service token. With access,
  check Home → Insights → Alerts, 390px menu and table scrolling, freshness
  status, and one permitted evidence link. Verify `cache.status=memory`,
  restart recovery, and rollback without running the manual pipeline.

### v0.7 Beta smoke

Use isolated Preview data and a test bot or a stub. Do not run the production
pipeline or send test messages into the live channel.

1. Verify an anonymous web request and direct API request are denied; after
   Beta login, open a valid evidence link. Direct API evidence still requires
   both service and evidence tokens. A missing evidence ID must not show live
   data as a substitute.
2. At 390px open Home → Latest session brief → evidence → Scorecard and
   Alerts. Check wrapping, menu collapse, and table scrolling. Compare a
   fixture Telegram session link with that exact edition after another session
   is published; check its first change and source times.
3. Inspect whale open/add/trim/close/flip examples. Compare verified fill
   price against the explorer and make sure an unverified snapshot has no
   fill price. Check event delay, stable dedupe, and restart recovery.
4. Compare scorecard fixture results to recorded marks; confirm a late mark
   shows no observation. Record a real, fixed sample before public claims.
5. Optional: enable `BETA_METRICS_ENABLED=true` on both services only after
   agreeing notice, retention and who can access the records. Opt in from a
   test browser, visit two published sessions in order, open a Telegram-tagged
   evidence link and revisit the scorecard on another UTC day. Read
   `GET /api/v2/beta/visits/summary?days=7` with the service and pipeline tokens.
   No token belongs in a URL or a shared transcript. Confirm opt-out stops
   new measurements. Aggregate browser counts are not people or subscriptions.
6. Record Preview deployment ID, backend SHA, database revision, time,
   pass/fail and evidence for each check. Unverified checks remain open.

### Beta access

Before granting Beta access on the default route, enable `BETA_ACCESS_ENABLED=true`
on both services. Set a matching, high-entropy `BETA_API_TOKEN` on both servers,
and a separate high-entropy `BETA_ACCESS_PASSWORD` on Vercel only. Invitees use
HTTP Basic username `beta` over HTTPS; share the password privately, never in a
URL. This is shared access for a small group, not individual accounts. Rotate
the password to revoke access for the entire group. Keep Preview and Production
secrets separate. Health and status probes also require the API token; export
it securely in the operator environment before running `app.ops_check`.
Pipeline and evidence still require their own credentials; an invite does not
grant those permissions. Verify anonymous rejection on both public URLs before
sharing either. Apply rate limits at the hosting/proxy layer before opening Beta.

## Optional route — Docker Compose

The following Compose-specific commands apply only when choosing
`docker-compose.prod.yml`. It builds from the checked-out revision.

## Before deploying

Pre-deploy verification (also defined in `.github/workflows/verify.yml`):

```bash
# backend/
python -m pytest -q
# frontend/ (Node 24 in CI)
npm ci
npm test
npm run build
```

The default backend suite is offline: it overrides local credentials, uses the
throwaway `tests/_pytest.db`, blocks unmocked HTTP and live Redis creation, and
redirects Telegram copy logs to pytest temporary files. Do not run two pytest
processes concurrently: they currently share the throwaway DB path. Optional
external CMC verification requires `python -m pytest -m live --run-live` and is
not part of CI. No live Telegram or paid LLM call is required for validation.
Integration tests exercise real routes/middleware in-process without lifespan;
they do not prove production startup, migration, restore, or external API access.
Check the GitHub Actions result at the exact deployed commit; a workflow file or
successful local run alone is not a successful hosted CI run.

The `postgres-rehearsal` CI job uses a disposable PostgreSQL 16 instance. It
checks fresh initialization, repair of three missing legacy columns, repeat
initialization, and restore into a separate database with a retained evidence
row. Docker here is a CI test dependency only. This does not replace versioned
migrations, an operational backup/restore rehearsal, or application rollback
against a representative copy of the production schema.

1. Pick the exact Git commit to deploy. Do not deploy an uncommitted working
   tree.
2. Create `.env` from `.env.example` on the host. Set a strong
   `POSTGRES_PASSWORD`, the exact public frontend origin in `CORS_ORIGINS`, and
   production values for `ENVIRONMENT=production`, `PIPELINE_RUN_TOKEN`,
   `API_DOCS_ENABLED=false`, and `CORS_ALLOW_CREDENTIALS=false`. Optionally set
   `PUBLIC_APP_URL` for Telegram deep links. Production compose passes these
   values into the backend and fails closed for the manual pipeline endpoint if
   its token is absent.
3. Add Telegram and AI provider credentials only in the host `.env`; never
   paste them into a terminal transcript, issue, or commit.
4. Confirm a recoverable database backup exists before changing code. The
   command below writes a dated SQL dump on the deployment host:

   ```bash
   docker compose -f docker-compose.prod.yml exec -T postgres \
     sh -lc 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' \
     > "hyperpulse-$(date +%F-%H%M).sql"
   ```

   A successful command is not a restore test. Backup/restore validation
   remains a separate launch requirement.

## Deploy

From a clean checkout at the chosen commit:

```bash
git fetch origin
git status --short
git rev-parse --short HEAD
docker compose -f docker-compose.prod.yml config --quiet
docker compose -f docker-compose.prod.yml up --build -d
docker compose -f docker-compose.prod.yml ps
```

Wait until `postgres`, `redis`, `backend`, and `frontend` report healthy. Then
run read-only smoke checks. `health/ready` may report Redis as `fallback` when
the application has intentionally switched to memory cache, but the database
and collector must be `ok` before declaring the deploy ready.

```bash
curl -fsS http://127.0.0.1:8000/health
curl -fsS http://127.0.0.1:8000/health/ready
curl -fsS http://127.0.0.1:8000/api/v2/pipeline/status
curl -fsS http://127.0.0.1:8000/api/v2/alerts/summary
curl -fI http://127.0.0.1:3000/
```

Do not call `POST /api/v2/pipeline/run` as a deployment smoke test: it can
generate real alert candidates. Instead, watch the normal scheduled collector
cycle and confirm the collector timestamp advances.

## Roll back application code

Use this only when the checkout has no uncommitted changes and the previous
known-good commit is recorded. The current stack has no Alembic migration
workflow, so application releases must not include destructive schema changes
until migration and restore procedures are introduced.

```bash
git status --short
git switch --detach <known-good-commit>
docker compose -f docker-compose.prod.yml up --build -d
docker compose -f docker-compose.prod.yml ps
curl -fsS http://127.0.0.1:8000/health/ready
```

After recovery, record the failed revision, the known-good revision, the
readiness output, and whether any Telegram deliveries failed. Return to the
normal branch only after the incident is understood:

```bash
git switch main
```

## Incident quick checks

Run a read-only operator check from `backend/`:

```bash
python -m app.ops_check --base-url http://127.0.0.1:8100
# Production compose uses port 8000:
python -m app.ops_check --base-url http://127.0.0.1:8000 --timeout 5 --max-stage-age 600
```

The command makes only four GET requests (liveness, readiness, pipeline status,
Telegram summary), with finite per-request timeouts and no redirects. It does
not import application settings/DB, start collectors, send Telegram messages,
or call the manual pipeline endpoint. Output is JSON without raw provider
errors or response bodies. Exit codes are **0 healthy, 1 warning, 2 critical**.
An old backend without `stages` is critical, not silently treated as healthy.
Use 600s for normal stage freshness; trader refresh allows 1800s because its
configured default cadence is 900s. Adjust thresholds if scheduler intervals
change. Never put credentials in the base URL.

Daily/on-incident response:

1. Exit 2: check readiness and component logs first. A live process is not proof
   the API is listening or that data is fresh. Check the actual configured port.
2. `collector_degraded` with `liquidations`: expected until a verified source is
   approved. Keep Paper Portfolio paused; do not bypass the guard to obtain green.
3. DB failure: preserve data, verify connectivity, use the documented recovery
   procedure. Do not delete/recreate the DB as an automated repair.
4. Redis fallback: service can still run on single-process memory; inspect Redis
   and confirm reconnection. Do not interpret cache recovery as DB recovery.
5. Telegram warnings refer to recent 24h history, not proof of a current outage.
   Check recent failed/queued records and bot permissions without sharing tokens.
6. Stuck/stale stage: collect stage times and sanitized logs before deciding on
   a restart. Recheck after recovery and retain the incident timestamp/revision.

This check can be used by a host monitor, but no recurring job or notification
destination is provisioned here. An independent uptime/incident alert channel
still needs an operator decision and deployment setup.

`GET /api/v2/pipeline/status` includes `stages` for collector, trader refresh,
inference, ranking and alert processing. Each reports `never_run`, `running`,
`ok`, `degraded`, `error` or `cancelled`, with timestamps, duration in milliseconds,
and consecutive failure count. Error types are public; exception messages are not.
The stage's `last_success_at` is preserved on failure. A completed alert cycle
with no candidates is `ok`; this is **not** a successful Telegram delivery. Use
`/api/v2/alerts/summary` for delivery outcomes. New queued/failed deliveries,
including retries, mark the alert cycle degraded. All stage state is process-local
and resets on restart; it is not a persistent uptime or multi-worker aggregate.

Redis failure switches cache reads/writes to process memory with the same TTL.
Connection and command timeouts are 2 seconds; reconnect is attempted after
60 seconds when a cache operation or readiness check runs. On recovery Redis
becomes authoritative and fallback entries are discarded rather than replayed.
Memory entries do not survive a backend restart and are not shared between
workers. DB-backed records remain separate from this disposable cache.
`/health/ready` reports `cache.status=fallback` during an outage.

- `docker compose -f docker-compose.prod.yml logs --tail=200 backend`
- `docker compose -f docker-compose.prod.yml logs --tail=200 frontend`
- `docker compose -f docker-compose.prod.yml logs --tail=200 postgres redis`
- `curl -fsS http://127.0.0.1:8000/health/ready`
- `curl -fsS http://127.0.0.1:8000/api/v2/alerts/summary`

Never include `.env` contents, Authorization headers, Telegram bot tokens, or
AI API keys in incident logs.

## Logging safeguards (2026-10-29)

Application startup installs a redacting formatter on existing root and Uvicorn
handlers. It sanitizes the final output, including exception tracebacks:
configured AI/Telegram/operations keys, DB/Redis passwords, credential-bearing
DSNs, Telegram bot URLs, Bearer/Basic credentials, and common secret assignments.
Provider status and non-sensitive timing context remain visible. Custom handlers
installed later must also use `app.logging_config.SecretRedactingFormatter`.

This is defence in depth, not permission to log request bodies, settings, `.env`,
or provider responses. A separate audit of host log exporters, retention, and
public error pages is still required. If a secret is exposed, restrict the log,
rotate the affected credential, and record the incident without copying it.


## Free liquidation wallet sample (2026-11-24)

운영자 결정: 유료 시장 전체 공급원 없이 무료 Hyperliquid 지갑 표본으로 운영한다.

배포 상태 갱신 (2026-11-25 KST): 운영 설정은 이미 적용되어 staged 변경이 없다. API에서 고정 지갑 10개, `watched_liquidations` 10/10 `ok`, 초기 snapshot 완료 및 heartbeat 갱신을 확인했다. 1h/4h/24h는 과거 연결 중단 때문에 `partial`이며 실제 청산 관측은 0건이다. 이는 전체 시장 청산 0건을 의미하지 않는다. 이전의 “설정 적용 대기/지갑 0개” 기록은 해소됐다.

추가 운영 이슈: 초기 점검에서 최근 24h 안에 관측 구간 69개와 반복 `ValueError` 재접속이 있었다. 동일 표본의 직접 WS 점검(100초, 952체결)에서는 오류를 재현하지 못했으므로 원인을 단정하지 않는다. 구독 거부·응답 형식 오류·모호한 청산 payload 격리를 고정 reason code로 구분하도록 로그를 보완한다. 원본 서버 오류 문자열이나 인증정보는 로그에 넣지 않는다. 실제 gap을 지우거나 미검증 체결을 인정해 지표를 녹색으로 만들지 않는다.

- Railway HyperPulse: `VERIFIED_LIQUIDATIONS_ENABLED=true`, `LIQUIDATION_OTHER_WS_USERS=0`, `LIQUIDATION_WATCH_ADDRESSES`에 고정 10개 주소. 배포 당시 추적 지갑의 account value 상위 10개를 선정하며 순위가 바뀌어도 자동 회전하지 않는다. 동일 IP의 다른 프로세스가 user-specific WS를 사용하면 총 10개 한도를 함께 고려해야 한다.
- `userFills` WebSocket만 구독한다. 주기적인 `userFillsByTime` 전체 지갑 조회는 하지 않는다. 초기 snapshot 수신 완료 후 coverage를 시작하고 heartbeat/연결 종료/프로세스 재시작을 DB에 기록한다.
- `GET /api/v2/liquidations/verified/windows`: 1h/4h/24h. `scope=watched_wallets`; `status=partial`이면 `observed_*`만 표본 관측액이다. 완전 관측 전에는 `long_usd/short_usd=null`이며, 연결이 살아 있고 해당 창을 연속 관측해야 `status=ok`가 된다. 끊긴 동안의 미관측을 0으로 채우지 않는다.
- 실제 청산 marker, 청산 대상 지갑, 포지션 방향, 가격·수량·시각·원본 hash를 검증한 체결만 집계한다. 재전송은 중복 저장하지 않고 불명확한 marker는 격리한다. Recent Watched Liquidations는 24h 내 최근 최대 50건과 원본 거래 링크를 제공한다.
- `GET /api/v1/liquidations/zones`: fresh 지갑/mark, 기존 alert 크기 하한 이상 포지션, 현재가에서 0–50% 거리만 집계한다. 1% 거리별로 묶되 asset/side/실제·추정 source를 분리한다. 가격은 포지션 금액 가중 평균이다. 지갑·시세 freshness는 `max(180초, collector_interval_seconds × 3)`이며 가짜 시계열을 생성하지 않는다.
- `source=liquidationPx`는 Hyperliquid 계정 상태의 실제 청산가, `source=estimate`는 entry/leverage 모델이다. cross margin 담보·다른 포지션을 반영한 보장 가격이 아니며, 이미 현재가를 지나간 추정치는 제외한다. Zones의 지갑 범위는 전체 추적 포지션, 실제 체결 관측은 고정 10개 지갑으로 서로 다르다.
- 시장 전체 `liquidations` collector는 여전히 unavailable이므로 readiness degraded 및 Paper Portfolio 중지는 유지한다. 표본 스트림은 별도 `watched_liquidations` collector로 확인한다. Telegram 활성화와 독립적이다.
- 검증: backend `253 passed / 1 skipped`, frontend `15 passed`, Next.js production build·타입 검사 통과. 실제 청산 발생 자체는 강제로 생성하지 않는다.

### Telegram priority pilot

Deploy with `TELEGRAM_PRIORITY_PILOT_ENABLED=false` to keep the current channel
mix. For an approved trial, enable the pilot on the backend and select:

- `TELEGRAM_PRIORITY_ASSETS=BTC,HYPE` limits the shared channel trial to those
  markets. `TELEGRAM_PRIORITY_MIN_MOVE_USD=2000000` applies to the change in the
  position after the existing whale event selection, including meaningful
  reductions and exits. Same-asset, same-direction entries, additions and flips
  across wallets are grouped at the end of a five-minute window. The grouped
  message shows changes per wallet and links to the full set of observations.
  The history size filter uses the largest individual move in the group.
  Verified fill prices and accumulated positions keep their existing labels.
- Liquidation warnings use the venue's reported liquidation price and the
  existing position size floor. The Mark must be at most three minutes old and
  the wallet observation at most ten minutes old. The pilot posts at entry into
  WATCH or on escalation to DANGER, subject to existing cooldowns and caps.
  Observed bands are held in process memory and recent sends provide cooldown
  protection after a restart.
- `TELEGRAM_PRIORITY_MARKET_MOVE_ENABLED=true` adds an optional price and
  positioning alert. It needs a fresh Mark, a baseline about one hour earlier,
  a price move of at least 1%, a contract open interest increase of at least 3%,
  and hourly funding of the same sign as the price move that widens by at least
  0.001 percentage points. Messages include the actual observation interval.
- `TELEGRAM_PRIORITY_BRIEF_SESSION=asia` or `us` selects one daily Telegram
  brief. `off` pauses Telegram briefs. The default `both` preserves the two
  desk slots. Website publishing follows its own schedule.

Check an exact evidence URL and a brief edition link using the same access
available to trial subscribers. In the web alert history, try asset, type and
minimum size filters together and verify an empty result. These filters apply
only to the displayed history. Telegram subscribers share one feed.

For an opted-in Beta sample, save the member count at the start and end of
the trial and review join/leave figures when Telegram provides them. Compare
`telegram_landings` (one browser per link and UTC day) alongside unique arrivals
and `telegram_return_within_7d_pct`. The latter uses browsers with a full
seven-day follow-up and reports a return on a later UTC day. The endpoint covers
the measured Home, Alerts, brief, evidence and scorecard pages. Ask participants
what prompted them to open an alert, whether they muted the channel, and which
events they wanted to receive. Record the collection window with the results.

### Quiet Telegram channel pilot

On the backend, set `TELEGRAM_DIGEST_PILOT_ENABLED=true` to try the quiet channel.
Use `TELEGRAM_DIGEST_SESSION=asia` (09:00 Korea time) or `us` (09:00 New York
time). Only the selected 90-minute session window can publish a recap, with
three Telegram headlines and one link to the dated mobile web edition. Empty
sessions are skipped. Telegram sends also require `ALERTS_ENABLED=true`,
configured bot credentials, and a public app origin for recap links. The site
can freeze recaps without sending Telegram. Beta access rules apply to links.

- Urgent pushes cover qualifying verified fills of at least $1M from the
  watched wallet sample, groups of at least two fresh tracked positions within
  2% and $10M total, and fresh verified flips at least $5M and 0.25% of market
  open interest by USD. The trial covers BTC, ETH and HYPE. Existing rate
  limits still apply, with a separate cap for the session message.
- Recaps reuse price and funding observations, confirmed sampled liquidation
  fills, current liquidation risk, and net changes calculated from the last
  24 hours of existing position snapshots per wallet and asset. Position
  changes compare observations and include partial collection windows.
- Recap pages expire after 7 days (`TELEGRAM_DIGEST_RETENTION_DAYS`, bounded
  to 1–30). The existing hourly retention job deletes expired recap rows in
  batches. Old links direct readers to the latest insights. Existing Market
  Brief editions, alert delivery audits and underlying market data are retained
  according to their own rules.
- Run the shared-channel trial for two weeks before building per-user delivery.
  Record send volume, qualifying events that missed a push, dispatch lag,
  opted-in digest arrivals and 7-day returns, and channel membership changes.
  Ask recipients which alerts were worth checking. Public pricing and personal
  coin filters require a separate rollout after the trial.

### Liquidation warning follow-ups

Warning evidence shows one hour of subsequent wallet activity on demand.
A confirmed position exit, reopen and liquidation are distinct states. A
crossed warning price without a confirmed fill stays unconfirmed. Fill reads
are limited to the wallet(s) named in the selected warning and have a short
cache. Alerts older than seven days do not issue a new lookup.

The shared Telegram pilot uses the existing fixed liquidation stream.
Verified fills from the same wallet, asset, side and transaction are summed
before applying the $1M floor. A matched follow-up requires uninterrupted
stream coverage from the warning to the liquidation. A saved exit boundary
makes the new position explicit. The stream retains only position exit
boundaries for BTC, ETH and HYPE for seven days. There is no new wallet
subscription or periodic REST scan.

### Temporary liquidation follow-up watch

Set `LIQUIDATION_FOLLOWUP_SLOTS=3` to reserve three of the existing ten
per-IP wallet slots for the most at-risk wallets in warnings sent in the
last hour. The ordered fixed roster supplies the remaining slots. Default
`0` preserves the current fixed roster. The public sample remains the fixed
roster and temporary observations feed verified notifications separately.

Reconnecting re-ingests verified snapshot fills with stable fill IDs.
Coverage remains partial across an unproven disconnect or before a temporary
subscription starts. An alert can link a related warning with continuity
unconfirmed. BTC, ETH and HYPE fills of the same asset and side in one
transaction are aggregated across observed wallets before the $1M threshold.
The Telegram dedupe key is tied to that transaction and side.

### PostgreSQL restore parity and size checks

Restore the dump into an isolated PostgreSQL database. Run
`python -m scripts.verify_postgres_restore` from `backend/` with
`BACKUP_SOURCE_DATABASE_URL` pointing to the frozen source corresponding
to the dump and `RESTORED_DATABASE_URL` to the separate restore. Exit 0 means
public-table columns, primary keys, row counts and row hashes match. Exit 1
lists mismatched tables. Exit 2 means comparison could not be completed.
A live source can change after a dump, so use the corresponding snapshot
or stop source writes during a planned rehearsal. Keep the restored service
isolated from collectors and Telegram.

Run `python -m scripts.maintain_storage --warn-database-mib 3500` to check
the database size against an example threshold for a 5 GB volume. Exit 1
means the threshold was reached. Pair this with Railway volume utilization
and trend monitoring because PostgreSQL's database size excludes WAL and
other files on the volume. The command only reads size and prints a status.
