# Initial SRS traceability matrix
Reconstructed SRS IDs; original not available. Candidate code locations below are not exhaustive line-level audit. Historical automated evidence applies only to tested baseline. All acceptance verification remains open unless recorded with exact commit in TEST-REPORT. Paths abbreviated relative to apps/server/src/snr_server where applicable.

| ID | Requirement | Candidate implementation/test evidence | Implementation review | Acceptance |
|---|---|---|---|---|
| FR-CAP-001 | Host에 연결된 영상 입력 장치를 식별하고 목록을 제공해야 한다. | infrastructure/capture.py; application/cameras.py | Partial | Not verified |
| FR-CAP-002 | 선택한 카메라에서 영상을 수집하고 시작·종료할 수 있어야 한다. | infrastructure/capture.py; application/cameras.py | Candidate; review required | Not verified |
| FR-CAP-003 | 장치 미연결 및 수집 실패를 정상 상태와 구분해야 한다. | infrastructure/capture.py; application/cameras.py | Candidate; review required | Not verified |
| FR-ENC-001 | 해상도, FPS, 코덱 및 인코딩 조건을 설정할 수 있어야 한다. | infrastructure/capture.py; application/cameras.py | Candidate; review required | Not verified |
| FR-ENC-002 | 장치와 인코더가 지원하는 설정을 검증해야 한다. | infrastructure/capture.py; application/cameras.py | Partial | Not verified |
| FR-ENC-003 | 인코딩 설정을 변경하거나 구현체를 교체할 수 있는 경계를 제공해야 한다. | infrastructure/capture.py; application/cameras.py | Candidate; review required | Not verified |
| FR-STR-001 | 수집·인코딩된 실시간 영상을 미디어 서버로 제공해야 한다. | application/cameras.py; infrastructure/mediamtx; tests/integration/smoke.py | Candidate; review required | Not verified |
| FR-STR-002 | 사용 가능한 영상 경로 및 프로토콜을 확인할 수 있어야 한다. | application/cameras.py; infrastructure/mediamtx; tests/integration/smoke.py | Candidate; review required | Not verified |
| FR-STR-003 | HLS/LL-HLS 및 WebRTC를 브라우저에서 검증할 수 있어야 한다. | application/cameras.py; infrastructure/mediamtx; tests/integration/smoke.py | Partial | Not verified |
| FR-STR-004 | RTSP/RTP TCP·UDP 재생을 별도 시험 도구로 검증할 수 있어야 한다. | application/cameras.py; infrastructure/mediamtx; tests/integration/smoke.py | Pending | Not verified |
| FR-STR-005 | 최종 운영 프로토콜을 설정할 수 있어야 한다. | application/cameras.py; infrastructure/mediamtx; tests/integration/smoke.py | Partial | Not verified |
| FR-STR-006 | 동일 영상 입력 및 인코딩 조건에서 다중 프로토콜 비교 시험을 수행할 수 있어야 한다. | application/cameras.py; infrastructure/mediamtx; tests/integration/smoke.py | Pending | Not verified |
| FR-CLI-001 | PC 및 모바일에서 서비스에 접근할 수 있어야 한다. | apps/client/src; apps/client/tests | Candidate; review required | Not verified |
| FR-CLI-002 | 반응형 UI 및 PWA 형태로 서비스를 제공해야 한다. | apps/client/src; apps/client/tests | Candidate; review required | Not verified |
| FR-CLI-003 | 사용자에게 카메라 선택 및 실시간 영상 화면을 제공해야 한다. | apps/client/src; apps/client/tests | Candidate; review required | Not verified |
| FR-PLY-001 | 영상 재생 구현체와 UI를 분리해야 한다. | apps/client/src; apps/client/tests | Candidate; review required | Not verified |
| FR-PLY-002 | 영상 수신 시작·종료 및 오류 상태를 확인할 수 있어야 한다. | apps/client/src; apps/client/tests | Candidate; review required | Not verified |
| FR-PLY-003 | 카메라나 프로토콜 전환 시 기존 재생 자원을 해제해야 한다. | apps/client/src; apps/client/tests | Candidate; review required | Not verified |
| FR-PLY-004 | 측정 가능한 재생 정보를 제공하고 측정 불가 항목을 구분해야 한다. | apps/client/src; apps/client/tests | Partial | Not verified |
| FR-OPS-001 | 카메라를 등록, 조회, 수정, 활성화 및 비활성화할 수 있어야 한다. | application/cameras.py; application/sessions.py; persistence/database.py | Candidate; review required | Not verified |
| FR-OPS-002 | 카메라별 설정을 영속적으로 관리해야 한다. | application/cameras.py; application/sessions.py; persistence/database.py | Candidate; review required | Not verified |
| FR-OPS-003 | 영상 접속 세션의 식별자, 카메라, 시작·종료 시각 및 확인 가능한 접속 주체를 기록해야 한다. | application/cameras.py; application/sessions.py; persistence/database.py | Candidate; review required | Not verified |
| FR-OPS-004 | 접속 이력 조회 및 필터링을 제공해야 한다. | application/cameras.py; application/sessions.py; persistence/database.py | Candidate; review required | Not verified |
| FR-OPS-005 | 종료 시각 및 접속 주체를 확인할 수 없는 경우 추정값 또는 미확인으로 구분해야 한다. | application/cameras.py; application/sessions.py; persistence/database.py | Partial | Not verified |
| FR-OPS-006 | 시스템 상태 및 장애 진단 기능을 제공해야 한다. | application/cameras.py; application/sessions.py; persistence/database.py | Partial | Not verified |
| FR-OPS-007 | 로그 보관 기간과 정리 정책을 제공해야 한다. | application/cameras.py; application/sessions.py; persistence/database.py | Pending | Not verified |
| SR-NET-001 | 공개 포트 포워딩과 Funnel을 초기 구성에서 사용하지 않는다. | api/security.py; compose.yaml; docs/guides/operation.ko.md | Candidate; review required | Not verified |
| SR-NET-002 | 영상 및 제어 경로 모두 승인된 Tailnet 접근 정책을 적용해야 한다. | api/security.py; compose.yaml; docs/guides/operation.ko.md | Candidate; review required | Not verified |
| SR-ACC-001 | 허가된 단말만 영상 및 관리 기능에 접근할 수 있어야 한다. | api/security.py; compose.yaml; docs/guides/operation.ko.md | Partial | Not verified |
| SR-ACC-002 | 내부 미디어 관리 인터페이스 및 DB를 외부에 직접 노출하지 않는다. | api/security.py; compose.yaml; docs/guides/operation.ko.md | Candidate; review required | Not verified |
| SR-ACC-003 | 사용자 입력과 접근 주체를 서버에서 검증해야 한다. | api/security.py; compose.yaml; docs/guides/operation.ko.md | Candidate; review required | Not verified |
| SR-TLS-001 | 웹 접근에 HTTPS를 적용한다. 초기 Tailscale Serve, 추후 Private CA 전환을 고려한다. | api/security.py; compose.yaml; docs/guides/operation.ko.md | Candidate; review required | Not verified |
| SR-PRV-001 | 불필요한 외부 API, CDN, 텔레메트리 및 영상 영속 캐싱을 배제한다. | api/security.py; compose.yaml; docs/guides/operation.ko.md | Candidate; review required | Not verified |
| SR-PRV-002 | 접속 이력과 설정은 Host 로컬에 보관하며 개인정보와 인증 비밀을 Git에서 제외한다. | api/security.py; compose.yaml; docs/guides/operation.ko.md | Candidate; review required | Not verified |
| SR-PRV-003 | Tailscale 제어 평면, 중계 및 공개 인증서 발급 과정의 메타데이터 노출 한계를 고려한다. | api/security.py; compose.yaml; docs/guides/operation.ko.md | Partial | Not verified |
| SR-CRY-001 | 기존 WireGuard 및 TLS/SRTP를 유지하고, 독립적인 미디어 암호화 경계를 선택적으로 지원할 수 있어야 한다. | infrastructure/crypto; application/crypto_sessions.py; tests/test_crypto.py | Partial | Not verified |
| SR-CRY-002 | 암호화 및 복호화 구현체는 프로토콜별 호환성과 검증 가능한 신뢰 경계를 고려하여 분리해야 한다. | infrastructure/crypto; application/crypto_sessions.py; tests/test_crypto.py | Partial | Not verified |
| SR-CRY-003 | 미디어 키는 기존 네트워크 및 TLS 자격 증명과 독립적으로 관리하며, 등록·배포·회전·폐기 정책을 정의해야 한다. | infrastructure/crypto; application/crypto_sessions.py; tests/test_crypto.py | Partial | Not verified |
| SR-CRY-004 | 암호화가 필수인 경우 호환성, 무결성 또는 키 검증 실패 시 평문으로 자동 전환하지 않아야 한다. | infrastructure/crypto; application/crypto_sessions.py; tests/test_crypto.py | Candidate; review required | Not verified |
| SR-CRY-005 | 암호화 키를 로그, SQLite, Git, URL 또는 localStorage에 저장하지 않아야 한다. | infrastructure/crypto; application/crypto_sessions.py; tests/test_crypto.py | Partial | Not verified |
| SR-CRY-006 | 동일 조건에서 암호화 적용 전후의 성능 및 실제 보호 범위를 검증해야 한다. | infrastructure/crypto; application/crypto_sessions.py; tests/test_crypto.py | Pending | Not verified |
| NFR-001 | 단일 Host 중심의 경량 구조와 낮은 운영 비용을 유지한다. | docs/SDS.md; TEST-PLAN.md | Candidate; review required | Not verified |
| NFR-002 | 수집, 미디어 서버 및 재생 구현체의 교체 가능성을 확보한다. | docs/SDS.md; TEST-PLAN.md | Candidate; review required | Not verified |
| NFR-003 | 구성 요소의 실행 여부와 서비스 준비 상태를 구분한다. | docs/SDS.md; TEST-PLAN.md | Candidate; review required | Not verified |
| NFR-004 | 정상 상태를 임의 추정하여 표시하지 않는다. | docs/SDS.md; TEST-PLAN.md | Candidate; review required | Not verified |
| NFR-005 | 사용자 이름, 장치 정보 및 IP를 검증할 수 없는 경우 미확인으로 기록한다. | docs/SDS.md; TEST-PLAN.md | Partial | Not verified |
| NFR-006 | 해상도, 지연, FPS, 자원 사용량을 동일 조건에서 비교하며 목표 수치는 시험 이후 결정한다. | docs/SDS.md; TEST-PLAN.md | Pending | Not verified |
| NFR-007 | 운영 설정과 실행 데이터를 분리하고 재현 가능한 설치 및 시험 절차를 제공한다. | docs/SDS.md; TEST-PLAN.md | Candidate; review required | Not verified |
| NFR-DEP-001 | Host 서비스와 정적 리소스는 Docker Compose를 기본 실행 경로로 제공해야 한다. | compose.yaml; apps/server; apps/client; contracts | Candidate; review required | Not verified |
| NFR-DEP-002 | 데이터와 실행 로그는 컨테이너 재생성 후에도 보존해야 한다. | compose.yaml; apps/server; apps/client; contracts | Candidate; review required | Not verified |
| NFR-DEP-003 | Host의 루프백 gateway만 게시하고 Tailscale 접근 제한을 유지해야 한다. | compose.yaml; apps/server; apps/client; contracts | Candidate; review required | Not verified |
| NFR-DEP-004 | 물리 장치는 필요한 영상 장치만 명시적으로 매핑해야 하며 privileged 모드를 기본 사용하지 않는다. | compose.yaml; apps/server; apps/client; contracts | Candidate; review required | Not verified |
| NFR-DEP-005 | 실행 준비 상태와 실제 영상 출력 성공을 구분하며 격리된 테스트 실행 환경을 제공해야 한다. | compose.yaml; apps/server; apps/client; contracts | Candidate; review required | Not verified |
| NFR-FAULT-001 | 장치·영상·세션·보안·DB·운영 자원의 관측 가능한 장애를 공통 코드로 구분한다. | infrastructure/faults.py; application/supervisor.py; tests/test_faults.py | Candidate; review required | Not verified |
| NFR-FAULT-002 | 장애 이력은 DB 장애 시에도 독립 저장 또는 메모리에서 조회 가능해야 한다. | infrastructure/faults.py; application/supervisor.py; tests/test_faults.py | Candidate; review required | Not verified |
| NFR-FAULT-003 | 자동 복구는 제한된 횟수로 수행하고 원인 미확인 시 불필요한 재시작을 방지한다. | infrastructure/faults.py; application/supervisor.py; tests/test_faults.py | Candidate; review required | Not verified |
| NFR-FAULT-004 | 확인할 수 없는 장애 및 클라이언트 보고를 검증된 서버 관측과 구분한다. | infrastructure/faults.py; application/supervisor.py; tests/test_faults.py | Candidate; review required | Not verified |
| NFR-ARCH-001 | Server와 Client의 소스·빌드·시험을 분리하되 Monorepo를 유지한다. | compose.yaml; apps/server; apps/client; contracts | Candidate; review required | Not verified |
| NFR-ARCH-002 | 기존 API 경로, DB 스키마, Compose 서비스명 및 영속 볼륨의 호환성을 유지한다. | compose.yaml; apps/server; apps/client; contracts | Candidate; review required | Not verified |
| NFR-ARCH-003 | 장애 카탈로그는 공통 계약을 기준으로 관리하고 공개 API 계약을 자동 검사한다. | compose.yaml; apps/server; apps/client; contracts | Candidate; review required | Not verified |
