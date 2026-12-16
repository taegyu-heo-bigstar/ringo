# Ringo 클래스 다이어그램

[상세 설계](SDS.md) · [시퀀스](SEQUENCE.md) · [저장 구조](ERD.md)

## 캡처와 재생 제어

![캡처와 재생 제어](diagrams/images/CLASS/01.png)

[Mermaid 원본](diagrams/sources/CLASS/01.mmd)

SessionAPI는 라우터와 세션 함수의 논리 경계다. 서버의 Store와 브라우저의 PlayerController는 같은 프로세스에 존재하지 않는다.

## 실험 기기 인증과 재생 키 수명

![실험 기기 인증과 재생 키 수명](diagrams/images/CLASS/02.png)

[Mermaid 원본](diagrams/sources/CLASS/02.mmd)

Session은 메모리의 기기 인증 세션이다. [CryptoService](../apps/server/src/snr_server/application/crypto_sessions.py)와 로컬 관리 도구가 KeyStore를 사용한다. 재생 이력 행과 수명주기가 다르다.
