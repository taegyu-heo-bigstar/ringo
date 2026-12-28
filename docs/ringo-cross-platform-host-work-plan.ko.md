# Ringo 크로스플랫폼 호스트 작업 계획

기준 제품은 Ringo `0.0.3` 개발 프리뷰다. 플랫폼 검증은 2026-12-28 KST에 `test`, `windows`, `linux`, `android`의 공통 커밋 `874c967b67231eae9a4edefdd3dd25f08f65ff10`에서 수행했다. 호스트는 카메라를 입력받고 FastAPI, 게이트웨이, MediaMTX를 구동해 영상을 제공하는 기기다. 브라우저와 PWA는 같은 Ringo의 시청 클라이언트다. [검증 기준 소스](https://github.com/taegyu-heo-bigstar/ringo/tree/874c967b67231eae9a4edefdd3dd25f08f65ff10)

## 확인된 기준선

| 플랫폼 | 검증 결과 | 증거와 남은 시험 |
| --- | --- | --- |
| Windows | Windows 실구동 미검증. Linux 격리 체크아웃에서 `git -c core.autocrlf=true clone --local` 후 `git ls-files --eol infrastructure/nginx/gateway.sh`가 `i/lf w/crlf`를 표시했다. `sh -n infrastructure/nginx/gateway.sh`는 9행 구문 오류와 종료 코드 2를 반환했고 원래 LF 파일은 통과했다. | Windows 웹캠 가이드는 Compose 기동 후 카메라 등록으로 이어진다. 합성 영상과 로컬 UI 시험에는 별도로 `SNR_LOCAL_DEV=1`과 `SNR_ENABLE_TEST_SOURCE=1`을 명시해야 한다. Linux에서 호스트 카메라 Compose 구성 검증과 `webcam.py --help`는 통과했다. `--list`는 해당 OS에서 의도대로 종료 코드 2를 반환했다. Windows, Docker Desktop, DirectShow 카메라, 로그인 작업, 장치 재연결은 실제 Windows에서 재검증한다. [웹캠 가이드](WINDOWS-WEBCAM.ko.md) · [설치 가이드](guides/installation.ko.md#2-소스-및-환경변수) · [게이트웨이 진입점](../infrastructure/nginx/gateway.sh) |
| Debian 13.7 amd64 | 합성 영상 실제 구동 통과. rootless Docker 29.9.2와 Compose 2.40.3에서 해당 SHA의 소스·설정 및 새 정적 빌드를 기존 의존성 이미지에 읽기 전용으로 연결했다. 루프백 `127.0.0.1:18086`에서 Nginx·FastAPI·MediaMTX 기동, 1280×720 30 FPS H.264 송출과 LL-HLS, 브라우저 첫 프레임 2.372초, 87프레임 디코딩·드롭 0, Stop과 세션 종료를 확인했다. | 호스트 FFmpeg가 별도로 30프레임을 디코딩했고 선별한 서버 pytest 14건과 클라이언트 Node.js 시험 5건이 통과했다. 재시작 때 카메라와 종료 세션이 유지됐고 격리 스택을 정상 종료했다. 최초 `up -d --build --wait`는 Docker `vfs` 저장공간이 부족해 pip 실행 전 스냅샷 준비에서 실패했다. 표준 신규 빌드, rootful Docker, Ubuntu, 실제 V4L2 및 Tailnet은 미검증이다. [서버 이미지 빌드](../apps/server/Dockerfile#L19) · [HTTP smoke](../tests/integration/smoke.py) |
| Android | 현재 호스트 실행 경로 미구현. 실제 APK 설치·기동·카메라·디코딩은 미검증이다. | 기준 소스에는 Gradle, Manifest, CameraX/Camera2 진입점이 없다. 시험 환경에 Android SDK·ADB·AVD·실기기가 없었다. Linux에서 OS 이름을 바꿔 실행한 모의 장치 탐색은 물리 카메라를 반환하지 않았고, 합성 소스만 선택적으로 반환했다. 미구현 `camera2` 입력은 거부됐다. [장치 탐색과 FFmpeg](../apps/server/src/snr_server/infrastructure/capture.py) |

## 제품과 어댑터의 경계

한 저장소에서 `VERSION`, FastAPI 앱, 공개 HTTP·재생 계약, PWA, SQLite 스키마 및 마이그레이션을 관리한다. 카메라 설정·식별자·세션 이력·장애 기록은 공통 서비스가 소유한다. 세 플랫폼은 같은 API와 화면으로 카메라 등록, 상태 확인, 재생 및 종료를 제공한다. 설치 패키지와 프로세스 감시, 카메라 장치 조회·권한, FFmpeg 또는 네이티브 인코더, 경로와 파일 권한, 미디어 서비스 프로세스의 배치는 플랫폼 프로필이 맡는다. [공통 계약](../contracts/README.md) · [버전 관리](VERSIONING.md) · [현재 구성과 수명 주기](../apps/server/src/snr_server/main.py)

`deployment/`의 설치 진입점은 실행 프로필을 명시한다. 후보 이름은 `linux-compose`, `windows-compose`, `windows-native`, `android-native`다. Linux 컨테이너에서 조회한 `platform.system()`은 컨테이너 런타임을 나타낸다. Windows 프로필은 Linux 컨테이너에는 미디어·게이트웨이·서버 구성을 전달하고 Windows 로그인 세션에서 DirectShow 송출기를 실행한다. `android-native`는 타당성 검증 패키지에서만 선택할 수 있다. 기존 Compose 명령은 기존 구성으로 이어지고 설정을 생략한 기존 네이티브 설치는 기존 실행 방식을 사용한다. 장치 자동 탐색은 선택된 어댑터 안에서만 허용한다. 미지원 프로필, 어댑터와 실행 환경 불일치, 필수 구성 누락은 시작 전에 구성 오류와 해결 절차를 표시한다. 활성 카메라를 다른 장치에 자동 연결하는 동작은 허용하지 않는다. [현재 설정](../apps/server/src/snr_server/settings.py) · [Compose 기본 진입점](../compose.yaml)

| 계약 | 공통 코어 | 플랫폼 어댑터 |
| --- | --- | --- |
| 장치 조회 | `devices()`와 카메라 설정을 검증한다. 기존 `device_identifier`와 `source_type=device/host`를 읽는다. | 안정적인 식별자, 표시명, 장치 종류, 조회 가능한 해상도·FPS를 반환한다. 같은 식별자의 재연결을 확인한다. 실제 노드, 장치 ID 또는 렌즈 ID로 해석한다. |
| 수명 주기 | `start(camera)`, `stop(id)`, `stop_all()`의 호출 순서와 활성 카메라 복구를 관리한다. 중복 시작·종료 요청을 멱등으로 처리한다. 외부 송출은 준비 상태를 관찰한다. | 로컬 캡처 프로세스나 Android 캡처 세션을 열고 닫는다. 외부 송출기는 자체 사용자 세션에서 실행한다. 실패나 중복 호출에서도 장치·자식 프로세스·청취 포트를 해제하고 검증 가능한 결과를 반환한다. |
| 미디어 확인 | MediaMTX 경로 준비, H.264 트랙 관측, 프레임 진행을 근거로 카메라 및 재생 상태를 판정한다. API 건강, 송출 준비, 브라우저 첫 프레임은 별도 지표다. | 캡처 시작과 마지막 프레임 진행을 단조 시계로 제공하고 장치 누락, 점유, 권한 거부, 모드 미지원, 프로세스 종료를 정규화한다. |
| 설정과 장애 | 기존 `SNR_*` 설정과 JSON 계약을 읽고 의미가 같은 장애엔 기존 코드를 쓴다. 새 코드가 필요하면 계약·UI·시험을 함께 바꾼다. | 시작 전에 실행 파일·경로·쓰기 권한·장치·포트·저장공간을 확인한다. 로그에 프로필, 실패한 단계와 운영자가 취할 수 있는 조치를 남긴다. |

후보 파일은 `apps/server/src/snr_server/infrastructure/host/`의 어댑터 계약과 선택 로직, `contracts/host-adapter.json`의 계약 문서다. 현재 [CaptureManager](../apps/server/src/snr_server/infrastructure/capture.py), [Supervisor](../apps/server/src/snr_server/application/supervisor.py), [카메라 서비스](../apps/server/src/snr_server/application/cameras.py)를 단계적으로 연결한다. 서버 수명 주기는 현재 `CaptureManager` 타입에 따라 감시 루프를 켠다. 다른 어댑터를 연결하기 전에 필요한 기능을 명시적으로 표현하고 모든 프로필에서 감시 시작·중단을 시험한다. 공개 JSON에 플랫폼을 추가해야 하는 경우 기존 필드의 의미와 기본값을 유지하고 계약 변경을 별도로 검증한다. [카메라 입력 스키마](../apps/server/src/snr_server/domain/schemas.py) · [HTTP 경로](../contracts/api-routes.json) · [장애 코드](../contracts/fault-codes.json)

### 공통 영상 입력

기본 검증 프로필은 영상 전용 H.264 Baseline, 8비트 4:2:0, 1280×720, 30 FPS, 2,000 kbps다. 짝수 폭과 높이를 검사하고 플랫폼마다 실제 지원하는 모드만 제시한다. 기본 GOP는 30프레임이며 기준 모드는 B 프레임 없이 약 1초마다 IDR을 생성한다. RTSP 디코더가 세션 시작 또는 재연결 시 SPS/PPS와 키프레임을 받을 수 있도록 하고, 세션 안에서 PTS 및 DTS가 정상 순서로 전진하는지 확인한다. 가변 입력과 DirectShow 타임스탬프는 기준 프로필의 고정 프레임률에 맞춘다. 세로 카메라의 회전, 전면 미러링, 자르기와 확대 정책은 출력 해상도와 함께 기록한다. 지원하지 않는 모드는 저장이나 송출 시작 전에 안내한다. [현재 FFmpeg 인코딩 입구](../apps/server/src/snr_server/infrastructure/capture.py#L55) · [현재 Windows 프레임률 보정](../deployment/windows/webcam.py) · [Android MediaCodec](https://developer.android.com/reference/android/media/MediaCodec)

공통 수신은 MediaMTX의 `live/camera-<id>`에 H.264 트랙을 RTSP/TCP로 게시하는 방식이다. 카메라 ID, 경로와 송출 권한은 코어가 관리한다. Android 후보 구현도 같은 MediaMTX와 기존 게이트웨이의 LL-HLS 또는 해당 프로필의 HLS를 통해 검증한다. 미디어 서버 버전, 게시 경로, init·세그먼트 응답 및 브라우저 디코딩을 각각 기록한다. 장치가 시작됐더라도 MediaMTX에 준비된 경로와 H.264 트랙이 없으면 `ONLINE`으로 처리하지 않는다. 재연결은 새 게시 세션으로 취급하고 이전 영상이 계속 재생되는지와 새 프레임이 실제 들어오는지를 구분한다. [MediaMTX 구성](../infrastructure/mediamtx/mediamtx.yml) · [공식 RTSP 게시 문서](https://mediamtx.org/docs/publish/rtsp-clients)

## 플랫폼별 설치·실행 계획

### Windows

- 기본 경로는 Docker Desktop의 Linux 컨테이너와 Windows 호스트의 DirectShow 송출기다. 지원되는 Windows와 WSL 2, Docker Desktop, Python 3.10 이상, DirectShow·`libx264`가 동작하는 FFmpeg, 데스크톱 앱 카메라 권한 및 사용자 로그인 세션을 준비한다. `compose.yaml`과 `compose.host-camera.yaml`을 함께 실행하고 `webcam.py --list`에서 실제 DirectShow 장치 ID를 확인한다. 기존 PowerShell 등록 스크립트로 작업을 시작하고, 설치·종료·재로그인·Docker 지연 기동을 검증한다. Docker Desktop 라이선스 적용 여부는 사용 주체에 맞춰 확인한다. [Compose 오버레이](../compose.host-camera.yaml) · [작업 등록 스크립트](../deployment/windows/install-webcam-task.ps1) · [Docker Desktop 요구사항과 라이선스](https://docs.docker.com/desktop/setup/install/windows-install/) · [WSL 2 백엔드](https://docs.docker.com/desktop/features/wsl/) · [FFmpeg DirectShow](https://ffmpeg.org/ffmpeg-devices.html#dshow)
- `core.autocrlf=true`로 받은 체크아웃에서도 Linux 컨테이너로 복사되는 스크립트와 Nginx 설정의 LF를 보장한다. 후보 변경은 루트 `.gitattributes`의 경로별 줄바꿈 규칙과 Windows 체크아웃을 거친 Linux 이미지 빌드·부팅 회귀 시험이다. 로컬 시험의 `.env` 설정과 실제 사용 프로필을 웹캠 가이드에서 구분한다. 검증 장치의 MJPEG 등 입력 포맷, 점유된 카메라, 장치 ID 변경은 시험 결과와 지원표에 기록한다. ID가 달라지면 운영자가 기존 카메라에 새 장치를 연결한다. 송출 설정과 로그를 해당 Windows 사용자 디렉터리에 두고, Compose의 공통 DB 볼륨과 송출기 파일을 별도로 백업한다. [게이트웨이 Dockerfile](../apps/client/Dockerfile) · [Windows 웹캠 가이드](WINDOWS-WEBCAM.ko.md)
- 네이티브 실행은 수동 개발과 장치 호환성 진단용 보조 경로다. 기존 Python 3.11 이상, FFmpeg, MediaMTX 1.22.x, Nginx `auth_request` 및 같은 PWA 정적 파일을 사용한다. 공개 지원 여부는 별도 실제 시험으로 판정한다. USB/IP도 시험 장치·WSL 드라이버·V4L2 노드가 모두 확보될 때 후보로 기록한다. [네이티브 가이드](guides/native.ko.md) · [WSL USB 연결](https://learn.microsoft.com/windows/wsl/connect-usb) · [Docker Desktop USB/IP](https://docs.docker.com/desktop/features/usbip/)

### Debian·Ubuntu

- 첫 인수 조합은 amd64 Debian 13과 Ubuntu 24.04 LTS로 제안한다. 각 호스트에 rootful Docker Engine 28 이상 및 Compose v2.20 이상을 설치하고 공식 `compose.yaml` 진입점에서 캐시 없는 이미지 빌드와 합성 재생을 실시한다. 저장공간 확인에는 Docker 데이터 루트, 스토리지 드라이버, 파일시스템 여유와 빌드 최고 사용량을 기록한다. 시험 러너 시작 여유 15 GiB를 초기 예산으로 잡고 실측치로 조정한다. `vfs`의 디스크 사용량과 일반 Docker 설치는 결과를 따로 기록한다. [Ringo 설치 가이드](guides/installation.ko.md) · [Docker Engine Debian](https://docs.docker.com/engine/install/debian/) · [Docker Engine Ubuntu](https://docs.docker.com/engine/install/ubuntu/)
- 실제 USB 카메라와 `v4l2-ctl`을 준비한다. 호스트에서 `/dev/v4l/by-id/` 및 장치 포맷을 확인하고, 선택한 노드만 `compose.camera.yaml`로 컨테이너 `/dev/video0`에 연결한다. 카메라를 분리하면 상태가 내려가는지, 재연결 때 기존 노드가 복원되는지 확인한다. 장치 경로가 바뀐 경우 Compose를 재생성하고 같은 물리 장치인지 매핑을 다시 확인한다. 프레임률과 해상도 선택은 실제 V4L2 포맷을 따른다. rootless의 물리 장치 접근과 특수 카메라·GPU는 별도 지원표에 기록한다. [장치 오버레이](../compose.camera.yaml) · [실제 카메라 연결 절차](guides/installation.ko.md#4-linux-실제-카메라-연결)
- SQLite와 로그는 기존 Compose 볼륨과 경로를 사용한다. 프로세스 시작 전에 디렉터리 접근 권한과 볼륨 공간을 검사하고 `down` 및 재기동 시 카메라·세션이 남는지 확인한다. `down -v`는 격리 시험 전용 볼륨 정리에만 사용한다. [운영 가이드와 백업](guides/operation.ko.md) · [Compose 볼륨](../compose.yaml)

### Android 타당성 검증

일반 Android 앱 환경에는 Ringo Compose에 필요한 지원 Docker daemon, Linux 이미지 런타임과 V4L2 장치 경로가 제공되지 않는다. Android는 앱 샌드박스, Bionic, ABI와 플랫폼 카메라 API를 사용한다. Android 호스트 인수에는 안드로이드 실기기에서 앱을 설치한 뒤 카메라 입력부터 공통 코어, 게이트웨이, 브라우저 디코딩까지 실행한 증거가 필요하다. Termux 기반 사용자 공간이나 별도 Linux 게스트는 게스트에서 코어를 띄우는 실험 후보다. 게스트는 기기 카메라 권한, ARM 네이티브 라이브러리, Android의 백그라운드 정책 및 MediaMTX까지의 로컬 전달을 독립적으로 해결해야 한다. 초기 지원 대상은 루팅이나 별도 Linux 게스트 없이 설치하는 앱을 전제로 한다. [Docker Engine 설치 대상](https://docs.docker.com/engine/install/) · [Android ABI](https://developer.android.com/ndk/guides/abis) · [Android 앱 샌드박스](https://source.android.com/docs/security/app-sandbox)

| 후보 | 구현 범위 | 확인 조건 |
| --- | --- | --- |
| Kotlin 호스트 앱 | 후보 `deployment/android/`에 Gradle wrapper와 Manifest, 설치·실행 UI, 카메라 foreground service, 코어 런타임 실행 및 정리를 둔다. 화면은 시작·중지·권한·상태·기존 PWA 열기만 제공한다. CameraX로 장치 수명 주기와 모드 탐색을 검토하고, 인코더 표면 연결과 프레임 제어가 필요하면 Camera2와 `MediaCodec` H.264를 검증한다. 기존 RTSP/TCP 게시 입구를 사용하는 유지보수 가능한 라이브러리를 선정한다. | SDK·NDK·JDK·Gradle·AGP 버전과 `minSdk`·`targetSdk`를 고정한다. 첫 범위는 Android 13 이상 `arm64-v8a` 실기기다. `x86_64` 에뮬레이터는 설치·수명 주기 보조 시험에 쓴다. 기기별 카메라·인코더 모드와 배포 라이선스를 기록한다. [CameraX](https://developer.android.com/media/camera/camerax) · [Camera2](https://developer.android.com/media/camera/camera2) · [NDK ABI](https://developer.android.com/ndk/guides/abis) |
| 같은 코어의 앱 내 패키징 | CPython 임베딩으로 현재 FastAPI·SQLite·공통 경로와 PWA를 검증한다. Python·표준 라이브러리·SQLite 및 `pydantic-core`, `cryptography` 등 네이티브 의존성의 ABI별 패키징과 기존 동작을 확인한다. MediaMTX의 Android용 빌드 또는 앱 내 실행 형태, 기존 게이트웨이 구성의 패키징을 각각 검증한다. 게이트웨이 대체가 필요한 경우 기존 HTTP·스트림·수명 주기 계약과 원격 승인 조건을 충족하는지 별도 평가한다. | 루팅 없는 일반 앱 설치에서 전체 스택이 기동·종료되고 재설치 전후 데이터 정책을 확인할 수 있어야 한다. 앱 전용 디렉터리에 설정·DB·로그를 두고 재기동과 앱 업데이트 후 SQLite를 보존한다. 기기에서 실제 H.264 게시와 기존 PWA 디코딩을 확인한다. 네이티브 링크, 런타임 배포 또는 게이트웨이 계약이 막히면 원인과 필요한 작업을 기록하고 호스트 지원 판정을 보류한다. [Android CPython 임베딩](https://docs.python.org/3/using/android.html) · [앱 전용 저장소](https://developer.android.com/training/data-storage/app-specific) |

사용자가 보이는 화면에서 카메라 권한을 부여하고 시작하도록 한다. API 수준에 맞춰 `CAMERA`, `FOREGROUND_SERVICE`, `FOREGROUND_SERVICE_CAMERA` 및 서비스 유형 `camera`를 선언하고, 실제 알림과 중지 동작을 검증한다. Android의 카메라 권한은 사용 중 권한이다. 첫 지원 범위는 화면에서 사용자가 직접 시작·정지하고 권한을 다시 부여한 뒤 재개하는 흐름이다. 화면 잠금·절전·앱 종료·서비스 재생성·열 제한을 실기기에서 시험하고 OS가 종료한 경우 중지 상태와 사용자 재개 방법을 표시한다. 배포 채널과 서명, 스토어 정책 및 기기 제조사별 동작을 기록한다. [카메라 foreground service](https://developer.android.com/develop/background-work/services/fgs/service-types#camera) · [백그라운드 시작 제한](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start)

## 작업 순서와 진입 조건

표의 신규 경로는 후속 구현 후 생성할 위치다. 각 항목은 담당 영역, 대상 SHA, 변경 파일, 실행 명령, 성공·실패·미검증 결과와 복구 절차를 기록한 뒤 다음 의존 작업으로 넘어간다.

| ID | 선행 | 작업·담당 영역 | 산출물과 종료 조건 |
| --- | --- | --- | --- |
| HOST-00 | 없음 | 기준선 확정 · 릴리스·시험 | `test` 기준 SHA와 빌드 입력, OS·Docker·FFmpeg·MediaMTX 버전, DB·볼륨 백업 경로를 준비한다. 기존 로컬 UI·HTTP 실동작을 고정하고 운영 환경과 분리한다. `docs/TEST-REPORT.md`에 기존 결과와 실기기 공백을 구분해 기록한다. |
| HOST-01 | HOST-00 | 공통 어댑터 계약 · 서버·클라이언트 | `settings.py`, `main.py`, `infrastructure/capture.py`, `application/supervisor.py`에 연결하고 신규 `infrastructure/host/`, `contracts/host-adapter.json`, 선택·수명 주기 회귀 시험을 만든다. 이전 `.env`, 공개 API·PWA, DB와 카메라 ID로 같은 기능을 검증한다. |
| HOST-02 | HOST-00, HOST-01 | Linux 기준 호스트 · Linux·인프라 | `compose.yaml`, `compose.camera.yaml`, 설치 가이드와 인수 시험을 정비한다. Debian과 Ubuntu의 공식 설치 진입점으로 클린 빌드·합성 재생·실제 V4L2·재시작·정지를 통과한다. Linux 결과가 공통 입력 기준이다. |
| HOST-03 | HOST-00, HOST-01 | Windows 호스트 · Windows·인프라 | `.gitattributes`, `deployment/windows/`, `compose.host-camera.yaml`, Windows 가이드와 런너 시험을 정비한다. LF 재현 회귀, Docker Desktop 전체 기동, DirectShow와 작업 스케줄러 실기기, 로컬 UI를 통과한다. Windows 네이티브 보조 경로 결과를 따로 남긴다. |
| HOST-04 | HOST-01, HOST-02의 공통 입력 확인 | Android 타당성 · Android·서버·미디어 | 격리 내에서 신규 `deployment/android/` 실험 패키지를 만든다. SDK/NDK/ABI별 빌드, 앱 수명 주기, 카메라→MediaMTX, 임베디드 코어와 공통 PWA의 전체 단계를 순서대로 검증한다. 앱 안의 카메라와 코어가 함께 실제 디코딩을 제공할 때만 지원 후보로 승격한다. |
| HOST-05 | HOST-02, HOST-03, HOST-04 판정 | 공통 검증·롤백 시험 · 릴리스·시험 | 기존 [서버 CI](../.github/workflows/server-ci.yml), [클라이언트 CI](../.github/workflows/client-ci.yml), [통합 CI](../.github/workflows/integration-ci.yml), [Watari 구성 CI](../.github/workflows/watari-config-ci.yml)와 플랫폼 검증을 합친다. 미지원 조합을 설치·운영 문서와 릴리스 지원표에 표시한다. 백업 복원과 이전 버전 회귀를 통과한다. |
| HOST-06 | HOST-05 및 기존 인수 절차의 해당 조건 | 개발 브랜치 승격 검토 · 릴리스·운영 | 통과한 OS만 지원표에 넣고 시험 증적과 지원 범위를 검토한다. 원격 호스트 시험과 운영 대상 확장은 별도 승인 및 기존 보안 인수 기록을 확보한 뒤 진행한다. [보안 작업서](ringo-security-work-plan.ko.md) · [1단계 인수](SECURITY-STAGE-1-ACCEPTANCE.ko.md) |

`test`는 공통 계약과 통합 검증을 수렴하는 브랜치다. 이후 공통 작업은 `test`에 검토받고 `linux`, `windows`, `android`에는 해당 프로필의 커밋만 쌓는다. 플랫폼 간 공통 수정은 수렴한 커밋을 기준으로 각 작업 브랜치에 반영한다. 플랫폼별 증적을 갖춘 커밋은 검토를 거쳐 `test`로 다시 수렴한다. Android 타당성 미통과 시 `android`의 실험 구현은 해당 브랜치에 남기고 나머지 지원 후보의 승격 범위를 명시한다. `dev` 반영은 별도 승인, 최신 기준 재확인, 테스트와 인수 결과 검토 뒤 진행한다. 현재 작업의 산출물은 계획서 한 파일이다.

로컬 기능 인수는 기존 보안 단계 판정과 따로 기록한다. 실제 Tailnet 권한 분리의 1단계를 통과한 뒤 2단계 암호키 보호로 진행하고, 2단계 통과 뒤 3단계 영상 기밀성 경계 강화로 진행한다. Windows 송출 자격 변경·플랫폼별 원격 접근 확대는 해당 단계와 기존 승인을 따른다. 합성 OFF 프로필과 로컬 시험 기동은 루프백에서 수행한다. 대상 OS와 배포 조합이 현재 보안 인수 절차를 충족할 때 원격 운영을 검토한다. 보안 작업서의 실기기·독립 검토와 승인 절차를 인수 증적에 연결한다. [단계별 선행 조건](ringo-security-work-plan.ko.md) · [실기기 인수 체크리스트](SECURITY-STAGE-1-ACCEPTANCE.ko.md) · [시험 계획](TEST-PLAN.md)

## 호환성과 복구

- 기존 `.env`, `SNR_LOCAL_DEV`, `SNR_ENABLE_TEST_SOURCE`, `SNR_CAMERA_DEVICE`, `SNR_HOST_RTSP_PORT`, `SNR_DB_PATH`, `SNR_LOG_DIR` 및 운영 프로필로 기동한다. 기존 `device`와 `host` 의미, 장치·카메라 ID, `live/camera-<id>` 경로, 세션 이력, Windows 송출 JSON과 PWA의 HLS 동작을 기존 자료로 검증한다. 새 설정은 선택값으로 추가하고 기존 환경과 충돌하면 진단과 해소 방법을 표시한다. 기존 데이터를 읽거나 쓰는 별도 플랫폼 구현을 도입할 때는 동일 스키마와 마이그레이션 계약을 적용한다. [설정](../apps/server/src/snr_server/settings.py) · [SQLite 저장소](../apps/server/src/snr_server/infrastructure/persistence/database.py) · [Windows 송출 설정 처리](../deployment/windows/webcam.py)
- 릴리스 후보별 제품 버전, 플랫폼 프로필 및 이미지·APK SHA, 마이그레이션 버전과 복구 가능한 DB 백업 세대를 연결한다. 배포 조합을 되돌릴 때 송출기를 먼저 종료하고 전체 스택을 내린 뒤 이전 레시피·이미지·실행 프로필을 적용한다. 새 스키마가 구버전과 호환되지 않으면 현재 DB를 보존하고 마이그레이션 전 일관된 백업을 별도 시험 볼륨에서 확인한 후 복구한다. 보안 상태를 포함한 복구는 기존 절차를 사용한다. [버전 관리](VERSIONING.md) · [종료·백업 및 복원](guides/operation.ko.md#5-데이터-백업) · [보안 작업서의 복원 조건](ringo-security-work-plan.ko.md#24-복원-뒤에도-철회-상태-보존--o3)

- 동일 장치의 영상이 잘못 연결되거나 기존 데이터·이력이 손실되면 승격을 중단한다. 반복 기동 실패, 정상 종료 후 장치·포트 점유 잔류, 지원 프로필에서 재현되는 첫 프레임 회귀도 롤백 조건이다. 격리 복구에서 이전 프로필의 기동·재생·종료와 데이터 접근이 정상임을 확인한 뒤 재평가한다. Android 앱의 구버전 설치가 OS 정책으로 거부되는 경우 이전 호환 코어를 포함한 상위 버전 업데이트와 데이터 복원 경로를 먼저 검증한다.

## 미결정 사항과 결정 기준

| 항목 | 결정 기준 | 확정 시점 |
| --- | --- | --- |
| 데스크톱 지원 행렬 및 패키지 | Windows x64와 Debian·Ubuntu amd64를 첫 검증 대상으로 두고, 실제 카메라·클린 빌드·종료 결과와 각 의존성 지원 범위로 OS 최소 버전 및 추가 CPU 아키텍처를 결정한다. Docker Compose를 유지하고 네이티브 설치의 공식 지원 범위는 별도로 판정한다. | HOST-02·03 |
| 프로필 설정 이름과 장치 식별자 | 설치 진입점이 지정한 값을 우선한다. 선택되지 않은 기존 환경에서 장치·DB가 그대로 열리는지, 컨테이너 OS를 호스트로 잘못 분류하는지 시험한 뒤 새 설정 이름과 식별자 형식을 확정한다. | HOST-01 |
| Android 배포 형태와 캡처 API | CameraX로 라이프사이클을 처리할 수 있는지와 Camera2의 인코더 표면 제어 필요성을 비교한다. 동일 Python 코어·MediaMTX·게이트웨이의 ABI별 패키징과 실제 장치 재생을 우선 입증하고 최소 API 수준, APK 배포 채널과 지원 행렬을 확정한다. | HOST-04 |
| 공통 성능 기준과 지원 범위 | 최초 인수 기준에 맞춰 대상 장비별 실패율, 빌드 최대 디스크 사용량, 디코딩·절전 결과를 수집한다. 수치를 충족한 조합만 지원표에 반영하고 정식 지원 여부를 검토한다. | HOST-05·06 |

## 인수 시험표

수치는 최초 기능 인수를 위한 제안 기준이다. 성능 보장 범위는 대상 장비와 반복 측정 결과를 바탕으로 정한다. 통과는 지정한 OS와 설치 진입점에서 결과를 수집했을 때만 기록한다. 코드 검토, 모의 장치, 실기기 실행과 실제 원격 결과를 각각 구분한다. 검증하려는 구성의 필수 단계가 실패하거나 환경이 없으면 원인과 필요한 장비·권한을 기록한다.

| 시험 | 필요 환경·진입점 | 통과 기준 |
| --- | --- | --- |
| AT-H01 기본 기동 | Debian 13 및 Ubuntu 24.04 rootful Docker, Windows Docker Desktop. `docker compose config --quiet`, `docker compose up -d --build --wait`. Windows는 웹캠 오버레이 포함. | 각 OS에서 캐시 없는 빌드와 정상 기동을 1회 통과한다. 기동 후 90초 내 API 건강, MediaMTX 응답 및 게이트웨이 정적 파일을 확인한다. 디스크 여유와 빌드 최고 사용량을 기록한다. Windows는 `core.autocrlf=true` 체크아웃에서도 이미지 기동을 통과한다. |
| AT-H02 공통 재생과 종료 | 같은 스택에서 루프백 합성 `testsrc2`, Chromium, FFmpeg. Shinigami에서 등록 후 Monitor에서 Play·Stop. | MediaMTX 게시가 `ONLINE`이 된 후 5회 각각 Play로 10초 이내 첫 프레임을 표시한다. `ffprobe`와 브라우저가 1280×720 H.264를 식별하고 30 FPS 기준 설정, HLS 자원 HTTP 200과 30프레임 연속 디코딩을 확인한다. 최소 60초 재생에서 영상 시간 증가를 확인하고 프레임 드롭 수를 기록한다. Stop 후 5초 내 영상 정지와 세션 `CLOSED`가 관측된다. |
| AT-H03 실제 카메라 | Windows 내장 또는 UVC와 DirectShow, Debian·Ubuntu의 UVC와 V4L2, Android 후면 카메라 2종의 실제 기기. | 지원 모드에서 3회 시작·정지 모두 재생한다. 카메라 점유·권한 취소·지원 외 모드가 진단에 표시된다. Windows·Linux USB 분리를 3회 반복해 15초 이내 `ONLINE` 상태가 해제되고, 같은 장치와 경로를 다시 사용할 수 있으면 30초 내 새 프레임을 검증한다. 노드가 바뀌면 안내된 매핑 복구 절차로 다시 시작한다. |
| AT-H04 저장·종료·실패 복구 | 기존 DB 백업 사본과 독립 Compose 프로젝트 또는 Android 앱 데이터. | 스택 정상 종료 3회에서 20초 내 카메라 자식 프로세스·포트를 정리한다. 이전 카메라 ID와 사용자 설정·세션 기록이 재시작 뒤 보존된다. Android는 서명된 업데이트 뒤 앱 전용 DB 읽기·쓰기를 확인한다. 필수 저장 경로를 쓰지 못하는 환경과 중복 시작 요청에서 명확한 진단과 회복을 확인한다. 별도 시험 볼륨에서 백업 복원과 롤백을 1회 실행한다. |
| AT-H05 Android 타당성 | 서명된 시험 APK, 제조사나 카메라 구성이 다른 `arm64-v8a` 실기기 2대, 앱 설치·ADB 로그 권한. | OS 버전·빌드·ABI와 권한 상태를 기록하고 설치에서 기존 PWA 재생까지 AT-H02 기준을 적용한다. 실행 중 30분간 온도·메모리·전력과 프레임 진행, 화면 잠금 및 앱 전환 결과를 기록한다. 기기 종료·카메라 권한 회수 시 새 프레임이 끊기고 중지 안내가 표시된다. 사용자가 다시 시작했을 때 전체 파이프라인이 복구된다. 앱이 함께 구동해야 할 코어 또는 게이트웨이가 빠지면 이 항목은 미충족이다. |
| AT-H06 기존 원격 인수 | Unix 소켓을 지원하는 rootful Linux 호스트와 Tailscale Serve, 격리된 시험 Tailnet, 승인된 PC·모바일 실기기 및 필요한 관리 역할. | 대상 배포 조합별로 기존 보안 단계 체크리스트와 실기기 결과를 연결한다. 현재 검증 기준선에서 이 항목은 미검증이다. [1단계 인수](SECURITY-STAGE-1-ACCEPTANCE.ko.md) · [최종 인수](ringo-security-work-plan.ko.md#35-원격-전환과-최종-인수) |

증적에는 SHA, 실제 장비·OS, 명령·종료 코드, 이미지 버전·ABI, 빌드 및 프레임 지표, 종료·복구 결과를 남긴다. 합의된 로컬 입력만 사용하고 계정·자격·개인 영상은 결과 기록에서 제외한다. 초기 자원은 Debian·Ubuntu 루트 권한 시험 호스트 1대씩, Windows Docker Desktop과 카메라를 쓸 수 있는 시험 PC 1대, Android 실기기 2대, 각 빌드 러너 및 격리 시험 Tailnet이다. Windows Docker Desktop 사용 조건, Android SDK/NDK 도구와 서명·배포 비용, 실기기와 러너 확보 비용은 실제 조직과 배포 채널 확정 후 산정한다.
