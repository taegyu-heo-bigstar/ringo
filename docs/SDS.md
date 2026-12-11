# Shinigami no Ringo — Software Design Specification (SDS)

| 문서 정보 | 내용 |
|---|---|
| 프로젝트명 | shinigami-no-ringo |
| 버전 | 0.0.1 |
| 작성일 | 2026-12-10 |
| 상태 | 초기 설계 |
| 라이선스 | MIT |
| 관련 문서 | SRS, FDS, UID, ERD |

## 1. 개요

개인 사용자가 PC에 연결된 카메라 영상을 외부 PC 및 모바일에서 안전하게 확인하는 경량 자체 호스팅 시스템을 설계한다. 프로토콜 비교 시험은 제품 목적이 아닌 기술 선정 및 검증 수단이다.

| ID | 설계 원칙 |
|---|---|
| DP-001 | Simplicity — 복잡성 최소화 |
| DP-002 | Modularity — 구성 요소 책임 분리 |
| DP-003 | Replaceability — 수집·전송·재생 구현체 교체 가능 |
| DP-004 | Privacy — 외부 정보 제공 및 불필요한 통신 최소화 |
| DP-005 | Security — 허가된 장치만 접근 |
| DP-006 | Self-hosting — 단일 Host 운영 |
| DP-007 | Cost Efficiency — 추가 유료 서비스 최소화 |
| DP-008 | Progressive Enhancement — 단계적 개선 |
| DP-009 | Single Source of Truth — 설정 중복 방지 |

명명: Camera = Shinigami, Registration = Summon, Connection History = Death Note, 시작 = Time of Entry, 종료 = Time of Death, 사인 = Heart Attack. 내부 오류 및 일반 기술 용어는 표준 명칭을 유지한다.

## 2. 기술 스택

| 계층 | 기술 | 결정 상태 |
|---|---|---|
| Frontend | HTML/CSS, Vanilla JavaScript | 채택 |
| Client | Web/PWA | 우선 적용 |
| Backend | Python, FastAPI, Uvicorn | 잠정 채택 |
| DB | SQLite, sqlite3 | SQLite 채택, 접근 방식 잠정 |
| Capture/Encoding | FFmpeg | 우선 적용 |
| Media Server | MediaMTX | 우선 적용 |
| Codec | H.264 | 초기 시험 기준 |
| Streaming | RTSP, HLS, LL-HLS, WebRTC | 시험 후 선정 |
| HLS Player | hls.js | 우선 적용 |
| WebRTC Player | MediaMTX Reader / Browser API | 우선 적용 |
| Reverse Proxy | Nginx | 우선 적용 |
| Network | Tailscale | 채택 |
| HTTPS | Tailscale Serve | 초기 채택 |
| Diagnostics | psutil 등 | 단계적 적용 |
| Deployment | Docker Compose v2, Docker Engine 28+ | 기본 Host 배포; 실환경 검증 필요 |

보류: go2rtc(비교 또는 MSE 필요 시), GStreamer(추후 수집 구현체), Private CA(추후 TLS 이전), Caddy(필요 시), SQLAlchemy(복잡성 증가 시), Tor(별도 접근 경로 필요 시).

## 3. 시스템 아키텍처

단일 Host에서 실행되는 모듈러 모놀리식 관리 애플리케이션과 독립 미디어 프로그램의 구성이다. 자체 백엔드는 초기 단일 Python 프로세스로 실행한다. FFmpeg, MediaMTX, Nginx, Tailscale은 외부 프로그램으로 사용한다. 마이크로서비스, 분산 DB, 메시지 브로커는 도입하지 않는다.

```mermaid
flowchart TB
    PC[PC Browser/PWA]
    Mobile[Mobile Browser/PWA]
    PC <-->|Tailnet| TS[Tailscale]
    Mobile <-->|Tailnet| TS
    subgraph Host[Host PC]
        Serve[Tailscale Serve :443]
        Proxy[Nginx]
        UI[Static PWA]
        API[FastAPI / Control Plane]
        DB[(SQLite)]
        Media[MediaMTX / Media Plane]
        Capture[FFmpeg]
        Cam[Camera devices]
        Serve <--> Proxy
        Proxy --> UI
        Proxy <--> API
        Proxy <--> Media
        API <--> DB
        API -. process control .-> Capture
        API -. Control API .-> Media
        Cam --> Capture --> Media
    end
    TS <--> Serve
    TS <-->|WebRTC media / approved RTSP test| Media
```

영상 경로: Camera → FFmpeg → MediaMTX → Client Player → Display. 영상 데이터는 FastAPI 및 SQLite를 경유하지 않는다.
제어 경로: Client → Tailscale → Serve → Nginx → FastAPI → Service → Repository → SQLite.
HLS/LL-HLS 및 WebRTC 시그널링은 HTTP 프록시 경유, WebRTC 미디어는 별도 Tailnet 경로, RTSP 시험은 승인된 TCP/UDP 경로를 이용한다.

### 3.1 컨테이너 배포

