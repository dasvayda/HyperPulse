# HyperPulse Launch Plan

| | |
|--|--|
| 갱신 | 2026-12-13 (청산 후속 감시·DB 복구·Closed Beta 검증) |
| 현재 판단 | 핵심 제품 MVP 완료 · Closed Beta 조건부 가능 · 공개 런칭 준비 미완료 |
| 기능 백로그 | [PRODUCT_BACKLOG.md](./PRODUCT_BACKLOG.md) |

## 목적

현재 HyperPulse는 핵심 분석 기능과 Telegram 채널 알림이 구현된 상태다. 이 문서는 기능 backlog와 별도로, 실제 사용자에게 서비스를 제공하기 위한 운영 준비와 출시 기준을 정의한다.

기본 전략은 한 번에 공개하지 않고 다음 세 단계로 위험을 줄이는 것이다.

1. 운영 기반 정비
2. 제한된 사용자 대상 Closed Beta
3. 공개 런칭 및 안정화

각 단계는 기능 개수보다 안정성, 데이터 신뢰성, 장애 대응 가능 여부를 기준으로 종료한다.

## 현재 상태 요약

- 핵심 제품 기능: 대부분 완료
- 공개 콘텐츠 발행: 세션별 공개 웹문서·검색 메타데이터·SNS 초안 구현. 실제 도메인 설정과 검색 서비스 등록은 배포 시 수행.
- Telegram: 단일 채널 발송 가능, Whale Move/Big Trade/Market Brief/LIQ WATCH·DANGER 운영
- Paper Portfolio: `$1,000` Forward Test 구현 완료, Shadow 관찰 중
- 프론트 production build: 컴파일 및 타입 검사 통과
- 백엔드 단위·API 계약 통합 테스트: 2026-10-29 기준 `177 passed, 1 skipped` (외부 live 조회 opt-in)
- 인증/사용자 계정: 없음
- 사용자별 Telegram 구독: 없음
- 기본 출시 경로: Railway 한 프로젝트에서 Next.js + 상시 실행 FastAPI 1개 + 영속 PostgreSQL. Redis는 Beta 필수가 아니다.
- 모니터링/알림/백업: 운영 수준 보완 필요

제품의 핵심 가치는 검증 가능한 상태다. 상위 고래 포지션, 최근 흐름, 시장 trend, funding과 실제 `liquidationPx`를 짧은 판단과 Telegram 알림으로 묶는 구성은 Hyperliquid 재량 트레이더에게 명확한 사용 이유가 있다.

다만 현재는 공개 런칭 직전이 아니다. **초대 기반 Closed Beta를 준비하는 단계**이며, 불특정 사용자 대상 공개 전에는 아래 네 가지 게이트를 모두 통과해야 한다.

| 공개 런칭 게이트 | 현재 | 핵심 미완료 항목 |
|---|---|---|
| 운영 안전성 | 미완료 | 인증, 운영 API 보호, migration, 백업/복구, 장애 감지 |
| 데이터 신뢰 | 일부 완료 | 화면별 freshness, coverage·출처·판단 근거, degraded mode |
| 사용자 관련성 | 미완료 | 관심 코인/알림 선택, Telegram deep link, 가입·해지 동선 |
| 성과 표현 | 관찰 중 | Paper Portfolio 30일·100개 완료 거래, 한계 고지, 컴플라이언스 |

---

## 공개 브리프 발행 운영

- Next.js의 `/briefs` 목록, `/briefs/YYYY-MM-DD-asia`·`-us` 발행본, `/briefs/methodology`는 로그인 없이 공개한다. 문서와 검색 파일만 Beta 인증에서 제외한다.
- 발행은 기존 Asia 09:00 KST·US 09:00 ET 세션과 90분 창을 따른다. 정상 백엔드의 주기 작업이 실행되어야 새 세션이 발행된다. 관찰 전용 서버는 세션 발행을 수행하지 않는다.
- Next.js 배포 환경의 `PUBLIC_APP_URL`에 실제 사이트 origin을 설정한다. `API_URL`에는 상시 백엔드 주소를 설정하고, Beta 사용 시 서버 전용 `BETA_API_TOKEN`도 설정한다. `PUBLIC_APP_URL` 미설정 시 canonical·sitemap URL·SNS 초안이 생성되지 않는다.
- `/robots.txt`, `/sitemap.xml`, 문서별 검색 메타데이터와 공유 이미지가 제공된다. 실제 도메인 배포 후 Google Search Console·Bing Webmaster Tools에 sitemap을 등록하고 접근·색인을 확인한다.
- X 게시 초안은 발행본의 분석과 UTM 링크를 사용한다. 문서의 `Share this brief on X`에서 복사해 게시할 수 있다.
- 정정 또는 후속 결과는 `POST /api/v2/publications/{slug}/notes`에 JSON `{"kind":"correction","text":"정정 내용"}` 또는 `{"kind":"follow_up","text":"후속 결과"}`로 추가한다. `X-Pipeline-Token`에 설정된 `PIPELINE_RUN_TOKEN`을 보내야 하며, Beta 사용 시 `X-Beta-Api-Token`도 필요하다. 운영 토큰 미설정 시 이 쓰기 API는 모든 환경에서 차단된다.
- 메모는 추가 방식으로 저장하며 같은 세션·종류·내용의 재시도는 한 건으로 유지한다. 본문과 최초 발행 시각은 보존하고, 문서 수정 시각과 sitemap의 `lastmod`에 메모 시각을 반영한다. 새 메모 테이블은 기존 `init_db`가 생성한다.
- 로컬 합성 데이터로 API·페이지 응답을 검증한 뒤 실제 공개 배포에서 검색 색인과 SNS 미리보기 결과를 확인한다.

## Phase 1 — 운영 기반 정비

### 목표

서비스를 외부에 공개하기 전에 보안, 배포, 데이터 보존, 장애 감지의 최소 기준을 갖춘다.

### 범위

#### 보안과 접근 제어

- [ ] 최소한의 사용자 인증 또는 초대 기반 접근 제어 추가
  - 2026-11-13: Vercel 공유 초대 로그인과 FastAPI 서버 간 토큰 검증 구현. 실제 HTTPS 환경·요청 제한·양쪽 URL 접근 검증 후 Beta 개방.
- [ ] 모든 공개 API와 특히 pipeline 실행 API 보호
- [x] `POST /api/v2/pipeline/run` 운영 토큰 보호 (production/staging에서 토큰 미설정 시 fail closed)
- [x] Market Brief·Fear & Greed의 `force=true`에도 운영 토큰 정책 적용. 일반 조회 권한과 분리.
- [x] production CORS 정책 강제: exact HTTPS origin만 허용, wildcard/null/인증정보/경로 차단, 잘못된 설정은 시작 전 실패 (2026-10-29). 실제 운영 도메인 값 설정은 배포 시 잔여. CORS는 사용자 인증을 대신하지 않는다.
- [x] API 문서 노출을 `API_DOCS_ENABLED`로 제어
- [x] CORS credential 허용을 `CORS_ALLOW_CREDENTIALS`로 제어하고 기본값을 비활성화
- [ ] PostgreSQL 자격 증명을 환경변수 또는 secret store로 관리 (Redis를 도입할 경우 동일 적용)
- [x] 운영 환경에서 API 문서 노출 정책 결정: production은 `API_DOCS_ENABLED=false` 권장
- [ ] `.env`, Telegram token, AI API key가 로그·오류 화면에 노출되지 않는지 점검 (2026-10-29: 앱/Uvicorn 로그 formatter에 설정 secret·DSN·Telegram URL·Authorization 마스킹 및 traceback 회귀 테스트 완료. 배포 로그 저장소·오류 화면 전체 보안 검수 잔여)

