# 네이티브 설치 및 운영 (Docker 대체 경로)

[English](native.en.md) | **한국어**

> L、知っているか？ 死神はリンゴしか食べない。
>
> 이제 당신만의 노트를 통해 사신을 지켜볼 수 있다.

PC와 모바일에서 개인 카메라의 실시간 영상을 안전하게 확인하는 개인정보 보호 중심의 경량 자체 호스팅 시스템.

**버전 0.0.3 · 개발 프리뷰**

Docker Compose를 기본 배포 경로로 사용한다. 본 문서는 Windows 카메라 직접 연결 및 수동 개발을 위한 네이티브 대체 경로다. [Docker 설치 가이드](installation.ko.md)를 참조한다.

## 주요 기능

- Monitor: HLS/LL-HLS를 이용한 브라우저 기반 실시간 영상 재생.
- Shinigami: 카메라 등록, 설정, 활성화 및 비활성화.
- Death Note (Playback History): SQLite 기반 영상 재생 세션 이력. 사인은 Heart Attack.
- 로컬 PWA 리소스, Tailscale 접근, 클라우드 영상 저장 미사용.
- WebRTC/WHEP 어댑터는 실험적 구현이며 기본적으로 비활성화되어 있다.
- 독립 암호화는 Docker/Linux 실험 프로파일에 구현되어 있다. 본 네이티브 가이드는 기본 OFF 모드만 다룬다.

## 아키텍처

영상: Camera → FFmpeg → MediaMTX → Browser Player

제어: Browser → Tailscale Serve → Nginx → FastAPI → SQLite

FastAPI는 HLS 응답마다 접근 권한을 확인한다. 상세 설계는 [SDS](../SDS.md)를 참조한다.

## 로컬 개발 환경

필수 구성 요소: Python 3.11 이상, Node.js/npm(리소스 준비용), libx264를 지원하는 FFmpeg, MediaMTX 1.22.x, auth_request 모듈을 지원하는 Nginx. 초기 카메라 장치 탐색 대상은 Linux와 Windows이며, 실제 하드웨어 호환성은 아직 검증되지 않았다.

리포지토리 루트에서 실행한다.

```bash
git clone -b dev https://github.com/taegyu-heo-bigstar/ringo.git
cd ringo
python -m venv .venv
source .venv/bin/activate
python -m pip install -r apps/server/requirements-dev.txt
npm install --prefix apps/client
python apps/client/scripts/build.py --prepare-runtime
```

Windows PowerShell에서는 `.venv\Scripts\Activate.ps1`로 가상 환경을 활성화하거나 가상 환경의 Python을 직접 사용한다.

첫 번째 터미널에서 MediaMTX를 실행한다.

```bash
mediamtx infrastructure/mediamtx/mediamtx.yml
```

다른 터미널에서 API를 실행한다(로컬 개발 전용).

```bash
SNR_LOCAL_DEV=1 SNR_ENABLE_TEST_SOURCE=1 python -m uvicorn snr_server.main:app --app-dir apps/server/src --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers
```

PowerShell에서 실행하는 경우:

```powershell
$env:SNR_LOCAL_DEV="1"
$env:SNR_ENABLE_TEST_SOURCE="1"
python -m uvicorn snr_server.main:app --app-dir apps/server/src --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers
```

리포지토리를 Nginx의 prefix로 지정하여 실행한다(구분자로 끝나는 절대 경로).

```bash
nginx -p "$PWD/" -c infrastructure/nginx/nginx.conf -t
nginx -p "$PWD/" -c infrastructure/nginx/nginx.conf
```

PowerShell: `nginx -p "$($PWD.Path)/" -c infrastructure/nginx/nginx.conf`.

http://127.0.0.1:8080에 접속한다. Shinigami (Camera)의 Summon (Add Camera)에서 합성 테스트 영상 소스 또는 사용 가능한 카메라를 등록하고, Monitor에서 선택한 후 Play를 누른다. 기본 LL-HLS는 잠정 프로파일이다. Nginx는 동일한 prefix에 `-s stop` 옵션을 사용하여 종료하고, Uvicorn과 MediaMTX는 각 터미널에서 종료한다. 런타임 파일은 Git 관리 대상에서 제외된다.

**로컬 개발 인스턴스를 네트워크에 노출하거나 SNR_LOCAL_DEV=1 상태에서 Tailscale Serve를 사용하지 않는다.**

## Linux 원격 접근