Docker Compose를 기본 배포 방식으로 적용한다. Tailscale/Serve는 Host에서 실행하며, gateway(Nginx), backend(FastAPI/FFmpeg/SQLite), mediamtx 컨테이너는 gateway의 전용 네트워크 네임스페이스를 공유한다. 기존 loopback 통신 및 미디어 발행 계약을 유지하며 Backend는 여전히 단일 프로세스 모듈러 모놀리스다. 별도 test 프로파일은 운영 데이터 없이 pytest를 실행한다. 상세 배포 명세: [DEPLOYMENT](DEPLOYMENT.md).

## 4. 백엔드 상세 설계

| 계층 | 책임 |
|---|---|
| Router | HTTP 요청·응답 |
| Schema | 입력 검증·응답 계약 |
| Service | 비즈니스 로직 |
| Repository | SQL·영속화 |
| Infrastructure | OS·외부 프로그램 연동 |

의존 방향: Router → Service → Repository 또는 Infrastructure. Router가 SQL이나 FFmpeg를 직접 제어하지 않는다.

| 모듈 | 책임 |
|---|---|
| shinigami | 카메라 등록 및 관리 |
| capture | 카메라 수집 프로세스 관리 |
| streaming | MediaMTX 연동 및 상태 확인 |
| death_note | 세션 및 이력 관리 |
| identity | 접속 주체 확인 |
| diagnostics | 시스템 진단 |
| configuration | 설정 관리 |

### 4.1 ShinigamiService
list_shinigami(), get_shinigami(id), summon(request), update(id, request), enable(id), disable(id), get_status(id), list_devices().
이름·장치·인코딩 설정 검증, 고유성 확인, SQLite 영속화, 실제 실행 상태 확인을 담당한다.

### 4.2 CaptureManager
start(id), stop(id), restart(id), get_status(id), list_devices().
Python subprocess 기반, 카메라별 프로세스 핸들을 메모리에서 관리한다. 사용자 입력을 Shell 명령 문자열에 삽입하지 않고 인자 목록과 허용값 검증을 사용한다. 동일 물리 장치 중복 실행 제한. CaptureAdapter를 통해 향후 GStreamer 구현체를 교체할 수 있다.

### 4.3 MediaServerAdapter
get_health(), get_stream_status(path), configure_stream(config), remove_stream(path), get_endpoints(path), list_sessions().
초기 MediaMTXAdapter, 추후 go2rtc 등의 별도 구현체. 서버별 고유 기능을 공통 인터페이스에 무리하게 포함하지 않는다.

### 4.4 DeathNoteService
create_session(), update_heartbeat(), close_session(), expire_sessions(), list_records(), get_record(id).
논리적 영상 재생 세션 기준으로 기록하며 동일 IP의 여러 세션을 허용한다.

### 4.5 IdentityResolver
resolve(request). 사용자 식별은 신뢰된 Tailscale Serve Identity Header, IP는 검증된 원본 주소 전달 경로, 장치 이름은 확인된 장치 정보를 이용한다. 확인 불가 값은 NULL. 브라우저가 제출한 IP나 사용자 이름을 신뢰하지 않는다.

```mermaid
classDiagram
    class ShinigamiRouter
    class DeathNoteRouter
    class SessionRouter
    class ShinigamiService {
        +summon(request)
        +update(id, request)
        +enable(id)
        +disable(id)
        +get_status(id)
    }
    class CaptureManager {
        +start(id)
        +stop(id)
        +restart(id)
        +get_status(id)
    }
    class CaptureAdapter {
        <<interface>>
        +start(config)
        +stop()
        +get_status()
    }
    class FFmpegAdapter
    class MediaServerAdapter {
        <<interface>>
        +get_health()
        +configure_stream(config)
        +get_stream_status(path)
        +get_endpoints(path)
    }
    class MediaMTXAdapter
    class DeathNoteService {
        +create_session()
        +update_heartbeat()
        +close_session()
        +expire_sessions()
        +list_records()
    }
    class IdentityResolver
    class ShinigamiRepository
    class DeathNoteRepository
    class SQLite
    ShinigamiRouter --> ShinigamiService
    DeathNoteRouter --> DeathNoteService
    SessionRouter --> DeathNoteService
    ShinigamiService --> ShinigamiRepository
    ShinigamiService --> CaptureManager
    ShinigamiService --> MediaServerAdapter
    CaptureManager --> CaptureAdapter
    CaptureAdapter <|.. FFmpegAdapter
    MediaServerAdapter <|.. MediaMTXAdapter
    DeathNoteService --> IdentityResolver
    DeathNoteService --> ShinigamiRepository
    DeathNoteService --> DeathNoteRepository
    ShinigamiRepository --> SQLite
    DeathNoteRepository --> SQLite
```

## 5. 영상 처리 설계

카메라당 FFmpeg 프로세스 하나를 사용하고 초기 내부 발행은 RTSP/TCP를 우선한다. 내부 발행과 외부 재생 프로토콜을 구분한다. MediaMTX는 영상 수신, RTSP/RTP, HLS/LL-HLS, WebRTC 제공 및 상태/세션 로그를 담당하며 재인코딩이나 영상 분석은 수행하지 않는 것을 원칙으로 한다.

