# Misa와 연결하기 · 전용 RTSP와 UDP 탐색

같은 Linux PC에서 Ringo와 Misa를 연결한다. Misa는 읽기 전용 RTSP로 영상을 받고 로컬 모델을 사용한다. 모바일 영상 재생은 기존 경로를 사용한다. UDP 탐색은 선택 사항이다.

## 전용 RTSP 준비

[운영 가이드](guides/operation.ko.md)에 따라 카메라, 소유자 인증, HTTPS 원점과 전용 소켓을 준비한다. 프로필을 전환할 때는 기존 Serve 경로를 일시 중지하고 검증이 끝난 뒤 재개한다. `SNR_LOCAL_DEV=0`과 `SNR_ENABLE_TEST_SOURCE=0`을 사용한다. Windows 호스트 카메라 오버레이와 이 분석 프로필을 함께 사용하지 않는다.

두 프로젝트에서 승인된 컨테이너만 연결할 내부 브리지 `watari-media`를 사용한다. 이 이름은 기존 Compose 설정에서 사용한다. 브리지가 없을 때만 생성하고, 기존 브리지도 `bridge true local`인지 확인한다.

```bash
docker network create --internal --driver bridge watari-media
docker network inspect --format '{{.Driver}} {{.Internal}} {{.Scope}}' watari-media
```

Ringo 저장소 루트에서 읽기 전용 계정과 설정 파일을 준비한다. 새 파일을 만들 때만 생성기를 실행한다. 설정 파일은 저장소 밖의 비공개 디렉터리에 두고, 계정 정보는 승인된 Misa에만 입력한다.

```bash
export RINGO_ID=ringo-01
export RINGO_RTSP_USER=misa_reader
read -r -s -p 'RTSP 비밀번호 32자 이상 ' RINGO_RTSP_PASSWORD
export RINGO_RTSP_PASSWORD
install -d -m 700 "$HOME/.config/ringo"
export RINGO_MANAGED_MTX_CONFIG="$HOME/.config/ringo/mediamtx-private.yml"
python3 scripts/make-watari-mediamtx-config.py "$RINGO_MANAGED_MTX_CONFIG"
unset RINGO_RTSP_PASSWORD
```

기존 Compose 프로젝트 이름, 볼륨, Linux 카메라 오버레이를 유지한다. 기존 프로필을 내릴 때는 그 프로필에 사용한 Compose 옵션을 그대로 쓴다. 탐색 없이 시작하려면 다음 명령을 사용한다. 호스트 USB 장치를 매핑할 때는 두 명령 모두에 `-f compose.camera.yaml`을 추가한다.

```bash
docker compose -f compose.yaml -f compose.watari.yaml config --quiet
docker compose -f compose.yaml -f compose.watari.yaml up -d --build --wait
```

첫 번째 카메라를 활성화하고, 같은 브리지에 연결된 Misa에서 `rtsp://ringo-01:8554/live/camera-1`을 입력한다. 읽기 전용 계정으로 첫 프레임을 확인하고, 잘못된 비밀번호와 다른 카메라 경로는 거부되는지 확인한다. 분석망에서 HTTP 관리·재생·내부 API에 접속할 수 없는지 확인한 뒤 Serve를 재개한다. 분석 컨테이너에 Serve 소켓이나 내부 API 소켓을 마운트하지 않는다.

## 선택적 UDP 탐색

탐색을 사용할 때는 위의 직접 기동 명령 대신 래퍼로 스택을 기동하고 [Misa 탐색 구성](https://github.com/taegyu-heo-bigstar/misa/blob/dev/docs/DISCOVERY.ko.md)의 두 프로젝트 연결 절차를 따른다. 기존 스택은 먼저 기존 옵션으로 내린다.

```bash
export RINGO_DISPLAY_NAME=현관
scripts/discovery-compose.sh -f compose.camera.yaml up -d --build
```

USB 장치를 연결하지 않는 환경은 `-f compose.camera.yaml`을 생략한다.

1. **Settings → Misa 탐색**에서 같은 전용망의 Misa 이름과 ID, 버전 및 규격을 확인한다.
2. Misa의 **실시간 스트림 → Ringo 자동 탐색**에서 Ringo ID를 확인한다. 사용자가 주소를 선택하고 읽기 전용 계정으로 연결을 검사해야 영상 요청이 시작된다. 현재 허용 경로는 `live/camera-1` 하나다.
3. 탐색 요청은 소유자와 기존 접근 정책을 적용한 `POST /api/v1/system/discovery`에서 처리한다. 이 분석 프로필에서는 자동 재시작 정책이 `no`로 바뀐다.

## 네트워크와 신뢰 범위

같은 PC의 Linux Docker Engine과 Docker Compose 2.36 이상을 사용한다. 기본 Ringo 실행에서는 탐색을 끈다. `scripts/discovery-compose.sh`는 내부 브리지 `watari-media`를 준비하며, 같은 이름의 외부 연결망이나 다른 드라이버가 있으면 중단한다. 탐색 전용 설정을 적용한 컨테이너에서만 `wtmedia0` 인터페이스를 사용한다. Docker의 포트 게시 설정에 UDP 포트를 추가하지 않는다.

- 화면에서 탐색을 누르면 동일한 임의 요청 ID로 두 번 질의한다. 응답 대기 시간은 각 450ms다. 응답은 요청한 주소와 포트에만 보낸다. 다른 서브넷의 응답, 오래된 요청 ID, 예상 밖의 필드나 512바이트 초과 패킷은 무시한다.
- 탐색 응답은 실행 중인 서비스의 자기 신고다. 운영자가 대상 ID와 주소를 대조하고, 읽기 전용 계정으로 연결해 첫 프레임을 확인한다. 표시 이름에 주소나 비밀 정보를 넣지 않는다. 영상, 키, 비밀번호, 토큰과 접속 URL은 UDP로 보내지 않는다. 내부 RTSP는 평문이다.
- 탐색 ID는 영문자로 시작하는 1~63자의 영문·숫자·하이픈으로 정한다. 대소문자만 다른 ID도 중복으로 취급한다. 표시 이름은 인쇄 가능한 48자 이내다.
- `WATARI_DISCOVERY=0`을 지정하고 같은 명령으로 다시 기동하면 탐색 송수신을 끈다. Ringo 단독으로 돌아가려면 해당 프로필에 사용한 명령으로 전체 스택을 내리고 기본 Compose로 다시 기동한다. 공유 브리지는 남겨둔다.

[탐색 패킷 형식](https://github.com/taegyu-heo-bigstar/watari/blob/dev/docs/DISCOVERY.ko.md)
