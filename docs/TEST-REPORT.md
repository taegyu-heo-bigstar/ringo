# Ringo test report

## 0.0.3 품질 보완 · 설치 문서 및 Mermaid

[Windows 웹캠 안내](WINDOWS-WEBCAM.ko.md)의 인라인 Mermaid로 링크 검사가 실패하는 현상을 재현했다. 원문을 별도 소스로 옮기고 PNG 링크를 연결한 뒤 링크 검사와 14개 PNG 렌더링이 통과했다. Cloud Chromium에서 로컬 파일 탐색이 제한되어 렌더러의 정적 파일만 루프백 HTTP로 제공했다. 이번 커밋에는 Windows 웹캠 PNG만 추가했다. 한·영 설치 문서의 버전도 `VERSION`의 0.0.3에 맞췄다.

## 0.0.3 품질 보완 · 이력 조회 범위

이력 조회의 `offset`에 SQLite 정수 최댓값보다 큰 값을 전달하면 500을 반환하는 문제를 재현했다. [서버 회귀 시험](../apps/server/tests/test_backend.py) 10건과 실제 루프백 Uvicorn API에서 정상값 및 최댓값은 200, 음수 및 최댓값+1은 422를 확인했다.

## 0.0.3 품질 보완 · 공개 정적 파일 권한

`umask 077`에서 추출한 동일 코드의 빌드 결과로 HTML과 JS 파일이 0600임을 재현했다. 수정 후 같은 조건에서 공개 파일은 0644, 디렉터리는 0755였으며 Docker Nginx에서 첫 화면과 앱 모듈·HLS 라이브러리가 모두 200을 반환했다. [클라이언트 CI](../.github/workflows/client-ci.yml)에 제한된 권한의 입력 파일과 산출물 권한 확인을 추가했다. Node.js 6건과 Docker OFF 합성 영상 시험이 통과했다.

## 0.0.3 품질 보완 · 상위 HLS 전송 오류

합성 루프백 HTTP에서 선언 길이보다 짧거나 빈 본문이 200으로 전달되는 문제를 재현했다. 연결 중단 두 형태, 길이 불일치, 빈 본문은 수정 후 모두 503을 반환하고 정상 응답으로 복구한 뒤 재요청은 200을 반환했다. 정상 Content-Length·chunked·HEAD를 포함한 [회귀 7건](../apps/server/tests/test_hls_transport.py), 서버 전체 64건, Docker Nginx·MediaMTX를 거친 [OFF 합성 영상 시험](../tests/integration/smoke.py)이 통과했다. 서버 내부 재시도는 추가하지 않았다.

## 0.0.3 보안 강화 1.4

2026-12-26 16:34–16:44 UTC · 로컬 `dev` · 구현 `f2bed23156e2dbd66c799c0bcb866f85ec14f67b` · Debian 13 x86-64. 기준 `0bee03d`와 Library 백업의 SHA-256을 대조했다. 별도 임시 프로젝트, 합성 영상, 루프백만 사용했다. [1단계 실제 인수 체크리스트](SECURITY-STAGE-1-ACCEPTANCE.ko.md)에 필요한 장비, 명령과 판정 기준을 기록했다.