#### 배포

**배포 결정 (2026-11-24):** 관리처와 초기 변경량을 줄이기 위해 Railway
Itaewon 워크스페이스의 `practical-success` 프로젝트에 Frontend(`/frontend`),
HyperPulse API(`/backend`), Postgres 세 서비스를 배포한다. API와 수집기는
한 프로세스·한 worker로 운영하고 메모리 캐시를 사용한다. PostgreSQL은 영속
볼륨을 사용한다. Vercel 통합 운영도 Services·Daemons와 상태 공유 구조 변경으로
가능하지만 현재 운영 대상은 Railway다. 상세 주소·설정은
[DEPLOYMENT_RUNBOOK.md](./DEPLOYMENT_RUNBOOK.md#railway-deployment-2026-11-24-kst)에 기록한다.

- [x] Railway production에서 프론트·백엔드·DB 연결, HTTPS, 베타 인증 및 주요 페이지 HTTP 점검
- [ ] Railway Preview 격리·실제 rollback·백업 복구 실증
- [x] `CACHE_BACKEND=memory`로 Redis 연결 차단, 정상 메모리 캐시와 Redis 장애 fallback을 readiness·운영 CLI에서 구분 (2026-11-13; 실제 Beta 호스트 검증은 잔여)
- 단일 worker의 메모리 TTL 캐시로 시작한다. 캐시는 재시작 시 소실되어도 되지만 DB의 알림 이력·판단 근거·원장은 보존한다. 재시작 후 부하와 외부 API 호출을 측정하고, 공유 캐시가 실제로 필요해질 때만 Redis를 검토한다. 다중 worker 전환은 수집/발송 중복 방지 검증이 별도로 필요하다.
- Docker는 로컬 재현과 선택 배포용으로 유지한다. 초기 서버는 Python 가상환경과 호스트 서비스 관리자로 운영할 수 있다.
- 상업 목적 출시는 Vercel Hobby를 전제로 잡지 않는다. [Vercel 플랜 약관](https://vercel.com/legal/terms)을 기준으로 적합한 플랜과 예산을 확인한다.

- [x] production backend에서 `--reload` 제거
- [x] production frontend를 `next build` + standalone server로 실행
- [x] 개발용 compose와 production compose 분리
- [ ] HTTPS 및 도메인 연결
- [x] backend/frontend/DB/Redis 컨테이너 healthcheck 추가
- [x] 애플리케이션 readiness에서 DB/Redis/collector 상태 구분 (`GET /health/ready`; Redis memory fallback 별도 표시)
- [x] Vercel 기본 경로와 선택 Docker 경로의 배포·rollback 절차 문서화 ([DEPLOYMENT_RUNBOOK.md](./DEPLOYMENT_RUNBOOK.md); 실제 rollback·복구 검증은 잔여)

#### 데이터와 운영

- [x] PostgreSQL을 production 기본 DB로 확정하고 Railway 영속 볼륨으로 배포
- [ ] Alembic 등 정식 schema migration 도입
- [ ] DB 백업 및 복구 테스트
- [x] Redis 장애 시 동작과 재시작 후 복구 범위 명시 (2026-10-09: TTL 유지·60초 재연결·Redis 복귀 시 메모리 폐기·재시작 시 캐시 소실; runbook 및 장애/복귀 테스트)
- [ ] Hyperliquid, AI provider, Telegram API의 timeout/retry/backoff 정책 점검
- [x] Telegram 발송 실패 재시도와 실패 이벤트 기록 추가 (최대 3회; 실패는 alert history와 최근 Telegram log에 보존)
- [x] 동일 Hyperliquid 원본 이벤트 ID의 Telegram 재발송 차단 (성공 건은 영구 차단, 실패 건은 같은 alert record로 재시도)

#### 관측성

- [x] collector/inference/ranking/alert별 마지막 성공 시각 기록 (2026-10-29: `/api/v2/pipeline/status.stages`에 시작/종료/마지막 성공·실패/소요시간/연속 실패, 프로세스 내 상태. 부분 수집·발송 실패는 degraded이며 성공 시각 보존)
- [ ] 외부 API 오류율과 latency 기록
- [ ] 로그 수집 및 보관 정책 결정
- [ ] 서비스 장애 및 Telegram 발송 실패 알림 채널 마련
- [x] 운영자용 상태 확인 절차 작성 (2026-10-29: `python -m app.ops_check`의 4개 GET·JSON·종료 코드와 DB/Redis/collector/Telegram 장애별 대응을 deployment runbook에 기록. 자동 외부 모니터·장애 알림 채널 설치는 별도)

#### 데이터 신뢰 표시

- [x] Dashboard, Insights, Whale Alerts, Liquidations, Ranking에 collector freshness/stale 상태를 전역 헤더로 일관되게 표시
- [x] tracked whale 표본의 규모와 coverage를 전체 Hyperliquid 시장으로 오해하지 않도록 Insights·Smart Money 화면에 설명
- [ ] 주요 시그널에서 사용한 지갑/rank, 포지션 delta, 시장 확인 근거를 확인할 수 있는 provenance 화면 또는 펼침 영역 제공 (2026-10-09: Whale Alerts·Insights·Liquidations 원천/룰/AI/추정 구간 설명 완료; Insights 판단 시점의 지갑 명단·rank 고정 snapshot 연결은 잔여)
- [ ] 검증된 청산 이벤트 feed 도입 및 기존 recentTrades 기반 청산 원장 audit (2026-10-09: 일반 거래 오분류 경로 중지, 기존 DB는 보존; 실시간 청산 집계 unavailable 및 Paper Portfolio 평가 일시 중지)
- [x] collector 일부 실패 시 마지막 정상 데이터와 degraded 상태를 구분하고 새 데이터처럼 표시하지 않음 (2026-10-09: 시장 실패 시 성공 시각 보존, 지갑 조회 성공/전체 수·partial/error 상태 API 및 전역 헤더 표시; 상태는 프로세스 재시작 시 초기화)
- [x] Smart Money Score와 whale rank의 산정 기준·한계를 사용자 가까이에 공개 (2026-10-08: tracked 표본·계정가치 선별·과거 성과 정렬과 현재 포지션 매매 등급이 아님을 Ranking 화면에 명시)

#### 검증

- [x] `pytest` 실행 의존성 고정
- [x] backend 테스트 전체 통과 (`177 passed, 1 skipped` · 2026-10-29; live CMC 제외, paid AI/Telegram/Redis 및 운영 로그 격리)
- [x] API 통합 테스트 추가 (2026-10-29: 실제 app/router/middleware의 health/readiness/운영 토큰/문서 비노출/status·alert 계약과 generic 오류 응답. 외부 의존성은 대역이며 실제 배포 E2E는 잔여)
- [x] frontend production build 통과
- [x] main push/PR CI 정의 추가 (2026-10-29: backend pytest, frontend test/build. GitHub runner 결과는 배포 전에 확인)
- [ ] 핵심 화면 E2E smoke test 추가
- [ ] collector 중단, DB 재시작, Telegram 실패, 외부 API timeout 시나리오 점검

### Phase 1 종료 기준

- 인증되지 않은 사용자가 운영 API를 실행할 수 없다.
- 새 환경에서 한 번의 문서화된 절차로 배포할 수 있다.
- DB 백업에서 실제 데이터를 복구할 수 있다.
- collector와 Telegram 장애를 운영자가 감지할 수 있다.
- backend 테스트와 frontend build가 CI 또는 배포 전 검사에서 통과한다.
- 장애 발생 시 rollback 방법이 검증되어 있다.

### 중단 조건

- secrets가 소스 또는 로그에 노출됨
- DB 복구가 검증되지 않음
- pipeline이 중복 실행되거나 장애 후 무한 반복됨
- Telegram 실패가 사용자에게 조용히 유실됨

---

## Phase 2 — Closed Beta

### 2026-12-13 우선순위 1~3 진행 결과

1. 청산 후속 감시. 기존 IP당 구독 예산 안에서 위험 경고 직후 지갑에 임시 슬롯을 배정한다. 기본값은 기존 고정 관측을 유지하는 `0`이다. 운영 적용 후 구독 교체, 재연결, 실제 청산 체결과 Telegram 중복 여부를 관찰한다. 재연결 snapshot으로 수집 연속성을 입증할 수 없는 기간은 공백으로 기록한다.
2. 운영 복구. PostgreSQL 복원본의 공개 스키마 테이블별 열 구성, 기본키, 행 수와 내용 해시를 비교하고 데이터 불일치를 시험하도록 CI를 보강했다. DB 크기 임계값 확인 명령과 Railway 볼륨 모니터링 절차를 [운영 런북](./DEPLOYMENT_RUNBOOK.md#postgresql-restore-parity-and-size-checks)에 기록했다. PostgreSQL CI 실행, 별도 보관한 운영 백업 복원, 실제 rollback, 볼륨 경보 연동은 후속 검증 항목이다.
3. Closed Beta. 현재 Railway 운영 배포에서 비공개 페이지 5개 비로그인 401과 로그인 200, 공개 Market Briefs 200, 프런트·백엔드 파이프라인 API 정상 응답, 토큰 없는 백엔드 요청 401을 확인했다. 총 14개 HTTP 검사다. 이후 모바일 보완본을 로컬 Chrome 390px 에뮬레이션에서 확인했다. 모바일 메뉴 이동, 순위표 열 고정, Scorecard 필터 제출과 상세 페이지 렌더링을 검증했다. 실기기 스와이프, Telegram 수신 후 근거 링크 이동, 초대 사용자 피드백은 잔여다.

재점검은 `backend/`에서 `BETA_ACCESS_PASSWORD`와 `BETA_API_TOKEN`을 프로세스 환경으로 주입한 뒤 `python -m app.beta_smoke --frontend <frontend-origin> --backend <backend-origin>`으로 실행한다. 결과는 경로별 상태 코드와 통과 여부만 기록한다.

### 목표

소수의 실제 사용자에게 제공해 데이터 신뢰성, 사용성, 알림 품질을 검증한다.

권장 규모는 운영자가 직접 피드백할 수 있는 5~20명이다.

### 범위

#### 사용자 경험

- [ ] 로그인 또는 초대 링크 기반 접근 제공
- [ ] 첫 방문 온보딩 추가
- [ ] HyperPulse가 추적하는 대상과 데이터 갱신 주기 설명
- [x] Telegram 채널 가입 링크를 `/alerts`에 노출 (`NEXT_PUBLIC_TELEGRAM_CHANNEL_URL`; public URL 또는 private invite URL)
- [ ] 첫 방문 온보딩에도 Telegram 채널 가입 링크 노출
- [ ] 알림이 없거나 데이터가 stale일 때 명확한 안내 제공
- [ ] 문의/버그 신고 경로 제공
- [x] Telegram 알림에서 관련 고래·청산·Market Brief 근거 화면으로 이동하는 deep link 제공 (`PUBLIC_APP_URL` 설정 시)

#### Telegram 운영

- [ ] 채널 공개 링크 또는 private invite link 확정
- [ ] 봇의 채널 관리자 권한과 게시 권한 확인
- [x] 알림 형식과 빈도에 대한 사용자 안내 (2026-10-09: /alerts에 종류·세션 시간·쿨다운·지연·검증 체결 안내)
- [x] 발송 성공률과 실패율 측정 (`GET /api/v2/alerts/summary`, Alerts 화면 최근 24h 표시)
- [ ] 중복 알림, 늦은 알림, 잘못된 stale 표시 수집
- [x] 초기에는 단일 채널 운영을 유지하고 사용자별 구독은 후속 범위로 명시 (2026-10-09: /alerts에 동일 게시물 수신·개인 필터 미지원 안내)

#### 데이터 품질

- [ ] 주요 화면의 as-of 시각과 stale 표시 검증
- [ ] Hyperliquid 데이터 누락/지연 케이스 확인
- [ ] Smart Money, whale size, funding, liquidation 문구가 실제 원천 데이터와 일치하는지 샘플 검수
- [ ] AI 결과가 실패하거나 heuristic fallback으로 전환될 때 UI가 오해를 만들지 않는지 확인
- [ ] Whale/Smart Money 시그널의 15분·1시간 후 가격 결과를 표본 검수해 잘못된 해석 패턴 기록

#### Paper Portfolio 검증

- [x] `top5_whale_trend_v1` 규칙·비용 가정·version hash 동결
- [x] `$1,000` Forward Test 원장과 NAV/BTC benchmark/최대 낙폭/거래 내역 구현
- [ ] 최소 30일 및 100개 완료 거래 Shadow Trading 확보
- [ ] 거래·equity·수수료·slippage·funding 계산 audit 표본 검증 (2026-10-09: [로컬 원장 회계 audit 및 롱/숏 비용·funding 방향 테스트](./DATA_VALIDATION_2026-10-09.md) 완료; 실제 funding 이력·청산 입력 원천 검증 잔여)
- [x] Beta 화면에 `실험 전략`, 가상 체결, 손실 가능성, 표본 수를 명확히 표시 (2026-10-09: 공통 Paper 카드에 시간별 기록/완전 종료 수·표본 부족·평가 중지·손실 가능성 표시)
- [ ] 관찰 중인 수익률을 마케팅 성과나 실제 수익 보장처럼 사용하지 않음

#### 제품 지표

- [ ] 일간 활성 사용자
- [ ] 재방문율
- [ ] Insights/Market Brief 열람률
- [ ] Telegram 채널 가입자 수
- [ ] Telegram 발송 성공률
- [ ] 데이터 stale 발생 시간
- [ ] 사용자 신고 오류 수와 평균 해결 시간

### Phase 2 종료 기준

- 2주 이상 중대한 장애 없이 운영된다.
- 테스트 사용자들이 핵심 화면과 Telegram 알림을 혼동 없이 사용한다.
- 치명적인 잘못된 알림 또는 데이터 출처 오류가 없다.
- Telegram 발송 성공률과 장애 대응 절차가 확인된다.
- 가장 빈번한 사용자 피드백을 backlog에 반영하거나 의도적으로 보류한다.
- 운영자가 하루 1회 상태 점검으로 서비스 상태를 파악할 수 있다.
- Paper Portfolio가 공개되는 경우 기간·거래 수·비용·최대 낙폭과 전체 이력이 함께 보인다.

### 중단 조건

- 잘못된 방향성/수치의 알림이 반복됨
- 데이터 stale 상태가 사용자에게 숨겨짐
- Telegram 메시지 유실 또는 중복이 지속됨
- 운영자가 장애 원인을 추적할 수 없음
- 사용자 접근 제어 우회가 발견됨

---

## Phase 3 — 공개 런칭 및 안정화

### 2026-12-14 공개 전환 점검

- 시장 전체 청산 피드 미제공은 API·화면에서 계속 드러난다. 수집기 준비 상태는 이 항목을 제외하고 실제 시장·고래·관측 지갑 수집 장애를 반영한다.
- 공개 읽기 모드는 프런트엔드 `PUBLIC_WEB_ENABLED=true`로 켠다. 먼저 운영자명·문의 주소·정책 문구·도메인과 공개 Telegram 채널을 확정한다. 백엔드는 `BETA_ACCESS_ENABLED=true`와 서버 토큰을 유지한다. 공개 화면은 Home, Live Read, Liquidation Radar, Alerts, 세션 요약과 공개 브리프이며, 상세 증거·Labs와 운영 API는 보호한다. 무료 사용자 설정은 브라우저의 웹 필터에 적용된다. Telegram 개인별 발송과 계정 등록은 별도 범위다.
- 공개 읽기 경로에는 배포 인스턴스별 요청 상한을 둔다. 분산 인스턴스로 확장할 때는 공통 제한 계층이 필요하다. 정책 페이지는 데이터 사용 범위와 서비스 한계를 설명한다. 공개 전 실제 운영 주체, 문의 주소, 로그 보존과 외부 처리 내역을 확인해 내용을 확정한다.
- 현재 봇은 운영자 개인 채팅으로 전송한다. 공개 채널의 주소와 게시 권한을 확인한 뒤 무료 수신용과 내부 운영용의 발송 정책을 확정한다. Railway 프런트엔드 런타임의 `TELEGRAM_PUBLIC_CHANNEL_URL`에 공개 주소를 설정하고, X → `/alerts` → 채널 가입 → 모바일 웹 브리프 또는 세션 요약으로 이어지는 흐름을 확인한다.
- 운영 Postgres의 일일 백업 일정 변경은 Railway 승인 확인 오류로 적용되지 않았다. 격리 PostgreSQL의 CI 복원은 운영 데이터 복원·배포 롤백 실증과 별도로 기록한다. Railway는 볼륨 스냅샷 복원을 동일 환경으로 제한하므로 운영 볼륨 전환 없이 복원 실증하려면 격리 PostgreSQL에 논리 덤프를 사용한다.
  [Railway 볼륨 백업](https://docs.railway.com/volumes/backups) · [개인정보처리방침 작성지침](https://pipc.go.kr/np/cop/bbs/selectBoardList.do?bbsId=BS217&etc1=%ED%98%84%EC%9E%AC+%EC%95%88%EB%82%B4%EC%84%9C&mCode=D010030020)

### 목표

불특정 사용자가 접근해도 예측 가능한 품질과 운영 대응이 가능한 상태로 전환한다.

### 공개 전 필수 항목

- [ ] 공개 서비스 URL과 HTTPS 확정
- [ ] 회원가입/로그인/세션 만료 정책 확정
- [ ] 개인정보처리방침, 이용약관, 데이터 사용 안내 게시
- [ ] 투자 조언이 아닌 데이터 기반 분석/알림이라는 한계 고지
- [ ] rate limit과 abuse 방지 적용
- [ ] API 및 frontend 오류 페이지 정비
- [ ] [Telegram 무료 가입과 권한 관리](#telegram-가입과-유료-전환) 검증. 유료 결제와 Pro 채널 공개는 별도 출시 단계로 관리한다.
- [ ] 최소 관심 코인 watchlist와 알림 종류 on/off 제공
- [x] Telegram 가입·해지·알림 빈도·지연 가능성을 한 화면에서 안내 (2026-10-09: /alerts)
- [ ] 비용 상한과 외부 API 사용량 모니터링 설정
- [ ] 온콜 또는 장애 대응 담당자와 대응 시간 정의
- [ ] tracked whale 표본, Smart Money Score, AI/heuristic 사용 여부를 서비스 내에서 설명
- [ ] Paper Portfolio 공개 조건 충족 여부와 공개 시작일·전략 버전·전체 이력 고정

### 공개 런칭 제품 계약

공개 서비스의 첫 화면과 알림은 다음 질문에 답해야 한다.

1. **무슨 일이 생겼는가?** — 가격·포지션·funding·liq 변화
2. **누가 어느 방향인가?** — tracked Top whale/Smart Money의 표본과 방향
3. **사용자가 무엇을 확인해야 하는가?** — Long/Short/Wait 또는 위험 축소 행동
4. **얼마나 최신이고 믿을 수 있는가?** — as-of, stale, coverage, source

AI 문장 자체를 핵심 가치로 판매하지 않는다. 공개 런칭의 핵심 약속은 **상위 고래 포지션 + 최근 흐름 + 시장 상태 + 청산 위험을 검증 가능한 근거와 함께 빠르게 전달하는 것**이다.

### 출시 방식

1. 5~20명 private Closed Beta
2. watchlist·가입 동선·운영 지표를 갖춘 invite-only 공개
3. 30일 안정성 확인 후 공개 가입 확대

대규모 홍보와 Paper Portfolio 성과 홍보는 오류율, 비용, Shadow 표본과 컴플라이언스 검토가 안정된 후 진행한다.

### Phase 3 종료 기준

- 30일간 치명적 장애 없이 운영된다.
- 주요 의존성 장애에 대한 fallback 또는 사용자 안내가 있다.
- 백업/복구와 rollback을 실제로 재검증했다.
- 보안 점검과 기본 부하 테스트를 통과했다.
- 사용자 문의 및 장애 처리 SLA를 지킬 수 있다.

---

## 출시하지 않는 기능

다음 항목은 현재 공개 런칭의 선행 조건으로 보지 않는다.

- 전체 네트워크의 모든 지갑을 대상으로 하는 완전한 스캐너
- 30일 이상 장기 청산 heatmap
- 다년간 backtest warehouse
- Binance식 자유 대화형 AI 채팅
- 고급 주문/stop radar
- 개인화된 portfolio coach
- 실제 주문 실행 또는 지갑 서명 권한 요청

이 기능들은 현재 제품 목표와 운영 리스크를 고려해 공개 런칭 이후 별도 판단한다.

읽기 전용 Hyperliquid 주소 연결과 포지션 기반 알림은 실제 주문 기능과 분리한다. 초기 공개 런칭의 필수 조건은 아니지만, watchlist 다음의 최우선 개인화 후보로 둔다.

## 실행 우선순위

제품 개선 릴리스는 **v0.7**로 관리한다. [v0.7 세부 실행 백로그](V0.7_PRODUCT_PLAN_2026-11-14.md)는
세션 브리프·고래 변동 알림·시그널 성적표의 구현 순서와 수용 기준을 정의한다.
기능 구현 완료가 아래 운영 게이트나 공개 출시 승인을 대신하지 않는다.

### L0 — Closed Beta를 열기 전에

1. 인증/초대 접근과 `POST /api/v2/pipeline/run` 보호
2. 전 화면 freshness/degraded 상태와 tracked-sample 설명
3. Telegram 가입 링크·deep link·발송 성공/실패 기록
4. PostgreSQL migration, 백업/복구, rollback 검증
5. collector/Telegram 장애 알림과 운영 runbook

### L1 — Invite-only 공개 전에

1. 관심 코인 watchlist와 알림 on/off
2. provenance 상세: 사용 지갑, rank, delta, market confirmation
3. 이용약관·개인정보·투자 비조언·데이터 한계 고지
4. API rate limit, abuse 방지, 기본 부하 테스트
5. Paper Portfolio Shadow 기준 충족 또는 공개 화면 비활성화 유지

### L2 — 공개 가입 확대 전에

1. 30일 안정 운영과 오류·비용 상한 확인
2. 알림 결과의 15분·1시간 사후 측정
3. 읽기 전용 지갑 연결과 포지션 연계 알림의 우선순위 재평가
4. 사용자 피드백과 이탈 원인을 근거로 유료 기능 범위 결정

## 의사결정 기준

기능이 backlog에 `[x]`로 표시되어 있어도 다음 질문에 `아니오`라면 출시 완료로 보지 않는다.

1. 사용자가 결과의 기준 시각과 출처를 이해할 수 있는가?
2. 데이터 수집 또는 외부 API가 실패해도 오해를 만들지 않는가?
3. 운영자가 장애를 감지하고 복구할 수 있는가?
4. 잘못된 알림과 보안 사고를 막을 수 있는가?
5. 현재 사용자 수보다 커져도 비용과 성능을 통제할 수 있는가?

## 2주 실행 관리 — 2026-11-06 ~ 2026-11-19 (KST)

추가 요구·설계 결정·검증 결과·잔여 작업은 이 절에서 관리한다. 기능 목록은
PRODUCT_BACKLOG.md를 유지하되 출시 작업을 두 문서에 중복 기록하지 않는다.
목표는 Closed Beta 진입 기준 검증이다. 일정 도래만으로 공개를 승인하지 않는다.
Paper Portfolio의 30일·100개 완료 거래 조건은 이 2주 일정으로 단축하지 않는다.

- [x] S1 설계 검토: 청산 원천의 범위·제약 및 판단 시점 provenance 계약 확정 (11/06).
- [x] S1 코드 구현·격리 검증 (11/08): 청산 표본 collector와 상태 API, legacy audit 도구,
  판단 근거 저장·조회·화면 및 회귀 테스트.
- [ ] S1 운영 원천 검증: 관측 지갑·구독 예산 확정, 실제 원천 샘플 대조, 운영 DB 복사본 audit.
  실제 수집 활성화는 아래 수용 기준 통과 후.
- [ ] S2 운영 DB (11/10~11/12): migration, 격리 환경 백업/복원·rollback 실증.
  2026-11-13: [격리 PostgreSQL CI](https://github.com/dasvayda/HyperPulse/actions/runs/43385879372)에서
  초기화·기존 컬럼 보강·반복 적용·백업 복원 통과. 버전 마이그레이션과 운영 데이터 복구·롤백은 잔여.
- [ ] S3 접근·장애 대응 (11/13~11/15): 초대 접근, HTTPS/secret 설정,
  collector·Telegram 장애 알림. 실제 운영 도메인·채널은 소유자 설정을 확인한다.
  Vercel Preview와 상시 실행 API 연결, 단일 worker·무Redis 운영 검증을 포함한다.
  2026-11-13: 무Redis·초대 코드와 [Vercel 연결 체크리스트](./DEPLOYMENT_RUNBOOK.md#vercel-handoff-checklist-before-importing) 준비.
  계정 연결과 실제 Preview/HTTPS 검증은 잔여.
- [ ] S4 Beta 검증 (11/16~11/19): 모바일 포함 핵심 화면 E2E,
  의존성 장애 훈련, CI 결과 확인, 초대·문의 동선과 출시 게이트 재판정.
- [ ] S5 장기 관찰: 검증된 입력과 전략 버전 확정 후 Shadow 재개 여부 판단.
  2주 내 미충족 시 성과 공개를 보류하고 나머지 Beta 준비와 독립 관리한다.

### S1 — 설계 당시 확인한 상태 (구현 전)

- `collectors/liquidations.py`는 live 청산 수집을 unavailable로 처리하고
  메모리 이벤트를 비운다. 기존 DB 원장은 보존한다.
- `services/paper_portfolio.py`는 collector 오류 시 평가를 건너뛰지만,
  위험 계산 자체는 `LiquidationRow`를 출처 필터 없이 합산한다.
  collector 상태만 정상화하면 legacy 오분류가 재사용될 수 있어 재개 전에 차단해야 한다.
- `services/market_brief.py`는 입력을 집계한 짧은 hash와 근거 종류를 저장하고
  `MarketBriefRow(id=latest)`를 덮어쓴다. 이 정보만으로 과거 판단의 지갑·rank를
  재현할 수 없다. 기존 hash를 새로운 immutable evidence ID로 간주하지 않는다.
- 이번 검토는 코드와 공식 문서 기준이다. 운영 DB audit, 실제 WebSocket payload
  확보, 공급자 연결 및 배포 상태 검증은 아직 수행하지 않았다.

### S1 — 청산 원천 결정과 수용 계약

공식 명세 확인 (2026-11-06): [WebSocket subscriptions](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/websocket/subscriptions),
[rate limits](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/rate-limits-and-user-limits).
`trades`에는 청산 판별 필드가 없고, 사용자 `WsFill`에는 선택적 `liquidation`
정보가 있다. 사용자 구독은 IP당 고유 주소 10개 한도이므로 전체 tracked 표본을
커버한다고 가정할 수 없다. 이하 저장·검증 정책은 HyperPulse의 설계 결정이다.

1. Beta의 첫 수집 후보는 고정 명단 최대 10개 주소의 `userFills` WebSocket이다.
   같은 IP의 다른 사용자 구독을 포함해 예산을 계산하고 명단·적용 기간을 보존한다.
   tracked 전체 REST fills 순회는 도입하지 않는다. 실제 payload 검증 전에는 비활성이다.
2. 공식 청산 marker와 청산당한 계정의 연결을 확인한 fill만 승인한다.
   `liquidatedUser`가 없거나 상대방 체결인지 확정할 수 없으면 격리한다.
   `startPosition`과 체결 방향으로 청산된 long/short를 검증하며 단순 매수/매도와
   혼동하지 않는다. 자산·시각·가격·수량·hash·tid·method와 원본을 함께 저장한다.
   계정 단위 `userEvents.liquidation`만으로 코인별 금액을 만들어내지 않는다.
3. 이벤트 ID는 network/asset/time/tid/청산당한 주소를 포함한다.
   재연결 snapshot·중복·양측 수신에도 청산당한 계정의 이벤트를 한 번만 합산한다.
   체결금액은 fill price × size이며 `markPx`와 별도 보존한다.
4. 별도 verified 원장과 coverage 구간을 둔다. source, schema version,
   received_at, event_at, roster, last message/heartbeat, gap을 기록한다.
   마지막 청산 발생 시각만으로 연결의 건강 상태를 판단하지 않는다.
   재연결 snapshot은 누락 없는 복구를 보장하지 않으므로 미복구 gap은 유지한다.
5. 집계에는 `scope=watched_wallets`, 명단 수, 관측 시작/종료, gap 여부,
   `ok/partial/unavailable`을 제공한다. 관측이 온전한 기간의 이벤트 없음만 0이다.
   그 외에는 null/unavailable로 API·UI·Brief 입력에 전달한다.
   표본 합계를 전체 시장 청산이나 기존 시장 위험 임계값의 대체 입력으로 쓰지 않는다.
6. 기존 `LiquidationRow`는 검증 불가 legacy로 취급한다. 읽기 전용 audit로
   기간별 건수·금액·원본 식별자·검증 가능 여부를 산출하고 신규 verified 원장과
   격리한다. 원본이 없으면 재검증 불가로 기록하며 임의 승격·삭제하지 않는다.
7. Paper `top5_whale_trend_v1`은 계속 중지한다. 표본 feed 도입만으로
   collector를 정상 처리해 평가를 재개하지 않는다. 기존 위험 규칙에 맞는 coverage를
   확보하거나 표본 전용 전략을 새 버전·hash로 정의하고 별도 관찰을 시작해야 한다.
   공급자/노드의 광범위 feed는 커버리지·비용·복구 가능성을 확인한 후 별도 도입 판단한다.

### Paper Portfolio v2 — 2026-11-25 구현

시그널을 따르는 가상 자산 Forward Test는 시장 전체 청산 feed를 필요로 하지 않는다.
`top5_whale_trend_v1` 원장과 설정은 그대로 두고 `top5_whale_trend_v2`를 별도 시작한다.
이 절의 v2 규칙이 앞의 v1 평가중지 결정을 대체하며 v1 성과를 이어 붙이지 않는다.

로컬 검증: backend 263 passed / 1 skipped, frontend 19 passed 및 production build 통과.
외부 funding 호출은 테스트 대역으로 검증했으며 Railway 실데이터 동작은 아직 미관찰이다.

- 신호: UTC 일별 Top 5 Smart Money 명단, 포지션 방향, 최근 1h Top 5 flow와
  1h/4h 가격 추세를 사용한다. 15m Pulse나 모든 BUY 카드의 체결 모사가 아니다.
  flow가 부족하면 기존 규칙에 따라 포지션+추세로 판단하며 없는 flow를 0으로 꾸미지 않는다.
- 매시간 새 판단 1개 묶음을 기록하고, 연속 두 시간의 확인 후 목표 비중을 정한다.
  Wait가 연속 확인되면 포지션을 정리한다. 확인 전에는 기존 비중을 유지한다.
  명단·입력 포지션·시장 snapshot ID/시각·flow·규칙 hash·판단을 저장한다.
- 같은 시각의 가격으로 체결하지 않는다. 각 자산의 **신호 이후 첫 관측 mark**가
  10분 안에 모두 확보되면 가상 주문을 실행하고, 매수/매도 방향의 slippage와 수수료를 적용한다.
  주문이 만료되면 과거 신호를 새로 만들거나 현재 가격으로 소급 체결하지 않는다.
  여러 자산의 관측 시각은 다를 수 있으며 원장에 각 snapshot과 묶음 실행 시각을 남긴다.
- BTC/ETH/SOL의 공개 `fundingHistory`를 최대 분당 자산별 1회 조회한다.
  실제 시간별 funding rate를 별도 보존하고 보유 방향·수량·해당 시각 직전 mark로
  가상 비용을 정산한다. mark는 최대 10분 이내 관측값이므로 실제 거래소 계정의
  funding 체결액과 같다고 보장하지 않으며 UI에 추정 비용으로 설명한다.
  [공식 funding history 명세](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/info-endpoint/perpetuals).
- 시장·고래 collector의 완전성과 10분 이내 최신성, 5개 ranked wallet,
  BTC/ETH/SOL의 현재·1h·4h 전 가격 이력을 검사한다. 청산 collector 상태는 gate가 아니다.
  funding이나 정산용 mark가 누락되면 거래/비용 변경을 rollback하고 대기 이유를 표시한다.
  장애 시간의 가격을 복원할 수 없으면 운영자가 원본 archive로 재검증하기 전까지 보류한다.
- 주문·체결·시간별 funding 원장은 DB에 남고 재실행 시 중복 정산하지 않는다.
  SQLite 쓰기 transaction / PostgreSQL 전략 row lock으로 동시 실행을 직렬화한다.
  추가 테이블은 기존 `init_db()`의 additive 생성으로 도입하며 정식 migration은 별도 과제다.
- `PAPER_PORTFOLIO_ENABLED=true`가 기본값이다. 배포 후 collector가 실행되고
  이력이 충분하면 내부 Shadow를 자동 시작하며 `false`로 비활성화할 수 있다.
  화면은 PAUSED/대기 사유, COLLECTING SAMPLE, PAPER RUNNING과 pending 주문 수를 구분한다.
  기존 30일·720개 hourly bucket·100개 완전 종료·audit 기준은 **공개 검증 기준**이며
  가상 매매 시작을 막는 조건이 아니다. 수익성 보장 기준도 아니다.

- [x] 후속 가격 체결, 주문 만료, 과거 신호 불변, 수수료·slippage,
  롱/숏 funding 방향·중복 방지·v1 보존 및 데이터 누락 보류 회귀 테스트.
- [ ] Railway 배포 후 새 v2 원장 생성·첫 판단·후속 가격 체결·funding 정산 관찰.
- [ ] PostgreSQL 환경의 동시 실행·backup/restore 및 장기 Shadow 회계 audit.

### S1 — provenance 저장·조회 계약

1. 판단 생성 시 하나의 immutable evidence envelope를 저장한다. schema/engine
   version, UTC 생성 시각, source별 as-of·상태·scope, canonical JSON의 SHA-256
   전체 digest를 기록한다. hash는 동일 입력 확인용이며 원천 진실성을 보증하지 않는다.
2. 판단에 사용한 지갑 주소, 당시 size rank와 Smart Money rank/score를 구분해
   저장하고 선정 규칙·분모·포지션 side/size·표본 coverage를 동결한다.
   flow는 이전/현재 값과 두 시각을 보존하고 snapshot delta인지 검증 fill인지 명시한다.
   시장 확인에는 mark/funding/추세 입력값과 시각, 청산 coverage 상태를 포함한다.
3. Brief·rule insight·alert는 해당 evidence ID를 참조한다. 입력을 복사한 뒤
   같은 복사본으로 계산하고, evidence와 판단을 함께 commit한다.
   저장 실패 시 근거 없는 신규 판단을 발행하지 않고 이전 결과를 stale로 제공한다.
   LLM/template 여부와 규칙 버전을 보존하고 비밀키·인증 header는 저장하지 않는다.
4. 향후 `GET /api/v2/evidence/{id}`는 저장본만 반환한다. 조회 시 최신 rank로
   다시 계산하지 않는다. 없는 과거 근거는 unavailable로 응답한다.
   초대 접근 정책을 적용하고 판단에 참조되는 evidence는 보관 DB로 이동해도 조회한다.
5. Insights/Alerts에 근거 펼침 영역을 제공한다. 기준 시각·추적 표본·지갑/rank·
   position delta·시장 확인·출처와 실패 상태를 표시하고 트레이더 링크를 연결한다.
   최근 값과 판단 당시 값을 섞지 않는다. 과거 `latest` 레코드는 소급 복원하지 않는다.

### S1 — 구현 검증과 운영 활성화 기준

- [x] 공식 형식 fixture로 일반 체결 제외, 부분 청산·backstop의 방향과 금액,
  상대방·불명확한 체결·잘못된 숫자의 격리를 검증했다.
- [ ] 운영 활성화 전 관측 지갑의 실제 원천 샘플과 대조한다.
- [ ] snapshot 재수신, 중복, 순서 역전, 연결 단절, 명단 변경, 재시작에서
  중복 합산과 gap 숨김이 없고 null과 0이 API부터 UI·Brief까지 구분된다.
- [ ] 운영 DB 복사본의 읽기 전용 audit를 검토하고 legacy 원장이 새 집계와
  Paper 위험 계산에 재유입되지 않는 회귀 테스트를 통과한다.
- [ ] 판단 후 rank/포지션을 바꿔도 evidence 조회가 동일하며 저장 실패·미존재·
  재시작·보관 이동 시 동작을 검증한다. 화면에서 판단 당시 근거를 확인한다.
- [x] 지갑 표본 feed와 별도로 live Paper 평가를 중지하도록 강제했다.
  source coverage와 전략 호환성이 검증되어야 재개할 수 있다.

2026-11-08 검증: backend 207 passed / 1 skipped (opt-in 외부 테스트), frontend 7 passed,
별도 production build 통과. 로컬 SQLite에 `audit_legacy_liquidations.py`를 읽기 전용으로
실행했다. 19,446건(거래 hash 있음 13,761건)에 대해 원천 청산 marker와 계정 귀속을
증명할 자료가 없어 기존 원장 그대로 보존했다. 운영 DB와 실제 WS payload는 아직 미검증이다.

- `VERIFIED_LIQUIDATIONS_ENABLED` 기본값은 `false`다. 활성화 전 고정 명단과
  `LIQUIDATION_OTHER_WS_USERS`를 확인한다. `/api/v2/liquidations/verified`와
  Liquidation Radar에 지갑 표본을 별도로 표시하며 시장 청산·Paper 입력에는 연결하지 않는다.
- Brief·Insights 카드·Telegram 이력은 저장된 근거 ID를 참조한다. 이전 관측 시각을
  저장하지 않은 과거 delta와 과거 신호의 근거는 소급 생성하지 않는다.
- 운영 근거 API는 `EVIDENCE_ACCESS_TOKEN` 미설정 시 접근을 차단한다. 웹 조회에는
  비Beta 경로는 `evidence_access` 쿠키를 사용한다. Beta에서는 초대 로그인을 다시 검증한 뒤
  웹 서버가 별도 evidence 토큰을 전달한다. 실제 Preview에서 양쪽 접근을 확인한다.

## 상용화 수익모델 검토안 — 2026-11-06

소유자가 제공한 수익모델 검토 내용을 아래에 관리한다. 가격·기능·결제 수단은
검증할 가설이며 출시 확약이나 구현 완료를 뜻하지 않는다. 외부 서비스 지원 범위,
수수료 및 referral 조건은 이번 문서 반영에서 확인하지 않았으며 도입 시 재검증한다.
기존 출시 게이트와 S1~S4를 우선하고, Beta 피드백으로 유료화 범위를 확정한다.

### 구독 티어와 가격 가설

- **Free — 무료 / 커뮤니티:** 공용 Telegram 채널에서 5~10분 지연 시그널과
  단순 funding 알림을 제공한다. 인지도 확보와 Pro 전환 유입 경로로 사용한다.
  지연을 적용할 경우 원래 판단 시각과 발송 시각을 함께 표시한다.
- **Pro — 월 $29~$49:** 실시간 웹 대시보드, 개인 Telegram/Discord 봇 알림,
  OI 급변 감지, 고래 지갑 대규모 포지션 변동 추적을 제공하는 주력 구독 후보다.
  개인 트레이더의 지불 의사와 유지율을 확인한다.
- **VIP / Whale — 월 $99~$199:** API, 초고속 초단타 시그널, webhook을 통한
  사용자 봇 연결, 전용 private alpha 채널을 전문가·봇 운영자 대상 후보로 검토한다.
  실제 제공 지연과 전달 안정성을 측정한 후 서비스 수준을 정한다.

현재는 단일 Telegram 채널이며 개인 구독·Discord·과금 권한·webhook이 구현되어
있지 않다. `실시간`, `지연 없음`, `초고속`은 원천 수집 주기와 종단 간 지연을
측정하기 전 보장 문구로 사용하지 않는다. VIP의 자동화 연결은 시그널 전달 범위로
검토하며 서비스가 주문 실행이나 지갑 서명 권한을 갖는 기능은 별도 판단한다.

### Telegram 가입과 유료 전환

**첫 출시 동선.** X(트위터) 프로필과 고정 게시물은 HyperPulse의 `/alerts`로
연결한다. 이 페이지에서 무료 범위·발송 빈도를 보여주고, 무료 공개 Telegram
채널로 이동할 수 있게 한다. 캠페인에는 유입 태그를 붙인다. 무료 공개 채널은
계정 생성 없이 가입할 수 있게 하고, 웹 근거 링크는 해당 콘텐츠의 접근 정책을
따른다. 가입 버튼 클릭과 실제 가입은 별도로 집계하며, 확인할 수 없는 가입은
클릭에서 추정하지 않는다. 운영용 비공개 초대 주소는 X나 공개 페이지에 올리지 않는다.

- [ ] **무료 운영.** X → `/alerts` → 무료 채널까지 모바일에서 검증한다. 무료
  채널에는 세션 요약과 공개로 정한 알림을 보낸다. 유료 출시 이후에도 무료
  구독은 유지하며, 관심 사용자는 웹에서 명시적으로 업그레이드를 신청한다.
- [ ] **유료화 기반.** HyperPulse 계정과 봇이 확인한 Telegram의 숫자 사용자 ID를
  만료되는 일회용 연결 코드로 묶는다. 텔레그램 사용자명, X 유입, 가입 버튼 클릭
  여부는 접근 승인 근거로 사용하지 않는다. 서버는 Free/Pro 권한, 적용 기간,
  부여 근거와 변경 이력을 관리한다. 결제를 열기 전 운영자 승인으로 테스트
  권한을 부여하고 회수해 본다. 계정 연결 해제와 재연결 시 기존 접근도 점검한다.
- [ ] **Pro 채널.** 별도 비공개 채널을 사용한다. 봇이 발급한 짧은 만료의 가입
  요청 링크를 제공하며, 요청을 받은 시점에 연결된 Telegram ID와 활성 Pro
  권한을 확인해 승인한다. 초대 링크가 전달되거나 만료된 경우, 연결되지 않은
  계정의 요청 및 중복 요청을 테스트한다. 유료 알림이 연결되는 웹 상세에도
  같은 권한 검사를 적용한다.
- [ ] **과금 개방 전.** 결제사 확인 이벤트로 권한을 갱신하고, 중복·순서 역전
  이벤트를 재처리해도 권한이 일관되게 유지되도록 한다. 기간 종료·취소·환불의
  적용 시점을 정하고, 권한 만료 시 웹 접근과 비공개 채널 멤버십을 회수한다.
  이미 가입한 회원은 초대 링크를 폐기한 것만으로 탈퇴 처리되지 않으므로 별도
  멤버십 제거와 재가입 검증이 필요하다. 무료 채널 멤버십은 영향을 받지 않는다.

결제 수단은 웹 구독과 Telegram 채널 권한을 함께 관리할 수 있는지 기준으로
결정한다. Telegram Stars의 채널 구독 링크는 Telegram 전용 유료 상품의
후보다. 웹 Pro까지 포함한다면 두 시스템의 권한과 만료 상태를 대조할 수
있는지 먼저 검증한다. 결제사·가격·유료화 시점은 이 단계에서 확정하지 않는다.
[Telegram 가입 요청 승인](https://core.telegram.org/bots/api#approvechatjoinrequest) ·
[멤버십 제거](https://core.telegram.org/bots/api#banchatmember) ·
[Stars 구독 링크](https://core.telegram.org/bots/api#createchatsubscriptioninvitelink)

### 크립토 결제와 권한 관리

- **검토 제안:** Arbitrum 또는 Hyperliquid L1 기반 USDC 정기 결제를 우선 후보로
  두고, 카드 결제(Stripe 등)와 글로벌 가입 편의·수수료·운영 부담을 비교한다.
- 온체인 입금 확인과 자동 정기 청구는 다른 기능이다. 선택한 네트워크·USDC 자산·
  결제 방식에서 자동 갱신이 가능한지 확인하고, 선불 기간 연장 방식도 비교한다.
- 결제 확인 후 Guild.xyz 또는 Collab.Land 등으로 Discord role이나 private
  Telegram 접근 권한을 자동 부여하는 방안을 검토한다. 해당 네트워크·채널 지원,
  결제 이벤트 연동과 만료 시 회수 가능 여부를 먼저 확인한다.
- 결제 원장과 구독 권한을 연결하고, 중복 입금 처리·확정 대기·갱신·만료·취소·
  환불·권한 회수 및 장애 후 재처리를 정의한 뒤 유료 가입을 연다.
  카드 차단이나 결제 비용이 없다고 가정하지 않고 실제 조건으로 비교한다.

### Referral 추가 수익

검토 원안은 가입·온보딩에서 운영자의 Hyperliquid referral 링크를 필수 경유하도록
유도하고, 거래 수수료 기반 보상을 구독 외 수익으로 확보하는 것이다.
필수 경유 여부는 아직 미결정이며 기존 계정 사용자 처리와 전환 이탈을 함께 평가한다.
적용 전 공식 referral 자격·연결 가능 시점·보상 기준·지급 조건을 확인하고,
운영자가 보상을 받는다는 사실을 사용자에게 표시한다. Referral 보상을 maker/taker
리베이트와 동일한 제도로 단정하거나 지속 수익으로 확정해 매출을 추정하지 않는다.

### 초기 마케팅과 체험

- **Proof of Performance:** 초기 1~2개월의 시그널 적중률, 수익률 검증 결과,
  고래 포지션 추적 사례를 X와 크립토 커뮤니티에 공개하는 방안을 검토한다.
  신호별 사전 고정 평가 기간(15분/1시간 등), 전체 표본·실패·누락·비용과
  전략 버전을 함께 기록한다. Backtest와 forward/paper 결과를 구분한다.
- Paper 성과 홍보는 기존 30일·100개 완료 거래 및 audit·공개 검토 게이트를 따른다.
  평가 중지 기간을 정상 관찰 기간으로 포함하거나 좋은 사례만으로 적중률을 만들지 않는다.
- **Free Trial:** Pro 7일 무료 체험을 후보로 두고 시작·종료·체험 후 권한·
  유료 전환 동의·중복 체험 처리 기준을 정한다. 자동 유료 전환 여부는 미결정이다.

### 상용화 후속 체크리스트

- [ ] M1 Beta 인터뷰·사용 지표로 티어별 지불 의사와 핵심 유료 가치를 검증한다.
- [ ] M2 [무료 가입과 유료 전환](#telegram-가입과-유료-전환)의 수용 기준을 검증한다.
  개인 알림·Discord는 운영 부담과 실제 전송 지연을 검증한 후 제공 범위를 정한다.
- [ ] M3 네트워크·결제 자산·결제 업체·갱신 방식과 권한 관리 연동을 선정한다.
- [ ] M4 과금/권한 상태 전이 및 환불·취소·만료·장애 복구를 검증한다.
- [ ] M5 Referral 공식 조건과 선택/필수 경유 정책·보상 고지를 확정한다.
- [ ] M6 성과 공개 지표·전체 이력·마케팅 문구와 7일 체험 정책을 확정한다.
- [ ] M7 API/webhook 수요, 전달 안정성, 사용량 제한과 티어별 원가를 검토해
  최종 가격을 결정한다. 구독 매출과 referral 매출은 구분해 추적한다.
