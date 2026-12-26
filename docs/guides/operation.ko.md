# 운영 가이드 — Docker Compose

[English](operation.en.md) | **한국어** | [설치 가이드](installation.ko.md)

버전 0.0.3 · 개발 프리뷰. 원격 실기기 인수는 대기 중이다. 저장소 루트에서 기존 프로젝트 이름과 동일한 Compose 추가 구성 옵션을 계속 사용한다.

## 1. 로컬 실행 및 종료

```bash
docker compose up -d
docker compose ps
docker compose logs -f --tail=100 backend mediamtx gateway
docker compose down
```

down은 Named Volume을 보존한다. down -v는 DB 및 수집 로그 삭제를 유발한다. gateway의 네트워크 네임스페이스를 다른 서비스가 공유하므로 gateway만 단독 재생성하지 않는다. 구성 변경 및 업데이트는 전체 스택 down 후 up으로 적용한다.

## 2. Linux에서 Tailscale Serve로 원격 접속

루트 권한으로 실행하는 Docker와 [Unix 소켓을 지원하는 호스트 Serve](https://github.com/tailscale/tailscale/blob/main/ipn/ipnlocal/serve.go)가 필요하다. 설치된 버전에서 `unix:` 대상을 지원하지 않으면 원격 접근을 닫아 둔다. TCP 8080을 Serve 대상으로 지정하거나 Funnel과 공인 포트 포워딩을 활성화하지 않는다. Compose는 호스트의 `127.0.0.1:8080`을 매핑하지만 웹 서버는 로컬 개발 모드에서만 이 포트를 연다. TCP 요청의 로그인 헤더는 신뢰하지 않는다.

1. `tailscale status`와 `tailscale serve status`를 확인한다. 모드 변경 전에 해당 Ringo 경로의 [기존 Serve 명령](https://tailscale.com/docs/reference/tailscale-cli/serve) 끝에 `off`를 붙여 그 경로만 중지한다. 다른 서비스의 설정은 보존한다. HTTPS 루트 경로는 Ringo 전용으로 확보하고 [Grants](https://tailscale.com/docs/features/access-control/grants)와 호스트 방화벽으로 승인된 단말만 허용한다.
2. `.env`에 실제 소유자 로그인과 정확한 HTTPS 원점을 입력한다. 원격 기동에는 실험용 REQUIRED 프로필과 새 내부 HLS 자격이 필요하다. 자격 생성과 기기 승인은 [암호화 안내](crypto.ko.md)를 따른다. 원격용 디렉터리는 저장소 밖에 두고 root가 소유하도록 한다. Compose는 `${SNR_SERVE_DIR:-./runtime/serve}`를 `/run/ringo-serve`에 마운트한다. 신뢰하지 않는 사용자가 이 디렉터리에 쓰거나 상위 경로를 바꿀 수 없도록 한다.

```dotenv
SNR_LOCAL_DEV=0
SNR_ENABLE_TEST_SOURCE=0
SNR_OWNER_LOGIN=your-login@example.com
SNR_PUBLIC_ORIGIN=https://your-host.your-tailnet.ts.net
SNR_SERVE_DIR=/run/ringo-serve
SNR_CRYPTO_MODE=REQUIRED
SNR_CRYPTO_EXPERIMENTAL=1
SNR_HLS_PROTOCOL=HLS
SNR_HLS_VARIANT=fmp4
```

3. DB와 키 볼륨을 보존한 채 전체 스택을 재생성하고 두 소켓을 확인한다. `/run`은 임시 경로이므로 재부팅할 때 호스트 디렉터리를 다시 준비한다.

```bash
sudo install -d -o root -g root -m 0700 /run/ringo-serve
docker compose config --quiet
docker compose down
docker compose up -d --build --wait
docker compose ps
sudo stat -c '%U %a %n' /run/ringo-serve /run/ringo-serve/private
sudo test -S /run/ringo-serve/private/ingress.sock
docker compose exec -T backend sh -c 'test -S /run/ringo-api/api.sock'
```

4. 백엔드가 정상이고 두 소켓 검사가 성공하며 두 디렉터리가 모두 `root 700`일 때만 다음 명령을 실행한다. API 전용 볼륨은 게이트웨이와 백엔드만 사용한다. root, Docker 관리자와 소켓에 접근할 수 있는 프로세스는 신뢰 대상이다.

```bash
sudo tailscale serve --bg unix:/run/ringo-serve/private/ingress.sock
tailscale serve status
```

[Serve는 외부 신원 헤더를 제거](https://tailscale.com/docs/features/tailscale-serve)하고 인증한 로그인 값을 전달한다. Nginx는 전용 수신 소켓에서만 `Tailscale-User-Login`을 받아 `X-SNR-User`를 설정한다. FastAPI가 소유자, 출처 및 설정된 기기 인증을 확인한다. 기기 승인은 호스트의 비공개 터미널에서만 진행한다.

승인된 단말에서 `SNR_PUBLIC_ORIGIN`을 열고 Monitor 재생을 확인한다. 다른 계정, LAN 직접 접속, 위조한 신원 헤더로 접근할 수 없어야 한다. 한 항목이라도 실패하면 해당 Ringo 경로를 닫고 재검증한 뒤 다시 연다.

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
| 포트 | 원격 모드에서 TCP 8080 및 내부 HTTP 경로 직접 접속 차단, 외부 미디어 포트 미공개 |
| PC/모바일 | 승인된 기기에서 HTTPS 접근 및 재생 |
| 재시작 | 데이터 유지 및 활성 카메라 재기동 |

현재 Docker 실행 및 위 인수 시험은 미수행 상태다.

## 독립 개발 시험

Server는 apps/server에서, Client는 apps/client에서 관리한다. Client 로컬 빌드 및 시험: `npm install --prefix apps/client`, `python apps/client/scripts/build.py`, `npm test --prefix apps/client`. OpenAPI는 서버 CI에서 파일로 내보내고 운영 HTTP 경로로 노출하지 않는다. 합성 영상 HTTP 통합 시험은 격리된 로컬 테스트 스택에서만 `python tests/integration/smoke.py`로 실행한다. 실제 운영 DB나 카메라에서 실행하지 않는다. [배포 및 이전 안내](../DEPLOYMENT.md) 참조.

## 독립 암호화 실험 모드

기본 OFF를 유지한다. QR 기기 등록 및 일반 HLS AES-256-GCM 실험은 [암호화 사용 가이드](crypto.ko.md)를 참조한다. 기존 DB Volume과 분리된 snr-keys Volume을 사용하며, 보호된 별도 백업 및 Host 디스크 암호화가 필요하다. `docker compose down -v`는 DB와 키를 함께 제거한다. 실제 운영 활성화 전 독립 검토·실기기 시험 필요.
