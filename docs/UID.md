# Shinigami no Ringo — User Interface Definition (UID)

> 아래 초기 명세에는 계획 항목도 포함된다. 현재 동작과 인수 조건은 이 문서 끝의 단일 PC 항목과 [문서 목차](README.md)를 함께 참고한다.

| 문서 정보 | 내용 |
|---|---|
| 프로젝트명 | shinigami-no-ringo |
| 문서 버전 | 0.0.1 |
| 작성일 | 2026-12-10 |
| 대상 플랫폼 | PC 및 모바일 |
| 클라이언트 | Web / PWA |
| 관련 문서 | SRS, FDS, ERD |
| 문서 상태 | 초기 화면 설계 |

## 1. 화면 설계 원칙
PC 및 모바일에서 동일한 반응형 웹 애플리케이션을 사용한다. 영상 모니터링을 중심으로 구성하고 불필요한 사용자 조작과 화면 전환을 최소화한다. 영상 재생 구현체와 UI를 분리한다. 확인되지 않은 시스템 상태를 임의 추정하여 표시하지 않는다. 세계관은 화면 이름, 색상 및 일부 문구에 반영하되 기능의 명확성을 저해하지 않는다.

| 항목 | 정의 |
|---|---|
| 기본 테마 | Dark Mode |
| 주 배경색 | #121212 |
| 보조 배경색 | #1E1E1E |
| 기본 문자색 | #E5E5E5 |
| 강조색 | #B91C1C |
| 정상 / 주의 / 오류 | Green / Amber / Red |
| 기본 폰트 | 시스템 Sans-serif |
| 장식 | 최소화 |

## 2. 화면 목록

| 화면 ID | 화면명 | 경로 예시 | 우선순위 |
|---|---|---|---|
| UI-001 | Monitor | / | P0 |
| UI-002 | Shinigami | /shinigami | P0 |
| UI-003 | Summon a Shinigami | /shinigami/new | P0 |
| UI-004 | Shinigami Details | /shinigami/{id} | P0 |
| UI-005 | Death Note | /death-note | P1 |
| UI-006 | Death Note Details | /death-note/{id} | P1 |
| UI-007 | Settings | /settings | P1 |
| UI-008 | Diagnostics | /diagnostics | P2 |
| UI-009 | Error | 공통 | P0 |

경로는 논리적 예시이며 독립 HTML 페이지일 필요는 없다. Diagnostics 우선순위는 후속 SDS와 일치하도록 P2로 조정하였다.

## 3. 공통 레이아웃
PC는 좌측 사이드바, 모바일은 하단 내비게이션 또는 접을 수 있는 메뉴를 기본으로 한다. Monitor, Shinigami, Death Note, Settings, Diagnostics를 제공한다. 주요 기능은 마우스 및 터치 입력을 지원한다.
공통 상태 정보: Connection(Host 서비스 접속 상태), Active Shinigami(활성 카메라 수), Version. 일반 웹 요청 실패를 Tailscale 연결 해제로 단정하지 않는다.

## 4. UI-001 — Monitor
최초 화면이며 활성화된 Shinigami의 실시간 영상을 확인한다.

| 요소 ID | 요소명 | 유형 | 기능 |
|---|---|---|---|
| MON-01 | Shinigami Selector | Select | 카메라 선택 |
| MON-02 | Video Player | Video | 실시간 영상 출력 |
| MON-03 | Playback Status | Indicator | 재생 상태 |
| MON-04 | Play | Button | 재생 시작 |
| MON-05 | Stop | Button | 영상 수신 종료 |
| MON-06 | Fullscreen | Button | 전체 화면 |
| MON-07 | Protocol | Select | 프로토콜 선택 |
| MON-08 | Statistics | Button | 통계 패널 표시 |
| MON-09 | Retry | Button | 연결 재시도 |

| 상태 | 표시 문구 |
|---|---|
| IDLE | Ready |
| CONNECTING | Connecting... |
| PLAYING | Live |
| BUFFERING | Buffering... |
| RECONNECTING | Reconnecting... |
| STOPPED | Stopped |
| ERROR | Connection failed |

사용자는 카메라와 지원 프로토콜을 선택하고 Play를 눌러 수신을 시작한다. Stop은 해당 세션을 종료한다. 카메라 및 프로토콜 전환 시 기존 세션과 연결을 해제하고 새로운 연결을 시작한다. 초기에는 단일 카메라 재생만 지원하며 동시 재생 및 분할 화면은 추후 확장한다.