| 인코딩 항목 | 초기 시험값 |
|---|---|
| Codec | H.264 |
| Width × Height | 1280 × 720 |
| FPS | 30 |
| Bitrate | 2000 kbps |
| GOP | 30 frames |
| Audio | Off |

실제 장치와 인코더 지원 범위에 따라 조정한다. 스트림 경로는 이름과 독립적으로 유지하며 live/camera-{id}를 권장한다. ryuk → live/camera-1, rem → live/camera-2 등의 예시. 추후 GStreamer는 수집 구현체를 교체하되 미디어 서버 입력 계약을 유지한다.

## 6. 데이터베이스 설계

SQLite 파일: runtime/data/shinigami.db. Backend만 접근. UTC ISO 8601 형식. 영상 저장 없음. 상세 컬럼 및 ER Diagram은 [ERD](ERD.md)를 따른다.

### 6.1 shinigami
id INTEGER PK, name TEXT UNIQUE NOT NULL, device_identifier TEXT NOT NULL, device_path TEXT NULL, stream_path TEXT UNIQUE NOT NULL, description TEXT NULL, width/height/fps INTEGER NOT NULL 양수, codec TEXT NOT NULL, bitrate_kbps/gop_size INTEGER NULL 또는 양수, enabled INTEGER NOT NULL DEFAULT 1(0/1), created_at/updated_at TEXT NOT NULL.

### 6.2 death_note
id INTEGER PK, shinigami_id INTEGER FK NOT NULL, session_id TEXT UNIQUE NOT NULL, ip_address/device_name/user_identity TEXT NULL, protocol TEXT NOT NULL, transport TEXT NULL, started_at TEXT NOT NULL, last_seen_at/ended_at TEXT NULL, bytes_sent INTEGER NULL 또는 0 이상, status TEXT NOT NULL, cause_of_death/termination_reason TEXT NULL.
session_id는 서버 생성 UUID 등을 사용하며 접속 기록 생성 이후 참조 카메라를 변경하지 않는다.

### 6.3 무결성 및 인덱스
- 모든 연결에 PRAGMA foreign_keys = ON.
- ON DELETE RESTRICT, ON UPDATE RESTRICT. 비활성화 우선.
- 종료 시각은 시작 시각 이전일 수 없다.
- idx_death_note_shinigami_started(shinigami_id, started_at)
- idx_death_note_started(started_at)
- idx_death_note_ip_started(ip_address, started_at)
- idx_death_note_status_seen(status, last_seen_at)
- PK/UNIQUE 자동 인덱스 중복 생성 금지.
- 파라미터 바인딩, 짧은 트랜잭션, WAL 및 busy_timeout 검토.
- 외부 프로세스·API 호출 중 DB 트랜잭션 장시간 유지 금지.

## 7. 상태 및 생명주기

### 7.1 카메라 상태
DISABLED(관리자 비활성), OFFLINE(수집/제공 중단), STARTING(시작 중), ONLINE(스트림 제공 가능), STOPPING(종료 중), ERROR(확인된 오류), UNKNOWN(확인 불가).
OFFLINE → STARTING → ONLINE → STOPPING → OFFLINE. enabled는 영속 설정이며 실제 상태와 구분한다.

등록: 요청 → 검증 → DB 등록 및 고유 스트림 경로 확보 → 미디어 경로 구성 → 활성화 시 FFmpeg 실행 → 준비 확인 → 상태 반환. DB의 NOT NULL stream_path를 만족시키도록 ID 기반 경로 할당은 등록 트랜잭션 내에서 설계한다. 등록 성공과 영상 시작 성공을 구분하고 실행 실패 시 등록 정보는 보존한다.
수정: DB 변경과 외부 실행 변경을 구분한다. 필요 시 재시작하며 실패 시 오류 상태 및 이전 설정 복구를 시도한다. DB 트랜잭션이 외부 변경까지 원자적으로 처리하지는 않는다.
비활성화: 설정 변경 → 신규 영상 접근 제한 → 수집 종료 → 기존 미디어 세션 종료 → 경로 정리 → 세션 기록 종료. 카메라별 제어 작업을 직렬화한다.

### 7.2 세션 상태

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: First frame rendered
    ACTIVE --> ACTIVE: Heartbeat
    ACTIVE --> CLOSED: User stopped
    ACTIVE --> TIMEOUT: Heartbeat expired
    ACTIVE --> ERROR: Playback failure
    ACTIVE --> UNKNOWN: Unconfirmed termination
    CLOSED --> [*]
    TIMEOUT --> [*]
    ERROR --> [*]
    UNKNOWN --> [*]
