# v0.0.1 Acceptance test plan
Run only on dedicated test hosts with synthetic data or consented camera video. Never expose LOCAL_DEV via Serve. Preserve production volumes and keys; never use down -v on an operational stack.
| ID | Procedure | Pass evidence |
|---|---|---|
| AT-001 | Fresh clone dev, copy .env, configure local synthetic flags, Compose config --quiet/up --build --wait | containers healthy and UI accessible |
| AT-002 | Linux rootful V4L2 mapping via compose.camera.yaml; Windows native DirectShow separately | selected camera identity and actual picture |
| AT-003 | Synthetic and physical source; play/stop | decoded frames, no false ready |
| AT-004 | Remote approved Windows/Android on different network; local dev disabled; Serve HTTPS | successful TLS and playback |
| AT-005 | Unapproved Tailnet identity, forged identity header, direct LAN access | denied; no video; no exposed internal ports |
| AT-006 | Register two cameras; switch/stop repeatedly | previous player and capture/session resources handled as designed |
| AT-007 | Unplug/replug test camera; inspect diagnostics | correct failure and bounded recovery, no false healthy |
| AT-008 | Restart backend and stack | playback recoverable; correct session termination |
| AT-009 | Register camera, create/close session, down/up without -v | same camera and session records |
| AT-010 | Android lock/unlock and background/foreground | truthful playback state; recovery or clear error |
| AT-011 | Temporarily disconnect test client, reconnect; direct vs DERP separately | documented recovery and measured time |
| AT-012 | Isolated REQUIRED with generated CDN credential; enroll, approve, authenticate, play, revoke | valid encrypted manifest/init/segment/decoded playback; replay/plaintext denied |
| AT-013 | 1h, 8h, 24h continuous playback; reauthenticate on documented expiry | resource trends, interruptions, errors and recovery recorded; no unexplained leak/crash |
| AT-014 | Backup test DB consistently while stopped; restore into isolated test volume; keys separate | data restored; no secrets in ordinary backup |
| AT-015 | Inspect published ports, listening addresses, Tailnet grants and Serve/Funnel status | only intended loopback gateway; no Funnel or public forwarding |
For every run record commit SHA, OS/device/browser/Docker versions, camera, config profile (redacted), timestamps, expected/actual, logs sanitized, pass/fail/not-run. Do not log tokens, keys, full config, or private identities. Use tests/integration/smoke.py and crypto_smoke.py only against isolated synthetic environment.

## 안정화 작업과 인수 기준

기존 작업 번호는 유지한다. 시험 결과는 [시험 기록](TEST-REPORT.md), 잔여 위험은 [위협 모델](THREAT-MODEL.md)에서 확인한다.

| 작업 | 우선순위 | 작업 및 인수 기준 | 현 상태 |
|---|---|---|---|
| RINGO-001 | P0 | 503 원인 확인, HTTP/Chromium 암호화 HLS 통합 및 OFF 회귀 | 8f0056a 합성 CI 통과, 실기기 대기 |
| RINGO-002 | P2 | 한/영 설치 명령 및 호환성 정합 | 문서 경로 수정, 실제 신규 설치 미검증 |
| RINGO-003 | P0/P2 | 위협 모델, 키/Nonce/재전송/폐기, fail-closed | 기존 보안 시험 유지, 독립 심사 및 키 회전/순방향 비밀성 후속 |
| RINGO-004 | P0 | 물리 카메라/PC/Android, 복구, 1/8/24h 연속 시험 | 시험 계획 작성, 실측 대기 |
| RINGO-005 | P1 | HLS/LL-HLS/WebRTC/RTSP TCP·UDP 동등 조건 비교 | 방법 정의, 실험 구성 및 실측 대기 |
| RINGO-006 | P1 | HLS fMP4 OFF/REQUIRED 오버헤드 비교 | 방법 정의, 실측 대기 |
| RINGO-007 | P1 | 장애 분류 및 제한된 자동 복구 | 기존 장애 코드 활용, 실환경 장애 주입 대기 |
| RINGO-008 | P0 | Tailnet 접근/TLS/직접·DERP 및 헤더 위조 검증 | 시험 계획, Private CA 후속 |
| RINGO-009 | P1 | SRS-코드-시험 추적성 및 결과 기록 | 초기 매트릭스/문서 작성, 전체 검증 대기 |
| RINGO-010 | P0 | CI 통과, 인수 시험, 승인 후 main/tag | dev만 변경, 릴리스 보류 |

순서: 001 → 003/007 → 004/008 → 005/006 및 장시간 시험 → 009/010.
완료 기준: P0 인수, 모든 CI 통과, 실제 카메라/PC/Android, 접근 제한/HTTPS, 데이터 영속, 장애 복구, 성능 비교 근거, 설치 문서 검증 및 사용자 승인. 추가 암호화는 OFF 기본, 실험적 상태. 실제 검증 없이 완료 처리하지 않는다.
