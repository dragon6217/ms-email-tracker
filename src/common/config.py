"""공통 설정. Pydantic Settings로 환경 변수 로드."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # PocketBase
    pb_url: str = "http://pocketbase:8090"
    pb_admin_email: str = ""
    pb_admin_password: str = ""

    # MS Graph (Crawler)
    ms_tenant_id: str = ""
    ms_client_id: str = ""
    ms_client_secret: str = ""
    crawler_target_users: str = ""  # 쉼표 구분: user1@a.com,user2@a.com

    # HTML 내 이미지 base path (Nginx 통해 PB 파일 접근 시)
    file_base_path: str = "/api"


def get_target_users_list(settings: "Settings") -> list[str]:
    """crawler_target_users 문자열을 리스트로 반환."""
    if not settings.crawler_target_users or not settings.crawler_target_users.strip():
        return []
    return [u.strip() for u in settings.crawler_target_users.split(",") if u.strip()]


# 싱글톤. 다른 모듈에서 from src.common.config import settings
settings = Settings()