```

ACTIVE는 최근 재생 확인, CLOSED는 정상 종료, TIMEOUT은 응답 만료, ERROR는 오류 종료, UNKNOWN은 종료 상태 미확인. 종료된 세션을 다시 ACTIVE로 변경하지 않는다.
초기 PWA는 첫 영상 출력 후 논리 세션을 생성한다. 실제 재생되지 않은 연결 실패는 운영 로그로 기록한다.

| 항목 | 초기 제안값 |
|---|---|
| Heartbeat Interval | 15초 |
| Session Timeout | 45초 |
| 만료 검사 | 15초 |

서버 시각으로 last_seen_at을 갱신하고 명시적 종료 시 ended_at을 기록한다. 브라우저 종료·네트워크 단절 시 TIMEOUT, 마지막 확인 시각 기반 종료 추정. ACTIVE의 ended_at 및 cause_of_death는 NULL.
종료 시 cause_of_death = Heart Attack. termination_reason은 USER_STOP, CAMERA_SWITCH, PROTOCOL_SWITCH, HEARTBEAT_TIMEOUT, PLAYBACK_ERROR, HOST_RESTART 등으로 별도 기록한다.

MediaMTX 내부 세션 ID와 논리 세션 ID는 별개다. Heartbeat는 재생 상태 추정으로 모든 미디어 접근의 감사 증거가 아니다. Nginx/MediaMTX 로그 별도 보관. RTSP 시험은 MediaMTX 로그, Hook, Control API로 확인한다. 두 종류 기록의 매핑이 검증되기 전 중복 집계하지 않는다.

```mermaid
sequenceDiagram
    actor User
    participant UI as PWA
    participant API as FastAPI
    participant DB as SQLite
    participant Media as MediaMTX
    User->>UI: Select Shinigami
    UI->>API: GET /shinigami/id/endpoints
    API->>DB: Read camera configuration
    DB-->>API: Camera information
    API-->>UI: Playback endpoints
    UI->>Media: Connect
    Media-->>UI: Video
    UI->>UI: First frame rendered
    UI->>API: POST /sessions
    API->>DB: INSERT ACTIVE
    DB-->>API: Record created
    API-->>UI: Session ID
    loop Every 15 seconds
        UI->>API: Heartbeat
        API->>DB: UPDATE last_seen_at
    end
    User->>UI: Stop playback
    UI->>Media: Disconnect
    UI->>API: Close session
    API->>DB: UPDATE ended_at, status
    Note over DB: Cause of Death = Heart Attack
    API-->>UI: Session closed
