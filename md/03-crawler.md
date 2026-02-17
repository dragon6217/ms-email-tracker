# Crawler 상세

## 역할

- MS Graph API로 Outlook 메일 수집.
- `projects` 키워드로 트래킹 대상 필터.
- 제목 정규화로 이슈 매칭, 본문 파싱(HTML 정제·cid 이미지 → PB 파일·`/api/...` URL 치환) 후 PB에 적재.

## 두 가지 주기

### 1. Delta 동기화 (예: 1분마다)

- `sync_state`에서 해당 mailbox의 `delta_link` 조회. 없으면 `messages/delta` 첫 요청.
- Graph에 `Prefer: IdType="ImmutableId"` 헤더로 호출 → 새/변경 메시지 수신 + 다음 `deltaLink` 반환.
- 각 메시지에 대해: 프로젝트 키워드 매칭 → 트래킹 대상만 처리.
- 메시지별: `graph_message_id`가 이미 `emails`에 있으면 스킵(멱등). 없으면 이슈 찾기/만들기 → 본문 파싱 → 첨부 업로드 → HTML src 치환 → email 생성 → (delta 페이지 완료 후) `sync_state.delta_link` 갱신.

### 2. 프로젝트 폴링 (예: 5분마다)

- PB에서 `projects` 전체 조회. 이전 스냅샷(키워드·id 목록)과 비교.
- 새 프로젝트 또는 키워드 변경된 프로젝트에 대해 “최근 30일”(또는 최근 N통) 메일만 Graph로 조회 (`$filter`·`$orderby`). 위와 동일한 파이프라인으로 처리. delta_link는 갱신하지 않음(증분 전용).

## 파싱 로직 (본문)

- `clean_html_body(html)` (archive/zzz.py 66번 근처와 동일):
  - `display: inline-block` 스타일의 `<hr>` 이후 노드 전부 제거(답장 이력).
  - `id="appendonsend"` 등 마커 제거.
  - `id`가 `reply_forward_body`(또는 `x_reply_forward_body`)인 요소 제거.
  - `hiworks.com` 이미지가 포함된 서명 블록(테이블 등) 제거.
  - `src="cid:xxx"` 인 `<img>`에서 cid 목록 추출.
- 반환: (soup, cid_list). cid에 해당하는 첨부는 Graph attachments API로 받아 PB에 업로드 후, HTML 내 `cid:xxx`를 `/api/files/emails/<record_id>/<pb_파일명>`으로 치환.

## 이미지 URL

- PB에 저장하는 HTML의 이미지 주소는 **호스트 없이 경로만**: `/api/files/emails/<record_id>/<파일명>`. Nginx가 `/api`를 PB로 넘기므로 사용자 브라우저에서 그대로 표시됨.

## 정합성·재개

- Crawler 중간 종료 시: `delta_link`는 “마지막으로 완전히 처리한 시점”만 저장하므로, 재시작 시 같은 deltaLink로 다시 요청 → 동일 메시지 재수신 → `graph_message_id`로 이미 있으면 스킵. 따라서 정합성 유지.
