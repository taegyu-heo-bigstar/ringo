# PC의 USB 카메라에서 모바일 기기까지

**Ringo의 목표는 사용자가 신뢰하는 PC의 USB 카메라 영상을 허가된 모바일 기기에서 기밀성과 무결성을 유지하며 실시간으로 보는 것이다.** PC에서 직접 보는 기능도 지원한다. Misa와 Watari를 추가할 때는 같은 PC에서 실행한다.

이 문서는 현재 동작과 후속 설계를 구분한다. 제품 버전은 [VERSION](../VERSION)을 따른다.

## 실행 방식

| 구성 | 영상 경로 | 준비 사항 |
|---|---|---|
| Ringo 단독 | USB 카메라 → FFmpeg → MediaMTX → 게이트웨이 → 모바일 브라우저 | PC와 모바일의 Tailscale, Serve HTTPS, 소유자와 공개 원점 설정 |
| Ringo + Misa | 기존 재생 경로를 유지하고 MediaMTX에서 Misa로 별도 전달 | PC 안의 전용 네트워크, 읽기 전용 RTSP 계정, Misa의 입력 URI와 로컬 모델 |
| Ringo + Misa + Watari | Watari가 등록 대상과 연결을 관리하고 Misa가 같은 PC의 Eyes에 검출을 요청 | Ringo 게이트웨이와 Misa, Eyes의 정확한 컨테이너 ID 및 관리 설정 |

기본 Compose에서 RTSP는 게이트웨이 네트워크 네임스페이스의 루프백에만 바인딩된다. 두 프로젝트를 각각 기본 설정으로 올리면 서로 연결되지 않는다. Watari 없이 연동할 때도 [사설 RTSP 설정](WATARI-INTEGRATION.md)을 사용해 Misa가 같은 전용 네트워크에서 읽을 수 있게 한다. 일반 Misa는 로컬 모델을 쓸 수 있다. 이 경우 Watari의 관리 설정 파일이나 공유 Eyes가 필요하지 않다.

## 보호 범위와 운영 원칙

1. **모바일 접속** — 기본 원격 경로는 Tailscale과 Serve HTTPS다. 소유자 로그인 및 요청 출처를 확인한다. 로컬 개발 모드는 외부에 노출하지 않는다. 호스트에 게시하는 기본 웹 포트는 루프백으로 제한한다.
2. **추가 기기 인증** — QR 등록과 AES-256-GCM HLS는 실험 기능이며 기본값은 OFF다. REQUIRED 구성에서 평문 재생으로 우회하지 않는다. 브라우저 기기 키를 철회하는 절차와 Tailnet 기기 접근 권한을 회수하는 절차를 구분한다. [암호화 안내](guides/crypto.ko.md)와 [위협 모델](CRYPTO.md)을 참고한다.
3. **내부 분석** — 관리용 RTSP와 Eyes의 HTTP는 신뢰하는 단일 PC 안에서만 사용한다. 전송 내용은 이 구간에서 평문이다. 네트워크 참여 컨테이너를 제한하고 RTSP와 Eyes를 호스트 외부에 공개하지 않는다. Ringo의 HLS 암호화는 Misa의 파일이나 외부 분석 요청에 적용되지 않는다.
4. **저장과 이력** — 기본 MediaMTX 녹화는 꺼져 있다. Ringo의 Death Note는 재생 세션의 추정 이력이다. 테마상의 사인과 실제 종료 사유를 구분한다. 관리 명령과 승인 이력은 Watari가 별도로 기록한다.

## 운영자가 확인할 사항

- 카메라를 등록하고 허가된 모바일 기기에서 첫 프레임과 연속 재생을 확인한다. 다른 계정의 요청은 거부돼야 한다. 실험 기능 사용 시에는 등록, 재생, 기기 철회 후 재접속도 확인한다.
- Misa나 Watari를 중지해도 원본 영상 재생이 유지되는지 확인한다. 관리 서비스 중단과 카메라 중단을 구분한다.
- 게이트웨이의 상태가 종료로 바뀌어도 백엔드와 MediaMTX의 종료는 보장되지 않는다. 현재 Watari의 Ringo 제어 범위는 게이트웨이 한 개다. 전체 종료가 필요하면 해당 Compose 프로젝트의 상태와 카메라 점유 해제를 별도로 확인한다.

## 후속 설계

- 현재 관리형 읽기 경로는 `live/camera-1`이다. 하나의 Ringo에서 카메라 여러 개를 선택하려면 인스턴스 ID와 소스 ID를 구분하고 읽기 권한, Misa 입력, 연결 확인 지문을 함께 확장한다.
- 분석 영상을 모바일에 제공할 때도 인증된 Ringo 재생 경로를 거치도록 설계한다. 현재 Misa의 처리 결과가 자동으로 다시 게시되지는 않는다.
- 서비스 전체 격리는 구성원별 ID와 영향받는 스트림을 확인하고 일부만 종료된 경우를 결과에 표시한다.

[설치](guides/installation.ko.md) · [운영](guides/operation.ko.md) · [Misa 분석 설계](https://github.com/taegyu-heo-bigstar/misa/blob/dev/docs/SINGLE-HOST.ko.md) · [Watari 운영 설계](https://github.com/taegyu-heo-bigstar/watari/blob/dev/docs/SINGLE-HOST.ko.md)
