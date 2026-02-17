"""인증 라우트: 로그인 (PB 토큰 취득 후 쿠키 설정)."""
import requests
from fastapi import APIRouter, Request, Form
from fastapi.responses import RedirectResponse

from src.common.config import settings

router = APIRouter()


@router.post("/auth/login")
async def login(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
):
    """PB 로그인 후 토큰을 쿠키에 설정하고 /projects 로 리다이렉트."""
    url = f"{settings.pb_url.rstrip('/')}/api/collections/users/auth-with-password"
    payload = {"identity": email, "password": password}
    try:
        resp = requests.post(url, json=payload, timeout=5)
        data = resp.json()
    except Exception:
        return RedirectResponse(url="/login?error=1", status_code=302)
    if resp.status_code != 200:
        return RedirectResponse(url="/login?error=1", status_code=302)
    token = data.get("token")
    if not token:
        return RedirectResponse(url="/login?error=1", status_code=302)
    response = RedirectResponse(url="/projects", status_code=302)
    response.set_cookie(key="pb_auth", value=token, httponly=True, samesite="lax")
    return response


@router.get("/auth/logout")
async def logout():
    """쿠키 삭제 후 로그인 페이지로."""
    response = RedirectResponse(url="/login", status_code=302)
    response.delete_cookie("pb_auth")
    return response
