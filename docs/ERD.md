# Shinigami no Ringo — Entity Relationship Diagram (ERD)

- Version: 0.0.1
- Date: 2026-12-10
- Status: Initial design
- DBMS: SQLite

## 1. ER Diagram

```mermaid
erDiagram
    SHINIGAMI ||--o{ DEATH_NOTE : observed

    SHINIGAMI {
        integer id PK
        string name UK
        string device_identifier
        string device_path
        string stream_path UK
        string description
        integer width
        integer height
        integer fps
        string codec
        integer bitrate_kbps
        integer gop_size
        boolean enabled
        datetime created_at
        datetime updated_at
    }

    DEATH_NOTE {
        integer id PK
        integer shinigami_id FK
        string session_id UK
        string ip_address
        string device_name
        string user_identity
        string protocol
        string transport
        datetime started_at
        datetime last_seen_at
        datetime ended_at
        integer bytes_sent
        string status
        string cause_of_death
        string device_id
        string encryption_profile
        string termination_reason
    }
```

## 2. shinigami

| 컬럼 | SQLite 타입 | 제약조건 | 역할 |
|---|---|---|---|
| id | INTEGER | PK | 불변 카메라 ID |
| name | TEXT | UNIQUE, NOT NULL | 사용자 지정 이름 |
| device_identifier | TEXT | NOT NULL | 카메라 식별 정보 |
| device_path | TEXT | NULL | OS 장치 접근 경로 |
| stream_path | TEXT | UNIQUE, NOT NULL | 미디어 서버 스트림 경로 |
| description | TEXT | NULL | 설명 |
| width | INTEGER | NOT NULL, > 0 | 설정 너비 |
| height | INTEGER | NOT NULL, > 0 | 설정 높이 |
| fps | INTEGER | NOT NULL, > 0 | 목표 FPS |
| codec | TEXT | NOT NULL | 코덱 |
| bitrate_kbps | INTEGER | NULL 또는 > 0 | 목표 비트레이트 |
| gop_size | INTEGER | NULL 또는 > 0 | 키프레임 간격 |
| enabled | INTEGER | NOT NULL, DEFAULT 1, 0/1 | 활성화 설정 |
| created_at | TEXT | NOT NULL | 등록 시각 |
| updated_at | TEXT | NOT NULL | 변경 시각 |

기본 이름은 ryuk, rem, shinigami-dai-o, sidoh, gelus, midora 순으로 미사용 이름을 제안한다. 모두 사용 중이면 shinigami-01 등 순번을 사용한다. 이름은 영문 소문자, 숫자, 하이픈을 허용하고 1~32자로 제한한다. 변경 후에도 ID와 접속 이력을 유지한다.

## 3. death_note

| 컬럼 | SQLite 타입 | 제약조건 | 역할 |
|---|---|---|---|
| id | INTEGER | PK | 기록 ID |
| shinigami_id | INTEGER | FK, NOT NULL | 카메라 참조 |
| session_id | TEXT | UNIQUE, NOT NULL | 논리 세션 식별자 |
| ip_address | TEXT | NULL | 확인된 접속 IP |
| device_name | TEXT | NULL | 확인된 장치 이름 |
| user_identity | TEXT | NULL | 확인된 사용자 |
| protocol | TEXT | NOT NULL | 재생 프로토콜 |
| transport | TEXT | NULL | 전송 방식 |
| started_at | TEXT | NOT NULL | 시작 시각 |
| last_seen_at | TEXT | NULL | 마지막 연결 확인 |
| ended_at | TEXT | NULL | 종료 시각 |
| bytes_sent | INTEGER | NULL 또는 >= 0 | 전송량 |
| status | TEXT | NOT NULL | 세션 상태 |
| cause_of_death | TEXT | NULL | 종료 시 Heart Attack |
| termination_reason | TEXT | NULL | 실제 종료 원인 |
| device_id | TEXT | NULL | 독립 인증 기기 ID |
| encryption_profile | TEXT | NULL | 논리 세션의 암호화 정책 프로파일 |

하나의 카메라는 0개 이상의 접속 기록을 가진다. 세션당 하나의 레코드를 생성한다. IP는 식별자가 아니다. 동일 IP에서 복수의 세션이 생성될 수 있다.

## 4. 제약 및 운영 정책
- FK: death_note.shinigami_id → shinigami.id, ON DELETE RESTRICT, ON UPDATE RESTRICT.
- 모든 SQLite 연결에서 PRAGMA foreign_keys = ON.
- 카메라 물리적 삭제보다 enabled = 0을 우선한다.
- UTC ISO 8601 문자열을 일관된 형식으로 저장한다.
- ACTIVE 세션의 ended_at 및 cause_of_death는 NULL.
- 종료 시 cause_of_death = Heart Attack, 실제 원인은 termination_reason.
- TIMEOUT 종료 시각은 추정값임을 status/종료 원인으로 구분한다.
- 지속시간은 시작·종료 시각 차이로 계산한다.
- 인덱스 후보: (shinigami_id, started_at), (started_at), (ip_address, started_at), (status, last_seen_at).

테이블 2개, 컬럼 32개(암호화 메타데이터 2개 추가). 실제 DDL 및 수집 가능 필드의 제약은 구현 시 검증한다.

## 컨테이너 저장소

Compose에서는 기존 두 테이블 및 데이터를 보존하며 snr-runtime Named Volume의 /app/runtime/data/shinigami.db에 저장한다. 데이터베이스 외부 게시 없음. 백업은 [운영 가이드](guides/operation.ko.md), 배포는 [DEPLOYMENT](DEPLOYMENT.md) 참조.

## 참고
- https://www.sqlite.org/lang_createtable.html
- https://www.sqlite.org/foreignkeys.html
- [SDS](SDS.md)

## 프로그램 분리 이후 저장 책임

SQLite는 Server의 infrastructure/persistence/database.py에서 관리한다. Client는 REST API를 통해서만 데이터를 조회/변경하며 DB 파일에 접근하지 않는다. 기존 데이터, Named Volume 및 /app/runtime/data/shinigami.db 경로는 유지한다.

## 암호화 메타데이터 Migration

PRAGMA user_version=1에서 death_note에 device_id 및 encryption_profile의 nullable TEXT 컬럼을 추가한다. 기존 행은 NULL로 유지한다. 기기 등록 메타데이터는 별도 POSIX Key Store에서 관리하므로 DB FK를 두지 않는다. Master/Session Key를 DB에 저장하지 않는다. enrollment 및 crypto session은 임시 상태이며 활성 인증 세션은 메모리 전용이다.