```

## 8. REST API 설계

Base Path: /api/v1. JSON UTF-8, UTC ISO 8601, HTTPS, Tailnet 및 서버 접근 정책. 구체적인 요청/응답 스키마는 별도 API 명세서에서 정의한다.

| Method | Endpoint | 기능 |
|---|---|---|
| GET | /shinigami | 목록 |
| POST | /shinigami | 등록 |
| GET | /shinigami/{id} | 상세 |
| PATCH | /shinigami/{id} | 설정 변경 |
| POST | /shinigami/{id}/enable | 활성화 |
| POST | /shinigami/{id}/disable | 비활성화 |
| GET | /shinigami/{id}/status | 실행 상태 |
| GET | /shinigami/{id}/endpoints | 재생 경로 |
| GET | /devices/cameras | 장치 목록 |
| GET | /death-note | 기록 목록 |
| GET | /death-note/{id} | 기록 상세 |
| POST | /sessions | 세션 생성 |
| POST | /sessions/{session_id}/heartbeat | 상태 확인 |
| POST | /sessions/{session_id}/close | 종료 |
| GET | /health | API 상태(P0) |
| GET | /system/status | 시스템 상태(P2) |
| GET | /system/resources | 자원 사용량(P2) |
| GET | /system/protocols | 지원 프로토콜(P1) |

Death Note 필터: shinigami_id, ip_address, protocol, status, started_from, started_to, limit, offset. 일반적인 DELETE/PATCH 미제공. 카메라 DELETE 초기 미제공.
세션 생성에는 카메라 ID와 프로토콜을 입력한다. IP, 사용자 식별 및 시각은 서버에서 결정한다. 세션 갱신/종료 권한 확인, 반복 종료는 기존 결과 유지.

HTTP 코드: 200 조회/처리, 201 생성, 204 본문 없는 성공, 400 잘못된 요청, 401 인증 부재, 403 권한 없음, 404 없음, 409 충돌, 422 검증 실패, 500 내부 오류, 503 서비스 사용 불가.

## 9. 프론트엔드

HTML/CSS 및 Vanilla JavaScript ES Module. 초기 React/Vue/Node 빌드 필수 구성 없음. 화면은 [UID](UID.md)를 따른다. Monitor, Shinigami, Summon, Details, Error(P0), Death Note 및 Details, Settings(P1), Diagnostics(P2).

| 모듈 | 책임 |
|---|---|
| app | 초기화 |
| router | 화면 전환 |
| api-client | REST 요청 |
| player-controller | 재생 상태 및 구현체 관리 |
| player-adapter | 공통 재생 계약 |
| session-client | 세션/Heartbeat |
| shinigami-view | 카메라 관리 |
| death-note-view | 이력 조회 |
| settings | 환경 설정 |
| diagnostics-view | 시스템 상태 |

Player Adapter: connect(source), disconnect(), getState(), getStats(). 상위 모듈에 상태 및 오류 이벤트를 전달한다. HlsPlayer(hls.js), WebRTCPlayer(Browser API/MediaMTX Reader), MsePlayer(선택 확장). RTSP는 FFplay/VLC 시험 도구로 검증한다.
전환: 기존 논리 세션 종료 → player 해제 → 타이머/리스너 해제 → 새 카메라/프로토콜 선택 → 구현체 초기화 → 연결 → 첫 영상 출력 후 신규 세션. 초기 단일 영상 재생, 복수 카메라 등록과 동시 재생을 구분한다.
PWA: manifest.json, 192×192 및 512×512 아이콘, HTTPS, standalone. 초기 Service Worker 미사용. 필요한 환경 설정만 localStorage에 저장하고 영상 및 인증 비밀 제외.

## 10. 네트워크 및 보안

| 서비스 | 포트 예시 | 접근 범위 |
|---|---|---|
| Tailscale Serve | TCP 443 | 승인 Tailnet |
| Nginx | TCP 8080 | 컨테이너 :8080, Host 127.0.0.1:8080만 게시 |
| FastAPI | TCP 8000 | Loopback |
| MediaMTX RTSP | TCP 8554 | 기본 Loopback |
| MediaMTX HLS | TCP 8888 | Loopback |
| MediaMTX WebRTC HTTP | TCP 8889 | 기본 Compose 비활성화 |
| MediaMTX WebRTC Media | UDP 8189 | 기본 Compose 미게시, 후속 시험 전용 |
| MediaMTX Control API | TCP 9997 | Loopback |
| SQLite | 없음 | 로컬 파일 |

Compose의 FastAPI 및 MediaMTX 리스너는 공유 네임스페이스 내부 루프백이며 Host에 게시하지 않는다. 기본 프로파일은 LL-HLS/RTSP TCP 내부 발행만 활성화한다. 외부 RTSP 및 WebRTC/UDP 시험은 별도 검증된 배포 프로파일 필요. 미사용 포트 비활성화. Docker 네임스페이스 내부 및 Host 로컬 프로세스는 신뢰 경계 내에 있으며 다른 컨테이너의 네트워크 연결을 금지한다.

| Nginx 경로 | 대상 |
|---|---|
| / | PWA |
| /assets/ | 정적 파일 |
| /api/v1/ | FastAPI |
| /streams/hls/ | HLS |
| /streams/webrtc/ | WebRTC 시그널링 |

미디어 관리 API 외부 직접 노출 금지. 하위 경로 재작성 및 Location 헤더 검증. 영상 응답에 불필요한 버퍼링/캐싱 배제.

- Grants 및 Host 방화벽으로 승인된 개인 장치만 접근. 기존 포괄 허용 정책 우회 여부 점검.
- 초기에는 허가된 관리자 장치만 관리 UI 접근. 향후 읽기/관리 권한 구분.
- Serve의 신원 헤더는 승인된 프록시 경로에서만 신뢰. 원본 IP 전달 방식은 시험 필요.
- WebRTC 미디어 경로에도 접근 정책 적용. Tailnet 주소 ICE 우선 검토, 불필요한 공용 STUN/TURN 배제, 실제 ICE 경로 확인.
- 동일 Origin, 불필요한 CORS 금지, 변경 요청 Origin 검증 및 필요한 CSRF 방어.
- 입력 검증, SQL Injection/명령어 삽입/HTML Injection 방지, 내부 오류 정보 제한.
- 초기 TLS: Client → Serve → Nginx. 추후: Client → Tailscale → 자체 Proxy(Private CA) → 서비스. 신원 확인 방식 변경 필요. 기존 공개 CT 로그 기록은 제거되지 않는다.

### 10.7 선택적 애플리케이션 암호화 계층 (P3)

기존 WireGuard와 TLS/DTLS-SRTP 위에 독립 키 기반의 애플리케이션 암호화를 선택적으로 도입하기 위한 확장 경계를 정의한다. 초기 MVP는 추가 암호화 OFF이며 기존 네트워크 및 전송 암호화는 유지한다.

송신: Capture/Encoding → Media Server → 프로토콜별 Encryption Adapter → TLS/SRTP → WireGuard. 수신은 역순의 Decryption Adapter → Player. 이는 논리적 예시이며 MediaMTX 자체를 신뢰 경계 밖에 두려면 암호화 위치를 MediaMTX 이전으로 이동하고 호환성을 별도 검증해야 한다.

공통 인터페이스: CryptoProvider, EncryptionAdapter, DecryptionAdapter, KeyManager, NonceManager, EncryptionPolicy. AES-256-GCM 후보를 검토하되 실제 wire format은 프로토콜별 표준을 우선한다. HLS AES-128-CBC와 WebRTC SFrame은 서로 다른 프로파일이다. 일반 H.264 스트림에 임의 암호문을 삽입하지 않는다.

키의 독립적인 등록·배포·회전·폐기 및 동일 키 내 nonce 유일성을 보장해야 하며, REQUIRED 모드에서는 미지원 또는 인증 오류 시 평문으로 자동 전환하지 않는다. 브라우저 코드의 신뢰성과 서버의 평문 접근 범위를 명시한다.

상세 모듈 계약, 디렉터리, 신뢰 경계, 프로토콜별 삽입점, 보안 시험 CT-001~010은 [CRYPTO.md](CRYPTO.md)를 따른다. 이번 개정에서 데이터베이스 스키마, 기본 포트, 전송 프로토콜, 초기 구현 동작은 변경하지 않는다.

## 11. 설정 관리

| 정보 | 기준 저장소 |
|---|---|
| 카메라 등록·인코딩 설정 | SQLite |
| 미디어 서버 전역 설정 | mediamtx.yml |
| 네트워크 접근 정책 | Tailscale |
| 프록시 | nginx.docker.conf (Compose), nginx.conf (네이티브) |
| 백엔드 전역 설정 | Compose 환경변수(.env) 및 설정 파일 |
| 클라이언트 환경 설정 | localStorage |
| 런타임 상태 | 프로그램 및 메모리 |
| 시험 결과 | CSV/JSON |

자동 생성된 실행 설정을 별도의 기준 설정으로 취급하지 않는다.

## 12. 디렉터리 구조

```text
apps/
  server/
    src/snr_server/
      main.py
      settings.py
      api/ (routes, security)
      application/ (cameras, sessions, supervisor)
      domain/ (models, schemas, errors, identity, contracts)
      infrastructure/ (capture, persistence/database, faults)
    tests/
    Dockerfile
    requirements.txt
    requirements-dev.txt
    pyproject.toml
  client/
    src/ (api, controllers, players, views, styles, app.js)
    public/
    scripts/build.py
    tests/
    package.json
    Dockerfile
