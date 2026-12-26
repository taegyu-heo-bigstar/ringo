# Ringo 카메라 영상 전송 보안 평가

> **민감한 영상의 상시 원격 전송은 보류할 것을 권고한다.** 신뢰하는 PC에서 승인된 단말로 영상을 보내는 구조는 갖췄다. 우선 시청 단말에 부여하는 관리 권한을 줄이고, 영상이 평문으로 처리되는 구간을 줄이며 장기 키를 격리해야 한다.

[taegyu-heo-bigstar/ringo](https://github.com/taegyu-heo-bigstar/ringo) · [dev / abd5e57](https://github.com/taegyu-heo-bigstar/ringo/tree/abd5e57db7b60063831b6d6f59ea36610edc0f9e) · 0.0.3 개발 프리뷰

### 판단의 기준

[main / 16fad5d](https://github.com/taegyu-heo-bigstar/ringo/tree/16fad5d09cb40851b41d109d54910318a640c6a9)에는 README와 라이선스만 있다. 구현이 있는 dev에서 단일 소유자가 USB 카메라 여러 대 중 한 대를 승인된 PC 또는 모바일에서 보는 상황을 평가했다. 호스트 관리자와 최종 재생 단말은 신뢰하며, 분실한 단말과 선택적 분석 서비스의 접근 범위를 최소화하는 것을 목표로 삼았다.

| 평가 영역 | 현재 판정 | 가장 중요한 근거와 조치 |
| --- | --- | --- |
| 영상 기밀성 | 조건부 충족 | 기본 원격 경로는 HTTPS와 사설망을 쓴다. 추가 암호화도 MediaMTX 뒤에서 시작하므로 평문 처리자를 제한해야 한다. |
| 권한 탈취 | 영향 범위 큼 | 시청 단말도 카메라 중지와 Windows 송출 자격 재발급이 가능하다. 시청과 관리를 분리한다. |
| 양자내성 | 확인 불가 | 정책 응답은 UNKNOWN이다. 전송 경로별 실제 키 교환과 인증·배포 서명의 전환 계획을 확인한다. |
| 의존성 제거 | 일부 자립 | 영상 처리와 웹 자산은 로컬이다. 원격 신원은 Serve에, 신규 빌드는 외부 저장소에 의존한다. |
| 시스템 가용성 | 부분 복구 | 제한된 자동 복구가 있다. 설정 불일치와 인증 만료, 저장 공간 부족, 선택 기능 중단 시 재생을 따로 검증한다. |

**유지할 보호 조치**  기본 루프백 게시, 녹화 비활성화, 로컬 웹 자산과 캐시 금지, REQUIRED의 로컬 등록 승인과 재전송 거부, 암호화 직전 기기 철회 재확인, 평문 대체 재생 차단은 유지한다.

### 우선순위와 적용 범위

**P0**는 민감한 영상이나 해당 선택 기능을 사용하기 전의 조치다. **P1**은 상시 운영 전, **P2**는 유지보수·확장을 위한 개선이다. 제안한 우선순위는 운영 판단용이며 실제 침해 발생이나 공격 성공을 의미하지 않는다.

> **검증 요약**  로컬 테스트 33건이 통과했다. 합성 영상 재생은 직전 코드 커밋의 CI에서 확인했다. 실물 카메라, 모바일·Tailnet, 장시간 부하와 복구 시간은 미측정이다.

근거　[docs/SRS.md 9-18](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/SRS.md#L9-L18) · [docs/SINGLE-HOST.ko.md 1-22](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/SINGLE-HOST.ko.md#L1-L22) · [docs/THREAT-MODEL.md 1-4](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/THREAT-MODEL.md#L1-L4) · [VERSION 1](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/VERSION#L1)

## 2. 영상 기밀성 · 평문 영상은 어디까지 전달되는가

> 기준은 **어느 구성 요소가 실제 영상 바이트를 읽을 수 있는가**다. 서버 측 녹화는 기본적으로 꺼져 있다. 전송 중 암호화와 캡처 장치·메모리·관리자에 대한 신뢰는 각각 따로 판단해야 한다.

| 경로 | 영상 처리 방식 | 신뢰해야 하는 대상 |
| --- | --- | --- |
| 공통 수집 | USB → FFmpeg → 로컬 RTSP/TCP → MediaMTX | 캡처 프로세스와 미디어 서버가 압축 영상을 읽는다. 기본 RTSP와 내부 HLS는 평문이다. |
| 원격 OFF | MediaMTX → Nginx → Serve → 브라우저 | PC 내부 게이트웨이와 HTTPS 종료 지점에서도 평문을 처리한다. 외부 전송은 Tailnet과 HTTPS로 보호한다. |
| 원격 REQUIRED | MediaMTX → FastAPI에서 암호화 → Nginx → Serve → 브라우저에서 복호화 | FastAPI까지 평문이다. 이후 재생목록·초기화 파일·세그먼트는 암호문이다. 제어 API는 HTTPS에 의존한다. |
| 분석 연동 시 | MediaMTX → 전용 브리지 → Misa | 별도 읽기 계정으로 camera-1을 제공한다. 이 경로와 후속 분석 파일에는 HLS 암호화가 적용되지 않는다. |

근거　[apps/server/src/snr_server/infrastructure/capture.py 55-79](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/capture.py#L55-L79) · [infrastructure/mediamtx/mediamtx.yml 9-39](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/infrastructure/mediamtx/mediamtx.yml#L9-L39) · [apps/server/src/snr_server/api/crypto_routes.py 57-86](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/api/crypto_routes.py#L57-L86) · [apps/client/src/crypto/hls-loader.js 31-49](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/client/src/crypto/hls-loader.js#L31-L49) · [scripts/make-watari-mediamtx-config.py 14-24](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/scripts/make-watari-mediamtx-config.py#L14-L24)

### C1 · P0 · 민감한 영상에 적용할 보안 정책을 명시한다

- **문제·원인**　기본값 OFF는 앱의 기기 인증과 영상 암호화를 함께 끈다. 운영자가 원격 소유자와 HTTPS 주소만 지정해도 이 상태로 시작할 수 있다. 네트워크 보호와 별도의 기기 승인이 필요한 환경에서는 요구 수준에 미달한다.
- **해결**　개발·일반 원격·고기밀 구성을 구분한다. 고기밀 구성은 로컬 개발·시험 소스와 OFF를 거부한다. 실험 기능은 독립 검토와 실기기 검증을 통과한 뒤에만 운영에 채택한다.
- **검증**　신규 브라우저와 이미 등록한 브라우저 모두에서 정책 누락·일반 HLS 전환·미지원 재생을 거부한다.

근거　[.env.example 1-20](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/.env.example#L1-L20) · [apps/server/src/snr_server/settings.py 47-60](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/settings.py#L47-L60) · [apps/server/src/snr_server/api/routes.py 65-89](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/api/routes.py#L65-L89) · [apps/client/src/views/enrollment.js 48-61](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/client/src/views/enrollment.js#L48-L61) · [apps/client/src/players/hls-player.js 5-19](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/client/src/players/hls-player.js#L5-L19)

### C2 · P0 · 평문 처리자와 클라이언트 배포자를 제한한다

- **문제·원인**　웹 코드를 보낸 서버는 복호화 동작에도 영향을 줄 수 있다. 추출 불가 키와 CSP는 동일 출처의 코드가 키를 사용하는 것까지 막지 못한다. 분석을 켜면 평문 수신자가 추가된다.
- **해결**　불필요한 분석 경로를 끄고 허용된 수신자만 연결한다. 다른 호스트로 확장할 때는 인증된 암호화 전송을 적용한다. 중계자를 신뢰할 수 없다면 독립 서명·배포한 클라이언트와 캡처 측 암호화, 암호문을 전달할 수 있는 미디어 경로를 함께 설계한다.
- **검증**　각 구성에서 평문을 볼 수 있는 프로세스를 목록과 대조한다. 신뢰 대상에서 제외한 중계자는 복호화 키나 클라이언트 교체 권한을 갖지 않아야 한다.

근거　[docs/CRYPTO.md 129-139](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/CRYPTO.md#L129-L139) · [apps/client/src/crypto/keys.js 27-36](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/client/src/crypto/keys.js#L27-L36) · [apps/client/src/crypto/keys.js 46-67](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/client/src/crypto/keys.js#L46-L67) · [docs/SINGLE-HOST.ko.md 19-22](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/SINGLE-HOST.ko.md#L19-L22)

## 3. 권한 탈취 · 시청 단말을 잃어버려도 관리 권한을 지키려면

> 단일 사용자여도 휴대폰과 관리용 PC의 권한은 다르게 줄 수 있다. 설계 목표는 **승인된 단말 하나를 분실해도 다른 카메라의 설정과 송출 자격을 지키는 것**이다.

### A1 · P0 · 신원 정보를 전달하는 경로를 격리한다

- **문제·원인**　기본 호스트 게시 주소는 127.0.0.1이다. Docker 내부 Nginx는 모든 인터페이스에서 수신하며 Serve의 로그인 헤더를 전달한다. 백엔드가 확인하는 로컬 접속자는 Nginx다. 호스트의 다른 프로세스와 Watari 공유 브리지 참여자까지 신뢰 범위가 넓어질 수 있다.
- **해결**　신뢰 프록시만 게이트웨이에 접속하게 전용 소켓이나 방화벽을 적용한다. 프록시에서 외부 신원 헤더를 제거하고 검증한 값만 전달한다. 분석망에는 전용 RTSP 중계만 연결하고 HTTP 관리 경로를 분리한다.
- **검증**　운영 경로에서 승인된 Serve 요청만 허용한다. 공유 브리지에서는 관리·재생 HTTP에 접근할 수 없어야 한다. 실제 외부 노출 여부는 배포망에서 따로 확인한다.

근거　[compose.yaml 9-15](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/compose.yaml#L9-L15) · [compose.watari.yaml 4-17](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/compose.watari.yaml#L4-L17) · [infrastructure/nginx/nginx.docker.conf 19-55](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/infrastructure/nginx/nginx.docker.conf#L19-L55) · [apps/server/src/snr_server/api/security.py 17-47](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/api/security.py#L17-L47) · [docs/guides/operation.ko.md 51-56](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/guides/operation.ko.md#L51-L56)

### A2 · P0 · 카메라별 시청 권한과 관리 권한을 분리한다

- **문제·원인**　소유자 검사와 기기 세션 검사는 있지만, 시청 전용 역할과 카메라별 허용 목록은 없다. REQUIRED의 영상 요청에는 별도 증명이 필요하다. 관리 API는 소유자 확인 후 기기 세션 토큰으로 설정 변경·비활성화·이력 조회·Windows 송출 자격 재발급까지 처리한다.
- **해결**　신규 단말은 명시적으로 허용한 카메라만 시청하게 한다. 설정·중지·이력·자격 발급을 서버에서 별도 인가하고, 민감한 변경은 로컬 승인 또는 사용자 확인을 요구하는 WebAuthn 재인증을 거친다.
- **검증**　관리자와 서로 다른 시청 단말 2대로 목록·일반 HLS·암호화 HLS·관리 API의 권한을 대조한다. 거부된 요청은 DB와 송출 상태를 바꾸지 않아야 한다.

근거　[apps/server/src/snr_server/api/routes.py 10-35](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/api/routes.py#L10-L35) · [apps/server/src/snr_server/api/crypto_routes.py 57-75](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/api/crypto_routes.py#L57-L75) · [apps/server/src/snr_server/application/cameras.py 132-144](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/application/cameras.py#L132-L144) · [apps/server/src/snr_server/application/crypto_sessions.py 94-123](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/application/crypto_sessions.py#L94-L123) · [apps/server/src/snr_server/application/sessions.py 71-101](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/application/sessions.py#L71-L101)

### A3 · P0 · 기기 분실 시 회수 절차를 하나로 묶는다

- **문제·원인**　브라우저 키 삭제, 앱 기기 철회, Tailnet 기기 제거는 별도 동작이다. OFF에서는 앱 기기 철회 자체가 적용되지 않는다. 이미 전달한 영상은 회수할 수 없다.
- **해결**　단말별 Tailnet ID와 앱 기기 ID의 대응을 관리한다. 분실 시 네트워크 접근 차단, 앱 기기·활성 세션 철회, 영향받은 송출 자격 교체와 결과 확인을 한 절차로 운영한다.
- **검증**　철회한 단말의 신규 인증과 후속 영상·제어 요청이 거부되고 다른 단말의 재생은 유지돼야 한다.

근거　[apps/client/src/views/enrollment.js 74-78](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/client/src/views/enrollment.js#L74-L78) · [apps/server/src/snr_server/application/crypto_sessions.py 99-113](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/application/crypto_sessions.py#L99-L113) · [apps/server/src/snr_server/application/crypto_sessions.py 133-153](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/application/crypto_sessions.py#L133-L153) · [docs/guides/crypto.ko.md 48-63](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/guides/crypto.ko.md#L48-L63)

## 4. 키와 실행 권한 · 장기 키와 송출 비밀번호를 분리해 보호한다

> Ringo는 기기별 32바이트 사전 공유 키(PSK), MediaMTX 내부 HLS 자격, 카메라별 Windows 송출 비밀번호를 서로 다른 용도로 쓴다. **교체와 폐기 범위도 각각 관리해야 한다.**

### K1 · P0 · 등록용 QR과 장기 자격의 수명을 분리한다

- **문제·원인**　QR에 장기 PSK 원문이 포함된다. 60초는 등록 유효시간이며 승인하면 만료 필드가 제거된다. 서버는 디렉터리 0700, 파일 0600과 원자적 저장을 적용하지만 키는 JSON에 평문으로 남는다. 승인 전 복사된 QR과 장기 백업도 민감하다.
- **해결**　QR에는 한 번만 쓰는 등록 정보만 남기고, 검토된 등록 절차로 기기 고유 자격을 발급한다. 서버는 OS 키 저장소나 TPM으로 보호한 별도 키로 장기 키를 감싸고, 원본과 백업을 암호화한다. 만료·재등록·교체·폐기 정책과 복구 책임자를 정한다.
- **검증**　QR 만료·등록 후 재사용이 거부되고 백업 또는 키 볼륨만으로 장기 비밀을 읽을 수 없어야 한다. 교체 전 자격과 기존 세션은 폐기 후 거부한다.

근거　[apps/server/src/snr_server/infrastructure/crypto/key_store.py 17-23](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/crypto/key_store.py#L17-L23) · [apps/server/src/snr_server/infrastructure/crypto/key_store.py 60-95](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/crypto/key_store.py#L60-L95) · [apps/server/src/snr_server/infrastructure/crypto/key_store.py 115-130](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/crypto/key_store.py#L115-L130) · [apps/server/src/snr_server/infrastructure/crypto/local_admin.py 21-34](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/crypto/local_admin.py#L21-L34)

### K2 · P0 · FFmpeg와 키를 다루는 서버의 권한을 분리한다

- **문제·원인**　백엔드 이미지에는 전용 USER 지정이 없고 FFmpeg는 백엔드의 자식 프로세스로 실행된다. 별도 사용자와 환경 필터가 없어 캡처 프로세스도 DB·키 볼륨 접근 권한과 내부 HLS 자격이 있는 환경을 물려받는다. 컨테이너 권한 축소만으로 이 경계가 생기지 않는다.
- **해결**　캡처를 별도 비특권 계정 또는 서비스로 분리한다. 지정 장치와 해당 경로의 송출 권한만 주고 키·DB 볼륨은 제외한다. 하위 프로세스 환경을 허용 목록으로 만들고 내부 비밀은 필요한 서비스에만 파일로 공급한다. 기존 권한 제한은 유지한다.
- **검증**　캡처 계정이 키와 DB를 읽을 수 없고 환경에 불필요한 자격이 없어도 인코딩과 재연결에 성공한다.

근거　[apps/server/Dockerfile 2-29](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/Dockerfile#L2-L29) · [compose.yaml 53-74](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/compose.yaml#L53-L74) · [compose.camera.yaml 1-5](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/compose.camera.yaml#L1-L5) · [apps/server/src/snr_server/infrastructure/capture.py 95-118](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/capture.py#L95-L118)

### K3 · P0 · Windows에서 송출 자격의 복사본을 줄인다

- **문제·원인**　DB에는 해시를 저장하지만 브라우저가 원문 JSON을 내려받고 송출기가 RTSP URL을 FFmpeg 실행 인수로 전달한다. 오류 로그 마스킹은 다운로드 파일과 프로세스 인수에 적용되지 않는다.
- **해결**　로컬에서 한 번만 등록하고 계정별 Windows 자격 증명 관리자 또는 DPAPI로 보관한다. 인수에 비밀번호가 필요 없는 라이브러리나 로컬 중계 방식을 적용하고 단기 송출 자격을 발급한다.
- **검증**　다운로드·동기화 폴더, 프로세스 인수, 로그에 원문이 남지 않고 다른 계정의 자격 사용이 거부된다.

근거　[apps/client/src/views/shinigami.js 31-40](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/client/src/views/shinigami.js#L31-L40) · [deployment/windows/webcam.py 18-45](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/deployment/windows/webcam.py#L18-L45) · [apps/server/src/snr_server/application/cameras.py 132-165](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/application/cameras.py#L132-L165)

## 5. 양자내성 · 암호화 적용과 양자내성 확인을 구분한다

> **현재 판정은 미확인(UNKNOWN)** 이다. 앱은 256비트 무작위 PSK를 이용한 대칭키 방식으로 영상을 보호할 수 있다. 이것만으로 VPN, HTTPS, 기기 인증, 업데이트 경로 전체의 양자내성을 입증할 수 없다.

| 구분 | 확인한 구현 | 운영에서 필요한 증거 |
| --- | --- | --- |
| 영상 데이터 | AES-256-GCM, HKDF-SHA-256, HMAC-SHA-256을 라이브러리로 사용한다. | 알고리즘·버전·키 수명·상호운용 결과. 영상 암호화 여부와 전송 계층의 협상 결과를 따로 표시한다. |
| 네트워크 | Tailscale 버전은 권고 사항이다. 정책 API는 PQC 상태에 고정값을 반환한다. | VPN과 HTTPS 각각의 실제 협상, 확인 주체, 시점, 적용 구간. |
| 신원과 배포 | PSK로 기기 소유를 증명한다. 인증서와 배포 경로의 양자내성은 확인되지 않았다. | 인증서·서명 검증 주체, 신뢰 루트, 키 교체 및 이전 버전 거부 정책. |

근거　[contracts/crypto-policy.json 1-15](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/contracts/crypto-policy.json#L1-L15) · [apps/server/src/snr_server/infrastructure/crypto/primitives.py 40-67](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/crypto/primitives.py#L40-L67) · [apps/server/src/snr_server/application/crypto_sessions.py 33-35](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/application/crypto_sessions.py#L33-L35) · [docs/CRYPTO.md 129-146](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/CRYPTO.md#L129-L146)

### Q1 · P1 · 실제 협상 결과를 기준으로 전송 정책을 적용한다

- **문제·원인**　장기 기밀성이 필요한 영상은 현재 수집된 통신이 나중에 노출될 위험까지 고려해야 한다. 버전과 설정값만으로는 해당 연결에서 어느 보호가 적용됐는지 알 수 없다.
- **해결**　전송 구성 요소가 제공하는 신뢰 가능한 진단으로 구간별 확인·미적용·미확인을 기록한다. 도구가 증거를 제공하지 않으면 미확인을 유지한다. 양자내성이 필수인 배포에서는 증거 없는 경로도 차단한다.
- **검증**　지원·미지원·정보 부재 환경의 표시와 허용 결과를 구분한다. VPN의 확인 결과를 HTTPS나 앱으로 확대하지 않는다.

근거　[apps/server/src/snr_server/application/crypto_sessions.py 33-35](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/application/crypto_sessions.py#L33-L35) · [docs/CRYPTO.md 144-146](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/CRYPTO.md#L144-L146)

### Q2 · P1 · 장기 키와 과거 세션을 분리하는 표준 경로로 전환한다

- **문제·원인**　자체 등록·인증 절차는 장기 PSK에 의존한다. 장기 키가 유출돼도 과거 세션을 보호하는 순방향 비밀성(Forward Secrecy)을 앱 계층은 제공하지 않는다. 짧은 세션과 주기적 PSK 교체만으로 과거 세션 보호가 보장되지는 않는다.
- **해결**　지원되는 종단에서 검토된 표준 프로토콜과 라이브러리의 일회성 키 교환 및 ML-KEM 하이브리드 지원을 평가한다. 기기 인증과 키 교환은 별도로 검증한다. 브라우저 제약이 있으면 지원 단말을 한정하고 독자 조합은 피한다.
- **검증**　독립 검토, 이기종 단말 상호운용, 정책 하향 거부, 재시작·키 교체 시험을 통과한 프로파일만 허용한다.

근거　[docs/CRYPTO.md 131-139](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/CRYPTO.md#L131-L139) · [apps/server/src/snr_server/application/crypto_sessions.py 67-97](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/application/crypto_sessions.py#L67-L97) · [apps/client/src/crypto/auth.js 39-49](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/client/src/crypto/auth.js#L39-L49)

> **서명 전환**  키 교환과 별개로 빌드 서명·인증서의 교체 가능성을 확보한다. 검증 도구가 지원하는 범위에서 ML-DSA를 검토한다. [NIST FIPS 203 · ML-KEM](https://csrc.nist.gov/pubs/fips/203/final) / [FIPS 204 · ML-DSA](https://csrc.nist.gov/pubs/fips/204/final)

## 6. 의존성 제거 · 외부 서비스와 빌드 의존성을 따로 줄인다

> 영상과 웹 자산은 자체 호스팅한다. **원격 신원 제공자, 설치할 때 필요한 저장소, 실행 중 필요한 구성 요소**를 나누면 제거 순서와 남는 의존성이 명확해진다.

### D1 · P1 · 원격 인증을 Tailscale Serve와 분리한다

- **문제·원인**　Nginx가 Serve 로그인 값을 전달하고 백엔드는 기기 세션보다 먼저 소유자를 확인한다. 현재 QR만으로 원격 인증을 대체할 수 없다. 외부 조정 서비스와 인증서 발급 과정의 메타데이터도 운영 범위에 들어간다.
- **해결**　신원을 검증하는 인터페이스를 분리하고 기존 Serve와 자체 관리 VPN·HTTPS·기기 인증서(mTLS) 중 선택하게 한다. 자체 관리 시 인증서 발급·폐기, 주소 탐색, NAT 중계, 복구 비용까지 계획한다. LOCAL_DEV는 운영 대체 경로에서 제외한다.
- **검증**　외부 서비스가 중단된 상황에서 기존 접속, 신규 접속, 재인증, 권한 철회, 인증서 갱신을 각각 확인한다. 미확인 사용자는 거부하고 별도 승인된 로컬 관리 경로는 유지한다.

근거　[infrastructure/nginx/nginx.docker.conf 32-55](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/infrastructure/nginx/nginx.docker.conf#L32-L55) · [apps/server/src/snr_server/api/security.py 19-47](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/api/security.py#L19-L47) · [docs/guides/operation.ko.md 18-56](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/guides/operation.ko.md#L18-L56) · [docs/SRS.md 59-68](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/SRS.md#L59-L68)

### D2 · P1 · 외부 저장소 없이도 같은 버전으로 복구한다

- **문제·원인**　직접 패키지 버전을 고정했지만 클라이언트 잠금 파일, Python 전이 의존성 해시와 이미지 다이제스트가 없다. 매 빌드의 npm·pip·APT 조회와 태그 기반 이미지·Actions는 재현성과 공급망 검증을 어렵게 한다.
- **해결**　잠금 파일과 npm ci, 해시를 포함한 Python 잠금, 이미지 다이제스트와 Actions 커밋 고정을 적용한다. OS 패키지 스냅샷과 정기 보안 갱신을 병행한다. 구성 목록(SBOM)·서명·직전 안정 이미지를 포함한 오프라인 배포본을 만든다.
- **검증**　빈 호스트에서 외부 저장소를 차단하고 서명을 검증한 이미지로 재빌드 없이 시작한다. 재생과 DB 호환성, 이전 버전 복구까지 확인한다.

근거　[apps/client/Dockerfile 1-22](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/client/Dockerfile#L1-L22) · [apps/server/Dockerfile 1-21](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/Dockerfile#L1-L21) · [apps/server/requirements.txt 1-4](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/requirements.txt#L1-L4) · [compose.yaml 22-31](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/compose.yaml#L22-L31) · [.github/workflows/client-ci.yml 15-26](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/.github/workflows/client-ci.yml#L15-L26)

### D3 · P2 · 선택 기능은 필요할 때만 로드한다

- **문제·원인**　OFF에서도 jsQR을 로드한다. 반면 REQUIRED는 hls.js와 브라우저 미디어 확장(MSE)이 필요하다. FFmpeg와 MediaMTX는 인코딩·HLS 패키징·상태 확인·송출 제어에 쓰인다.
- **해결**　QR 스캐너는 등록 화면에서만 로컬 로드하고 발급 도구는 관리 패키지로 분리한다. Node는 빌드에만 둔다. 재생·암호 라이브러리는 유지한다. HLS CDN 비밀은 내부 인증용이므로 외부 서비스 제거 대상에서 제외한다.
- **검증**　OFF에서 QR 로드가 없고 외부 웹 자산 없이 재생된다. MSE 미지원 시 REQUIRED는 안전하게 중단한다.

근거　[apps/client/public/index.html 11-13](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/client/public/index.html#L11-L13) · [apps/client/scripts/build.py 52-60](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/client/scripts/build.py#L52-L60) · [apps/client/src/players/hls-player.js 5-19](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/client/src/players/hls-player.js#L5-L19) · [apps/server/src/snr_server/infrastructure/crypto/media.py 54-69](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/crypto/media.py#L54-L69)

## 7. 시스템 가용성 · 서버가 정상이어도 영상은 멈출 수 있다

> **설정 검사, 미디어 준비, 실제 첫 프레임을 각각 확인해야 한다.** 네트워크가 잠시 불안정할 때는 복구를 시도하되 인증이나 무결성 검증에 실패한 영상은 계속 차단한다.

### V1 · P0 · 암호화 모드와 HLS 형식을 함께 검증한다

- **문제·원인**　Compose에서 백엔드의 HLS 프로토콜과 MediaMTX의 출력 형식을 따로 설정한다. REQUIRED·HLS에서 형식을 생략하면 기본 lowLatency가 남아도 백엔드 검증은 통과했다. 암호화 경로의 재생목록 검사는 부분 세그먼트를 거부한다. 현재 상태 검사는 게이트웨이·DB·미디어 API까지만 확인한다.
- **해결**　하나의 배포 설정으로 REQUIRED·실험 동의·HLS·fmp4·WebRTC 비활성·내부 자격을 함께 생성한다. 실제 미디어 설정과 다르면 시작 전에 중단한다. 준비 상태에는 활성 카메라의 새 프레임과 재생목록 유효성을 포함한다.
- **검증**　불일치 조합을 배포 전에 거부한다. 정상 조합은 합성 영상으로 승인된 클라이언트의 첫 프레임까지 확인한다. 실제 HTTP 503 발생 여부는 미측정이다.

근거　[compose.yaml 29-31](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/compose.yaml#L29-L31) · [compose.yaml 58-65](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/compose.yaml#L58-L65) · [apps/server/src/snr_server/settings.py 47-56](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/settings.py#L47-L56) · [apps/server/src/snr_server/infrastructure/crypto/media.py 22-30](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/crypto/media.py#L22-L30) · [deployment/docker/entrypoint.py 16-25](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/deployment/docker/entrypoint.py#L16-L25)

### V2 · P1 · 일시적인 과부하와 인증 실패를 구별한다

- **문제·원인**　암호화 경로는 자원당 최대 32 MiB를 통째로 읽고 동시 조회 4건을 허용한다. 슬롯을 암호화·전송 전에 반환하므로 프로세스 메모리는 128 MiB를 넘을 수 있다. 슬롯 부족도 503이 되고 로더는 비정상 HTTP 응답을 복호화 실패로 보고 재생을 종료한다.
- **해결**　조회부터 전송 완료까지 메모리와 동시 처리량을 제한한다. 단말별 할당량과 제어 요청 여유를 둔다. 용량 부족에는 Retry-After를 제공하고 일시 오류만 새 요청 ID로 횟수를 제한해 재시도한다. 인증·무결성 오류에는 즉시 중단한다.
- **검증**　목표 시청 수에서 메모리 최고치, 첫 프레임 지연의 95백분위(p95), 제어 응답, 복귀 시간을 측정한다. 일시 장애와 인증 오류가 다른 코드로 남아야 한다.

근거　[apps/server/src/snr_server/infrastructure/crypto/media.py 11-12](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/crypto/media.py#L11-L12) · [apps/server/src/snr_server/infrastructure/crypto/media.py 54-78](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/crypto/media.py#L54-L78) · [apps/server/src/snr_server/api/crypto_routes.py 72-86](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/api/crypto_routes.py#L72-L86) · [apps/client/src/crypto/hls-loader.js 23-43](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/client/src/crypto/hls-loader.js#L23-L43) · [apps/client/src/controllers/player-controller.js 23-29](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/client/src/controllers/player-controller.js#L23-L29)

### V3 · P1 · 인증이 끝나기 전에 사용자에게 알린다

- **문제·원인**　인증 세션은 최대 30분, 미디어 요청은 세션당 16,384회다. 동시 인증 세션은 16개이며 서버 재시작 시 사라진다. 재인증이 필요해 연속 시청이 중단될 수 있다.
- **해결**　만료 예고와 사용자 확인 후 재인증, 새 세션으로 재생 재개를 제공한다. 철회 상태를 재검사하고 만료된 세션·키를 연장하거나 평문으로 전환하지 않는다.
- **검증**　30분을 넘는 재생, 요청 한도 도달, 탭 재개와 서버 재시작에서 예상한 재인증 또는 안전한 종료를 확인한다.

근거　[apps/server/src/snr_server/application/crypto_sessions.py 92-109](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/application/crypto_sessions.py#L92-L109) · [apps/server/src/snr_server/application/crypto_sessions.py 115-137](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/application/crypto_sessions.py#L115-L137) · [apps/client/src/crypto/auth.js 39-70](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/client/src/crypto/auth.js#L39-L70) · [contracts/crypto-policy.json 10-15](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/contracts/crypto-policy.json#L10-L15)

## 8. 장애 복구 · 영상 중단과 송출 중단을 따로 확인한다

> 프레임 진행 감시, 최대 3회 재시도, 60초 안정 후 재시도 기록 초기화가 구현돼 있다. **복구는 사용자의 중지·철회 의사보다 우선할 수 없다.**

### R1 · P0 · Windows 송출을 끊었는지 확인한다

- **문제·원인**　비활성화와 송출 비밀번호 변경은 DB에 먼저 반영된다. MediaMTX 경로 조회가 실패하면 연결 해제 함수가 돌아오고 종료 실패는 경고로 끝난다. 모의 조회 장애에서 자격 발급과 DISABLED 표시가 가능했지만 종료 요청은 없었다. 기존 송출 지속 여부는 확인할 수 없었다.
- **해결**　비활성화 시 앱은 새 영상 요청을 즉시 차단한다. 기존 연결에는 종료 대기·실패 상태를 두고 세션 ID를 확인해 재시도한다. 종료를 확인한 뒤 재활성화한다. 웹캠 자체를 끄려면 Windows 송출 작업과 장치 점유까지 확인한다.
- **검증**　제어 API 복구 후 구 세션이 없고 새 자격으로만 송출된다. 카메라 비활성 중에는 웹 미디어 요청을 계속 거부하며 실제 수집 상태를 별도로 표시한다.

근거　[apps/server/src/snr_server/application/cameras.py 101-112](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/application/cameras.py#L101-L112) · [apps/server/src/snr_server/application/cameras.py 132-144](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/application/cameras.py#L132-L144) · [apps/server/src/snr_server/infrastructure/capture.py 157-163](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/capture.py#L157-L163) · [apps/server/src/snr_server/infrastructure/capture.py 201-213](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/capture.py#L201-L213) · [docs/WINDOWS-WEBCAM.ko.md 42-46](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/WINDOWS-WEBCAM.ko.md#L42-L46)

### R2 · P1 · 마지막으로 정상 작동한 카메라 설정을 보존한다

- **문제·원인**　해상도·FPS를 DB에 저장한 뒤 기존 프로세스를 중지하고 다시 시작한다. 장치가 지원하지 않는 조합이면 복구와 재부팅도 같은 설정을 재사용한다. 목록 조회도 카메라별로 미디어 경로를 다시 읽어 장애 시 지연이 누적될 수 있다.
- **해결**　장치가 지원하는 조합을 먼저 확인하고 후보 설정으로 새 프레임까지 확인한 후 확정한다. 실패 시 같은 카메라의 품질 설정만 복원한다. 카메라 목록에는 한 번 조회한 상태와 관측 시각을 공유한다.
- **검증**　잘못된 품질 변경 뒤 기존 영상이 복구되고 재부팅 후에도 유지된다. 중지한 카메라나 교체한 장치를 자동으로 다시 켜지 않는다.

근거　[apps/server/src/snr_server/application/cameras.py 30-34](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/application/cameras.py#L30-L34) · [apps/server/src/snr_server/application/cameras.py 91-112](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/application/cameras.py#L91-L112) · [apps/server/src/snr_server/infrastructure/capture.py 95-120](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/capture.py#L95-L120) · [apps/server/src/snr_server/infrastructure/capture.py 196-199](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/capture.py#L196-L199) · [apps/server/src/snr_server/application/supervisor.py 103-123](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/application/supervisor.py#L103-L123)

### R3 · P1 · 탐색과 관리 서비스의 장애를 격리한다

- **문제·원인**　탐색 스크립트가 Watari 설정도 불러와 세 서비스의 자동 재시작이 모두 꺼진다. 탐색 초기화 오류는 API 기동에도 영향을 준다. Watari의 게이트웨이 단독 중지는 전체 캡처 종료를 보장하지 않는다.
- **해결**　탐색망과 외부 관리자의 재시작 정책을 분리한다. 전용망 오류 시 탐색만 중단한다. 전체 정지는 백엔드·MediaMTX·호스트 송출기까지 확인하되 보안상 격리된 서비스의 자동 재시작은 금지한다.
- **검증**　독립 탐색 구성의 호스트 재기동과 Misa 중단 후 재생을 확인한다. 전체 정지 시 카메라 점유가 해제돼야 한다.

근거　[scripts/discovery-compose.sh 9-14](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/scripts/discovery-compose.sh#L9-L14) · [compose.watari.yaml 9-19](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/compose.watari.yaml#L9-L19) · [apps/server/src/snr_server/main.py 82-91](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/main.py#L82-L91) · [apps/server/src/snr_server/discovery.py 115-136](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/discovery.py#L115-L136) · [docs/SINGLE-HOST.ko.md 24-28](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/SINGLE-HOST.ko.md#L24-L28)

## 9. 추가 개선 사항 · 개인정보, 저장 공간과 복원 정책

> 기본 녹화를 끄더라도 접속 시간, 카메라 이름, 사용자·단말 식별자는 생활 패턴을 드러낼 수 있다. **남길 정보와 지울 시점, 복구 후 신뢰할 기록**을 미리 정한다.

### O1 · P1 · 재생 추정 기록과 보안 감사 기록을 분리한다

- **문제·원인**　Death Note는 첫 프레임 이후 클라이언트가 보낸 세션 시작과 주기적 신호를 바탕으로 한다. 실패한 기록과 실제로 전송한 영상은 일치하지 않을 수 있다. Nginx의 기본 접근 로그에는 요청 경로와 질의 문자열이 남을 수 있다.
- **해결**　등록·철회·설정 변경·송출 자격 발급·미디어 허용과 거부는 서버에서 기록한다. 단말 가명, 카메라 식별자, 결과, 시각만 남기고 읽기 권한과 보존 기간을 제한한다. 원문 URL, 질의, 비밀, 사용자 에이전트는 수집을 최소화한다.
- **검증**　클라이언트 기록이 실패해도 서버의 인가 결과를 확인할 수 있다. 시험용 식별자와 민감값이 불필요한 로그에 남지 않고 보존 기간이 지난 기록은 자동으로 삭제된다.

근거　[apps/client/src/controllers/player-controller.js 35-49](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/client/src/controllers/player-controller.js#L35-L49) · [apps/server/src/snr_server/application/sessions.py 35-69](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/application/sessions.py#L35-L69) · [apps/server/src/snr_server/infrastructure/faults.py 67-96](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/faults.py#L67-L96) · [infrastructure/nginx/nginx.docker.conf 14-24](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/infrastructure/nginx/nginx.docker.conf#L14-L24)

### O2 · P1 · 로그가 DB 저장 공간을 소진하지 않게 한다

- **문제·원인**　Docker 출력과 장애 저널에는 회전 제한이 있다. 백엔드의 카메라별 FFmpeg 표준 오류 파일은 계속 추가 기록되며 SQLite와 같은 볼륨이다. 저용량 감지만으로는 DB 쓰기 실패를 예방할 수 없다.
- **해결**　FFmpeg 출력을 계속 읽는 수집기에 파일 크기·개수·전체 용량 제한을 둔다. DB와 로그의 공간을 분리하거나 DB 여유 공간을 예약한다. 경고에 자동 정리와 운영자 알림을 연계한다.
- **검증**　제한된 시험 볼륨에서 로그가 정해진 상한 안에 머물고 DB 쓰기·기기 철회·재시작이 가능해야 한다. 장애 저널의 저장 실패도 감지한다.

근거　[apps/server/src/snr_server/infrastructure/capture.py 107-113](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/capture.py#L107-L113) · [compose.yaml 16-20](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/compose.yaml#L16-L20) · [compose.yaml 66-68](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/compose.yaml#L66-L68) · [apps/server/src/snr_server/application/supervisor.py 29-35](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/application/supervisor.py#L29-L35) · [apps/server/src/snr_server/infrastructure/faults.py 53-59](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/faults.py#L53-L59)

### O3 · P0 · 과거 백업을 복원해도 폐기한 권한이 살아나지 않게 한다

- **문제·원인**　기기 상태는 별도 키 볼륨, 송출 자격 해시는 SQLite에 있다. 백업 시점 이후의 철회·비밀번호 교체가 복원본에 반영되지 않으면 과거 자격이 다시 유효해질 수 있다.
- **해결**　DB와 암호화한 키 백업은 별도 보관하되 같은 백업 세대로 식별한다. 외부 접근을 닫은 상태에서 독립 보관한 최신 폐기 기록과 대조한다. 일치 여부를 확인할 수 없으면 이전 자격을 무효화하고 재등록 후 개방한다.
- **검증**　백업 이후 한 기기를 철회하고 송출 자격을 바꾼 뒤 빈 호스트에 복원한다. 이전 자격은 거부되고 재승인한 단말만 재생해야 한다. 복구 시간과 유실된 기록의 범위를 남긴다.

근거　[docs/guides/operation.ko.md 87-96](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/guides/operation.ko.md#L87-L96) · [docs/guides/operation.ko.md 123-125](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/guides/operation.ko.md#L123-L125) · [apps/server/src/snr_server/infrastructure/crypto/key_store.py 115-130](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/crypto/key_store.py#L115-L130) · [apps/server/src/snr_server/infrastructure/persistence/database.py 71-80](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/src/snr_server/infrastructure/persistence/database.py#L71-L80)

## 10. 검증 및 실행 순서 · 확인한 결과와 운영 전 통과 기준

> 검토 기준은 **dev / abd5e57**이다. 직전 [ac12978](https://github.com/taegyu-heo-bigstar/ringo/commit/ac12978dd698b637832368283efb3d1c7d7878c0)에서 바뀐 파일은 Windows 안내서 한 개다. 아래에서 로컬 실행, 원격 CI 기록, 운영 환경에서 남은 시험을 구분했다.

| 확인 경로 | 결과 | 범위와 해석 |
| --- | --- | --- |
| 로컬 테스트 | 33건 통과 | Python 3.12에서 서버 25건, Watari 설정 2건, Node 24에서 클라이언트 6건을 확인했다. 서버 테스트에는 Starlette가 쓰는 AnyIO 별칭의 지원 종료 안내가 1건 있었다. |
| 구성·모의 시험 | 불일치 확인 | Compose 8개 조합의 최종 설정을 확인했다. 형식 누락 시 백엔드 검증 통과와 LL-HLS 태그 거부를 따로 확인했다. Windows 송출은 경로 조회 장애를 모의했다. |
| 직전 코드 CI | 성공 | [서버](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/51499987520) · [클라이언트](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/51499987494) · [통합](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/51499987511). 합성 HLS, 재시작 후 저장, 암호화 HTTP와 Chromium 영상 재생을 확인했다. 로컬 Docker 통합은 재실행하지 않았다. |
| 현재 커밋 CI | 일부 실패 | [Watari 설정](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/51500142028)은 통과했다. [다이어그램 생성](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/51500142009)은 실패했다. 로컬 버전 일치 검사는 통과했다. |

근거　[apps/server/tests/test_crypto.py 45-79](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/apps/server/tests/test_crypto.py#L45-L79) · [.github/workflows/integration-ci.yml 23-52](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/.github/workflows/integration-ci.yml#L23-L52) · [docs/TEST-REPORT.md 13-14](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/TEST-REPORT.md#L13-L14) · [docs/WINDOWS-WEBCAM.ko.md 44-52](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/WINDOWS-WEBCAM.ko.md#L44-L52)

### O4 · P2 · 문서 검사와 Windows 통합 시험을 정비한다

- **문제·원인**　Windows 안내서에 직접 넣은 Mermaid 블록을 검사기가 거부한다. 로컬 링크 검사에서도 같은 오류가 발생했다. Windows 송출용 합성 시험 파일은 있지만 현재 통합 워크플로가 실행하지 않는다.
- **해결**　다이어그램 원본을 전용 .mmd 경로로 옮기고 생성 PNG와 원본을 문서에서 연결한다. Windows 송출은 별도 격리된 합성 시험 작업을 추가한다.
- **검증**　링크 검사와 문서 생성이 통과하고 송출 자격 교체, 중지, 재연결, 디코딩 결과가 CI에 각각 남는다.

근거　[docs/WINDOWS-WEBCAM.ko.md 11-24](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/WINDOWS-WEBCAM.ko.md#L11-L24) · [scripts/render-mermaid.py 23-64](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/scripts/render-mermaid.py#L23-L64) · [tests/integration/host_camera_smoke.py 77-116](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/tests/integration/host_camera_smoke.py#L77-L116)

### 운영 전 확인 순서

1. **기밀성과 권한**  승인·미승인 단말, 기기 분실·철회, 관리 동작, 분석망 분리, 키 보관과 이전 백업 복원을 점검한다. 양자내성이 필수라면 실제 협상 증거가 확보될 때까지 사용을 제한한다.
2. **연속 재생과 복구**  실제 모바일·Tailnet과 USB 장치에서 첫 프레임, 재인증, 장치 재연결, 재부팅, 장시간 동작을 확인한다. 동일한 HLS/fMP4와 인코딩으로 OFF와 REQUIRED를 각각 3회 이상 비교해 p95 지연·CPU·메모리·중단률을 기록한다.
3. **독립 운영**  외부 서비스 장애 시 허용 범위와 오프라인 복구 결과를 확인한다. 실험 프로토콜의 독립 검토, 목표 복구 시간과 허용 데이터 손실 범위를 정한 후 상시 운영 여부를 다시 판단한다.

근거　[docs/benchmarks/CRYPTO.md 1-7](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/benchmarks/CRYPTO.md#L1-L7) · [docs/KNOWN-ISSUES.md 2-7](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/KNOWN-ISSUES.md#L2-L7) · [docs/CRYPTO.md 152-154](https://github.com/taegyu-heo-bigstar/ringo/blob/abd5e57db7b60063831b6d6f59ea36610edc0f9e/docs/CRYPTO.md#L152-L154)
