# 같은 PC에서 WebRTC로 재생하기

이 프로필은 **Linux Docker 호스트의 브라우저에서 Ringo를 직접 보는 실험용 구성**입니다. 목표는 Raphael CPU, RTX 4070, RAM 16 GB 환경에서 카메라 4대가 각각 1920×1080·60 FPS를 유지하고 영상 평균 지연이 100 ms 이내인 것입니다. 이 조합의 실기 성능은 별도로 측정해야 합니다.

## 실행

같은 PC의 브라우저에서 `http://127.0.0.1:8080`으로 접속합니다. TCP 8080은 시그널링과 UI, UDP 8189는 영상용입니다. 두 포트 모두 호스트 루프백에 바인딩합니다. 기본 Compose와 보호된 원격 배포의 프로토콜은 그대로 유지됩니다. 이 오버레이를 원격, Watari 또는 Windows 호스트 퍼블리셔 배포에 추가하면 게이트웨이가 시작을 거부합니다.

합성 입력 네 개를 CPU 인코딩으로 시험하려면 기본 운영 환경과 별개인 프로젝트 이름을 사용합니다.

```sh
SNR_LOCAL_DEV=1 SNR_ENABLE_TEST_SOURCE=1 SNR_TEST_SOURCE_COUNT=4 \
  docker compose -p ringo-webrtc-lab -f compose.yaml -f compose.webrtc-local.yaml up -d --build
```

카메라 관리에서 `testsrc2`, `testsrc2-2`, `testsrc2-3`, `testsrc2-4`를 각각 등록합니다. 모니터의 Cameras를 4로 놓고 각 화면에서 WebRTC를 선택합니다. HLS도 명시적으로 선택할 수 있습니다.

## 실제 카메라와 NVENC

NVIDIA 드라이버, NVIDIA Container Toolkit과 `gpus` 설정을 지원하는 Docker Compose가 필요합니다. `compose.camera.yaml`의 장치 매핑 형식으로 카메라 네 대를 고유한 컨테이너 장치에 매핑한 오버레이를 준비합니다. 장치가 노출하는 입력 형식과 FHD 60 FPS의 조합은 먼저 확인합니다.

```sh
SNR_LOCAL_DEV=1 docker compose -f compose.yaml -f compose.webrtc-local.yaml \
  -f compose.nvenc.yaml -f /path/to/local-camera-mappings.yaml up -d --build
```

각 카메라를 FHD·60 FPS로 설정합니다. 첫 영상 품질 시험은 대당 6000 kbps, GOP 30 프레임에서 시작하고 장면 복잡도와 실제 부하에 맞춰 조정합니다. 카메라 비트레이트가 비어 있으면 NVENC는 4000 kbps를 사용합니다. Windows 호스트 퍼블리셔의 인코더는 이 오버레이의 적용 범위 밖입니다.

호환 Linux UVC 장치에서 USB 입력 대역폭을 줄이려면 위 명령에 `SNR_V4L2_INPUT_FORMAT=mjpeg`를 추가합니다. 이 설정은 해당 백엔드의 모든 V4L2 입력에 적용됩니다. 드라이버가 지정한 해상도와 프레임률에서 MJPEG를 지원해야 하며, 카메라를 여러 USB 컨트롤러에 나눠 연결할 필요가 있는지도 확인합니다. NVENC 프로필은 저지연 설정을 요청하며 초기화가 실패하면 FFmpeg 카메라 로그와 카메라 상태에 오류가 나타납니다.

## 목표 판정

- 각 화면의 Statistics에서 표시 FPS, 브라우저 드롭과 WebRTC 추정 캡처 경과 시간을 확인합니다. 캡처 경과 시간은 브라우저가 제공하는 프레임 타임스탬프에 기반한 참고값입니다. 값이 없는 브라우저에서는 N/A로 표시됩니다.
- 60 Hz 이상 디스플레이와 실제 사용 브라우저에서 하드웨어 디코딩, NVIDIA 인코더 사용률, 입력·표시 FPS를 각각 확인합니다. 실제 카메라의 입력 드롭과 브라우저가 집계한 드롭을 구분합니다.
- 워밍업을 분리한 뒤 네 화면을 동시에 30분간 실행합니다. 물리 카메라가 보는 시계 또는 LED와 재생 화면을 고속 카메라로 함께 촬영하거나, 같은 시계에 동기화된 검증 장비로 영상 나이를 고정 간격에 기록합니다. 정지 중에는 마지막 프레임의 나이를 계속 반영하고, 영상 없음과 재접속 시간은 별도로 기록합니다.
- 4대 각각에 대해 실제 고유 표시 프레임률, 영상 지연 평균·p95, 드롭과 정지 시간을 보고합니다. 각 카메라의 표시 60 FPS 유지와 평균 100 ms 이하를 개별 판정합니다. 합성 입력과 루프백 시험은 재생 기능과 전송 경로를 확인하는 데 사용합니다.