| 단계·작업 번호 | 커밋·환경·대상 | 기대 결과 | 실제 결과와 증적 링크 | 판정·잔여 위험 | 확인자·일자 |
|---|---|---|---|---|---|
| 1.4 · 앱 철회와 실패 복구 | `f2bed23` · SQLite, 실제 POSIX CLI | 대상 단말의 권한과 재생 세션만 철회. 부분 실패 대상 표시 | [권한표 시험](../apps/server/tests/test_device_access.py)에서 키 파일 권한 오류와 DB 경로 오류를 분리해 재현했다. CLI는 성공한 조치와 재시도할 저장소를 구분했다. 같은 ID로 재실행한 뒤 철회 이력이 일치했고 다른 단말은 유지됐다. 철회와 겹친 재생 시작 요청은 403이고 활성 행이 생성되지 않았다. | 통과 · 격리 장애 주입. Tailnet 회수는 별도 | Codex · 12-26 UTC |
| 1.4 · 권한표 | `f2bed23` · Nginx 1.26.3, 실제 MediaMTX·FFmpeg, Chromium 156.0.8078.159 | 관리 단말, 서로 다른 카메라의 시청 단말 2대, 미등록 요청의 권한 분리 | [철회 통합 시험](../tests/integration/revocation_smoke.py)에서 호스트 CLI로 승인했다. 각 시청 컨텍스트는 지정 카메라만 디코딩했다. 반대 카메라와 변경·중지·자격 발급 요청, 미등록 변경 요청을 거부했다. 카메라 설정과 자격 비교값, MediaMTX 송출 연결 ID와 FFmpeg 프로세스가 유지됐다. | 통과 · 합성 영상과 브라우저 컨텍스트 | Codex · 12-26 UTC |
| 1.4 · AT-012 일부 | `f2bed23` · 동시 Chromium 재생 | 철회한 단말의 다음 요청만 거부, 다른 단말은 재생 유지 | [철회 통합 시험](../tests/integration/revocation_smoke.py)에서 한 단말을 철회한 후 새 세그먼트·제어·재인증 요청은 403이었다. 기존 재생 행은 `DEVICE_REVOKED`로 종료됐다. 나머지 브라우저에서 CLI 완료 이후 시작한 새 세그먼트 요청의 200과 재생 시각 증가를 확인했다. 기존 버퍼는 판정에 사용하지 않았다. | 통과 · 격리 실시간 재생. 실제 단말과 Tailnet 인수 대기 | Codex · 12-26 UTC |
| 1.4 · 공통 회귀 | `f2bed23` · Python 3.12.16, Compose 5.8.1 | 준비·1.1~1.3의 로컬 시험 유지 | 서버 57건, 클라이언트 6건, Watari 2건 통과. 버전, 빌드, API 내보내기, 기본·호스트 Compose 및 [CI YAML과 셸 구문](../.github/workflows/integration-ci.yml) 확인. 실제 루프백에서 OFF·REQUIRED, 재시작, 관리자 복구, 송출 전용 자격과 브라우저 디코딩을 다시 검증했다. | 통과 · 기존 AnyIO 경고 1건. Docker CI 미실행 | Codex · 12-26 UTC |
| 1.1·1.4 · 실제 인수 | `f2bed23` · 지정 실행 환경 | 실제 Unix 소켓, Watari 브리지와 Tailnet 네 단말 확인 | 기본 AF_UNIX socket 생성은 EPERM이었다. Docker 엔진·API 소켓과 Tailscale 소켓이 없었다. AT-004·005·015와 AT-012 실기기 증적을 [체크리스트](SECURITY-STAGE-1-ACCEPTANCE.ko.md)에 미실시로 남겼다. | 미실시 · 1단계 인수 및 2단계 진입 대기 | Codex · 12-26 UTC |

## 0.0.3 보안 강화 1.3

2026-12-26 16:18–16:30 UTC · 로컬 `dev` · 구현 `46f893173f5c705e3b13a4b70cb5641663c82fb1` · Debian 13 x86-64. 기준 `7c5d5aa`의 깨끗한 작업 트리와 해당 Library 백업의 SHA-256을 대조했다. 임시 DB, 새 시험용 키, 루프백과 합성 영상만 사용했다.

| 단계·작업 번호 | 커밋·환경·대상 | 기대 결과 | 실제 결과와 증적 링크 | 판정·잔여 위험 | 확인자·일자 |
|---|---|---|---|---|---|
| 1.3 · 제어 인가 | `46f8931` · FastAPI, SQLite | 카메라·세션·이력·진단을 같은 권한으로 제한 | [권한 시험](../apps/server/tests/test_device_access.py)에서 관리자와 시청 단말 두 대의 범위를 각각 확인했다. 목록, 상세, 상태, 엔드포인트와 세션 요청에서 다른 카메라를 거부했다. 관리자 이력은 제한·페이지 처리 전에 필터링했고, 범위 밖 상세는 404였다. 진단의 복구 ID, 장애 내역, 활성 세션 수 및 장치 목록에서 다른 카메라를 제외했다. | 통과 · 합성 단말 | Codex · 12-26 UTC |
| 1.3 · 영상 응답 | `46f8931` · FastAPI | 재생목록·초기화 파일·세그먼트의 요청과 응답을 검사 | [응답 시험](../apps/server/tests/test_media_access.py)에서 보호 영상의 승인·미승인 경로, 로컬 HLS의 응답 전 비활성화, 보호 영상 조회 중 철회·권한 변경·비활성화를 확인했다. 암호화 직후 카메라를 꺼도 영상 바이트 대신 403을 반환했다. | 통과 · 조회 중 변경은 시험용 업스트림에서 재현 | Codex · 12-26 UTC |
| 1.3 · 호환성 및 기동 | `46f8931` · Nginx 1.26.3, MediaMTX 1.22.1, FFmpeg 7.1.6 | 원격 OFF 차단, 로컬 OFF와 송출 유지 | [기동 진입점](../deployment/docker/entrypoint.py)의 원격 OFF 실행 및 상태 검사는 모두 종료 코드 1이었다. [로컬 OFF](../tests/integration/smoke.py)에서 LL-HLS 수신·세션 종료·재시작 후 기존 데이터 보존 확인. Chromium에서 로컬 관리 버튼과 실제 LL-HLS 디코딩을 확인했다. [송출 시험](../tests/integration/host_camera_smoke.py)에서 지정 경로 송출, RTSP 읽기 차단, HLS 디코딩, 자격 교체·재연결·비활성화 확인. | 통과 · Linux 합성 소스 | Codex · 12-26 UTC |
| 1.3 · AT-012 일부 | `46f8931` · Chromium 156.0.8078.159 | 시청 화면에 승인 범위만 표시하고 보호 영상 재생 | [암호화 통합 시험](../tests/integration/crypto_smoke.py)에서 실제 Nginx를 통해 로컬 승인, 관리자 교체, 암호화 재생목록·초기화 파일·세그먼트, 평문·재전송 거부 및 Chromium 디코딩을 확인했다. 시청 단말에서 관리 버튼·이력·진단·Misa 탐색을 숨겼고, 세션을 닫으면 카메라 목록이 비워졌다. [API 계약](../contracts/api-routes.json)에 현재 역할을 조회하는 `GET /api/v1/access`를 추가했다. | 통과 · 루프백 REQUIRED. 실제 단말 인수 대기 | Codex · 12-26 UTC |
| 1.3 · 공통 | `46f8931` · Python 3.12.16, Node 24.24.0, Compose 5.8.1 | 빌드 및 기존 동작 유지 | 서버 57건, 클라이언트 6건, Watari 2건 통과. 버전 동기화, 클라이언트 빌드, OpenAPI 내보내기, Compose 설정 및 Git 공백 검사 통과. | 통과 · 기존 AnyIO 경고 1건. Docker 엔진과 통합 CI 미실행 | Codex · 12-26 UTC |

