# Ringo test report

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
| 1단계 | 1.1~1.4 | 권한표·복구·철회 검증 | 대기 | 미실시 | — |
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
