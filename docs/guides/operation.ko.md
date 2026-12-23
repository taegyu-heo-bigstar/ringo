# 운영 가이드 — Docker Compose

[English](operation.en.md) | **한국어** | [설치 가이드](installation.ko.md)

버전 0.0.2 / 개발 프리뷰. 실제 원격 통합 시험 및 보안 검증은 아직 수행되지 않았다. 명령은 리포지토리 루트에서 실행하며, 카메라 override를 사용한 경우 동일한 -f 옵션을 추가한다.

## 1. 로컬 실행 및 종료

```bash
docker compose up -d
docker compose ps
docker compose logs -f --tail=100 backend mediamtx gateway
docker compose down
```

down은 Named Volume을 보존한다. down -v는 DB 및 수집 로그 삭제를 유발한다. gateway의 네트워크 네임스페이스를 다른 서비스가 공유하므로 gateway만 단독 재생성하지 않는다. 구성 변경 및 업데이트는 전체 스택 down 후 up으로 적용한다.

## 2. Tailscale 원격 접근

Host 및 원격 PC/모바일에 Tailscale을 설치하고 로그인한다. 동일 Tailnet의 승인된 기기만 접근하도록 Grants 및 방화벽을 설정한다. 기존에 전체 Tailnet을 허용하는 정책이 있다면 먼저 제한한다. Funnel 및 공인 포트 포워딩을 활성화하지 않는다.

```bash
tailscale status
tailscale serve status
```

Tailnet의 Host DNS 이름과 HTTPS 사용 가능 여부를 확인한다. .env를 다음처럼 수정한다(값은 실제 환경으로 교체).

```dotenv
SNR_LOCAL_DEV=0
SNR_ENABLE_TEST_SOURCE=0
SNR_OWNER_LOGIN=your-login@example.com
SNR_PUBLIC_ORIGIN=https://your-host.your-tailnet.ts.net
```

테스트 모드에서 전환하는 경우 기존 Serve 경로를 먼저 중단하고, Compose 전체를 재생성한 뒤 정상 상태를 확인한다.

```bash
docker compose down
docker compose up -d --build
docker compose ps
```

Host에서 승인된 접근 정책 및 설정을 확인한 후 실행한다.

```bash
tailscale serve --bg http://127.0.0.1:8080
tailscale serve status
```

이미 다른 Serve 설정을 사용하는 Host라면 기존 구성에 미치는 영향을 검토한다. 원격 기기에서 SNR_PUBLIC_ORIGIN의 HTTPS URL을 열고 Monitor를 사용한다. 지원 브라우저에서는 PWA를 설치할 수 있다. 앱 설치 및 모바일 재생은 아직 실기기 검증 전이다.

- Host의 127.0.0.1:8080만 게시된다. MediaMTX API/RTSP/HLS 및 FastAPI는 공유 네임스페이스 내부의 루프백 전용이다.
- Nginx는 Serve의 Tailscale-User-Login을 내부 X-SNR-User로 덮어써 전달한다. 인증 헤더가 없거나 계정이 일치하지 않으면 원격 모드에서 거부한다.
- Host의 로컬 프로세스와 공유 네임스페이스의 프로세스는 신뢰 경계 안에 있다. 루프백에 직접 요청 가능한 공격자로부터 독립적인 인증을 제공하는 구성은 아니다.
- 반드시 비인가 Tailnet 기기와 공용 LAN에서 접근 차단 여부를 확인한다. 원본 접속 IP 헤더는 기본 미사용이며, 사용자 이름이 장치 식별자라는 가정을 하지 않는다.
- Compose 기본 구성은 LL-HLS 전용이다. HTTPS 경로에서 Apple 기기 호환성은 별도 시험한다. WebRTC 및 외부 RTSP/UDP 포트는 노출하지 않는다.

Tailscale 문서: https://tailscale.com/docs/features/tailscale-serve 및 https://tailscale.com/docs/features/access-control/grants

## 3. 로그 및 상태 확인

```bash
docker compose ps
docker compose logs --tail=200 backend
docker compose logs --tail=200 mediamtx
docker compose logs --tail=200 gateway
docker compose exec backend ls -l /app/runtime/logs
```