로컬 OFF의 HLS도 FastAPI가 리소스 단위로 읽고 상태를 확인하는 경로를 사용한다. 한 리소스는 최대 32 MiB로 제한한다. 원격 기동에는 REQUIRED가 필요하다. 1.1의 실제 Unix 소켓·Docker 브리지·Tailnet 검증과 1.4의 실기기 철회 인수는 대기 중이다.

## 0.0.3 보안 강화 1.2

2026-12-26 16:02–16:15 UTC · 로컬 `dev` · 구현 `72cc25b3dc2de015c7fcb8425d2131791ec77a00` · Debian 13 x86-64. 준비와 1.1 기록이 포함된 `afc2368`을 검증된 Library 증분 백업에서 복구했다. 임시 DB와 키 디렉터리, 합성 영상과 루프백만 사용했다.

| 단계·작업 번호 | 커밋·환경·대상 | 기대 결과 | 실제 결과와 증적 링크 | 판정·잔여 위험 | 확인자·일자 |
|---|---|---|---|---|---|
| 1.2 · SQLite 이전 | `72cc25b` · Python 3.12.16 | v2 보존, v3 원자적 이전, 실패 후 재시도 | [이전 시험](../apps/server/tests/test_access_migration.py)에서 기존 카메라·세션·송출 데이터와 외래 키 보존, 신규 권한 테이블 초기 상태 확인. 빈 DB와 v2 DB에서 마지막 DDL 실패를 주입해 버전과 기존 스키마가 유지되는지 확인했다. 원인을 제거한 뒤 이전과 재실행이 성공했고 상위 버전은 거부됐다. | 통과 · 격리된 DB | Codex · 12-26 UTC |
| 1.2 · 관리자 및 권한표 | `72cc25b` · POSIX TTY, FastAPI | 로컬 최초 지정·복구, 카메라별 접근, 민감 작업 추가 승인 | [권한표 시험](../apps/server/tests/test_device_access.py)에서 실제 로컬 CLI로 기기를 승인했다. 키만 승인한 기기와 비대화형 CLI를 거부하고, 관리자 한 대와 서로 다른 카메라를 가진 시청 단말 두 대를 확인했다. 다른 카메라 및 타인 세션 접근, 만료 승인, 잘못된 작업·카메라 승인, 승인 재사용을 거부했다. 동시 변경 요청 두 건 중 하나만 승인됐고, 복구 실패로 기존 관리자 권한이 바뀌지 않았다. | 통과 · 합성 단말, ASGI 소켓 주소 모의 | Codex · 12-26 UTC |
| 1.2 · AT-012 일부 | `72cc25b` · Nginx 1.26.3, MediaMTX 1.22.1, Chromium 156.0.8078.159 | 관리 복구와 승인 단말의 실제 재생 | [암호화 통합 시험](../tests/integration/crypto_smoke.py)을 실제 네이티브 Nginx와 백엔드 진입점에 연결했다. 로컬 CLI로 승인·일회 설정 변경·관리자 복구를 수행했다. 기존 관리자 세션과 재인증은 403, 새 관리자는 지정 카메라만 조회했다. Chromium에서 시청 기기를 등록하고 암호화 HLS를 디코딩했다. 재전송과 평문 경로는 거부됐다. | 통과 · 루프백 REQUIRED. Docker 통합 CI와 실제 단말 대기 | Codex · 12-26 UTC |
| 1.2 · 송출 및 호환성 | `72cc25b` · FFmpeg 7.1.6 | RTSP 자격은 지정 송출에만 사용하고 기존 로컬 재생 유지 | [호스트 송출 시험](../tests/integration/host_camera_smoke.py)에서 승인 경로 송출 및 HLS 디코딩, 동일 자격의 RTSP 읽기 거부, 잘못된 경로·자격 차단, 교체 후 재연결 및 비활성화를 확인했다. [OFF 시험](../tests/integration/smoke.py)에서 HLS 수신, 세션 종료와 재시작 후 데이터 보존을 확인했다. | 통과 · Linux 합성 소스. 실제 Windows와 USB 미실시 | Codex · 12-26 UTC |
| 1.2 · 공통 | `72cc25b` · Python·Node·Compose | 이전 시험과 빌드 유지 | 서버 46건, 클라이언트 6건, Watari 2건 통과. SQLite·키 분리 백업 복원, 버전 동기화, 클라이언트 빌드, OpenAPI 내보내기, 기본 Compose 설정 확인. 분석 계정의 허용 경로 재생은 기존 1.1 Misa 증적 참조. | 통과 · 기존 AnyIO 사용 중단 경고 1건 | Codex · 12-26 UTC |

