# FastAPI · UI

## 인증

- 쿠키에 PB 토큰 저장. FastAPI는 요청 시 쿠키의 토큰을 PB에 검증(예: `GET /api/users/me` 또는 auth with token).
- 토큰 없거나 만료 → 로그인 페이지. 있으면 다음 화면으로.

## 라우트 개요

| 경로 | 설명 |
|------|------|
| GET / | 로그인 또는 메인(프로젝트 목록) |
| POST /auth/login | 로그인 처리 (PB 인증 후 쿠키 설정) |
| GET /projects | 프로젝트 목록 (카드/블록) |
| GET /projects/{id} | 해당 프로젝트의 이슈 목록 (가로 리스트) |
| GET /issues/{id} | 해당 이슈의 이메일 스레드 (시간순) |

- HTMX로 조각 로딩: 예) `/`에서 프로젝트 카드는 `hx-get="/projects"` 등으로 로드.

## 템플릿 구조

- base.html: 공통 레이아웃, Tailwind·HTMX 스크립트.
- login.html: 로그인 폼.
- index.html: 로그인 후 진입 또는 프로젝트 목록 진입점.
- projects.html (또는 조각): 프로젝트 카드 목록.
- issue_list.html: 이슈 짝대기 목록.
- email_thread.html: 이슈별 이메일 시간순 목록, 본문은 이미 `/api/...`로 저장된 HTML 그대로 렌더.

## PB 호출

- FastAPI 서버에서 PB Admin 또는 사용자 토큰으로 `projects`·`issues`·`emails` 조회. relation 확장하여 템플릿에 전달.