[Serve가 Unix 소켓을 지원하는](https://github.com/tailscale/tailscale/blob/main/ipn/ipnlocal/serve.go) 전용 Linux 호스트에서 진행한다. [원격 접근 절차](operation.ko.md)에 따라 Tailnet Grants, 방화벽과 HTTPS를 확인하고 해당 Ringo 경로만 중지한다. 다른 Serve 경로는 보존한다. 로컬 개발 서버를 먼저 종료하고 Docker 배포와 경로·프로세스를 공유하지 않는다.

관리자는 부팅할 때마다 신뢰할 수 있는 상위 경로 아래에 소켓 디렉터리를 만든다. 예시에서는 root 권한이 없는 전용 사용자와 그룹 `ringo`를 사용한다. 이 계정과 파일은 승인된 운영자만 관리한다. 같은 계정이나 root로 실행되는 프로세스는 두 소켓에 모두 접근할 수 있다.

```bash
sudo install -d -o root -g root -m 0711 /run/ringo-serve
sudo install -d -o ringo -g ringo -m 0700 /run/ringo-serve/private /run/ringo-api
```

MediaMTX는 `MTX_HLSVARIANT=fmp4`로 루프백에서 실행한다. 두 서비스의 비공개 환경에서 `MTX_HLSCDNSECRET`과 `SNR_HLS_CDN_SECRET`에 같은 내부 자격을 공급한다. 생성·입력 방법은 [암호화 안내](crypto.ko.md)를 따른다. 준비한 저장소에서 `ringo` 계정으로 가상 환경을 활성화하고 Uvicorn을 시작한다. 로그인과 HTTPS 원점은 실제 값으로 교체한다.

```bash
export SNR_LOCAL_DEV=0 SNR_ENABLE_TEST_SOURCE=0
export SNR_OWNER_LOGIN=your-login@example.com
export SNR_PUBLIC_ORIGIN=https://your-host.your-tailnet.ts.net
export SNR_CRYPTO_MODE=REQUIRED SNR_CRYPTO_EXPERIMENTAL=1 SNR_HLS_PROTOCOL=HLS
python -m uvicorn snr_server.main:app --app-dir apps/server/src --uds /run/ringo-api/api.sock --workers 1 --no-proxy-headers
```

같은 서비스 계정의 다른 터미널에서 원격용 Nginx 설정을 사용한다. 로컬용 `nginx.conf`는 개발용 루프백 TCP를 사용하며 신원 헤더를 인증 정보로 전달하지 않는다.

```bash
nginx -p "$PWD/" -c infrastructure/nginx/nginx.serve.conf -t
nginx -p "$PWD/" -c infrastructure/nginx/nginx.serve.conf
test -S /run/ringo-api/api.sock && test -S /run/ringo-serve/private/ingress.sock
```

모든 검사가 통과한 뒤에만 관리자 터미널에서 전용 소켓을 Serve에 연결한다. Unix 소켓 연결을 지원하지 않으면 원격 접근을 닫아 둔다. TCP 8080을 Serve로 공개하거나 Funnel을 켜지 않는다.

```bash
sudo tailscale serve --bg unix:/run/ringo-serve/private/ingress.sock
tailscale serve status
```

[Serve는 클라이언트가 보낸 신원 헤더를 제거한다](https://tailscale.com/docs/features/tailscale-serve). Nginx는 전용 수신 소켓에서만 검증한 로그인 값을 받아 API 소켓으로 FastAPI에 전달한다. MediaMTX 포트는 공개하지 않는다. 승인된 단말의 HTTPS 재생을 확인하고 다른 계정, TCP 직접 요청, 위조한 신원 헤더로 접근할 수 없는지 검사한다. 실기기 인수는 대기 중이다.

## 테스트

```bash
python -m pytest apps/server -q
```

테스트는 모의 영상 수집 장치를 사용하므로 실제 카메라, 브라우저, Tailscale 및 MediaMTX 통합 동작을 입증하지 않는다. 이번 개발 프리뷰의 테스트 실행 결과는 아직 확인되지 않았다.

## 설계 문서

[요구사항 명세서(SRS)](../SRS.md) · [기능 정의서(FDS)](../FDS.md) · [소프트웨어 설계 명세서(SDS)](../SDS.md) · [데이터베이스 관계 설계서(ERD)](../ERD.md) · [화면 정의서(UID)](../UID.md) · [암호화 설계서](../CRYPTO.md)

## 제한 사항

초기 구현 단계다. 운영체제별 카메라 지원 기능 탐색, 신뢰할 수 있는 IP 및 기기 식별 정보 매핑, 전체 프로토콜 벤치마크, 시스템 진단, 완전한 재생 복구 및 독립 미디어 암호화는 후속 과제로 남아 있다. 세션 이력은 클라이언트 보고를 기반으로 추정한 재생 기록이며 모든 미디어 접근에 대한 완전한 감사 로그가 아니다. 운영 환경의 보안 검증은 아직 수행하지 않았다.

## 라이선스

[MIT](../../LICENSE). 서드파티 구성 요소에는 각각의 라이선스가 적용된다.