contracts/ (api-routes.json, fault-codes.json)
infrastructure/ (nginx, mediamtx)
deployment/docker/entrypoint.py
tests/integration/smoke.py
scripts/export_openapi.py
docs/
compose.yaml
compose.camera.yaml
.env.example
```

Server와 Client는 동일 Monorepo에 두되 소스, 빌드, 시험 경계를 분리한다. 공통 계약은 contracts에서 관리한다. Server composition root에서 서비스 및 라우터를 조립한다. 서비스는 일부 HTTP 타입 및 SQL에 직접 의존하므로 완전한 Clean Architecture/Repository abstraction이라고 보지는 않는다. Client 빌드는 정적 리소스와 공통 장애 코드 모듈을 dist에 생성한다. HTTP 및 데이터 호환성, 기존 Named Volume과 네트워크 경계를 유지한다. [REFACTORING](REFACTORING.md) 참조.

## 13. 운영 및 장애 복구

Compose 기본 실행: apps/client/Dockerfile 및 apps/server/Dockerfile 독립 빌드, gateway → MediaMTX → backend 시작. backend는 Control API 준비를 확인한 뒤 Uvicorn을 시작한다. Healthcheck는 gateway/API와 미디어 서버 응답을 검증하되 실제 영상 출력은 보증하지 않는다. gateway 교체 시 전체 스택 down/up을 사용하고 Named Volume을 보존한다. Linux 물리 카메라는 compose.camera.yaml로 명시적 매핑한다. Windows/macOS Docker Desktop은 합성 영상 기준이며 네이티브 장치 연결은 별도 검증한다. 아래 일반적인 생명주기 설명은 네이티브 구성에도 적용된다.


실행 순서: Tailscale 확인 → 설정 검증 → MediaMTX → FastAPI/DB 초기화 → 활성 카메라 조회 → FFmpeg → Nginx → Serve 확인 → 준비 상태 검증.
종료: 신규 요청 제한 → 세션 종료 → FFmpeg 종료 → FastAPI 종료 → MediaMTX 종료 → Nginx 종료. 다른 서비스가 사용 중인 Tailscale은 임의 중단하지 않는다.
재시작: 미완료 세션 정리(UNKNOWN/TIMEOUT), 활성 카메라 설정으로 수집 재구성.

| 장애 | 처리 |
|---|---|
| 카메라 분리 | ERROR 및 로그 |
| FFmpeg 비정상 종료 | 오류 기록 및 정책에 따른 재시작 |
| MediaMTX 연결 실패 | 스트림 불가 |
| SQLite 접근 실패 | 관리 API 오류 |
| 네트워크 단절 | 재생 오류 및 세션 만료 |
| 종료 이벤트 누락 | Heartbeat Timeout |
| 인증서 오류 | 연결 실패 |
| 시스템 재시작 | 설정 복원 및 세션 정리 |

### 13.1 장애 감시 및 복구 (초기 구현)

FaultManager, Supervisor와 FFmpeg progress reader를 추가한다. 5초 주기 상태 감시, 20초 영상 진행 정지 감지, 카메라당 자동 재시작 최대 3회, 30/60초 재시도 간격을 사용한다. MediaMTX Control API가 확인되지 않으면 재시작을 보류하며 비활성화된 카메라는 복구하지 않는다. 수동 Retry 또는 60초 연속 ONLINE 관측 후 예산 초기화. 브라우저의 전경 재생 진행 정지 또는 버퍼링 20초 초과 시 재생 종료. 활성 장애는 메모리, 이력은 독립적인 회전 JSONL로 보관한다. 데이터베이스 오류는 HTTP 503으로 구분하되 자동 파괴적 복구는 금지한다. 상세 코드와 API는 [FAULTS](FAULTS.md) 참조. 실제 장애 주입 시험 미수행.

## 14. 로깅 및 개인정보
Compose에서는 FastAPI, MediaMTX, Nginx의 stdout/stderr를 Docker local 로그 드라이버로 수집한다. 카메라별 FFmpeg 로그 및 SQLite는 snr-runtime Named Volume의 /app/runtime에 저장한다. 네이티브 실행은 기존 로컬 로그 경로를 사용한다.
Death Note 논리 세션은 SQLite에 별도 보관. 로그는 Host 내부 저장, 30일 보관 잠정 제안(FFmpeg 파일 로그 자동 정리는 아직 미구현, 컨테이너 로그는 크기 기반 회전). Git 제외: DB/WAL, runtime/, 실제 환경변수, 개인키, 실행 로그, 영상, 개인정보 포함 시험 결과. 예제 설정 및 마이그레이션은 Git 관리.

## 15. 시험 설계

Compose 검증 항목: 구성 해석, 이미지 빌드, 컨테이너 상태, 합성 영상, Linux V4L2, 영속 볼륨, 포트 격리, 비인가 접근 차단, PC/모바일 재생. 테스트는 docker compose --profile test run --build --rm --no-deps test로 실행하며 실제 미디어 및 보안 시험과 구분한다. 현재 실행 검증은 미수행이다.

| ID | 단위 시험 |
|---|---|
| UT-001 | 카메라 이름 검증 |
| UT-002 | 인코딩 설정 검증 |
| UT-003 | 중복 등록 방지 |
| UT-004 | FFmpeg 인자 생성 |
| UT-005 | 세션 생성/종료 |
| UT-006 | Heartbeat 만료 |
| UT-007 | 지속시간 계산 |
| UT-008 | 상태 변경 검증 |

| ID | 통합 시험 |
|---|---|
| IT-001 | FFmpeg–MediaMTX |
| IT-002 | FastAPI–SQLite |
| IT-003 | 등록 및 영상 제공 |
| IT-004 | 설정 변경 및 재시작 |
| IT-005 | PWA 재생 |
| IT-006 | 프로토콜 전환 |
| IT-007 | 카메라 전환 |
| IT-008 | Death Note 기록 |
| IT-009 | Host 재시작 복구 |
| IT-010 | 비활성화 및 접근 차단 |

| ID | 보안 시험 |
|---|---|
| ST-001 | 승인 장치 접근 |
| ST-002 | 미허가 장치 차단 |
| ST-003 | 공개 인터넷 접근 차단 |
| ST-004 | 관리 API 직접 접근 차단 |
| ST-005 | 신원 헤더 위조 방지 |
| ST-006 | SQL Injection 방지 |
| ST-007 | 명령어 삽입 방지 |
| ST-008 | HTTPS 인증서 검증 |
| ST-009 | WebRTC 미디어 경로 검증 |
| ST-010 | IPv4/IPv6 노출 점검 |
| ST-011 | 캐싱 및 개인정보 노출 점검 |
| ST-012 | 세션 갱신/종료 권한 검증 |

RTSP/TCP, RTSP/UDP, HLS, LL-HLS, WebRTC를 동일 영상 입력 및 인코딩 조건으로 시험한다. End-to-End Latency, Startup Latency, Output FPS, Dropped Frames, Network Throughput, CPU/GPU/Memory Usage, Recovery Time을 측정하고 Tailscale 직접/중계 연결을 구분한다. 결과에 따라 최종 운영 프로토콜을 선정한다.

## 16. 개발 단계

1. 영상 파이프라인: FFmpeg, MediaMTX, RTSP, HLS/WebRTC 기초 시험.
2. 관리 백엔드: FastAPI, SQLite, Repository/Service, 관리 API 및 실행 관리.
3. 클라이언트: Monitor, Shinigami, Player Adapter, HLS/WebRTC, Serve/PWA.
4. Death Note: 세션 생성/종료, 신원 확인, Heartbeat/Timeout, 조회 UI.
5. 성능 및 안정성: 비교 시험, 최종 프로토콜, 복구, 장시간 시험, 미사용 리스너 비활성화.
6. 운영 및 보안: Diagnostics, 자동 복구, Private CA, 필요 시 GStreamer/go2rtc.

7. 선택적 미디어 암호화(P3): 독립 키 관리 및 호환 가능한 표준 프로파일 선정, 암호화 어댑터 구현, 무결성·재전송·성능 시험. 기본 OFF 유지.

## 17. 아키텍처 결정 기록

| ADR | 결정 |
|---|---|
| ADR-001 | 단일 Host 자체 호스팅 |
| ADR-002 | 모듈러 모놀리식 백엔드 |
| ADR-003 | Python/FastAPI 우선 |
| ADR-004 | MediaMTX 우선 |
| ADR-005 | 영상 데이터는 관리 백엔드 미경유 |
| ADR-006 | 최종 프로토콜 사전 확정 금지 |
| ADR-007 | Vanilla JS PWA |
| ADR-008 | UI와 Player Adapter 분리 |
| ADR-009 | SQLite |
| ADR-010 | 두 테이블 독립 정수형 PK |
| ADR-011 | Tailscale 접근 제한 |
| ADR-012 | 초기 Serve, 추후 Private CA |
| ADR-013 | GStreamer 추후 |
| ADR-014 | go2rtc 선택 비교 후보 |
| ADR-015 | 복수 등록, 초기 단일 영상 재생 |
| ADR-016 | Diagnostics P2 |
| ADR-017 | 논리 세션과 미디어 로그 분리 |
| ADR-018 | 선택적 애플리케이션 암호화 경계 및 독립적 키 관리 (P3, 초기 OFF) |

| ADR-019 | Docker Compose 기본 배포, 네이티브 대체 경로 유지 |
| ADR-020 | 공유 전용 네트워크 네임스페이스 및 Host Tailscale, 루프백 포트 게시 |

| ADR-021 | 공통 장애 코드, 독립 로컬 저널 및 제한된 자동 복구 |

| ADR-022 | Server/Client Monorepo 내부 분리, 독립 빌드 및 공통 계약 |

## 18. 미확정 사항

Host OS, 카메라 식별, 최종 코덱·프로토콜·인코딩 설정, 미디어 서버 최종 선택, Docker 실환경 호환성 및 물리 장치 접근, 원본 IP 전달, 미디어 세션 매핑, Private CA 구현체, 로그 보관 기간. FastAPI/sqlite3, ID 기반 경로, Heartbeat 및 포트 수치는 잠정 설계값이다. MVP 및 Docker 구성 파일은 구현되었으나 실제 구동·통합 테스트는 아직 수행하지 않았다.

추가 암호화의 프로파일, 삽입 위치, 독립적 키 수립 방식 및 브라우저 신뢰 모델은 미확정이다.

## 19. 참고 자료
- [컨테이너 배포 명세](DEPLOYMENT.md)
- [설치 가이드](guides/installation.ko.md), [운영 가이드](guides/operation.ko.md)
- https://docs.docker.com/reference/compose-file/workload-spec/
- https://docs.docker.com/engine/network/port-publishing/
- [SRS](SRS.md), [FDS](FDS.md), [UID](UID.md), [ERD](ERD.md)
- https://mediamtx.org/docs/kickoff/introduction
- https://mediamtx.org/docs/references/configuration-file
- https://mediamtx.org/docs/references/control-api
- https://mediamtx.org/docs/features/hooks
- https://mediamtx.org/docs/read/web-browsers
- https://mediamtx.org/docs/features/expose-the-server-in-a-subfolder
- https://ffmpeg.org/documentation.html
- https://fastapi.tiangolo.com/tutorial/sql-databases/
- https://docs.python.org/3/library/sqlite3.html
- https://www.sqlite.org/pragma.html
- https://www.sqlite.org/foreignkeys.html
- https://tailscale.com/docs/features/tailscale-serve
- https://tailscale.com/docs/features/access-control/grants
- https://tailscale.com/docs/how-to/set-up-https-certificates
- https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps
- https://github.com/video-dev/hls.js

## 변경 이력

| 버전 | 작성일 | 변경 사항 |
|---|---|---|
| 0.0.1 | 2026-12-10 | 초기 설계 및 주요 다이어그램 |
| 0.0.1 | 2026-12-10 | 추가 암호화 확장 경계, ADR-018 및 Phase 7 추가 |
| 0.0.1 | 2026-12-10 | Docker Compose 기본 배포 및 운영·보안 설계 갱신(ADR-019~020) |
| 0.0.1 | 2026-12-11 | 공통 장애 관리 및 Diagnostics 초기 구현 설계 반영 |
| 0.0.1 | 2026-12-11 | Server/Client 분리, 공통 계약 및 독립 빌드 반영 |

## 독립 암호화 구현 부록 (2026-12-11, 현행)

SNR-HLS-GCM-1은 OFF 기본 및 실험 opt-in REQUIRED 정책이다. Server infrastructure/crypto/{primitives,key_store,media,local_admin}.py, application/crypto_sessions.py, api/crypto_routes.py를 사용한다. Client crypto/{keys,auth,hls-loader}.js 및 views/enrollment.js를 사용한다. 공통 프로파일은 contracts/crypto-policy.json에 기록된다. 기존 단일 backend의 전용 media route에서 MediaMTX 전체 HLS 리소스를 bounded fetch하여 인증 암호화한다. API는 인증 Bearer 토큰과 기존 HTTPS/Tailscale에 의존하며 제어 데이터 자체의 독립 AEAD는 제공하지 않는다. REQUIRED는 기존 평문 HLS/WebRTC 경로를 차단하고 HLS/fMP4만 지원한다. 내부 Host 및 MediaMTX는 신뢰 영역이며 악성 동일 Origin JavaScript나 Host 침해는 방어 범위 밖이다. 별도 POSIX 키 볼륨과 additive SQLite migration을 사용한다. 자세한 프로파일·제약·시험은 [CRYPTO](CRYPTO.md), [CRYPTO-PLAN](CRYPTO-PLAN.md), [DEPLOYMENT](DEPLOYMENT.md).
