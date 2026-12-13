# HyperPulse Product Backlog

**Canonical doc** — 벤치마크 배경 + 실행 백로그를 이 파일 하나로 본다.  
(구 `.cursor/plans/2026-07-22-coinmarketman-ideation.md`, `2026-07-23-hyperpulse-backlog.md` 병합)

출시 준비와 운영 단계는 [LAUNCH_PLAN.md](./LAUNCH_PLAN.md)에서 관리한다. 이 backlog의 기능 완료와 production 출시 승인은 별도 기준이다.

| | |
|--|--|
| 작성 | 2026-07-22 ~ 07-23 |
| 갱신 | 2026-12-13 (청산 후속 감시·DB 복구·Closed Beta 검증) |
| 제품 목표 | [README Product Goals](../README.md#product-goals) |
| 설계 제약 | [ARCHITECTURE](./ARCHITECTURE.md#product-goals--design-constraints) |
| 벤치마크 참고 | [HyperTracker Perps](https://app.coinmarketman.com/hypertracker/perps) (시그널·UX만). [Binance AI Brief](./BINANCE_AI_BRIEF_REF.md) (답변 패턴만, 챗/TA 복제 아님) |

### 사용법

- 진행/완료 시 아래 체크박스를 `[x]`로 바꾼다.
- **참고 우선순위:** 일상 실행은 [§4 Backlog](#4-backlog--실행-체크리스트)만 보면 됨.  
  왜 이 항목인지가 필요하면 [§1–3 벤치마크](#1-벤치마크-관점)를 본다.

---

## 0. 진행 현황 (한눈에)

### 2026-12-13 출시 준비 우선순위 1~3

- [x] 청산 후속 감시용 WebSocket 슬롯을 별도로 예약할 수 있게 하고, 같은 거래의 검증 체결은 합산·중복 제거. 연결 연속성이 확인되지 않으면 기존 경고와의 관계를 미확정으로 기록.
- [x] PostgreSQL 복원본의 테이블별 행 수·내용 검증을 CI 리허설에 추가하고, 운영 DB의 읽기 전용 용량 임계값 점검 명령을 추가.
- [x] Railway Closed Beta의 비공개 화면 5개, 공개 Market Briefs, 프런트와 백엔드 API 연결을 읽기 전용으로 점검. 재실행 방법과 남은 검증은 [런칭 플랜](./LAUNCH_PLAN.md#2026-12-13-우선순위-13-진행-결과)에 기록.
- [ ] 청산 후속 슬롯 운영 활성화·실체결 수집 관찰, PostgreSQL 리허설 CI 결과·운영 백업 복원·롤백 검증, 실제 사용자 모바일·Telegram 여정 검증.

### 2026-12-02 Signal Scorecard 현지 시간

- [x] `15m Signal Scorecard`의 신호·15분 목표·관측 시각을 브라우저의 언어와 기기 시간대로 표시하고 적용 시간대를 안내. SSR에서는 서버 시간대를 현지 시간으로 오인하지 않도록 브라우저 확인 후 표시.
- [x] 날짜 필터와 페이지 이동에도 기기 IANA 시간대를 전달. 해당 지역 자정부터 다음 자정 직전까지 조회하며 서머타임의 23/25시간 하루를 지원. 시간대 없는 기존 API 요청은 UTC 유지, 24시간/7일/30일 rolling window는 경과 시간 기준 유지. 한국 자정·뉴욕 서머타임 시작/종료와 페이지 경계 회귀 검증.


### 2026-12-02 DB 용량 복구 및 저장량 개선

- [x] 5GB DB의 디스크 가득 참·복구 루프 원인 확인. 증거 2,062건이 약 4GB를 차지한 전체 고래 흐름 중복 저장 구조를 식별. 승인된 테스트 원본 정리 후 발행·증거·paper 원장 보존을 검증하고 서비스 복구.
- [x] 증거마다 전체 1시간 원본을 복사하던 구조를 원본 미리보기 100건 + 지갑/자산별 합계로 변경. 부분 범위를 UI에 명시하고 신규 증거 저장 크기 256KiB 상한 적용.
- [x] Paper 판단 입력을 실제 사용한 자산·상위 지갑으로 한정하고 cached brief의 불필요한 context 생성을 생략. 기존 원장과 판단 규칙은 유지.
- [ ] 배포 후 신규 증거 크기·시간당 DB 증가량을 관측해 보존 기간 대비 용량 추정. 용량 경보·쓰기 backpressure는 후속 과제.
- 복구 절차·측정값·제약: [STORAGE_RETENTION.md](./STORAGE_RETENTION.md#2026-12-02-kst-disk-full-recovery-and-bounded-evidence).

### 배포 후 확인된 청산 데이터 보완

- [x] Home의 1h 청산 집계·코인별 청산 열에서 미수집 데이터를 `$0` 또는 Quiet로 표시하던 문제 수정. Zones·Recent Events 빈 표에 사용 불가 안내와 지갑별 위험 조회 경로 추가.
- [x] 무료 고정 지갑 표본의 실제 청산 관측을 Home·Liquidation Radar에 연결. 1h/4h/24h 및 원본 거래 링크 제공. 끊김·재시작·명단 변경은 coverage gap으로 처리하고, 부분 관측액과 완전 관측 집계를 구분. 실제 발송과 독립 운영.
- [x] 실거래 포지션 기반 Tracked Liquidation Zones 생성. 신선한 지갑·시세만 사용하고 실제 `liquidationPx`와 entry/leverage 추정 구간을 분리. 현재가를 이미 넘어간 추정치·소액 잔여 포지션 제외, 가짜 sparkline 생성 금지.
- [ ] 시장 전체 검증 청산 공급원은 후속 선택 과제. **2026-11-24 운영자 결정: 유료 공급원 없이 무료 지갑 표본으로 우선 운영.** 일반 recentTrades를 청산으로 간주하지 않으며, 표본 데이터를 시장 전체 집계나 Paper Portfolio의 검증 근거로 사용하지 않는다.

### Shipped (유지보수만)

- [x] 2026-11-24 Railway 통합 Beta 배포 — Itaewon / practical-success에 Frontend, HyperPulse API, 영속 Postgres 구성. 루트 디렉터리·서버 간 인증·HTTPS·메모리 캐시·단일 수집 worker·생존 점검 적용. 주요 페이지 HTTP 200과 비공개 경로의 익명 401 확인. 기존 청산 feed 부재로 readiness는 degraded. 초기 AI는 heuristic, Telegram 발송 비활성. [배포 운영 기록](./DEPLOYMENT_RUNBOOK.md#railway-deployment-2026-11-24-kst)
- [x] 배포 보안 점검 — Node 24 이미지, Next.js 15 수정판·PostCSS override 적용 후 npm audit 0건. 백엔드 249 passed / 1 skipped, 프론트 12 passed. 유료 AI 키 복사는 운영자 승인 후 적용.

- [x] 2026-11-22 공개 콘텐츠 발행 — 기존 Asia·US 세션 발행본을 `/briefs/YYYY-MM-DD-asia` 또는 `-us`의 고정 웹문서로 제공. 공개 목록·분석 방법·관측 시각·출처·표본 범위·이전 세션 비교 포함. 중복·동시 발행 시 원문 유지, 빈 분석 신규 발행 차단.
- [x] 검색·SNS 배포 기반 — 문서별 title/description/canonical, Article JSON-LD, Open Graph·X 미리보기와 이미지, robots·sitemap, UTM 링크가 포함된 X 게시 초안 복사. 웹 발행은 Telegram 발송과 독립. SNS 계정 자동 게시 연동은 후속 과제.
- [x] 정정·후속 기록 — 운영 토큰으로 날짜가 붙는 메모를 추가하고 원문을 보존. 같은 메모 재시도 중복 방지. 공개 문서는 Beta 로그인 제외, 백엔드 Beta 토큰과 기존 앱 접근 제어는 유지. 배포 설정과 운영 API는 [LAUNCH_PLAN.md](./LAUNCH_PLAN.md#공개-브리프-발행-운영) 참고.
- 검증 기록 — 백엔드 전체 `248 passed, 1 skipped`, 프론트 `12 passed`, TypeScript와 production build 통과. 합성 데이터 HTTP 점검에서 공개 문서·canonical·JSON-LD·UTM 초안·공유 PNG·sitemap 및 비공개 앱의 인증 확인. 시각 점검은 로컬 브라우저 접근 제한으로 미수행. 실제 도메인 배포 후 검색 색인과 SNS 외부 미리보기 확인 필요.

- [x] 2026-11-20 관찰 후속 개선 — 체결 검증된 $200만 이상 축소는 일반 반복 억제 예외로 선정. 후속 미검증 증액이 앞선 검증 축소를 가리지 않도록 보존하고 최신 포지션 스냅샷 시각을 표시. 이미 선정된 축소의 재선정 방지.
- [x] 관찰 운영 상태 — 시작 로그에 종료 예정 시각, 종료 로그에 수집·실패·후보·선정 건수 기록. `/health`에서 `observation_status`로 실행·정상 종료·실패·취소 상태를 구분하고 종료 후 `collecting=false` 반환.
- 검증 기록 — 관련 회귀 테스트 29건 통과. 11월 16~17일 24시간 로그 재생에서 기존 100건 유지, 누락된 BTC 약 $322만·$332만 축소 2건 추가. 이벤트 중복 포함 없음, 일반 반복 억제 유지. 실시간 재관찰은 후속 실행에서 확인.

- [x] Whale book + WhaleBiasPanel (count/value)
- [x] Coin Pulse (funding/OI/bias 일부)
- [x] Open positions on trader detail
- [x] Open ROI / uPnL (position + ranking) — `clearinghouseState` + mark
- [x] Smart money ranking / AI insights / Telegram alerts
- [x] Live-fetch trader positions
- [x] BL-02 Per-coin stance (whale + funding/liq)
- [x] BL-04 Biggest Positions (tracked notional Top N)
- [x] Coin Pulse live board (vol sort, OI bar, bias label, liq timeline)
- [x] BL-05 Alert quality (entry/mark, uPnL/ROI, book %, stale, no Unknown)
- [x] BL-11 Funding crowdedness callout
- [x] Telegram alert mix — Consensus / Whale Move / Big Trade / LIQ WATCH·DANGER
- [x] Telegram Market Brief digest (BL-14 TL;DR + desk prose + Stance; hash dedupe)
- [x] Market Brief (LLM desk commentary + template fallback) + Insights evidence board
- [x] BL-14/15/16/17 Binance-style Brief TL;DR, coin tabs, tension, chips
- [x] BL-01 Fresh whale entries (24h filter + size delta)
- [x] BL-03 Liquidation windows (1h / 4h / 24h)
- [x] BL-06 Smart-money vs rest bias
- [x] BL-08 Copy-worthiness / due-diligence strip
- [x] BL-10 Market pulse strip (OI / Vol / Liq)
- [x] BL-12 Liquidation proximity (tracked whales)
- [x] BL-07 Cohort heatmap (majors + thin coins)
- [x] BL-09 userFills 24h flow (trader detail)
- [x] 15m Pulse (rules_v1) — emit + auto-resolve vs mark; Evidence bar + Brief chip

### Active backlog

- [x] **P0** BL-01 Fresh whale entries
- [x] **P0** BL-02 Whale bias → actionable insight card
- [x] **P0** BL-03 Liquidation windows (1h / 4h / 24h)
- [x] **P0** BL-04 Biggest open positions (tracked)
- [x] **P0** BL-05 Alert quality pass
- [x] **P1** BL-06 Smart-money vs rest bias
- [x] **P1** BL-07 Thin coin × cohort heatmap
- [x] **P1** BL-08 Copy-worthiness / due-diligence strip
- [x] **P1** BL-09 userFills recent behavior
- [x] **P1** BL-15 Coin-scoped Market Brief
- [ ] **P1** BL-18 HyperPulse Paper Portfolio — 구현 완료, Shadow 관찰 중
  - 2026-10-09: [데이터 신뢰·로컬 원장 audit](./DATA_VALIDATION_2026-10-09.md) 완료. 37시간 bucket/완전 종료 3건으로 표본 부족. 청산 원천 오분류 확인에 따라 불완전 source 중 평가 일시 중지; source 재검증 후 Shadow 재개.
- [x] **P2** BL-10 Market pulse strip (3 cards)
- [x] **P2** BL-11 Funding crowdedness callout
- [x] **P2** BL-12 Liquidation proximity (tracked whales)
- [x] **P2** BL-14 Brief TL;DR strip (3 bullets)
- [x] **P2** BL-16 Price vs whale-book tension
- [x] **P2** BL-17 Insights starter prompts

### Launch readiness

**v0.7 서비스 개선:** [실행 계획과 세부 백로그](V0.7_PRODUCT_PLAN_2026-11-14.md).
세션 브리프 → 검증 가능한 고래 변동 알림 → 15m 시그널 성적표 → Closed Beta 검증 순서로 진행한다.

기본 배포는 Vercel 프론트 + 상시 실행 단일 FastAPI + 영속 PostgreSQL이다.
Redis·Docker는 출시 필수가 아니다. 무Redis 운영 검증과 배포 순서는
[런칭 플랜](./LAUNCH_PLAN.md#phase-1--운영-기반-정비)에서 관리한다.

2026-10-29 실행 묶음 (도메인·운영 DB 설정 및 실제 발송은 제외):

- [x] OPS-01 운영 CORS exact HTTPS origin 강제 및 preflight 회귀 테스트
- [x] OPS-02 로그의 secret 마스킹 및 예외 traceback 검증
- [x] OPS-03 단계별 pipeline 성공/실패/소요시간 관측
- [x] OPS-04 읽기 전용 운영 점검 CLI와 장애 대응 runbook
- [x] OPS-05 API 계약·장애 통합 테스트와 CI 자동 검증

검증 결과: backend **177 passed, 1 skipped** (외부 CMC live 테스트 opt-in),
frontend **7 passed**, 분리 production build 통과. CI는 main push/PR에서 동일
검증을 실행하도록 추가했으며 GitHub runner의 실행 결과는 별도 확인한다.
테스트는 가짜 DB·credentials·HTTP transport·Telegram 임시 로그를 사용하고
실제 Redis 연결을 차단한다. 운영 포트 8100의 읽기 전용 점검은 응답 없음으로
critical을 반환했다(서버 재기동·실제 배포는 이번 범위 제외).

기능 구현과 공개 승인은 분리한다. 아래 항목의 상세 체크리스트와 종료 기준은 [LAUNCH_PLAN.md](./LAUNCH_PLAN.md)에서 관리한다.

- [ ] **L0** 운영 안전성 — 인증/운영 API 보호, migration, 백업·복구, 장애 감지
- [ ] **L0** 데이터 신뢰 — 전 화면 freshness/degraded, tracked-sample coverage, provenance (Smart Money score/rank 한계 공개 완료; provenance·degraded 잔여)
- [ ] **L0** Telegram Beta 동선 — 가입 링크, 화면 deep link, 발송 성공·실패 기록
- [ ] **L1** 사용자 관련성 — 관심 코인 watchlist와 알림 종류 on/off
- [ ] **L1** Telegram 무료 가입·유료 전환 기반 — X와 웹의 무료 가입 동선, 웹 계정과 Telegram 사용자 연결, Free/Pro 권한과 별도 비공개 채널. 결제 전에도 가입·만료·권한 회수를 검증한다. [상세 기준](./LAUNCH_PLAN.md#telegram-가입과-유료-전환)
- [ ] **L1** 공개 정책 — 약관, 개인정보, 투자 비조언, 데이터·가상 체결 한계 고지
- [ ] **L1** BL-18 공개 게이트 — 최소 30일·100개 완료 거래, audit, 컴플라이언스

현재 판정은 **핵심 제품 MVP 완료 · Closed Beta 조건부 가능 · 공개 런칭 준비 미완료**다. 기능 체크박스가 완료되어도 위 런칭 게이트를 통과하기 전에는 production-ready로 표시하지 않는다.

### Deferred (의도적 보류)

- [ ] ~~BL-X1~~ Full-network Shrimp~Leviathan cohorts — 전수 인덱싱, 목표 충돌
- [ ] ~~BL-X2~~ 30d liq heatmap / Net TWAP 숲 — 밀도↑
- [ ] ~~BL-X3~~ Claimed / favourites / referrals — 소셜, 비핵심
- [ ] ~~BL-X4~~ Order/stop Market Radar — 복잡도↑ (알림 트리거로만 재검토)
- [ ] ~~BL-X5~~ Multi-year backtest warehouse — 축적 판매 모델
- [ ] ~~BL-X6~~ Competitor API integration — 벤치마크만
- [ ] ~~BL-X7~~ Binance-style chat / 뉴스·규제 QA — 제품 축이 챗이 아님
- [ ] ~~BL-X8~~ Classic TA (MACD, SuperTrend, 99d MA) — HL 고래 북과 축 충돌

---

## 1. 벤치마크 관점

| | CoinMarketMan HyperTracker | HyperPulse |
|--|---------------------------|------------|
| 초점 | 전수 스캐너 + 코호트 데이터 플랫폼 | AI whale / smart money intelligence |
| UX | 고밀도 테이블·스파크라인 | 짧고 행동 가능한 insight + alert |
| 범위 | 지갑 ~수백만, 16 cohort | tracked whale / top traders |
| 벤치마크 포인트 | 어떤 시그널이 먹히는가 | 같은 시그널을 더 짧게·더 해석해서 주는가 |

**Binance AI (2026-09-14)** — 답변 뼈대만. 상세: [BINANCE_AI_BRIEF_REF.md](./BINANCE_AI_BRIEF_REF.md)

| | Binance AI | HyperPulse |
|--|------------|------------|
| 질문 | `BTC market analysis` (코인 1개 + 챗) | 시장 전체 Market Brief (Top3) + coin stance 카드 |
| 첫 화면 | TLDER 3불릿 → Current state 접기 | headline 1줄 + market_status 문단 |
| 지표 | 가격·24h/7d/30d, MACD, MA, SuperTrend | 고래 북, funding, liq, stance |
| 배울 점 | 분석과 행동을 분리, 라벨→근거, 3번째 줄은 however, Current state는 숫자만 확대 | 그 문장 규칙을 **우리 스냅샷 필드**에 입힘. 챗/MACD는 안 가져옴 |

**원칙**
- 산만한 perps 테이블 복제 금지
- 시그널의 핵만 가져와 우리 파이프라인(수집 → ranking → inference → alert → insight)에 재설계
- 데이터 = Hyperliquid 직접 수집 + 우리 집계 (경쟁사 API 연동 없음)
- Now-insight · 심플 · 신뢰 · 트레이딩 실용 (축적 데이터 판매 비목표)

---

## 2. 벤치마크 item 맵 (참고용)

### A. Perps 보드
- Summary: OI, Daily Volume, Active Traders (+Δ, sparkline)
- Per-coin: Last, 24h Vol, OI, Funding, Net TWAP, 24h Liq Timeline, Whale Bias
- Whale Bias: long/short % + $ + sentiment 라벨

### B. Wallet Cohorts
- Equity: Shrimp → Leviathan / PnL: Giga-Rekt → Money Printer
- 카드: count, sparkline, sentiment, avg lev, % in position
- Position Age: `<24h` / 7d / 30d / all

### C. Docs 기능 카탈로그 (연동 대상 아님)
Trader & Wallet · Positions (uPnL) · Cohort · Heatmap · Orders · Liquidation · Leaderboards · Stats/WS

우리는 **L2 알파 스크리너 + L3 스마트머니 센티먼트 + 알림형 L5**에 가깝게 가져감.

### 벤치마크 → 재해석

| 그들이 보여줌 | 우리는 이렇게 |
|---------------|---------------|
| Slightly Bearish 배지 | `Sell/Hold` + tracked whale long/short 근거 |
| Cohort 카드 8×2 | Ranking 상위 vs tracked 전체 bias 1패널 |
| 24h Liq Timeline | 1h/4h/24h 요약 + alert 한 줄 |
| Position Age `<24h` | Fresh whale entries |
| Biggest Positions | Tracked whale Top 5 + ROI + link |
| Money Printer cohort | AI strategy + ROI/consistency |
| Binance TLDER 문장 | 분석만 3슬롯 (Now / short / however). Prefer는 배지+Suggestions (BL-14) |
| BTC market analysis 챗 | 코인 탭 Brief. 챗/뉴스 없음 (BL-15) |
| MACD vs 99일선 충돌 | 24h 가격 vs 고래 북 충돌 1줄 (BL-16). 이평/MACD 안 씀 |

---

## 3. 갭에서 나온 후보 → 백로그 ID 매핑

| 옛 ideation | Backlog | 상태 |
|-------------|---------|------|
| I1 Open Position ROI/uPnL | (shipped) | [x] |
| I2 Bias → Insight | BL-02 (+ BL-11) | [x] |
| I3 Position Age / Fresh | BL-01 | [x] |
| I4 Smart money cohort 축소 | BL-06 | [x] |
| I5 Thin heatmap | BL-07 | [x] |
| I6 Due diligence | BL-08 | [x] |
| I7 Market pulse | BL-10 | [x] |
| I8 Funding + Liq timeline | BL-03, BL-11 / Coin Pulse liq | [x] |
| Biggest Positions | BL-04 | [x] |
| Market Brief / Insights hero | (shipped 2026-07-25) | [x] |
| Binance TLDER 3불릿 | BL-14 | [x] |
| Binance 코인 단위 분석 | BL-15 | [x] |
| 짧은 구간 vs 구조 충돌 | BL-16 | [x] |
| 시작 질문 칩 | BL-17 | [x] |

---

## 4. Backlog — 실행 체크리스트

Priority: **P0** now-insight → **P1** smart-money 해석 → **P2** 맥락 1~2개 → **Later** 보류

### P0 — Now-insight

#### BL-01 · Fresh whale entries
- [x] Done (2026-09-14)
- **Why:** `<24h` 필터가 시그널을 날카롭게 함
- **HL:** whale size-change + `clearinghouseState` (+ `userFills` 보강)
- **Deliverable:** Fresh(24h) vs Open book 토글 또는 `fresh entry` 알림 태그
- **Done when:** 최근 진입 필터 + 진입 시각/size delta 표시
- **Effort:** M
- 세부:
  - [x] 진입 시각/delta 소스 확정 (`classify_size_change` + `size_delta_usd`)
  - [x] UI 또는 alert 태그 (Whale Alerts Fresh 24h + Telegram FRESH)
  - [x] Done when 검증 (`tests/test_fresh_liq_p0.py`)

#### BL-02 · Whale bias → actionable insight card
- [x] Done (2026-07-23)
- **Why:** 숫자는 있음 → Buy/Sell/Hold + 근거 1줄
- **HL:** whale book + funding (`metaAndAssetCtxs`) + liq skew
- **Deliverable:** 코인별 stance 최대 3장
- **Done when:** bias·funding·liq 중 ≥2개 근거
- **Effort:** S–M
- 세부:
  - [x] stance 규칙 (`_build_coin_stance_insights` in `inference.py`)
  - [x] Insight UI 연결 (homepage prefers coin stance cards)
  - [x] Done when 검증 (unit smoke: card당 ≥2 signal families)

#### BL-03 · Liquidation windows (1h / 4h / 24h)
- [x] Done (2026-09-14: 1h dashboard + 4h/24h Liquidations strip)
- **Why:** “지금 청산이 어느 쪽인가” 요약
- **HL:** `recentTrades` liq + 짧은 persist
- **Deliverable:** 윈도우별 long/short $ + pressure 한 줄
- **Out of scope:** 30d heatmap, velocity 게이지 복제
- **Effort:** M
- 세부:
  - [x] 1h rollup → `MarketStatus.liq_1h_*` + dashboard StatCard (Latest Consensus 대체)
  - [x] 4h / 24h strip (Liquidations 상단; 대시보드는 1h만)
  - [x] insight/alert 재사용 (`Liq pressure · 1h/4h` card)

#### BL-04 · Biggest open positions (tracked)
- [x] Done (2026-07-23)
- **Why:** 카피/센티먼트에 바로 쓰임 (전수 불필요)
- **HL:** whale book `clearinghouseState`
- **Deliverable:** Top 8 — asset / side / size / entry / uPnL·ROI / trader link
- **Effort:** S
- 세부:
  - [x] API `/api/v2/whale-book/biggest-positions`
  - [x] 대시보드 테이블 + trader 상세 링크
  - [x] mark 기반 ROI/uPnL (market_ticks)

#### BL-05 · Alert quality pass
- [x] Done (2026-07-24)
- **Why:** 신뢰는 알림 한 줄에서 결정
- **HL:** entry/mark, uPnL/ROI, asset whale long%
- **Deliverable:** 템플릿 표준 + rate limit 유지 + stale 표시
- **Done when:** 샘플 20건 필수 필드 누락 0
- **Effort:** S
- 세부:
  - [x] 템플릿 필드 체크리스트 (entry/mark, uPnL/ROI, book %, strategy)
  - [x] Unknown strategy 비율 개선 (collect + send heuristic fallback)
  - [x] STALE (>45m) Telegram title + whale-alerts badge
  - [x] whale-alerts UI: Entry/Mark, uPnL/ROI, Book (Win Rate 컬럼 제거)
---

### P1 — Smart money 해석

#### BL-06 · Smart-money vs rest bias (2-cohort)
- [x] Done (2026-09-15)
- **HL:** ranking 상위 N vs tracked 전체 positions
- **Deliverable:** 주요 코인 3~5개, 두 집단 long% 비교 패널
- **Effort:** M
- 세부:
  - [x] 집계 (`cohort_bias.py` + `GET /api/v2/whale-book/cohort-bias`)
  - [x] 패널 UI (`CohortBiasPanel` on Dashboard)
  - [x] insight 인용 (`Smart vs rest · {asset}` when |delta| ≥ 12pp)

#### BL-07 · Thin coin × cohort heatmap (2~4열)
- [x] Done (2026-09-17)
- **HL:** BL-06 재사용
- **Deliverable:** 자산 × smart/rest/(optional style) 색 매트릭스
- **Effort:** M
- 세부:
  - [x] 매트릭스 UI (`CohortHeatmap`, Insights 하단 · Smart/Rest/All 3열)
  - [x] 모바일 가독성 (고정 3열 그리드 + `thin` 태그, 테이블 아님)
  - [x] 범례 1줄 (green long-heavy / red short-heavy / grey balanced)
- 비고: thin = 거래대금 majors 밖인데 tracked 고래가 아직 들고 있는 코인
  (`include_thin=true`). 셀은 long share %, 부제는 whale share of OI

#### BL-08 · Copy-worthiness / due-diligence strip
- [x] Done (2026-09-15)
- **HL:** leaderboard + open ROI/uPnL + lev + inference
- **Deliverable:** 상세 상단 5필드 + `Watch / Caution / Skip`
- **Effort:** M
- 세부:
  - [x] 휴리스틱 규칙 문서 (`copy_check.py` docstring)
  - [x] UI (trader detail Due diligence strip)
  - [x] 재현성 검증 (`tests/test_bl_p1_p2.py`)

#### BL-09 · userFills recent behavior (tracked only)
- [x] Done (2026-09-17)
- **HL:** `userFills` / `userFillsByTime` (rate limit 주의)
- **Deliverable:** Last 24h fills summary (buy/sell notional, 코인)
- **Effort:** M–L
- 세부:
  - [x] collector + 캐시 (`collectors/fills.py`, 180s TTL, 상세 요청 시 1건만 조회)
  - [x] 트레이더 상세 UI (`RecentFlowPanel` — bought/sold/net + 코인별 바)
  - [x] open position과 정합성 표시 (`position_check`: Adding / Trimming / No open …)
- **Rate limit:** 배경 루프에서 tracked 전체를 훑지 않음. 상세 페이지 요청 시 주소 1건만 + 캐시

#### BL-18 · HyperPulse Paper Portfolio
- [ ] Implemented (2026-10-05) · 30일/100거래 Shadow 검증 후 완료 처리
- **Why:** 전체 고래 평균이 아니라 Top 5 Whale/최근 Top 5 거래대금의 방향을 시장 trend로 검증했을 때의 누적 손익·위험·비용을 보여줌
- **Plan:** [HyperPulse Paper Portfolio 기획서 — 2026-10-05](./PAPER_PORTFOLIO_PLAN_2026-10-05.md)
- **Deliverable:** $1,000 무레버리지 Forward Test 원장 + NAV/BTC benchmark/최대 낙폭/전체 거래 내역
- **Launch:** Closed Beta 전 내부 Shadow Trading → 검증 후 공개 판단
- **Non-goal:** 다년간 backtest warehouse, 실제 주문 실행, 결과가 좋은 기간만 선택한 성과
- **Effort:** L
- 세부:
  - [x] `top5_whale_trend_v1` 명단·합의·flow·trend·위험 감점 규칙 동결 및 version hash 저장
  - [x] Top 5 Smart Money 일별 명단과 position delta 기반 최근 1h Top 5 net flow audit snapshot 저장
  - [x] decision/order/trade/position/equity 독립 원장 구현
  - [x] fee/slippage/funding을 반영한 net NAV와 benchmark 계산
  - [ ] 최소 30일·100개 완료 거래 Shadow Trading과 audit 검증
  - [x] Dashboard teaser + 상세 성과/거래/가정 페이지
  - [ ] 가상 성과·손실 가능성·한계 고지 및 공개 전 컴플라이언스 검토 (2026-10-09: Dashboard/상세 공통 카드에 실험·가상체결·표본수·손실 가능성·평가중지 고지 완료; 공개 검토 잔여)

---

### P2 — 시장 맥락 (제품 노출 최대 1~2개)

#### BL-10 · Market pulse strip (3 cards)
- [x] Done (2026-09-15)
- **HL:** `metaAndAssetCtxs` + BL-03
- **Deliverable:** OI / Vol / Liq(24h) + 짧은 Δ
- **Effort:** M
- 세부:
  - [x] 스냅샷 저장 (기존 `market_snapshots` 1h 창 비교)
  - [x] 대시보드 3카드 (`GET /api/v2/market/pulse`, 메인 테이블화 금지)

#### BL-11 · Funding crowdedness callout
- [x] Done (2026-07-24, 2026-07-25 개편)
- **HL:** assetCtx funding + dayNtlVlm
- **Deliverable:** 거래대금 Top20 ∩ |funding| ≥ 0.02% 인 코인만 "Extreme funding" callout (바닥/천장 후보). 극단 없으면 callout 없음
- **Effort:** S
- 세부:
  - [x] 집계 (`_build_funding_crowdedness_insight`)
  - [x] InsightCard callout + homepage preview 노출
  - [x] 2026-07-25: 상위 유동성 ∩ 극단 필터로 변경 — thin alt(STX 등)가 callout 독점하는 문제 제거. Consensus는 거래대금 Top3 고래 북만 사용, funding 완전 분리

#### BL-13 · Market Brief (Insights hero)
- [x] Done (2026-07-25)
- **Why:** AI는 트레이더 Speculative 태그가 아니라 시장 상태·포지션 제안이어야 함
- **HL:** Top3 whale book + coin stance + extreme funding + liq 1h/24h + biggest positions (기존 집계만)
- **Deliverable:** `GET /api/v2/insights/brief` + Insights 히어로 + Dashboard 헤드라인 1줄; Style mix 제거; strategy 라벨 canonicalize
- **Effort:** M
- 세부:
  - [x] `market_brief.py` 스냅샷 + template + LLM 쿨다운/검증
  - [x] Evidence 보드 (Prefer 정렬 + Top3 Consensus 카드)
  - [x] Dashboard 티저(헤드라인만) / Insights 전문 분리
  - [x] AGENTS.md / ARCHITECTURE / PRODUCT_BACKLOG 페이지 소유권·LLM 용도 기록

#### BL-12 · Liquidation proximity (tracked whales)
- [x] Done (2026-09-15)
- **HL:** `liquidationPx` / margin + mark
- **Deliverable:** distance% Top N + optional alert
- **Effort:** M
- 세부:
  - [x] distance 계산 (`liq_proximity.py`, collector parses `liquidationPx`)
  - [x] 리스트 UI (Liquidations · Closest Tracked Whales)
  - [x] alert (2026-10-05: actual `liquidationPx` only, ≤5% WATCH / ≤2% DANGER, 6h band cooldown)

#### BL-14 · Brief TL;DR strip (3 bullets)
- [x] Done (2026-09-14)
- **Why:** Binance는 3줄이라서가 아니라 **분석과 매매 지시를 안 섞고**, 줄마다 역할이 다름. 우리 headline은 `"… — Prefer shorts"`로 둘을 붙임
- **Ref:** [BINANCE_AI_BRIEF_REF.md](./BINANCE_AI_BRIEF_REF.md) §2–3, §8
- **HL:** 기존 Brief 필드 + **이미 있는** `market_ticks` (mark, 24h%, OI, volume). 캔들/MACD 없음. 7d 없이도 슬롯1 가능
- **Deliverable:** Insights hero 불릿 3개 고정 슬롯 + 카피 계약
  - 1 Now tape (숫자 + as_of)
  - 2 Short read (`라벨: 근거 A and 근거 B`)
  - 3 However / 확인 (넓은 그림이 같은 쪽인지)
  - TL;DR 문장에 Prefer/Wait 금지. stance는 배지. Suggestions/Risks는 아래
  - `market_status` 문단은 Current state처럼 **같은 논지 숫자 확대** (새 스토리 금지)
- **Done when:** 불릿이 형용만 쓰지 않음. headline/TL;DR에 매매 지시 없음. 슬롯 3이 비지 않음
- **Effort:** S–M
- 세부:
  - [x] snapshot → 3불릿 템플릿 (규칙 우선, LLM은 문장만)
  - [x] headline에서 Prefer 분리 (배지 / Suggestions만)
  - [x] `BRIEF_SYSTEM_PROMPT` + few-shot을 §2 카피 계약에 맞춤
  - [x] `MarketBriefHero` TL;DR → status → suggestions 순서
  - [x] Dashboard 티저는 서술 headline만 (불릿·Prefer 덤프 금지)

#### BL-15 · Coin-scoped Market Brief
- [x] Done (2026-09-14)
- **Why:** 사용자가 실제로 던지는 질문은 “BTC 지금 어때?”임. 지금은 시장 전체 Brief + 코인 stance 카드만 있음
- **Ref:** [BINANCE_AI_BRIEF_REF.md](./BINANCE_AI_BRIEF_REF.md) §4
- **HL:** 해당 코인 whale book + funding + liq + (있으면) mark. 기존 집계 재사용
- **Deliverable:** Insights에서 BTC/ETH/SOL(또는 Top3) 선택 → 그 코인 headline + TL;DR 3줄 + stance. 챗 입력창 없음
- **Out of scope:** 자유 질문, 전 코인 검색창
- **Done when:** 코인 Brief가 다른 코인 숫자를 인용하지 않음
- **Effort:** M
- 세부:
  - [x] `GET /api/v2/insights/brief?asset=BTC` 또는 snapshot slice
  - [x] 코인 탭/칩 UI
  - [x] 시장 전체 Brief와 공존 (기본은 전체)

#### BL-16 · Price vs whale-book tension
- [x] Done (2026-09-14)
- **Why:** Binance 답의 핵은 “일봉은 약한데 큰 그림은 아직 아니다”. MACD 대신 **24h 가격 vs 고래 북**으로 같은 충돌을 말함
- **Ref:** [BINANCE_AI_BRIEF_REF.md](./BINANCE_AI_BRIEF_REF.md) §3, §8
- **HL:** ticks의 `change_pct_24h` (`prevDayPx`) + 기존 Top3·coin book. 새 캔들 창고 없음. 30d·이평·MACD 금지
- **Deliverable:** 메이저 1~3코인, “가격 24h ↓ / 북은 long-heavy” 같은 충돌 1줄 → Brief TL;DR 3번째 슬롯 또는 stance Wait 근거
- **Done when:** 가격과 북이 같으면 충돌 줄 없음. 다를 때만 노출
- **Effort:** M
- 세부:
  - [x] 24h Δ 소스 확정 (캔들 창고 없이)
  - [x] 충돌 규칙 (가격 vs long_pct)
  - [x] BL-14 3번째 불릿 또는 evidence 1장

#### BL-17 · Insights starter prompts
- [x] Done (2026-09-14)
- **Why:** Binance 시작 칩이 “어디로 보면 되는지”를 가르침. 챗이 아니라 **있는 섹션으로 점프**
- **Ref:** [BINANCE_AI_BRIEF_REF.md](./BINANCE_AI_BRIEF_REF.md) 화면 B
- **HL:** 없음 (UI only)
- **Deliverable:** Insights 상단 칩 3~4개 예: `Top3 lean?` / `극단 funding?` / `1h liq 어느 쪽?` / `BTC Brief`
- **Out of scope:** 입력창, 뉴스 칩, 입금/구매 칩
- **Effort:** S
- 세부:
  - [x] 칩 → 앵커 (Brief / funding callout / liq / coin brief)
  - [x] 라이브 Top3 티커 칩 (질문 투어 아님)

---

## 5. 추천 구현 순서

```text
BL-05 Alert quality
  → Telegram alert mix (Consensus / Whale Move / Big Trade)
  → BL-02 Bias insight
  → BL-04 Biggest positions
  → BL-01 Fresh entries
  → BL-03 Liq windows
  → BL-11 Funding (또는 BL-02에 흡수)
  → BL-06 Smart vs rest
  → BL-12 Liq proximity
  → BL-08 Due diligence
  → BL-09 userFills
  → BL-07 Heatmap / BL-10 Pulse (둘 중 하나만 먼저)
  → BL-14 Brief TL;DR
  → BL-17 starter chips
  → BL-16 price vs book (24h Δ 가능할 때)
  → BL-15 coin-scoped Brief
  → BL-18 Paper Portfolio (Shadow Trading부터 시작)
```

한 화면에 동시 상륙 금지. 완료 후 “트레이더 다음 행동에 쓰는가?”로 검수.

---

## 6. HL source ↔ backlog

| HL source | IDs |
|-----------|-----|
| `clearinghouseState` | BL-01, 04, 05, 06, 08, 12 |
| `metaAndAssetCtxs` | BL-02, 10, 11, 16 |
| `recentTrades` (liq) | BL-03, 05, 10 |
| leaderboard stats | BL-06, 08 |
| `userFills` / ByTime | BL-01, 09 |
| `openOrders` (later) | BL-X4 재검토 시 |
| 기존 Brief snapshot만 | BL-14, 15, 17 |
| whale book + cohort + funding + liq + Pulse | BL-18 |

---

## 7. Acceptance template (티켓 공통)

완료 체크 전에 모두 만족하는지 확인:

- [ ] **Decision use** — 바꾸게 하는 결정이 무엇인가?
- [ ] **HL provenance** — 필드 → endpoint 매핑이 코드/주석에 있는가?
- [ ] **Simplicity** — 새 숫자 ≤ 3개 (또는 기존 교체)?
- [ ] **Insight link** — alert 또는 insight 문장에 연결되는가?
- [ ] **Non-goal** — 전수/장기 아카이브/스캐너 밀도 증가가 아닌가?

---

## 8. 한 줄 결론

Home 노출 개선(2026-10-10): Market Brief의 핵심 분석(`digest.read` →
`tldr.short_read`)을 먼저 표시하고, 방향 배지·주의사항·시장 현황·갱신 시각을
분리했다. 분석 문장은 줄 수로 자르지 않으며, 분석 미제공은 명시적으로 안내한다.
Home Alert Feed는 5건의 간결한 미리보기로 제공하되 미검증 경고를 유지한다.
Whale Long/Short의 강제 높이 맞춤을 제거하고 Smart vs Rest는 전체 폭으로
분리해 AI/Alert 좌우 열의 큰 높이 차이를 줄인다. 상세 Alerts 표시는 유지한다.
검증: `cd frontend && npm test`(Node 22.6+), 별도 production 빌드,
데스크톱·모바일 Home 및 상세 분석 링크 확인.

- [ ] 공통 모바일 레이아웃 후속 개선: 390px 폭에서 고정 220px 사이드바가
  본문을 압축하고 가로 넘침이 발생한다. 이번 Home 문장/데스크톱 배치 개선과
  별개로 모바일 메뉴·헤더·본문 폭을 함께 정리해야 한다.
  - 2026-11-13: 모바일 접이식 메뉴·헤더·본문 배치 구현, 프론트 테스트 7건 및 빌드 통과.
    390px 실제 메뉴 이동·표 스크롤 확인은 브라우저 자동화 비활성으로 잔여.

운영 안정성 보완(2026-10-10): 랭킹 계산의 이벤트 루프 차단 제거, 최신 가격 공유,
스냅샷 인덱스, Home 부분 로딩/timeout 및 안전한 보관 DB 이동 도구를 추가했다.
상세 원인과 적용 절차는 [성능·DB 보관 문서](PERFORMANCE_AND_STORAGE_2026-10-10.md)를 참고한다.
기존 원본의 자동 삭제와 시간별 집계는 적용하지 않는다.

경쟁사는 **무엇을 보여주면 먹히는지**의 벤치마크다.  
HyperPulse는 HL 온체인으로 **ROI(완료) / Fresh bias / Smart-money 대비 / Liq 요약**을 골라, **지금 쓸 수 있는 insight**로만 제품화한다.  
Binance AI는 **분석/행동 분리 + 3슬롯 TL;DR(Now / short / however)**만 가져오고, 챗·이평·MACD는 가져오지 않는다.