성능 정보 패널: Protocol, Resolution(px), Frame Rate(FPS), Bitrate(Mbps), Dropped Frames(frames), Startup Time(ms), End-to-End Latency(ms), Connection Duration(hh:mm:ss). 측정 불가 항목은 N/A. RTSP 직접 재생은 초기 웹 플레이어 범위에 포함하지 않는다.
관련 기능: CLI-003~009, PLY-001~006 (FDS 원문 ID 대조 필요).

## 5. UI-002 — Shinigami
등록된 카메라 목록 및 관리 화면.

| 요소 ID | 요소명 | 유형 | 기능 |
|---|---|---|---|
| SHI-01 | Shinigami List | List/Table | 카메라 목록 |
| SHI-02 | Summon | Button | 등록 화면 이동 |
| SHI-03 | View | Button | Monitor 이동 |
| SHI-04 | Details | Button | 상세 조회 |
| SHI-05 | Enable / Disable | Toggle | 활성화 설정 |
| SHI-06 | Refresh | Button | 갱신 |

목록: Name, Device(device_identifier), Resolution(width × height), Frame Rate, Codec, Status.

| 표시 상태 | 설명 |
|---|---|
| Disabled | 관리자가 비활성화 |
| Offline | 실행 중인 영상 소스 없음 |
| Starting | 수집 시작 중 |
| Online | 스트림 제공 가능 |
| Error | 확인된 오류 |
| Unknown | 실행 상태 확인 불가 |

활성화 설정과 실제 실행 상태를 구분한다. 빈 목록: "No Shinigami summoned." 영상 제공이 불가능하면 View를 비활성화하거나 상태를 안내한다.

## 6. UI-003 — Summon a Shinigami

| 요소 ID | 입력 항목 | 유형 | 필수 여부 |
|---|---|---|---|
| REG-01 | Name | Text | 필수 |
| REG-02 | Camera Device | Select | 필수 |
| REG-03 | Description | Text | 선택 |
| REG-04 | Width | Integer | 필수 |
| REG-05 | Height | Integer | 필수 |
| REG-06 | Frame Rate | Select/Number | 필수 |
| REG-07 | Codec | Select | 필수 |
| REG-08 | Bitrate | Integer | 선택 |
| REG-09 | GOP Size | Integer | 선택 |
| REG-10 | Stream Path | Text | 자동 생성 / 선택 수정 |
| REG-11 | Enabled | Toggle | 필수 |
| REG-12 | Summon | Button | 등록 |
| REG-13 | Cancel | Button | 취소 |

기본 이름: ryuk, rem, shinigami-dai-o, sidoh, gelus, midora 순으로 미사용 이름 제안. 소진 시 shinigami-01 등 순번 사용.

검증: 이름 1~32자, 영문 소문자/숫자/하이픈, 중복 금지. 접근 가능한 장치만 선택. 장치 및 인코더 지원 해상도와 FPS로 제한. Bitrate/GOP는 양수 또는 미지정. Stream Path는 유효한 형식 및 고유성 검증.
등록 성공 시 shinigami 레코드 생성 후 목록 이동. 실패 시 입력값 유지 및 오류 표시. 등록 성공과 영상 시작 성공은 구분한다.

## 7. UI-004 — Shinigami Details

표시: ID, Name, Description, Device Identifier, Device Path, Stream Path, Resolution, FPS, Codec, Bitrate, GOP Size, Enabled, Created At, Updated At, Runtime Status.

조작: Edit, Save, Cancel, View, Enable/Disable, Connection History.

이름 변경 시 ID 및 접속 이력 유지. 영상 인코딩 변경 시 프로세스 재시작 가능성을 안내한다. 기존 세션에 영향을 주는 변경에는 확인을 요구한다. 물리적 삭제는 초기 제외, 비활성화 우선.

## 8. UI-005 — Death Note

| 요소 ID | 요소명 | 유형 | 기능 |
|---|---|---|---|
| DN-01 | History Table | Table | 접속 기록 |
| DN-02 | Shinigami Filter | Select | 카메라별 필터 |
| DN-03 | IP Filter | Text | IP 검색 |
| DN-04 | Date Range | Date Range | 조회 기간 |
| DN-05 | Protocol Filter | Select | 프로토콜 필터 |
| DN-06 | Status Filter | Select | 세션 상태 필터 |
| DN-07 | Details | Button | 상세 조회 |
| DN-08 | Pagination | Navigation | 페이지 이동 |
| DN-09 | Refresh | Button | 갱신 |

목록: IP Address, Shinigami, Protocol, Time of Entry, Time of Death, Duration, Status, Cause of Death. started_at 내림차순 기본 정렬.

