# PocketBase 스키마 (컬렉션)

PB Admin UI에서 컬렉션을 생성·수정한다. 아래는 논리 스키마.

## projects

프로젝트(폴더) 정의. Crawler는 여기서 키워드 리스트를 읽어 “어떤 메일을 트래킹할지” 판단.

| 필드 | 타입 | 비고 |
|------|------|------|
| name | string | 표시명 |
| keywords | json (array of string) | 제목에 하나라도 포함되면 이 프로젝트에 속함 |

## issues

이슈 = 제목 정규화(Re:/RE: 제거 등)한 문자열이 동일한 메일 묶음.

| 필드 | 타입 | 비고 |
|------|------|------|
| title | string | 정규화된 제목 (이슈 키) |
| project_id | relation → projects | 어떤 프로젝트 소속인지 |
| status | string | 선택 (예: doing, done) |

## emails

필터 통과한 메일 1통당 1레코드.

| 필드 | 타입 | 비고 |
|------|------|------|
| subject | string | 원본 제목 |
| body | string | HTML 본문 (이미지 src는 `/api/files/emails/...`) |
| received_at | date/datetime | 수신 시각 |
| issue_id | relation → issues | 소속 이슈 |
| graph_message_id | string | Graph ImmutableId, 중복 방지·멱등용 |
| attachments | file[] | PB 파일 필드 (인라인 이미지 등) |

- (선택) `project_id` relation: 이슈를 거치지 않고 “프로젝트별 이메일” 조회 시 사용. 초기에는 issue만 있어도 됨.

## sync_state

Crawler 재개용. 메일박스별로 deltaLink 저장.

| 필드 | 타입 | 비고 |
|------|------|------|
| mailbox | string | 사용자 메일 주소 (또는 식별자) |
| delta_link | string | Graph API deltaLink |
| updated_at | datetime | 마지막 성공 처리 시각 (선택) |

---

- **사용자·인증**: PB 기본 `users`·admin 인증 사용. FastAPI는 쿠키 토큰을 PB에 넘겨 검증.
