# PocketBase 컬렉션 수동 생성 안내

PB Admin UI (`http://<서버>/api/_/`)에서 아래 컬렉션을 생성한다.

## projects

- **name** (Text, required)
- **keywords** (JSON, optional) — 예: `["[칩스]", "D7-Hunter"]`

## issues

- **title** (Text, required)
- **project_id** (Relation → projects, single)
- **status** (Text, optional) — 예: doing, done

## emails

- **subject** (Text)
- **body** (Editor 또는 Text, large)
- **received_at** (Date 또는 Text, ISO 문자열)
- **issue_id** (Relation → issues, single)
- **graph_message_id** (Text, unique 권장)
- **attachments** (File, multiple)

## sync_state

- **mailbox** (Text, unique)
- **delta_link** (Text)
- **updated_at** (Date, optional)

## users

PB 기본 users 컬렉션 사용. 로그인은 PB의 auth-with-password로 처리한다.
