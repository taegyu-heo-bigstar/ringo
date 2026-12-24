# ringo

[Misa 탐색과 전용 RTSP 연결](docs/DISCOVERY.ko.md) · 동일 PC에서 선택적으로 사용하는 UDP 탐색

> L、知っているか？ 死神はリンゴしか食べない。
>
> Now you can watch your Shinigami through your very own Note.

A lightweight, privacy-focused, self-hosted camera monitoring system.

PC와 모바일에서 개인 카메라의 실시간 영상을 확인하는 개인정보 보호 중심의 경량 자체 호스팅 시스템.

**Version: 0.0.3 · Development preview · Docker Compose**

[PC USB 카메라에서 모바일까지 · 기밀성과 단일 PC 연동](docs/SINGLE-HOST.ko.md)

[Windows 웹캠에서 Docker로 송출 · 구조와 설치](docs/WINDOWS-WEBCAM.ko.md)

## Documentation / 문서

| Language | Project | Installation | Operation |
|---|---|---|---|
| English | [README](readme.en.md) | [Installation](docs/guides/installation.en.md) | [Operation](docs/guides/operation.en.md) |
| 한국어 | [README](readme.ko.md) | [설치](docs/guides/installation.ko.md) | [운영](docs/guides/operation.ko.md) |

Docker is the preferred Host deployment; clients use a browser/PWA. Native execution remains an alternative for camera compatibility.

## Design specifications / 설계 문서

[문서 목차](docs/README.md) · [클래스](docs/CLASS.md) · [시퀀스](docs/SEQUENCE.md) · [SRS](docs/SRS.md) · [FDS](docs/FDS.md) · [SDS](docs/SDS.md) · [ERD](docs/ERD.md) · [UID](docs/UID.md) · [CRYPTO](docs/CRYPTO.md) · [FAULTS](docs/FAULTS.md) · [DEPLOYMENT](docs/DEPLOYMENT.md)

## License / 라이선스

[MIT](LICENSE)

## Repository layout / 저장소 구조

- [Server](apps/server/README.md): FastAPI / FFmpeg / SQLite
- [Client](apps/client/README.md): shared PC/mobile PWA
- [Contracts](contracts/README.md): shared API and fault definitions
- Infrastructure and deployment are separate from application source; root Compose commands are unchanged.

Experimental QR-based application encryption (OFF by default): [한국어](docs/guides/crypto.ko.md) / [English](docs/guides/crypto.en.md).

## Stabilization / 안정화

[Traceability](docs/TRACEABILITY.md) · [Test plan](docs/TEST-PLAN.md) · [Test report](docs/TEST-REPORT.md) · [Known issues](docs/KNOWN-ISSUES.md) · [Changelog](docs/CHANGELOG.md)

See [version management](docs/VERSIONING.md).