| 세션 상태 | 표시 |
|---|---|
| ACTIVE | Alive |
| CLOSED | Dead |
| TIMEOUT | Dead — Timeout |
| ERROR | Dead — Error |
| UNKNOWN | Unknown |

종료 시 기본 사인 Heart Attack, 실제 종료 원인은 termination_reason으로 별도 관리한다. 진행 중인 세션에는 사망 시각과 사인을 표시하지 않는다. 지속시간은 ended_at - started_at이며 진행 중에는 확인된 시간까지만 표시한다. 추정 종료 시각은 정상 종료와 구분한다.

## 9. UI-006 — Death Note Details
표시: Record ID, Session ID, Shinigami, IP Address, Device Name, User Identity, Protocol, Transport, Time of Entry, Last Seen, Time of Death, Duration, Bytes Sent, Status, Cause of Death, Termination Reason.
조작: 목록 복귀, Shinigami 상세 조회, 기록 복사. 임의 수정은 허용하지 않는다. 미확인 정보는 Unknown.

## 10. UI-007 — Settings

| 항목 | 유형 | 초기값 |
|---|---|---|
| Default Shinigami | Select | 미지정 |
| Preferred Protocol | Select | 시험 후 결정 |
| Auto Play | Toggle | Off |
| Auto Reconnect | Toggle | 구현 전 비활성화 |
| Show Statistics | Toggle | Off |
| Theme | Select | Dark |
| Time Display | Select | Local Time |

필요한 설정만 localStorage에 저장한다. 인증 정보와 영상 데이터는 제외한다. 네트워크 정책, 인증서 및 포트는 일반 웹 설정에서 변경하지 않는다.

## 11. UI-008 — Diagnostics (P2)
Host Status, Media Server, Stream Status, Active Sessions, Available Protocols, CPU Usage, Memory Usage, Network Mode, Recent Errors를 표시한다. 수집 기능이 구현된 항목만 표시한다. MediaMTX 관리 API는 브라우저에서 직접 호출하지 않는다. 벤치마크 시험 도구는 일반 운영 화면과 구분한다.

## 12. UI-009 — Error

| 코드 | 표시 문구 |
|---|---|
| CONNECTION_FAILED | Unable to connect. |
| ACCESS_DENIED | Access denied. |
| CAMERA_UNAVAILABLE | Shinigami unavailable. |
| STREAM_UNAVAILABLE | Stream unavailable. |
| PLAYBACK_FAILED | Playback failed. |
| UNSUPPORTED_PROTOCOL | Unsupported protocol. |
| DUPLICATE_NAME | This name is already in use. |
| INVALID_CONFIG | Invalid configuration. |
| UNKNOWN_ERROR | An unexpected error occurred. |

Retry, Back, Home을 지원한다. 인증서 오류 및 웹 자체 로드 불가는 브라우저 오류 화면을 사용한다.

## 13. 화면 전환

![13. 화면 전환](diagrams/images/UID/01.png)

[Mermaid source](diagrams/sources/UID/01.mmd)

## 14. 데이터 연동

| 화면 | 데이터 출처 | 처리 |
|---|---|---|
| Monitor | Media Server, shinigami | 재생 및 조회 |
| Shinigami | shinigami | 목록 및 상태 |
| Summon | Host 장치, shinigami | 생성 |
| Shinigami Details | shinigami | 조회 및 변경 |
| Death Note / Details | death_note, shinigami | 조회 |
| Settings | localStorage | 환경 설정 |
| Diagnostics | Host, Media Server | 런타임 상태 |

브라우저는 SQLite에 직접 접근하지 않고 Host API를 이용한다. 상세 API 계약은 별도 명세에서 확정한다.

## 15. 보안
허가된 Tailnet 장치만 접근한다. 영상 조회와 설정 변경 권한을 구분 가능하게 설계하며 초기 단일 사용자 환경에서 별도 로그인/회원가입 화면은 제외한다. 서버 측 입력 검증, 내부 관리 인터페이스 비공개, 접속 기록 외부 전송 금지.

## 16. 구현 및 검증
- Phase 1: Monitor, Error
- Phase 2: Shinigami, Summon, Details
- Phase 3: Death Note 및 Details
- Phase 4: Settings, Diagnostics
- Phase 5: 선택적 분할 화면

Windows 및 Android 접근, 종횡비 유지, 전환 시 세션 종료, 중복 이름·잘못된 설정 거부, 이름 변경 후 이력 유지, 상태 표시 일치, 측정 불가값 구분, 미허가 접근 차단을 확인한다.

