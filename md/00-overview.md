# 이슈 트래커 (메일 기반) — 개요

## 목적

- **사내 서버**(또는 테스트용 노트북)로 접속 시 UI 제공.
- **백그라운드**: MS Outlook 이메일을 자동 수집·파싱하여 DB(PocketBase)에 적재.
- **포그라운드(UI)**: DB에 저장된 데이터를 프로젝트 → 이슈 → 이메일 순으로 보기 좋게 표시.

## 스택

| 역할 | 기술 |
|------|------|
| 리버스 프록시 | Nginx (80) |
| 웹 앱 / HTML 제공 | FastAPI + Jinja2 + HTMX + Tailwind CSS |
| DB·인증 | PocketBase (8090, Nginx에서 `/api`로 노출) |
| 메일 수집 | Crawler (MS Graph API → 파싱 → PB 적재) |

## 문서 인덱스

- [01-architecture.md](01-architecture.md) — 전체 아키텍처·흐름
- [02-pb-schema.md](02-pb-schema.md) — PocketBase 컬렉션 설계
- [03-crawler.md](03-crawler.md) — Crawler 상세 (Delta·프로젝트 폴링)
- [04-fastapi-ui.md](04-fastapi-ui.md) — FastAPI·UI·라우트
- [05-nginx.md](05-nginx.md) — Nginx 설정
- [06-config-env.md](06-config-env.md) — 설정·환경 변수
- [07-pb-collections-setup.md](07-pb-collections-setup.md) — PB Admin에서 컬렉션 수동 생성 안내

## 배포 전 참고

- `.env` 파일을 `.env.example`을 참고해 작성.
- `pydantic-settings` 등 의존성 추가 후 `uv lock` 실행 권장.
- PB 컬렉션(projects, issues, emails, sync_state)은 Admin UI에서 수동 생성.
