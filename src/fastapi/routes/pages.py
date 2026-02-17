"""페이지 라우트: 로그인, 프로젝트 목록, 이슈 목록, 이메일 스레드."""
from pathlib import Path

from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from src.fastapi.deps import get_pb_admin, require_auth

router = APIRouter()
BASE = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE / "templates"))


@router.get("/", response_class=HTMLResponse)
async def root(request: Request):
    """로그인 여부에 따라 로그인 페이지 또는 프로젝트 목록으로."""
    from src.fastapi.deps import get_token_from_cookie, validate_pb_token
    token = get_token_from_cookie(request)
    if token and validate_pb_token(token):
        return RedirectResponse(url="/projects", status_code=302)
    return templates.TemplateResponse("login.html", {"request": request})


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "title": "로그인"})


@router.get("/projects", response_class=HTMLResponse)
async def projects_list(request: Request, _auth=Depends(require_auth)):
    if isinstance(_auth, RedirectResponse):
        return _auth
    pb = get_pb_admin()
    try:
        items = pb.collection("projects").get_full_list()
    except Exception:
        items = []
    return templates.TemplateResponse(
        "projects.html",
        {"request": request, "projects": items, "title": "프로젝트"},
    )


@router.get("/projects/{project_id}", response_class=HTMLResponse)
async def project_issues(request: Request, project_id: str, _auth=Depends(require_auth)):
    if isinstance(_auth, RedirectResponse):
        return _auth
    pb = get_pb_admin()
    try:
        project = pb.collection("projects").get_one(project_id)
    except Exception:
        return templates.TemplateResponse(
            "error.html",
            {"request": request, "message": "프로젝트를 찾을 수 없습니다."},
            status_code=404,
        )
    try:
        issues = pb.collection("issues").get_full_list({"filter": f'project_id = "{project_id}"'})
    except Exception:
        issues = []
    return templates.TemplateResponse(
        "issue_list.html",
        {"request": request, "project": project, "issues": issues, "title": project.name},
    )


@router.get("/issues/{issue_id}", response_class=HTMLResponse)
async def issue_emails(request: Request, issue_id: str, _auth=Depends(require_auth)):
    if isinstance(_auth, RedirectResponse):
        return _auth
    pb = get_pb_admin()
    try:
        issue = pb.collection("issues").get_one(issue_id)
    except Exception:
        return templates.TemplateResponse(
            "error.html",
            {"request": request, "message": "이슈를 찾을 수 없습니다."},
            status_code=404,
        )
    try:
        emails = pb.collection("emails").get_full_list({
            "filter": f'issue_id = "{issue_id}"',
            "sort": "received_at",
        })
    except Exception:
        emails = []
    return templates.TemplateResponse(
        "email_thread.html",
        {"request": request, "issue": issue, "emails": emails, "title": issue.title},
    )