## 17. 참고
- [SRS](SRS.md), [FDS](FDS.md), [ERD](ERD.md), [SDS](SDS.md)
- https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps
- https://mediamtx.org/docs/read/web-browsers
- https://www.sqlite.org/foreignkeys.html

## 배포 참고

Host의 Docker gateway가 동일한 웹/PWA 리소스를 PC와 모바일에 제공한다. 클라이언트에 Docker 설치는 필요하지 않다. 화면 구성 및 기존 UI 계약은 변경하지 않는다. [DEPLOYMENT](DEPLOYMENT.md) 참조.

## Diagnostics 초기 구현 참고

실제 구현은 수동 갱신 방식의 시스템 상태, 활성 장애 및 최근 장애 이벤트 표를 제공한다. 관측 코드, 심각도, 카메라 ID, 상태, 출처, 시각을 표시하고 사용자 보고와 서버 관측을 구분한다. [FAULTS](FAULTS.md) 참조. 고급 진단 및 자동 갱신은 미구현.

## Client 소스 분리

apps/client/src/views에서 각 화면을 독립 모듈로 유지하고 controllers/players/api로 재생, 세션, 통신 책임을 분리한다. public과 dist를 구분하며 기존 화면 디자인 및 URL 계약은 유지한다.

## 변경 이력
| 버전 | 날짜 | 내용 |
|---|---|---|
| 0.0.1 | 2026-12-10 | 초기 화면 정의, 다중 카메라 관리 및 접속 이력; Diagnostics P2 반영 |
| 0.0.1 | 2026-12-10 | Docker 배포 관련 문서 연결 (화면 정의 변경 없음) |
| 0.0.1 | 2026-12-11 | Diagnostics 초기 구현 범위 갱신 |
| 0.0.1 | 2026-12-11 | Client 모듈 분리 반영 |

## Device Key (실험 프로파일)

Device Key 메뉴는 Host QR 실시간 스캔, 비밀 입력의 수동 등록, 소유 증명 후 로컬 승인 안내, Authenticate, Close session, Forget local key를 제공한다. 서버 폐기는 Host CLI에서 수행한다. Scanner는 화면 이탈 및 백그라운드 진입 시 정지하고 이미지를 저장하지 않는다. Monitor 통계의 Application encryption은 실제 첫 영상 출력 이전에는 Not verified로 표시한다. OFF 및 REQUIRED 정책과 기존 PWA 테마를 유지한다. [CRYPTO](CRYPTO.md).

## 모바일 상태와 사용자 조작

| 화면 | 진입과 주요 정보 | 조작 · 오류 · 종료 |
|---|---|---|
| UI-001 Monitor | 카메라, 프로토콜, 영상 영역, 연결 상태와 재생 통계 | Play는 기존 플레이어를 먼저 중지한다. Connecting → Live, 대기 시 Buffering을 표시한다. 중지 또는 오류 뒤에는 이전 영상 소스를 비운다. |
| Device Key | REQUIRED 또는 이전 등록 기기의 정책 변화 | QR 스캔·수동 입력 → 증명 확인 → PC 승인 대기 → 인증. 화면이 숨겨지면 스캔을 중단한다. 키 삭제와 서버 철회를 구분한다. |
| UI-005/006 Death Note | 카메라, 세션 시각, 상태와 종료 사유 | 테마상의 사인과 실제 종료 사유를 구분한다. Heartbeat 기반 추정값을 시청 증명으로 표시하지 않는다. |
| UI-008 Diagnostics | 게이트웨이와 백엔드 버전, 장애 이력 | version_drift의 true는 차이, false는 동일한 깨끗한 커밋, null은 확인 불가다. 상태 API가 실패해도 장애 이력은 별도 조회한다. |

### UI-001 좁은 화면의 검토 기준

```text
Host available                 Monitor
카메라 [ryuk ▼]           [HLS ▼]
┌────────────────────────────────┐
│           영상 영역             │
└────────────────────────────────┘
Live                    1280 × 720
[Play]                      [Stop]
애플리케이션 암호화 상태 · 세션 안내
```

이 배치는 검토용 예시다. 화면 회전과 잠금 복귀 후에도 중지 버튼과 오류 문구가 보여야 한다. 호스트 연결 가능, 첫 프레임 수신, 애플리케이션 암호화 상태를 따로 읽을 수 있어야 한다. OFF는 추가 암호화 설정이며 외부 구간 TLS 여부를 나타내지 않는다.

[클라이언트 상태 구현](../apps/client/src/controllers/player-controller.js) · [QR 화면](../apps/client/src/views/enrollment.js)