컨테이너 로그는 Docker local 드라이버의 크기 기반 제한을 적용한다. FFmpeg 카메라별 파일 로그는 Named Volume에 별도로 저장되며 자동 30일 삭제는 아직 미구현이다. 개인정보를 포함할 수 있는 로그 및 DB 파일을 공개 저장소에 올리지 않는다.

Diagnostics에서 관측 상태와 최근 장애 이력을 조회한다. 서버는 카메라 자동 재시작을 최대 3회 수행하며 소진 후 수동 Retry를 사용할 수 있다. 장애 저널: /app/runtime/logs/faults.jsonl (회전 저장). 코드, 임계값 및 한계는 [FAULTS](../FAULTS.md) 참조.

## 4. 업데이트 및 복구

```bash
git switch dev
git pull --ff-only origin dev
docker compose down
docker compose up -d --build
docker compose ps
```

DB 스키마 변경이 있는 버전으로 업데이트하기 전 백업한다. 카메라 연결 실패 시 장치 매핑, 사용 중인 다른 프로그램, FFmpeg 로그, 지원 해상도 및 FPS를 확인한다. 미디어 서버 재시작 이후 FFmpeg가 종료되면 카메라 Retry 또는 전체 스택 재시작이 필요할 수 있다.

## 5. 데이터 백업

SQLite가 존재하는 상태에서 일관된 스냅샷을 생성한다.

```bash
docker compose exec -T backend python -c "import sqlite3; s=sqlite3.connect('/app/runtime/data/shinigami.db'); d=sqlite3.connect('/app/runtime/data/backup.db'); s.backup(d); d.close(); s.close()"
docker compose cp backend:/app/runtime/data/backup.db ./shinigami-backup.db
```

백업은 개인 정보가 포함된 데이터로 취급하고 별도 보안 저장소에 보관한다. 복원은 backend가 중단되고 DB 및 WAL/SHM이 열려 있지 않은 상태에서 수행하며, 기존 볼륨을 보존한 채 검증된 복원 절차를 사용한다. 자동 복원 스크립트는 아직 없다.

## 6. 시험

```bash
docker compose config --quiet
docker compose --profile test run --build --rm --no-deps test
```

시험 서비스는 독립적인 컨테이너에서 모의 카메라 기반 pytest를 실행하며 런타임 DB 볼륨을 연결하지 않는다. 다음 수동 인수 시험도 수행한다.

| 항목 | 통과 기준 |
|---|---|
| 로컬 합성 영상 | 첫 영상 표시 및 중단 성공 |
| 실제 Linux 카메라 | 등록 및 재생, 분리 시 오류 |
| 세션 | 재생 시작/종료/타임아웃 및 DB 영속화 |
| 접근 제어 | 미허가 원격 기기 및 LAN에서 접근 불가 |
| 포트 | Host 루프백 8080 이외의 미디어/관리 포트 미게시 |
| PC/모바일 | 승인된 기기에서 HTTPS 접근 및 재생 |
| 재시작 | 데이터 유지 및 활성 카메라 재기동 |

현재 Docker 실행 및 위 인수 시험은 미수행 상태다.

## 독립 개발 시험

Server는 apps/server에서, Client는 apps/client에서 관리한다. Client 로컬 빌드 및 시험: `npm install --prefix apps/client`, `python apps/client/scripts/build.py`, `npm test --prefix apps/client`. OpenAPI는 서버 CI에서 파일로 내보내고 운영 HTTP 경로로 노출하지 않는다. 합성 영상 HTTP 통합 시험은 격리된 로컬 테스트 스택에서만 `python tests/integration/smoke.py`로 실행한다. 실제 운영 DB나 카메라에서 실행하지 않는다. [배포 및 이전 안내](../DEPLOYMENT.md) 참조.

## 독립 암호화 실험 모드

기본 OFF를 유지한다. QR 기기 등록 및 일반 HLS AES-256-GCM 실험은 [암호화 사용 가이드](crypto.ko.md)를 참조한다. 기존 DB Volume과 분리된 snr-keys Volume을 사용하며, 보호된 별도 백업 및 Host 디스크 암호화가 필요하다. `docker compose down -v`는 DB와 키를 함께 제거한다. 실제 운영 활성화 전 독립 검토·실기기 시험 필요.
