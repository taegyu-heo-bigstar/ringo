# Misa와 연결하기 · UDP 탐색

Watari가 없어도 Ringo와 Misa가 서로를 찾을 수 있다. 모바일 영상 재생은 기존 경로를 사용한다.

## Ringo 기동

기존 카메라, 소유자 인증과 HTTPS 설정을 준비한다. 저장소 루트에서 [전용 RTSP 안내](WATARI-INTEGRATION.md)에 따라 별도의 읽기 전용 계정과 저장소 밖의 설정 파일을 준비한다. 새 설정 파일을 만들 때만 다음 생성기를 실행한다. 기존 파일은 덮어쓰지 않는다.

```bash
export RINGO_ID=ringo-01 RINGO_DISPLAY_NAME=현관
export RINGO_RTSP_USER=misa_reader
read -r -s -p 'RTSP 비밀번호 32자 이상 ' RINGO_RTSP_PASSWORD
export RINGO_RTSP_PASSWORD
mkdir -p "$HOME/.config/ringo"
export RINGO_MANAGED_MTX_CONFIG="$HOME/.config/ringo/mediamtx-private.yml"
python3 scripts/make-watari-mediamtx-config.py "$RINGO_MANAGED_MTX_CONFIG"
unset RINGO_RTSP_PASSWORD
scripts/discovery-compose.sh -f compose.camera.yaml up -d --build
```

USB 장치를 연결하지 않는 환경은 `-f compose.camera.yaml`을 생략한다. 첫 번째 카메라를 활성화하고 [Misa 탐색 구성](https://github.com/taegyu-heo-bigstar/misa/blob/dev/docs/DISCOVERY.ko.md)을 시작한다.

1. **Settings → Misa 탐색**에서 같은 전용망의 Misa 이름과 ID, 버전 및 규격을 확인한다. 이 목록은 연결 여부를 나타내지 않는다.
2. Misa의 **실시간 스트림 → Ringo 자동 탐색**에서 Ringo ID를 확인한다. 사용자가 주소를 선택하고 읽기 전용 계정으로 연결을 검사해야 영상 요청이 시작된다. 현재 허용 경로는 `live/camera-1` 하나다.
3. 탐색 요청은 소유자와 기존 접근 정책을 적용한 `POST /api/v1/system/discovery`에서 처리한다. 관리용 Compose 설정을 함께 적용하면 게이트웨이와 백엔드의 자동 재시작 정책은 `no`가 된다.

## 네트워크와 신뢰 범위

같은 PC의 Linux Docker Engine과 Docker Compose 2.36 이상을 사용한다. 기본 실행에서는 탐색을 끈다. `scripts/discovery-compose.sh`가 내부 브리지 `watari-media`를 준비하고, 같은 이름의 외부 연결망이나 다른 드라이버가 있으면 중단한다. 네트워크는 여러 프로젝트가 공유하므로 종료 시 삭제하지 않는다. 탐색 전용 설정을 적용한 컨테이너에서만 `wtmedia0` 인터페이스를 사용한다. Docker의 포트 게시 설정에 UDP 포트를 추가하지 않는다.

- 화면에서 탐색을 누르면 동일한 임의 요청 ID로 두 번 질의한다. 응답 대기 시간은 각 450ms다. 응답은 요청한 주소와 포트에만 보낸다. 다른 서브넷의 응답, 오래된 요청 ID, 예상 밖의 필드나 512바이트 초과 패킷은 무시한다.
- 이 프로토콜은 실행 중인 서비스의 자기 신고를 전달한다. **응답은 신원 증명이나 영상 재생 보장이 아니다.** 표시 이름에 주소나 비밀 정보를 넣지 않는다. 영상, 키, 비밀번호, 토큰과 접속 URL은 UDP로 보내지 않는다. 전용망에는 신뢰하는 컨테이너만 연결한다. 내부 RTSP와 Eyes HTTP는 평문이다.
- 탐색 ID는 영문자로 시작하는 1~63자의 영문·숫자·하이픈으로 정한다. 대소문자만 다른 ID도 중복으로 취급한다. 표시 이름은 인쇄 가능한 48자 이내다. 이름과 ID는 서로 다른 항목이다.
- `WATARI_DISCOVERY=0`을 지정하고 같은 명령으로 다시 기동하면 탐색 송수신을 끈다. 미디어망과 RTSP 설정은 유지된다. 독립 실행으로 완전히 돌아가려면 같은 스크립트로 기존 구성을 내리고 기본 Compose로 다시 기동한다. 등록된 컨테이너를 재생성하기 전에 Watari에서 기존 Docker ID와 연결·격리 상태를 대조한다.

[패킷과 운영 규칙](https://github.com/taegyu-heo-bigstar/watari/blob/dev/docs/DISCOVERY.ko.md)
