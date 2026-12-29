# Ringo 설계 문서 · 0.0.1

PC의 USB 카메라부터 허가된 모바일 브라우저까지의 흐름은 [단일 PC 설계](SINGLE-HOST.ko.md)에 정리했다. 기존 설계의 실험 항목과 현재 구현은 각 명세의 단일 PC 항목을 기준으로 구분한다.

[Windows 웹캠과 Docker](WINDOWS-WEBCAM.ko.md)에서 Windows 송출기가 필요한 이유와 설치·복구 절차를 설명한다.

| 질문 | 문서 |
|---|---|
| 어떤 기능을 제공하는가 | [기능 정의](FDS.md) · [요구사항과 인수 조건](SRS.md) |
| 사용자가 보는 상태는 무엇인가 | [화면 정의](UID.md) · [오류와 복구](FAULTS.md) |
| 컴포넌트와 데이터는 어떻게 이어지는가 | [SDS](SDS.md) · [클래스](CLASS.md) · [시퀀스](SEQUENCE.md) · [ERD](ERD.md) |
| 어느 구간이 보호되는가 | [위협 모델](THREAT-MODEL.md) · [실험 암호화](CRYPTO.md) · [Misa 전용 RTSP와 탐색](DISCOVERY.ko.md) |
| Watari의 현재 상태는 무엇인가 | [개발 보류 및 기존 관리형 설치](WATARI-INTEGRATION.md) |
| 어떤 순서로 보안을 강화하는가 | [0.0.3 보안 평가서](ringo-security-review.ko.md) · [평가서 PDF](ringo-security-review.ko.pdf) · [권한 분리부터 영상 기밀성 경계 강화까지의 순차 작업서](ringo-security-work-plan.ko.md) |
| 어떻게 설치·검증하는가 | [배포](DEPLOYMENT.md) · [설치](guides/installation.ko.md) · [운영](guides/operation.ko.md) · [시험 계획](TEST-PLAN.md) · [시험 기록](TEST-REPORT.md) |
| 무엇이 남아 있는가 | [요구사항 추적](TRACEABILITY.md) · [알려진 문제](KNOWN-ISSUES.md) · [버전 관리](VERSIONING.md) |

도식은 [Mermaid 원본](diagrams/README.md)에서 생성한다. 브라우저 재생과 Misa의 내부 분석 구간은 서로 다른 권한과 성공 조건을 사용한다.
