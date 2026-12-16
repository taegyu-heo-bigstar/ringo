# 모바일 재생 시퀀스

[기능 정의](FDS.md) · [화면](UID.md) · [클래스](CLASS.md)

## RH-F01~04 · 일반 모바일 재생과 전환

![RH-F01~04 · 일반 모바일 재생과 전환](diagrams/images/SEQUENCE/01.png)

[Mermaid 원본](diagrams/sources/SEQUENCE/01.mmd)

PWA의 모든 API 호출은 동일 원점 게이트웨이를 경유한다. 캡처와 모바일 시청 세션은 독립적이다.

## RH-F03 · 등록과 철회

![RH-F03 · 등록과 철회](diagrams/images/SEQUENCE/02.png)

[Mermaid 원본](diagrams/sources/SEQUENCE/02.mmd)

추가 프로필을 사용하는 경우만 해당한다. 단말 분실 시 Tailnet 접근 회수와 기기 키 철회를 모두 확인한다.
