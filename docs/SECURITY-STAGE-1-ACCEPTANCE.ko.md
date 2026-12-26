# 1단계 권한 분리 인수

[순차 작업서](ringo-security-work-plan.ko.md) · [인수 시험](TEST-PLAN.md) · [결과 기록](TEST-REPORT.md)

## 장비와 시험 범위

- Unix 소켓과 rootful Docker Engine을 지원하는 전용 Linux 시험 호스트를 준비한다. 실제 Serve 시험에는 Unix 소켓 연결을 지원하는 Tailscale과 격리된 시험 Tailnet을 사용한다. 운영 호스트·볼륨·자격·영상은 시험과 분리한다.
- 서로 다른 합성 영상 또는 촬영 동의를 받은 카메라 A와 B를 준비한다. 관리자 단말 한 대, A에만 접근하는 시청 단말 한 대, B에만 접근하는 시청 단말 한 대, 앱 미등록 단말 한 대를 사용한다. AT-004에서는 다른 네트워크에 연결한 승인 Windows 및 Android 단말의 실제 HTTPS 재생도 확인한다. 미등록 앱 단말과 Tailnet에서 제외한 단말을 구분해 기록한다.
- 분석 기능을 사용하는 배포는 추가로 Watari 전용 브리지와 승인된 Misa 읽기 계정을 검증한다. Watari와 Windows 호스트 송출은 별도 스택으로 실행한다.

## 1.1 실제 원격 경로 확인

[운영 가이드](guides/operation.ko.md)에 따라 시험 스택을 REQUIRED로 준비하고, 전용 Serve 소켓과 API 소켓의 소유권을 확인한다. 해당 시험 호스트에서 다음 명령을 사용한다.

```bash
docker compose config --quiet
docker compose ps
sudo stat -c '%U %a %n' /run/ringo-serve /run/ringo-serve/private
sudo test -S /run/ringo-serve/private/ingress.sock
docker compose exec -T backend sh -c 'test -S /run/ringo-api/api.sock'
docker compose exec -T backend python deployment/docker/entrypoint.py --health
tailscale status
tailscale serve status
tailscale funnel status
```

- [ ] AT-015에서 승인된 Serve 경로의 대상이 Unix 소켓인지 확인한다. 호스트와 분석 컨테이너에서 게시 및 수신 포트를 각각 확인한다. 로컬 개발 리스너는 닫고 암호화 REQUIRED를 확인한다. Funnel과 공개 포워딩을 사용하지 않는다.
- [ ] 별도 격리 스택에서 [전용 수신·브리지 시험](../tests/integration/identity_smoke.py)을 [통합 CI 절차](../.github/workflows/integration-ci.yml)에 따라 실행한다. 실제 Unix 소켓에서 올바른 시험 신원만 허용하고, 다른 분석 컨테이너에서는 RTSP 8554만 연결되는지 확인한다. 8080·8000·8001·8888·9997은 직접 연결이 거부돼야 한다. Misa에서 승인 경로의 첫 프레임이 나오고 승인되지 않은 경로가 거부되는지 기록한다.
- [ ] AT-004에서 승인 단말이 실제 HTTPS로 접속해 기기 인증과 허용 영상의 연속 재생을 완료하는지 확인한다. AT-005에서 승인되지 않은 실제 계정, 미등록 기기, 직접 LAN 연결과 시험 클라이언트가 제출한 신원 헤더의 처리 결과를 확인한다.

## 1.4 철회 전후

- [ ] [로컬 권한 절차](guides/crypto.ko.md)대로 관리자를 복구한 뒤 해당 역할의 기능을 확인한다. 이전 관리자의 앱 세션과 재인증은 거부돼야 한다. 실제 Tailnet 노드를 회수하는 절차는 아래와 같다.
- [ ] [권한표](ringo-security-work-plan.ko.md#12-관리자-복구와-권한-정책-도입--a2)에 맞춰 네 단말에서 목록·상태·영상·세션·이력과 관리 요청을 비교한다. 시청 단말의 설정 변경·카메라 중지·송출 자격 발급을 거부한 뒤 해당 카메라 설정과 자격 세대, 두 송출 연결의 상태가 유지되는지 확인한다. 호스트 콘솔에서 비교값을 확인하고 자격 원문이나 해시를 증적에 옮기지 않는다.
- [ ] 시청 단말 두 대에서 각각 A와 B를 재생한다. 타임스탬프와 마스킹한 대응표를 남긴 뒤 A 단말만 앱에서 철회한다. 검증한 로컬 앱 기기 ID를 `LOST_APP_DEVICE_ID`에 넣고 비공개 대화형 터미널에서 실행한다.

```bash
docker compose exec backend python -m snr_server.infrastructure.crypto.local_admin revoke "$LOST_APP_DEVICE_ID"
docker compose exec backend python -m snr_server.infrastructure.crypto.local_admin list
```

- [ ] 앱 권한, 활성 재생 세션, 키의 처리 상태를 확인한다. 명령이 불완전 상태를 보고하면 DB 또는 키 저장소에 대한 안내를 따라 같은 기기 ID로 다시 실행한다. 앱 철회를 확인한 직후, 시험 Tailnet에서 A의 연결을 회수하기 전에 A의 새 세그먼트·제어·재인증 요청이 거부되고 B의 신규 세그먼트가 수신·디코딩되는지 확인한다. Network 패널에서는 요청 시작 시각과 응답 상태만 기록한다. 이미 다운로드한 버퍼의 재생은 별도로 표시한다.
- [ ] 같은 A 단말의 **시험 Tailnet 노드**를 관리 콘솔의 Machines에서 확인하고 해당 노드의 접근을 제거한다. Grants가 같은 노드의 우회 접근을 허용하는지도 확인한다. A에서 새 HTTPS 접속을 시도해 Tailnet 접근이 회수됐음을 검증하고 B가 계속 수신하는지 확인한다. 브라우저에서 키를 지우는 동작은 그 브라우저의 저장소에만 적용된다.
- [ ] AT-004·005·012·015에 각각 UTC 시각, 커밋, 단말 별칭, 구성과 기대·실제 상태를 기록한다. 기록에 쿠키·기기 세션·키·QR·등록 원문과 마스킹하지 않은 노드 식별값을 넣지 않는다.

앱 처리나 Tailnet 회수 중 하나라도 실패하면 분실 단말 처리는 미완료다. 해당 시험 Serve 경로를 닫고 실패한 쪽만 재시도한다. 관리자 복구, 실제 권한표와 철회 시험 및 1.1 실제 경로 검증을 모두 마친 뒤에 1단계를 통과로 판정한다.

## 격리 회귀 시험

[revocation_smoke.py](../tests/integration/revocation_smoke.py)는 실제 Nginx와 MediaMTX, FFmpeg 송출 두 개, Chromium 시청 컨텍스트 두 개 및 로컬 관리 CLI를 사용하는 루프백 시험이다. 전용 Linux 시험 호스트에서는 [통합 CI](../.github/workflows/integration-ci.yml)의 ‘Verify one-device revocation’ 단계에 있는 격리 프로젝트, Compose 조합 및 REQUIRED 환경을 사용한다. 이 시험은 Tailnet 실기기 인수를 대체할 수 없다.
