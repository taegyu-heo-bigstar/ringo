# 네이티브 설치 및 운영 (Docker 대체 경로)

[English](native.en.md) | **한국어**

> L、知っているか？ 死神はリンゴしか食べない。
>
> 이제 당신만의 노트를 통해 사신을 지켜볼 수 있다.

PC와 모바일에서 개인 카메라의 실시간 영상을 안전하게 확인하는 개인정보 보호 중심의 경량 자체 호스팅 시스템.

**버전: 0.0.2 · 개발 프리뷰**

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

관리 API는 영상 데이터를 중계하지 않는다. 상세 설계는 [SDS](../SDS.md)를 참조한다.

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

## 원격 접근 (배포 체크리스트, 통합 시험 미수행)

- 로컬 개발 모드 및 테스트 영상 소스를 비활성화한다. SNR_OWNER_LOGIN에 정확한 Tailscale 로그인 계정을 지정하고 SNR_PUBLIC_ORIGIN에 HTTPS Serve URL을 지정한다.
- API, Nginx, MediaMTX의 HTTP 및 RTSP 리스너를 루프백에 유지한다. Uvicorn은 단일 워커와 --no-proxy-headers 옵션으로 실행한다. 해당 포트를 외부에 공개하지 않는다.
- Tailscale Grants를 설정하여 승인된 기기로 접근을 제한하고 지나치게 광범위한 허용 규칙을 제거한다. IPv4/IPv6 방화벽의 외부 노출 여부를 확인한다.
- 접근 정책을 확인한 후에만 `tailscale serve --bg http://127.0.0.1:8080`을 사용한다. Funnel은 활성화하지 않는다.
- Nginx는 Serve의 사용자 식별 헤더를 FastAPI에 전달한다. 로컬 Host는 신뢰할 수 있다고 가정한다. 원격 배포 전에 비인가 접근 및 헤더 위조 방지 시험을 수행한다.
- 원본 전달 IP 헤더는 기본적으로 신뢰하지 않으며, 확인할 수 없는 IP와 기기 정보는 미확인 값으로 기록한다.
- WebRTC는 기본적으로 비활성화되어 있다. 활성화하려면 Tailnet 전용 ICE 리스너 및 주소, 방화벽, WHEP 프록시 호환성을 검증해야 한다. 기본 구성에서 네이티브 RTSP는 루프백 전용이다.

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
