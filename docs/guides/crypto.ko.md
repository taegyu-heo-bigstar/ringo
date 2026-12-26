# 독립 미디어 암호화 — 실험적 사용 가이드

[English](crypto.en.md) | **한국어**

버전 0.0.3 / SNR-HLS-GCM-1. OFF는 격리된 로컬 호환성 시험에만 사용한다. 원격 기동에는 REQUIRED가 필요하다. 실제 모바일·Tailnet 인수와 독립 보안 검토는 대기 중이다. 기존 Tailscale Grants와 HTTPS를 유지한다.

## 1. 격리된 로컬 시험

기존 Serve를 닫고 일관된 SQLite 백업을 만든다. 키 저장소는 별도로 암호화해 보관한다. 서버는 시작할 때 SQLite v2를 v3으로 이전한다. 카메라와 이력은 유지되고 기존 등록 기기의 역할과 허용 카메라는 호스트에서 다시 지정한다. 이전에 실패하면 원격 접근을 닫은 상태로 유지하고, 문제를 해결한 뒤 재시도하거나 호환 이미지와 백업 쌍을 복원한다. 실제 운영 스택과 분리된 시험 호스트에서 .env를 다음과 같이 설정한다.

```dotenv
SNR_LOCAL_DEV=1
SNR_ENABLE_TEST_SOURCE=1
SNR_CRYPTO_MODE=REQUIRED
SNR_CRYPTO_EXPERIMENTAL=1
SNR_HLS_PROTOCOL=HLS
SNR_HLS_VARIANT=fmp4
SNR_HLS_CDN_SECRET=<64 lowercase hex characters>
```

신뢰하는 로컬 터미널에서 `openssl rand -hex 32` 또는 Python의 `secrets.token_hex(32)`로 새 값을 생성해 .env에 직접 입력한다. 예시 문자열을 그대로 사용하지 않는다. 이 값은 MediaMTX의 내부 CDN 인증용이며 기기 PSK와 별개다. .env를 Git에 추가하거나 로그에 출력하지 않는다. `docker compose config --quiet`만 사용한다. Docker 관리자에게는 환경변수가 보일 수 있다. 기존 REQUIRED 배포에는 이 설정이 필요하며 OFF 배포에는 필요하지 않다.

```bash
docker compose down
docker compose up -d --build --wait
docker compose ps
```

Host에서 http://127.0.0.1:8080 을 열고 Settings 안의 Device Key를 확인한다. LOCAL_DEV는 Serve 및 LAN에 노출하지 않는다.

## 2. 기기 등록

Host의 신뢰할 수 있는 로컬 터미널에서 실행한다.

```bash
docker compose exec backend python -m snr_server.infrastructure.crypto.local_admin issue
```

Client에서 Settings → Device Key → Scan QR을 선택하고 Host 화면을 직접 스캔한다. 동일한 Origin으로 제공되는 Client에서만 등록된다. 스캔은 브라우저 메모리에서 처리되며 사진을 저장하거나 업로드하지 않는다. 키 등록 시점에 Host와 Client가 연결되어 있어야 한다. 모바일 카메라 권한과 HTTPS가 필요하며 실제 실기기 호환성은 검증 대상이다.

PC에서 직접 스캔할 수 없을 경우 `issue --manual`로 발급한 원문을 신뢰되는 로컬 방식으로 입력한다. 원격 화면 공유, 메신저, 클립보드 동기화, 터미널 녹화 및 QR 촬영을 피한다. 키 원문이 표시된 터미널의 스크롤백을 보호한다.

Client의 소유 증명 확인 후 Host에서 60초의 발급 유효시간 안에 다음 명령을 실행한다.

```bash
docker compose exec backend python -m snr_server.infrastructure.crypto.local_admin list
docker compose exec backend python -m snr_server.infrastructure.crypto.local_admin approve DEVICE_ID
```

키가 승인되면 호스트의 비공개 대화형 터미널에서 권한을 지정한다. 각 기기는 명시된 카메라만 재생할 수 있다.

```bash
docker compose exec backend python -m snr_server.infrastructure.crypto.local_admin init-admin ADMIN_DEVICE_ID --camera CAMERA_ID
docker compose exec backend python -m snr_server.infrastructure.crypto.local_admin grant VIEWER_DEVICE_ID --role viewer --camera CAMERA_ID
```

`--camera`를 반복해 여러 카메라를 지정할 수 있다. 목록은 매번 교체하며, 생략하면 시청 가능한 카메라가 없다. 한 번에 관리자 한 대를 지정한다. 빈 설치에서는 `init-admin`에 카메라를 생략하고 `allow-once ADMIN_DEVICE_ID create`로 첫 카메라 등록을 승인한다. 등록 후 `grant ADMIN_DEVICE_ID --role admin --camera CAMERA_ID`로 시청 권한을 부여한다.

