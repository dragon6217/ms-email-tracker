# 설정 · 환경 변수

## Pydantic Settings

- `src/common/config.py`에서 `Settings` 클래스 정의. `settings = Settings()` 한 번 로드 후, 다른 모듈에서는 `from src.common.config import settings` 후 `settings.pb_url` 등으로 참조.

## 환경 변수 목록

| 변수 | 용도 | 예시 |
|------|------|------|
| PB_URL | PocketBase 주소 | http://pocketbase:8090 |
| PB_ADMIN_EMAIL | PB Admin 로그인 (Crawler 등) | admin@example.com |
| PB_ADMIN_PASSWORD | PB Admin 비밀번호 | *** |
| MS_TENANT_ID | Azure AD 테넌트 ID | ... |
| MS_CLIENT_ID | 앱(클라이언트) ID | ... |
| MS_CLIENT_SECRET | 클라이언트 시크릿 | ... |
| CRAWLER_TARGET_USERS | 수집 대상 메일 주소 (쉼표 구분) | user1@company.com,user2@company.com |
| FILE_BASE_PATH | HTML 내 이미지 base path | /api |

- `.env` 파일 또는 docker-compose `env_file`·`environment`로 주입. 코드에서는 절대 비밀값 하드코딩하지 않음.
