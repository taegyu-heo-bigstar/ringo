# Tailscale 버전 권장 정책

- 권장: Tailscale 1.106.0 이상의 최신 안정 버전.
- 별도의 최소 지원 버전 제한은 지정하지 않는다. 정상적인 Serve/HTTPS 동작이 전제이며 모든 구형 버전의 호환성/보안을 보장하지 않는다.
- 1.106.0 미만은 Host 로그 및 Client 경고만 표시한다. 접근 제어, 인증, 영상 재생, 서버 건강 상태에는 영향을 주지 않는다. 1.106.0은 권장 기준을 충족한다.
- 실제 PQC 키 교환 결과는 UNKNOWN이다. 버전은 지원 가능성을 판단하는 자료일 뿐이다.

## Host

네이티브 실행 시 시작 시점의 `tailscale status --json` 중 로컬 daemon Version만 조회한다. 실패하면 UNKNOWN. 컨테이너는 Host의 daemon에 직접 접근할 수 없으므로 Docker socket/daemon socket/API token을 추가하지 않는다.

Python 3가 설치된 Host에서 선택적으로 다음 명령을 실행한다.

```bash
python scripts/check_tailscale.py
python scripts/check_tailscale.py --compose up -d --build
```

두 번째 명령은 Host에서 확인한 버전만 환경변수로 전달하여 기존 Compose 실행을 수행한다. Python을 사용하지 않으면 Host의 `tailscale status --json` 또는 `tailscale version --daemon`을 확인하고 .env의 SNR_TAILSCALE_HOST_VERSION에 해당 daemon 버전을 직접 기입해도 된다. 평소의 docker compose 명령도 그대로 사용 가능하다. 미입력 또는 확인 실패는 UNKNOWN이다. 시작 시점의 스냅샷이므로 Tailscale 업데이트 후 재확인하고 backend를 재생성한다. 전체 상태 JSON, 피어 목록, IP, 인증정보는 저장하거나 전송하지 않는다.

## Client

브라우저/PWA는 설치된 Tailscale 앱 버전을 자동 조회할 권한이 없다. PC에서 CLI를, 모바일에서 앱 정보 화면을 확인하고 Settings → Tailscale Client version에 직접 입력한다. 해당 브라우저 localStorage에 버전만 저장한다. 입력하지 않으면 UNKNOWN, 권장 버전 미달이면 경고를 표시한다. 자체 보고값을 보안 인증이나 접근 판단에 사용하지 않는다.

Host와 Client의 별도 경고가 화면에 표시된다. Tailscale 버전 판정과 별개로 기존 접근 제어 및 독립 암호화 정책은 그대로 유지한다.

공식 참고: https://tailscale.com/docs/concepts/post-quantum-cryptography · https://tailscale.com/docs/reference/tailscale-cli · https://tailscale.com/docs/reference/tailscale-client-versions