1.2의 구현과 격리 검증을 마쳤다. 관리 승인 범위는 기기·동작·카메라 한 건이며 60초 후 만료된다. 키는 기존 별도 저장소에 남긴다. 1.3의 이력·진단과 영상 응답 검사 및 UI 권한 표시, 1.1의 실제 Unix 소켓·Docker 브리지·Tailnet 시험, 1.4의 실기기 철회는 아직 열려 있다. 로컬 개발 환경을 외부에 공개하지 않았다.

## 0.0.3 보안 강화 1.1

[순차 작업서](ringo-security-work-plan.ko.md#11-신원-전달-경로-제한--a1) · [인수 시험](TEST-PLAN.md) · 2026-12-26 UTC · Codex

**구현 및 격리 시험 완료, 원격 인수 대기**　기준 `0c441c8`의 준비 커밋 `fdf33fb`, `8050c94`에 1.1을 적용했다. 아래 결과는 로컬 `dev`의 `5ca26e5671d0ea3f78b95419c18efba12c83c1ff`에 해당한다. 준비 시험과 같은 Debian 13 x86-64 환경에서 임시 DB, 합성 영상, 시험 전용 자격과 루프백만 사용했다.

| 단계·작업 번호 | 커밋·환경·대상 | 기대 결과 | 실제 결과와 증적 링크 | 판정·잔여 위험 | 확인자·일자 |
|---|---|---|---|---|---|
| 1.1 · 공통 | `5ca26e5` · Python 3.12.16 | 자동 시험과 빌드 성공 | [서버](../apps/server/tests/) 41건, [클라이언트](../apps/client/tests/) 6건, [Watari](../tests/test_watari_config.py) 2건 통과. 버전 동기화, Python 컴파일, 클라이언트 빌드, JS 구문, OpenAPI 내보내기와 Compose 설정 검사 통과 | 통과 · 기존 AnyIO 사용 중단 경고 1건 | Codex · 12-26 |
| 1.1 · A1 · AT-005 일부 | `5ca26e5` · Nginx 1.26.3, Uvicorn 0.34.2 | TCP 신원 주장 무시, 직접 요청 거부 | [로컬 Nginx](../infrastructure/nginx/nginx.conf)를 거쳐 모의 수신기에서 루트·상태·암호화 미디어 요청을 관찰했다. 외부 신원 및 전달 IP 제거, URI 재생성, Origin과 필요한 기기 세션 전달 확인. 원격 모드 Uvicorn을 시험용 루프백 TCP로 띄워 올바른 소유자·Origin으로 상태, 카메라 목록, 내부 접근 검사, 암호화 정책을 직접 요청해 모두 403 확인 | 통과 · 원격 허용 경로는 아래에서 별도 판정 | Codex · 12-26 |
| 1.1 · A1 | `5ca26e5` · FastAPI, 기동 및 상태 검사 | 소유자·Origin·기기 검증 유지, 등록과 송출 예외 분리 | [미들웨어 시험](../apps/server/tests/test_security.py)에서 중복 헤더, 메서드·경로 변경, 잘못된 원점, 미등록 및 철회 단말 거부와 승인 세션 성공 확인. [진입점 시험](../apps/server/tests/test_entrypoint.py)에서 원격 상태 검사 실패 시 TCP 재시도 없음 확인 | 통과 · Unix 소켓의 ASGI 주소와 상태 검사 연결은 모의 환경 | Codex · 12-26 |
| 1.1 · AT-003·008·009·012 | `5ca26e5` · 네이티브, Chromium 156 | OFF 및 REQUIRED 재생 유지 | [OFF](../tests/integration/smoke.py)에서 Summon → Monitor → Play 640×360 디코딩과 재시작 후 카메라·종료 이력 확인. [REQUIRED](../tests/integration/crypto_smoke.py)에서 등록·승인·인증·암호화 재생, 재생목록·초기화 파일·세그먼트, 일반 경로·재전송·철회 후 접근 거부 확인 | 통과 · 로컬 개발 모드, 승인에 시험용 KeyStore 사용 | Codex · 12-26 |
| 1.1 · 송출 및 분석 | `5ca26e5` · MediaMTX 1.22.1, FFmpeg 7.1.6 | 송출 전용 인증과 읽기 경로 제한 | [호스트 시험](../tests/integration/host_camera_smoke.py)에서 루프백 8001의 POST 인증, 잘못된 자격·경로 거부, 디코딩, 교체·재연결·비활성화 확인. 별도 [관리형 구성](../scripts/make-watari-mediamtx-config.py)에서 두 경로 송출 중 [Misa](https://github.com/taegyu-heo-bigstar/misa/tree/5712fa3b5de5c20ce10323c6370bb9fbd3ac6978) 연결 검사로 잘못된 비밀번호와 2번 경로는 400, 1번은 200과 640×360 첫 프레임 확인 | 통과 · Linux 합성 송출과 별도 루프백 주소 사용 | Codex · 12-26 |
| 1.1 · A1 · AT-015 일부 | `5ca26e5` · Compose 5.8.1 | 게시 주소와 내부 리스너 분리 | [기본](../compose.yaml)·카메라·호스트·[Watari](../compose.watari.yaml)·Watari와 탐색·호스트와 Watari 조합 6종의 렌더링 결과 확인. 호스트에는 루프백만 매핑하고 MediaMTX에 소켓을 공유하지 않는다. [게이트웨이](../infrastructure/nginx/gateway.sh)가 Watari와 개발 모드 또는 호스트 송출의 병용을 거부했다 | 통과 · 설정과 시작 조건만 확인 | Codex · 12-26 |
| 1.1 · A1 · 원격 수신 | `5ca26e5` · Nginx 설정 시험 | 원격 Unix 소켓 생성과 상태 검사 성공 | 임시 경로에서 두 로컬 설정의 `nginx -t` 성공. 원격 [Docker](../infrastructure/nginx/nginx.docker.conf)·[네이티브](../infrastructure/nginx/nginx.serve.conf) 설정은 모두 구문 확인 뒤 Unix 소켓 생성 시 `Operation not permitted`로 종료 | 실패 · 현재 실행 환경에서 소켓을 열 수 없어 실제 연결 미검증 | Codex · 12-26 |
| 1.1 · AT-004·005·015 | `5ca26e5` · Linux Docker, Tailnet | 전용 소켓에서만 로그인 허용, 분석망의 관리 HTTP 차단, 승인 단말 HTTPS 재생 | Docker 데몬과 시험용 Tailnet 단말이 없어 [추가한 통합 시험](../tests/integration/identity_smoke.py) 및 실기기 인수 대기. 워크플로 YAML과 실행 스크립트 구문 확인 | 미실시 · CI 미실행, 실제 브리지·Serve·PC·모바일·Windows USB 미검증 | Codex · 12-26 |

### 1.1 재검증 기록

2026-12-26 10:17–10:20 UTC · `dev` `8c04f15` · 실행 코드 `5ca26e5` · Debian 13 x86-64. 격리된 임시 디렉터리와 루프백만 사용했다. 외부 연결, 배포, 원격 CI 실행은 하지 않았다.

| 단계·작업 번호 | 커밋·환경·대상 | 기대 결과 | 실제 결과와 증적 링크 | 판정·잔여 위험 | 확인자·일자 |
|---|---|---|---|---|---|
| 1.1 · 전용 소켓 | `8c04f15` · Nginx 1.26.3, Python 3.12.16 | 원격 소켓 생성 | 임시 상위 디렉터리의 권한을 0700으로 설정했다. Python의 `socket(AF_UNIX, SOCK_STREAM)` 호출이 bind 이전에 EPERM으로 실패했다. [원격 수신 설정](../infrastructure/nginx/serve.inc)을 포함하는 두 설정의 `nginx -t`도 구문 확인 뒤 socket()에서 같은 오류로 종료했다. 로컬 설정 2종은 종료 코드 0 | 실패 · 실행 환경의 소켓 생성 제한. 파일 권한이나 소켓 경로 변경으로 해결할 수 없음 | Codex · 12-26 |
| 1.1 · 상태 검사 | `8c04f15` · 네이티브 스택 | 정상 TCP 서버가 있어도 원격 검사 실패 시 우회하지 않음 | Nginx, FastAPI, MediaMTX를 가동하고 [실제 진입점](../deployment/docker/entrypoint.py) `python deployment/docker/entrypoint.py --health`를 로컬 → 원격 REQUIRED → 로컬 순으로 실행했다. 종료 코드는 0 → 1 → 0이었다. 원격 시험 설정은 유효했고 전용 연결에서 PermissionError 1을 확인했다 | 통과 · 연결 실패 시 거부 확인. 정상 소켓 경로는 미실시 | Codex · 12-26 |
| 1.1 · 신원 검사 | `8c04f15` · Uvicorn 0.34.2, FastAPI | 전달 주소와 헤더에 따라 요청 구분 | 메모리에서 소켓 주소 반환값을 모의하고 실제 Uvicorn h11 파서와 [인증 미들웨어](../apps/server/src/snr_server/api/security.py)에 HTTP 요청 12건을 전달했다. 소유자의 상태·정책은 200, 루트 접근 검사는 204였다. 누락·중복 신원, 잘못된 Origin, 원본 로그인 헤더, 세션 없는 카메라·보호 영상, 일반 HLS, TCP 직접 요청 2건은 모두 403이었다 | 통과 · 실제 소켓과 Serve는 제외 | Codex · 12-26 |
| 1.1 · 분석망 모의 | `8c04f15` · MediaMTX 1.22.1, 네이티브 개발 스택 | 별도 주소에서는 RTSP만 연결 | [관리형 구성](../scripts/make-watari-mediamtx-config.py)의 RTSP 수신을 127.0.0.2로 한정했다. 127.0.0.1에서 8080·8000·8001·8888·9997의 실제 연결을 먼저 확인했다. [분석망 시험](../tests/integration/identity_smoke.py)의 `test_analysis_peer`에서 이름 해석만 127.0.0.2로 지정했다. 실제 TCP 8554 연결은 성공했고 다섯 HTTP 포트는 모두 연결 거부였다 | 통과 · 두 루프백 주소의 수신 분리만 확인. 컨테이너 브리지 인수는 대기 | Codex · 12-26 |
| 1.1 · 회귀 | `8c04f15` · Compose 5.8.1 | 기존 검증 유지 | [신원](../apps/server/tests/test_security.py)·[진입점](../apps/server/tests/test_entrypoint.py) 15건 재통과, AnyIO 기존 경고 1건. 앞서 기록한 Compose 조합 6종, Watari의 병용 거부 2건과 통합 작업의 셸 구문 재확인 | 통과 · 이전 41건 중 15건을 재실행 | Codex · 12-26 |
| 1.1 · 실제 연결 | `8c04f15` · Docker CLI 29.9.3 | 실제 전용 경로와 공유 브리지 검증 | 지정된 실행 환경에 Docker API 소켓이 없고 로컬 엔진 연결도 거부됐다. 시험용 Tailscale 데몬과 승인·미승인 원격 단말은 연결되지 않았다 | 미실시 · 실제 Docker·Serve 및 단말 증적 없음 | Codex · 12-26 |

**판정 범위**　[원본 계획서 9–14행](https://github.com/taegyu-heo-bigstar/ringo/blob/0c441c862b073e923b872368bf7b0e9780d78048/docs/ringo-security-work-plan.ko.md#L9-L14)과 [공통 시험 178–185행](https://github.com/taegyu-heo-bigstar/ringo/blob/0c441c862b073e923b872368bf7b0e9780d78048/docs/ringo-security-work-plan.ko.md#L178-L185)은 단계와 작업 번호를 구분한다. 1.1과 1.2는 모두 1단계에 속한다. 원본에는 1.2의 격리 구현 전에 실기기 인수를 마쳐야 한다는 조건이 없다. 이전 기록에서 추가한 1.2 착수 보류 조건은 정정한다. 이번 작업은 1.1 검증에 한정했다.

**남은 검증 순서**

1. Unix 소켓을 지원하는 격리된 Linux Docker 호스트에서 [통합 CI](../.github/workflows/integration-ci.yml)의 전용 수신·Watari 시험을 실행한다. 실제 소켓 권한, 정상 상태, 소유자 허용, 위조 신원·다른 원점·미인증 기기 거부를 확인한다. 분석망 시험 컨테이너에서 RTSP 8554에 연결하고 8080·8000·8001·8888·9997 직접 연결이 모두 거부되는지 기록한다.
2. [네이티브 절차](guides/native.ko.md)에서도 원격 설정과 두 소켓을 검사한다. [운영 절차](guides/operation.ko.md)에 따라 시험용 Serve와 승인·미승인 단말, LAN에서 AT-004·005·015를 확인한다. 검증 실패 시 원격 경로를 닫아 두고 TCP로 대체하지 않는다.
3. [A1 검증 기준](ringo-security-review.ko.md#a1--p0--신원-정보를-전달하는-경로를-격리한다)에 따라 실제 전용 경로의 허용·거부와 브리지 차단 증적을 추가해 1.1을 판정한다. [1.4](ringo-security-work-plan.ko.md#14-분실-단말-철회와-단계-인수--a3)에서 AT-004·005·012·015와 실제 단말 철회, 권한표, 관리자 복구를 확인하고 필수 시험 통과와 실패 항목 재검증 전에는 2단계로 넘어가지 않는다. [3.5](ringo-security-work-plan.ko.md#35-원격-전환과-최종-인수)에서 실제 배포 조합과 독립 보안 검토를 다시 확인한다.

## 0.0.3 보안 강화 준비

[순차 작업서](ringo-security-work-plan.ko.md) · [인수 시험](TEST-PLAN.md) · 2026-12-26 05:40–05:50 UTC · Codex

**격리된 합성 기준선**　시작점은 [dev `0c441c8`](https://github.com/taegyu-heo-bigstar/ringo/commit/0c441c862b073e923b872368bf7b0e9780d78048)이다. 작업서의 기준 `abd5e57`과 실행 코드는 같다. 실물 카메라가 연결되지 않은 독립 Linux 호스트에서 임시 DB·키 디렉터리와 루프백만 사용했다. 운영 볼륨, Serve, LAN, 실영상에는 접근하지 않았다.

- **신뢰 범위**　작업서 기본 목표인 단일 PC를 적용한다. REQUIRED에서도 캡처·FFmpeg, 동일 PC의 MediaMTX와 암호화 백엔드, 승인된 재생 단말이 평문을 처리한다. OFF와 Misa 평문 수신은 합성 시험에 한정했다. 실제 분석망은 열지 않았다. 중계자 배제 목표(3.4)는 선택하지 않았다.
- **시험 환경**　Debian 13 x86-64, Python 3.12.16, Node 24.24.0, FFmpeg 7.1.6, Nginx 1.26.3, MediaMTX 1.22.1, Playwright 1.65.3, Debian Chromium Headless 156.0.8078.129. Docker CLI 29.9.3과 Compose 5.8.1은 설정 검사에 사용했다.
- **복구 기준**　합성 시험 세대 `prep-0c441c8-01`은 0.0.3 서버·게이트웨이, SQLite `user_version=2`와 철회 1건·활성 1건의 스냅샷이다. [서버](../apps/server/Dockerfile) 기반은 `python:3.12-slim-bookworm`, [게이트웨이](../apps/client/Dockerfile)는 `nginx:1.28-alpine`, [미디어 서버](../compose.yaml)는 `bluenviron/mediamtx:1.22.1`이다. 이 값은 배포 명세의 태그이며 현재 설치된 운영 이미지나 다이제스트는 확인하지 않았다.
- **복구 재현**　저장소 루트에서 서버 개발 의존성을 설치하고 `python -m pytest apps/server/tests/test_crypto.py -q -k isolated_backup_restore`를 실행한다. 매번 새 시험 자격을 발급한다. 앱 종료 후 SQLite 온라인 백업 API로 DB를 복제하고 키 파일은 Fernet으로 별도 암호화한다. 백업 DB, 암호화 보관 파일, 복원 DB와 키 파일은 권한 `0600`으로 생성한다. 보호 키는 메모리에만 유지하고 복원 검증 뒤 임시 자료를 폐기한다. 운영 전환 전에는 해당 호스트에서 별도 백업 세대와 최신 철회 기록을 확보해야 한다.

| 단계·작업 번호 | 커밋·환경·대상 | 기대 결과 | 실제 결과와 증적 링크 | 판정·잔여 위험 | 확인자·일자 |
|---|---|---|---|---|---|
| 준비 · 공통 | `0c441c8` → `fdf33fb` · Linux | 버전, 빌드, 자동 시험과 설정 일치 | [서버](../apps/server/tests/) 25→26건, [클라이언트](../apps/client/tests/) 6건, [Watari](../tests/test_watari_config.py) 2건 통과. 버전 동기화 검사, 클라이언트 빌드, JS 구문, OpenAPI 내보내기와 기본·호스트·Watari·탐색 Compose 설정 검사 통과 | 통과 · Starlette의 AnyIO 사용 중단 경고 1건 | Codex · 12-26 |
| 준비 · AT-014 | `fdf33fb` · 격리 복원본 | 카메라·철회 상태 보존, 로컬 관리 접근 가능 | [복구 시험](../apps/server/tests/test_crypto.py)에서 무결성·외래 키 정상, DB에 시험용 장기 키 문자열 없음. [로컬 관리 CLI](../apps/server/src/snr_server/infrastructure/crypto/local_admin.py)의 키 식별자와 활성·철회 상태 일치. 이전 세션과 철회 단말은 403, 재인증한 활성 단말은 `testsrc2`와 `other` 두 대 모두 ONLINE | 통과 · 백업 후 추가 철회 반영은 2.4에서 검증 | Codex · 12-26 |
| 준비 · AT-003·008·009 | `0c441c8` · OFF | 브라우저 재생과 재시작 후 데이터 보존 | Chromium의 Summon → Monitor → Play에서 640×360 영상 확인. [일반 HLS 시험](../tests/integration/smoke.py)에서 첫 세그먼트, 세션 종료, 전체 재시작 후 카메라와 종료 이력 확인 | 통과 · 합성 영상 | Codex · 12-26 |
| 준비 · AT-012 | `0c441c8` · REQUIRED | 암호화 재생 성공, 일반 경로·재전송·철회 후 접근 거부 | [암호화 시험](../tests/integration/crypto_smoke.py)에서 재생목록·초기화 파일·세그먼트, 거부 응답, Chromium 등록·인증·영상 디코딩 확인 | 통과 · 로컬 합성 프로필 | Codex · 12-26 |
| 준비 · Windows 송출 수신 | `0c441c8` · 호스트 송출 전용 | 자격과 경로 제한, 디코딩, 교체·비활성화 반영 | [호스트 시험](../tests/integration/host_camera_smoke.py)에서 FFmpeg 합성 송출, 잘못된 자격·경로 거부, HLS 디코딩, 구 연결 종료, 재연결 및 비활성화 확인 | 통과 · Linux에서 수신 경로 검증. Windows DirectShow·USB는 미실시 | Codex · 12-26 |
| 준비 · Watari·Misa | `0c441c8` · [Misa `5712fa3`](https://github.com/taegyu-heo-bigstar/misa/tree/5712fa3b5de5c20ce10323c6370bb9fbd3ac6978) | 두 경로 송출 중 지정 경로만 읽기 허용 | [관리형 설정](../scripts/make-watari-mediamtx-config.py)으로 Misa GUI 연결 검사. 잘못된 비밀번호와 2번 경로는 Misa API 400, 1번은 200 및 640×360 첫 프레임. 기본 탐색 꺼짐 확인 | 통과 · 루프백에서 별도 수신 주소 사용. 사설 브리지와 UDP 탐색 실동작은 미실시 | Codex · 12-26 |
| 1단계 | 1.1~1.4 | 권한표·복구·철회 검증 | [1.1 격리 시험](#003-보안-강화-11), [1.2 격리 검증](#003-보안-강화-12), [1.3 격리 검증](#003-보안-강화-13), [1.4 격리 검증](#003-보안-강화-14) 기록 | 1.1 실제 환경 검증 및 1.4 실기기 인수 대기 | Codex · 12-26 |
| 2단계 | 2.1~2.4 | 키 분리·교체·이전 백업 복원 검증 | 1단계 인수 후 진행 | 미실시 | — |
| 3단계 | 3.1~3.5 | 기밀성 경계와 실제 단말 검증 | 2단계 인수 후 진행 | 미실시 | — |

**실행 차이와 재검증**

- 이 호스트에는 Docker 데몬이 없다. 네이티브 Nginx의 임시 경로를 조정하고 [백엔드 진입점](../deployment/docker/entrypoint.py)을 실행했다. REQUIRED 시험은 Docker 내부 명령 대신 동일한 시험용 KeyStore를 로컬에서 호출했다. Playwright 다운로드가 403으로 막혀 Debian Chromium으로 재시험했다. Windows 수신과 Watari 시험은 각각 별도 스택에서 RTSP를 루프백에 한정했다. Misa 요청은 별도 루프백 주소에서 들어오도록 해 로컬 무인증 읽기 규칙과 분리했다.
- [마지막 실행 코드 커밋 이후 변경](https://github.com/taegyu-heo-bigstar/ringo/compare/ac12978dd698b637832368283efb3d1c7d7878c0...0c441c862b073e923b872368bf7b0e9780d78048)은 문서에 한정된다. 당시 [Docker 통합 CI](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/51499987511/job/159155977794), [서버](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/51499987520), [클라이언트](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/51499987494) 및 시작점의 [Watari CI](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/51902893507) 통과를 확인했다. 새 시험의 컨테이너 실행과 사설 브리지 검사는 Docker 호스트에서 다시 진행한다.
- [기존 문서 CI](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/51902893195/job/160470255253)는 Windows 안내서 11행의 인라인 Mermaid로 실패했다. 문서 정비 시 도식 원본을 분리하고 렌더링을 다시 확인한다.
- [실기기 인수](TEST-PLAN.md)는 대기 중이다. Windows 송출과 Watari 병용은 미지원으로 유지한다. 실제 Windows와 USB 재연결, HTTPS·Tailnet, 모바일 재생, 운영 백업과 독립 보안 검토는 별도 증적이 필요하다.

## v0.0.1 development preview

### Historical evidence (baseline 835cda0, 2026-12-11)
- [Server CI](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/48714027040): 18 passed, Docker build succeeded.
- [Client CI](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/48714027050): 4 tests, build succeeded.
- [Integration CI](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/48714027045): OFF synthetic HLS and persistence passed; REQUIRED manifest HTTP 503, Chromium not reached.
### Candidate fix 2766c54
[Server CI](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/49032428903): 21 passed, Docker build succeeded. [Integration CI](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/49032428941): OFF and persistence passed; authenticated encrypted manifest/init/segment, replay, plaintext blocking and revocation passed; Chromium failed at browser registration (Error). Locator-based test follow-up avoids string-eval waits without weakening CSP; exact failure cause and browser acceptance still unconfirmed. Check [Actions](https://github.com/taegyu-heo-bigstar/ringo/actions) for exact commit results. Added config, upstream credential/redirect and fMP4 initialization checks. No local Docker execution performed during repository edit.
### Encryption regression history
- At c84e2d9, an HLS redirect escaped the expected prefix in [run 48694822149](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/48694822149). The correction passed [run 48709497835](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/48709497835).
- At cd98db3, server, client and baseline integration runs 48710871655, 48710871710 and 48710871698 passed.
- The follow-up at 8f0056a passed encrypted HTTP and Chromium playback in [Integration CI](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/49719051077). See [known issues](KNOWN-ISSUES.md) for the remaining physical acceptance work.

### Manual acceptance
AT-001–015 real-device/operational evidence not supplied; status NOT RUN (historical synthetic checks are not physical acceptance). Benchmarks not measured. Do not declare release readiness.
