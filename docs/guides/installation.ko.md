# 설치 가이드 — Docker Compose

[English](installation.en.md) | **한국어** | [README](../../readme.ko.md)

버전 0.0.3 / 개발 프리뷰. Host에만 Docker를 설치한다. 원격 모니터링 PC 및 모바일은 Tailscale과 브라우저를 사용한다. 실제 실행 검증 전까지 운영 배포용으로 간주하지 않는다.

## 1. 환경 준비

| 구성 | 요구사항 |
|---|---|
| Linux Host | Docker Engine 28 이상(rootful) + Compose v2.20 이상 권장 |
| Windows/macOS Host | 최신 Docker Desktop, Linux 컨테이너 모드 |
| 소스 다운로드 | Git |
| 원격 접근 | Host와 각 원격 기기에 Tailscale 설치 |
| 자원 | CPU H.264 인코딩 가능 장비, 이미지 빌드 및 DB용 디스크 공간 |

Docker는 공식 가이드에 따라 설치한다.
- Linux: https://docs.docker.com/engine/install/
- Windows: https://docs.docker.com/desktop/setup/install/windows-install/
- macOS: https://docs.docker.com/desktop/setup/install/mac-install/
- Compose: https://docs.docker.com/compose/install/
- Tailscale: https://tailscale.com/download

Docker 실행 상태를 확인한다.

```bash
docker version
docker compose version
docker info
```

Linux에서는 Docker daemon이 실행 중이어야 하며 Docker 접근 권한은 Host 관리 권한에 준하므로 신뢰하는 사용자에게만 부여한다. Docker Engine 28 미만은 루프백 게시 포트의 동일 L2 노출 이슈가 있어 기준에서 제외한다.

## 2. 소스 및 환경변수

```bash
git clone -b dev https://github.com/taegyu-heo-bigstar/ringo.git
cd ringo
cp .env.example .env
```

PowerShell: `Copy-Item .env.example .env`.

로컬 시험 시 .env 파일을 다음처럼 수정한다.

```dotenv
SNR_LOCAL_DEV=1
SNR_ENABLE_TEST_SOURCE=1
SNR_OWNER_LOGIN=
SNR_PUBLIC_ORIGIN=
SNR_CAMERA_DEVICE=/dev/video0
```

기본 예제는 fail-closed(로컬 모드 OFF, 원격 계정/Origin 미설정 시 백엔드 시작 거부)다. 로컬 개발 모드를 Serve에 노출하지 않는다. 원격 모드는 [운영 가이드](operation.ko.md) 참조.

같은 Linux PC에서 저지연으로 재생하거나 NVIDIA 인코딩을 시험하려면 [로컬 WebRTC 가이드](webrtc-local.ko.md)를 참조한다.

## 독립 빌드

```bash
docker compose build backend
docker compose build gateway
```

각 Dockerfile은 apps/server 및 apps/client 아래에 위치하며 contracts의 공통 정의를 사용한다. 통합 Compose 실행 및 데이터 경로는 유지된다.

## 3. 합성 영상으로 최초 실행

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose logs --tail=100 backend mediamtx gateway
```

빌드 중 npm 및 pip 의존성과 컨테이너 이미지를 내려받는다. 정상 빌드 후 Host에 별도 Python/Node.js/FFmpeg/Nginx가 필요 없다. 의존성은 버전이 지정된 직접 패키지와 이미지 태그를 사용하지만 이미지 digest 및 전이 의존성까지 완전히 고정된 재현 빌드는 아니다.

백엔드가 healthy가 되면 Host에서 http://127.0.0.1:8080에 접속한다. Shinigami (Camera) → Summon (Add Camera) → FFmpeg synthetic test pattern → 등록 → Monitor → 카메라 선택 → Play 순서다.

접속 실패 시 컨테이너 상태와 로그를 확인한다. healthcheck는 제어 API와 MediaMTX 응답을 점검하며 영상 재생 성공을 보장하지 않는다.

## 4. Linux 실제 카메라 연결

Host에서 USB 카메라를 연결하고 V4L2 영상 노드를 확인한다.

```bash
ls -l /dev/video*
ls -l /dev/v4l/by-id/
```

실제 영상 노드를 확인한 뒤 .env의 SNR_CAMERA_DEVICE를 해당 경로로 설정한다. 예: /dev/video2. 필요 시 Host에서 v4l2-ctl --list-devices 및 --list-formats-ext를 사용한다.

```bash
docker compose down
docker compose -f compose.yaml -f compose.camera.yaml config --quiet
docker compose -f compose.yaml -f compose.camera.yaml up -d --build
docker compose -f compose.yaml -f compose.camera.yaml exec backend ls -l /dev/video0
```

컨테이너에서는 선택한 카메라를 /dev/video0으로 인식한다. 복수 장치는 compose.camera.yaml의 devices에 서로 다른 컨테이너 노드를 명시적으로 추가한다. 호스트 경로 또는 물리 장치를 변경할 때 기존 카메라 ID가 다른 장치를 가리키지 않도록 Shinigami 설정을 검토한다.

- privileged 모드, Docker socket 또는 전체 /dev를 마운트하지 않는다.
- Host 및 컨테이너 장치 접근 권한을 확인한다. rootless Docker 및 특수 카메라/GPU는 별도 검증 대상이다.
- 분리/재연결로 장치 노드가 바뀌면 Compose를 재생성하고 등록 정보를 확인한다.
- 이후 구동·종료·로그 명령에서도 동일한 -f 옵션을 사용하는 것을 권장한다.

## 5. Windows 및 macOS

Docker Desktop Linux 컨테이너는 Host의 네이티브 카메라 API에 직접 접근하지 않는다. Windows의 DirectShow 웹캠을 compose.camera.yaml만으로 사용할 수 있다고 가정하지 않는다. 합성 영상으로 소프트웨어 구성을 먼저 검증한다. USB/IP는 Docker 공식 지원 조건과 카메라 드라이버 및 V4L2 노출이 맞는 경우에만 별도 검증한다. 대안: [네이티브 가이드](native.ko.md).

공식 USB/IP 안내: https://docs.docker.com/desktop/features/usbip/

## 6. 데이터 위치 및 다음 단계

SQLite 및 FFmpeg 로그는 snr-runtime Named Volume의 /app/runtime에 저장한다. Docker daemon이 실제 볼륨 이름에 프로젝트명을 붙일 수 있다. docker compose down은 볼륨을 보존한다. down -v는 데이터 삭제 명령이므로 사용하지 않는다.

다음: [운영 가이드](operation.ko.md) — Tailscale 원격 접근, 종료, 로그, 백업 및 시험.

## 독립 암호화 실험 모드

기본 OFF를 유지한다. QR 기기 등록 및 일반 HLS AES-256-GCM 실험은 [암호화 사용 가이드](crypto.ko.md)를 참조한다. 기존 DB Volume과 분리된 snr-keys Volume을 사용하며, 보호된 별도 백업 및 Host 디스크 암호화가 필요하다. `docker compose down -v`는 DB와 키를 함께 제거한다. 실제 운영 활성화 전 독립 검토·실기기 시험 필요.
