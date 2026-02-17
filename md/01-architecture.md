# 아키텍처

## 구성도

```
[사용자] → [Nginx:80]
              ├─ /api/*     → PocketBase:8090
              └─ /*         → FastAPI:8000

[Crawler] → MS Graph API (메일 수집)
         → PocketBase (emails, issues, sync_state 등 적재/갱신)
```

## 데이터 흐름

1. **Crawler (백그라운드)**
   - 주기 1: **Delta 동기화**(예: 1분마다) — Graph `messages/delta` 호출, 새/변경 메일만 수신.
   - 주기 2: **프로젝트 폴링**(예: 5분마다) — PB `projects` 스냅샷 비교, 키워드/프로젝트 변경 시 해당 프로젝트 최근분(예: 30일) 재스캔.
   - 메일 1통 처리: 프로젝트 키워드 매칭 → 이슈 정규화(제목 Re: 제거) → issue 연결/생성 → 본문 파싱(HTML 정제, cid 이미지) → 첨부 PB 업로드 → HTML 내 `src`를 `/api/files/emails/...`로 치환 → `emails` 레코드 생성.
   - 재개·멱등: `sync_state`에 deltaLink 저장, `emails.graph_message_id`(ImmutableId)로 중복 스킵.

2. **FastAPI (포그라운드)**
   - 쿠키 토큰을 PB에 검증 → 로그인 여부 판단.
   - 프로젝트 목록 → 프로젝트별 이슈 목록 → 이슈별 이메일 스레드(시간순) 조회 후 Jinja·HTMX로 HTML 제공.

## 주요 설계 결정

- **이미지 URL**: Crawler가 PB에 저장하는 HTML 본문의 이미지 `src`는 `/api/files/emails/<record_id>/<파일명>` 형태로 저장. Nginx가 `/api`를 PB로 넘기므로 사용자 접속 시 그대로 동작.
- **설정**: Pydantic `Settings` 한 곳에서 로드, `settings.pb_url` 등으로 참조.
- **Crawler 다운 대비**: deltaLink 저장 + graph_message_id 기반 멱등 처리로 재시작 시 정합성 유지.
