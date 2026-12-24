# Windows 웹캠을 Docker의 Ringo에 연결하기

## Windows 송출 프로세스가 필요한 이유

Docker Desktop이 Linux 컨테이너를 실행하면 리눅스 커널은 WSL 2 가상 머신 쪽에서 실행된다. Windows가 인식한 웹캠은 Windows 드라이버와 DirectShow를 통해 접근할 수 있다. Compose의 `devices:` 옵션은 리눅스에 이미 존재하는 `/dev/video0` 같은 장치 노드를 컨테이너에 연결한다. Windows가 카메라를 인식하는 것만으로는 WSL 2에 그 노드가 생기지 않는다. [Docker Desktop의 WSL 2 백엔드](https://docs.docker.com/desktop/features/wsl/) · [Microsoft의 USB 연결](https://learn.microsoft.com/windows/wsl/connect-usb)

USB/IP를 사용하면 장치를 WSL로 넘길 수 있다. 그 방식에서는 Windows의 USB 공유, WSL 연결 상태 및 리눅스 카메라 드라이버까지 관리해야 한다. Ringo는 Windows에서 웹캠 영상을 한 번 캡처하고, Docker에는 네트워크를 통해 H.264만 전달한다. 이 선택으로 카메라 드라이버와 장치 재인식은 Windows에서 처리하고, Docker는 개발과 운영에서 같은 수신·인증·재생 경로를 사용한다. 테스트에서는 같은 RTSP 경로에 합성 영상을 보낼 수 있다.

## 현재 구조

```mermaid
flowchart LR
    subgraph Windows
        U[웹캠] --> D[DirectShow와 FFmpeg]
        S[로그인 시 시작되는 송출기] --> D
    end
    subgraph Docker
        M[MediaMTX] -->|LL-HLS| N[Nginx]
        M -->|송출 인증| A[FastAPI와 SQLite]
        A -->|경로와 트랙 상태 조회| M
    end
    D -->|H.264 · RTSP/TCP · 127.0.0.1:18554| M
    N -->|Tailscale Serve · HTTPS| P[허가된 모바일 브라우저]
```

- Windows 송출기는 등록한 DirectShow 장치 ID만 열고 영상만 보낸다. FFmpeg는 USB가 분리되면 종료하거나 프레임을 멈춘다. 송출기는 10초 동안 프레임이 증가하지 않는 프로세스를 종료하고, 종료 후 3초 간격으로 장치와 RTSP 포트를 다시 확인한다. 장치를 같은 ID로 인식하면 자동으로 송출을 재개한다. 다른 USB 포트에서 Windows가 새 ID를 부여하면 장치를 다시 선택해야 한다.
- Docker의 `compose.host-camera.yaml`은 게이트웨이의 RTSP 포트를 호스트 루프백에만 게시한다. MediaMTX는 Ringo에 송출 인증을 위임한다. 카메라별 비밀번호는 SQLite에 해시로 저장하고, 카메라가 비활성 상태이거나 다른 경로로 송출하면 연결을 거절한다. `live/camera-<id>`에 H.264 트랙이 준비되면 `ONLINE`이 된다.
- 모바일은 기존 Ringo 페이지의 Monitor에서 LL-HLS를 재생한다. Tailscale Serve의 HTTPS 주소와 기존 Ringo 접근 제어를 사용한다. 재연결 후 기존 플레이어가 오류로 멈춘 경우 **Play**를 다시 눌러 재생할 수 있다.

## 설치 및 운영

1. Windows 호스트에 Docker Desktop, Python 3.10 이상, DirectShow 및 `libx264`가 포함된 FFmpeg를 설치한다. Windows에서 데스크톱 앱의 카메라 접근을 허용한다.
2. Ringo 저장소 루트에서 `docker compose -f compose.yaml -f compose.host-camera.yaml up -d --build`를 실행한다. 포트 변경이 필요한 경우 시작 전에 `SNR_HOST_RTSP_PORT`를 지정한다. 이 구성은 독립 실행형 Docker 배포용이며 Watari의 RTSP 구성과 함께 사용하려면 별도 통합 검증이 필요하다.
3. Ringo의 **Shinigami (Camera)**에서 카메라 소스로 **Windows host webcam**을 선택하고 지원하는 해상도와 FPS를 입력한다. 등록한 카메라의 **Download publisher config**로 JSON을 내려받아 해당 Windows 계정만 접근할 수 있는 폴더에 저장한다. 다시 발급하면 이전 비밀번호가 폐기된다.
4. 아래 명령으로 장치 ID를 조회하고, 해당 ID로 로그인 작업을 한 번 등록한다. 경로는 실제 저장 위치에 맞춘다.

```powershell
python deployment/windows/webcam.py --list
./deployment/windows/install-webcam-task.ps1 -Config .\runtime\windows-webcam.json -Device '<DirectShow 장치 ID>'
```

이후 Windows 로그인 시 송출기가 백그라운드에서 시작된다. Docker가 아직 실행 중이 아니면 루프백 RTSP 포트가 열릴 때까지 기다린다. Windows 로그인 세션이 실행 조건이다. 카메라의 해상도·FPS를 변경한 경우 새 JSON으로 교체하고 작업을 재시작한다. 로그는 JSON과 같은 폴더의 `.log` 파일에 기록된다. 송출을 종료하려면 작업 스케줄러에서 **Ringo Windows Webcam Publisher**를 중지한다. 다음 로그인에도 시작되지 않게 하려면 해당 작업을 사용 안 함으로 설정한다.

## 테스트와 복구

- 격리된 로컬 Compose 스택에서 `tests/integration/host_camera_smoke.py`를 실행하면 잘못된 비밀번호와 경로 거부, HLS 프레임 디코딩, 키 재발급, 접속 복구 및 카메라 비활성화를 확인한다. 합성 영상 테스트 전용 스택에서만 `SNR_ENABLE_TEST_SOURCE=1`을 사용한다.
- Windows 송출을 중지하고 기본 Compose 구성으로 돌아가면 RTSP 호스트 포트가 닫힌다. 구버전 서버로 내리기 전에는 새 SQLite 파일을 별도로 보관하고, 마이그레이션 전에 만든 SQLite 백업을 사용한다.

## 남은 검증

- [ ] 모바일 실기기 재생. Tailscale에 등록된 휴대폰에서 Ringo를 열고 **Monitor → windows-webcam → Play**로 영상이 움직이는지 확인한다. 게이트웨이에서도 모바일의 HLS 영상 세그먼트 응답이 HTTP 200인지 확인한다.
- [ ] 실제 USB 재연결. 외부 USB 웹캠을 분리해 `OFFLINE`을 확인하고, 같은 포트에 다시 연결해 송출기를 수동으로 재시작하지 않아도 `ONLINE`으로 돌아오고 새 영상이 재생되는지 확인한다. 현재 테스트 PC의 내장 웹캠에서는 관리자 권한으로 해당 장치만 비활성화·재활성화해 Windows 장치 재인식과 송출 복구를 따로 검증할 수 있다.
