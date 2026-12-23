# ringo

[English](readme.en.md) | **한국어**

> L、知っているか？ 死神はリンゴしか食べない。
>
> 이제 당신만의 노트를 통해 사신을 지켜볼 수 있다.

PC와 모바일에서 개인 카메라의 실시간 영상을 확인하는 개인정보 보호 중심의 경량 자체 호스팅 시스템.

**버전: 0.0.2 · 개발 프리뷰**

[모바일 영상 기밀성과 단일 PC 연동 설계](docs/SINGLE-HOST.ko.md)

## 주요 기능

- Monitor: HLS/LL-HLS 기반 브라우저 실시간 영상 재생.
- Shinigami (Camera): 카메라 등록, 설정, 활성화 및 비활성화.
- Death Note (Playback History): SQLite 기반 재생 세션 추정 기록. 사인은 Heart Attack.
- PC와 모바일에서 동일한 반응형 웹/PWA 사용.
- Diagnostics: 장애 코드·로컬 이력 및 제한된 카메라 자동 복구.
- Docker Compose 기반 배포, 로컬 리소스, 클라우드 영상 저장 미사용.
- Host 및 외부 단말의 Tailscale과 Serve 기반 HTTPS 접근.
- WebRTC/WHEP는 실험적 구현이며 기본 비활성화. 독립 QR 기기 인증 및 AES-256-GCM HLS는 실험적 구현이며 기본 OFF. [실험 사용 가이드](docs/guides/crypto.ko.md).

## 아키텍처

영상: Camera → FFmpeg(백엔드 컨테이너) → MediaMTX → Nginx Gateway → Browser

제어: Browser → Tailscale Serve(Host) → Nginx → FastAPI → SQLite

컨테이너 3개가 전용 네트워크 네임스페이스를 공유하며 Host의 루프백 TCP 8080만 게시한다. SQLite 및 영상 수집 로그는 Named Volume에 저장한다. [SDS](docs/SDS.md) 참조.

## 빠른 시작 (로컬 합성 영상 시험 전용)

필수: Git, Docker Engine 28 이상 또는 최신 Docker Desktop(Linux containers), Docker Compose v2(2.20 이상 권장). Host에 Python, Node.js, FFmpeg, Nginx를 별도 설치할 필요가 없다.

```bash
git clone -b dev https://github.com/taegyu-heo-bigstar/ringo.git
cd ringo
cp .env.example .env
```

PowerShell에서는 cp 대신 `Copy-Item .env.example .env`를 사용한다. .env에서 다음 두 설정을 명시적으로 변경한다.

```dotenv
SNR_LOCAL_DEV=1
SNR_ENABLE_TEST_SOURCE=1
```

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

http://127.0.0.1:8080에 접속한다. Shinigami (Camera)의 Summon (Add Camera)에서 합성 영상 소스를 등록하고 Monitor에서 선택 후 Play를 누른다.

**로컬 개발 모드를 Tailscale Serve 또는 외부 네트워크에 노출하지 않는다.** 종료 명령은 `docker compose down`이며 데이터는 유지된다.

## 설치 및 운영 가이드

| 항목 | 문서 |
|---|---|
| Docker 설치, 초기 실행, Linux 카메라 매핑, Windows 제약 | [설치 가이드](docs/guides/installation.ko.md) |
| Tailscale 원격 접근, 시작·종료, 로그, 백업, 시험 | [운영 가이드](docs/guides/operation.ko.md) |
| 네이티브 설치(Windows DirectShow 대안 포함) | [네이티브 가이드](docs/guides/native.ko.md) |

Linux의 rootful Docker에서는 compose.camera.yaml로 V4L2 카메라를 명시적으로 매핑한다. Windows Docker Desktop의 Linux 컨테이너에는 네이티브 DirectShow 장치가 자동 전달되지 않는다. USB/IP가 검증되기 전에는 합성 영상 또는 네이티브 실행 경로를 사용한다. 원격 PC/모바일에는 브라우저와 Tailscale만 필요하다.

## 저장소 구조

| 경로 | 책임 |
|---|---|
| apps/server/ | FastAPI 서버, 독립 Dockerfile 및 pytest |
| apps/client/ | PC/모바일 공통 웹/PWA, 독립 Dockerfile 및 Node 시험 |
| contracts/ | API 경로/응답 코드 계약, 공통 장애 카탈로그 |
| infrastructure/ | Nginx, MediaMTX 설정 |
| deployment/docker/ | 컨테이너 실행 진입점 |
| tests/integration/ | 합성 영상 HTTP 통합 검증 |

빌드: `docker compose build backend`, `docker compose build gateway`. 두 이미지는 상대 애플리케이션 소스를 빌드하지 않는다. 기존 통합 실행 명령은 동일하다. 상세: [DEPLOYMENT](docs/DEPLOYMENT.md).

## 개발 및 시험

```bash
docker compose --profile test run --build --rm --no-deps test
```

모의 카메라 기반 백엔드 시험을 실행하는 명령이다. 실제 브라우저·카메라·Tailnet 통합 동작은 별도 검증해야 한다. 원격 CI에서 기존 Docker 빌드 및 OFF 프로파일의 HTTP 통합 시험을 통과했다. 실제 기기 검증 및 독립 보안 심사는 별도 필요하다.

## 설계 문서

[SRS](docs/SRS.md) · [FDS](docs/FDS.md) · [SDS](docs/SDS.md) · [ERD](docs/ERD.md) · [UID](docs/UID.md) · [암호화 설계서](docs/CRYPTO.md) · [장애 관리](docs/FAULTS.md)

## 제한 사항

기본 컨테이너 프로파일은 CPU H.264 인코딩 및 LL-HLS를 사용한다. WebRTC, 외부 RTSP/UDP, GPU 가속, 카메라 지원 기능 탐색, 정확한 접속 IP/기기 매핑, 고급 네트워크·장치 진단, 독립 암호화의 실기기 호환성 및 운영 보안 검증은 미완료다. 세션 이력은 클라이언트 보고 기반 재생 추정이며 완전한 접근 감사 로그가 아니다.

## 라이선스

[MIT](LICENSE). 서드파티 구성 요소는 각각의 라이선스를 따른다.

## Tailscale 권장 버전

v1.106 이상 최신 안정 버전을 권장한다. 애플리케이션 자체의 최소 지원 버전 제한, 버전 조회 및 경고 기능은 두지 않는다. 실제 PQC 키 교환 여부는 별도 검증이 필요하다.

[Stabilization / 안정화](docs/TEST-PLAN.md) · [Known issues](docs/KNOWN-ISSUES.md)