Client에서 Authenticate를 선택하고 Monitor에서 HLS로 재생한다. 역할이나 허용 목록을 바꾸거나, 30분 세션이 끝나거나, 서버가 재시작되면 다시 인증한다. 시청 단말의 화면에는 허용된 카메라와 재생 기능이 표시된다. 관리자 이력과 진단도 허용 카메라로 제한한다. 서버는 제어 요청과 영상 요청에 같은 권한을 적용한다.

### 민감한 관리 요청 승인

승인한 관리 단말과 카메라를 지정하고, 60초 안에 해당 동작을 한 번 요청한다.

```bash
docker compose exec backend python -m snr_server.infrastructure.crypto.local_admin allow-once ADMIN_DEVICE_ID update --camera CAMERA_ID
```

동작은 `create`, `update`, `enable`, `disable`, `credentials`다. `create`에는 카메라 번호를 생략하고 나머지는 관리 단말에 허용된 번호를 지정한다. 기기 승인과 철회는 계속 호스트에서 처리한다.

## 3. 관리자 복구와 기기 폐기

분실한 관리자를 교체할 때는 새 기기의 등록 및 소유 증명을 마치고 `approve`한 뒤 기존 관리자 ID와 새 ID를 지정한다. 새 관리자의 시청 목록은 따로 지정한다. 기존 관리자의 앱 권한은 즉시 철회된다. 실제 Tailnet 접근 회수는 1.4의 인수 절차에 포함된다.

```bash
docker compose exec backend python -m snr_server.infrastructure.crypto.local_admin recover-admin LOST_DEVICE_ID NEW_DEVICE_ID --camera CAMERA_ID
```

```bash
docker compose exec backend python -m snr_server.infrastructure.crypto.local_admin revoke DEVICE_ID
```

폐기 이후 신규 요청과 암호화 세션의 접근은 거부된다. 이미 전송되었거나 클라이언트에 버퍼링된 영상은 회수할 수 없다. Client의 Forget local key는 로컬 키만 삭제하며 서버 폐기와 별개다. 키 재발급은 기존 기기 폐기 후 새로운 QR로 등록한다.

로컬 CLI는 앱 권한, 종료한 재생 세션 수, 키 처리 결과를 표시한다. DB나 키 저장소 문제가 있으면 안내된 저장소의 접근을 회복하고 같은 기기 ID로 `revoke`를 다시 실행한다. Tailnet 노드 회수와 새 접속 거부는 별도로 확인해야 한다. 앱 처리 또는 Tailnet 회수가 미완료이면 해당 Serve 경로를 닫고 실패한 조치를 재검증한다. [1단계 인수 체크리스트](../SECURITY-STAGE-1-ACCEPTANCE.ko.md)

## 4. 원격 시험 조건

검증된 Tailnet의 승인된 기기로만 시험한다. 로컬 모드와 합성 소스를 끄고 `SNR_OWNER_LOGIN`, `SNR_PUBLIC_ORIGIN`을 실제 HTTPS Serve Origin으로 지정한 후 전체 스택을 재생성한다. QR의 Origin은 해당 URL과 정확히 일치한다. 기기마다 별도 QR을 발급한다. 운영 전에는 평문 우회, 헤더 위조, 변조, 폐기, 실제 재생 시험이 필요하다. Funnel 또는 공용 포트 포워딩을 사용하지 않는다.

## 5. 키 저장 및 제한 사항

별도 snr-keys Volume의 /app/keys/store는 POSIX 권한 0700/0600으로 보호된다. **저장 시 암호화는 미구현**이며 Host 관리 권한, 디스크 암호화 및 백업 보안이 필요하다. 키 파일을 일반 DB 백업에 포함하지 않는다. down -v는 키와 DB를 모두 삭제한다. PWA IndexedDB에는 non-extractable HKDF CryptoKey를 저장하지만 동일 Origin의 악성 JavaScript 또는 Host/Client 침해를 방어하지 못한다. 실험적 프로파일은 장기 PSK 유출 이후의 과거 세션 보호(Forward Secrecy)를 제공하지 않는다.

기본 OFF로 돌아갈 경우 전체 스택 재생성이 필요하며, 이전 등록 키가 있는 브라우저는 묵시적으로 평문 모드로 전환하지 않는다. 키 폐기 및 명시적 로컬 삭제 절차를 거친다. Native Windows의 실험적 키 저장소는 지원하지 않는다. Docker Linux 컨테이너 또는 Linux POSIX 환경을 사용한다.

[암호화 프로파일](../CRYPTO.md) · [시험 기록](../TEST-REPORT.md)
