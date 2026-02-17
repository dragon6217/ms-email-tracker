"""FastAPI 의존성: PB 클라이언트, 인증."""
from fastapi import Request, Response
from fastapi.responses import RedirectResponse
from pocketbase import PocketBase

from src.common.config import settings

# Admin용 PB (목록 조회 등). 인증은 쿠키로 사용자 토큰 검증 시 별도.
_pb_admin: PocketBase | None = None


def get_pb_admin() -> PocketBase:
    global _pb_admin
    if _pb_admin is None:
        _pb_admin = PocketBase(settings.pb_url)
        _pb_admin.admins.auth_with_password(settings.pb_admin_email, settings.pb_admin_password)
    return _pb_admin


def get_token_from_cookie(request: Request) -> str | None:
    """쿠키에서 PB 토큰 읽기. 쿠키 이름은 pb_auth 또는 token."""
    return request.cookies.get("pb_auth") or request.cookies.get("token")


def validate_pb_token(token: str) -> bool:
    """PB에 토큰 검증 요청 (GET /api/users/me)."""
    import requests
    url = f"{settings.pb_url.rstrip('/')}/api/users/me"
    resp = requests.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=5)
    return resp.status_code == 200


async def require_auth(request: Request) -> str | RedirectResponse:
    """
    인증 필요 시. 토큰 있으면 토큰 문자열 반환, 없거나 만료면 로그인 페이지로 리다이렉트.
    """
    token = get_token_from_cookie(request)
    if not token:
        return RedirectResponse(url="/login", status_code=302)
    if not validate_pb_token(token):
        return RedirectResponse(url="/login", status_code=302)
    return token
