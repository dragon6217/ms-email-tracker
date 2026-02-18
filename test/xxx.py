"""
실험용 모놀리식 스크립트: 메일 1통만 Graph에서 가져와서 파싱 후 PB에 적재.

사용 전:
  - PB + (선택) nginx, FastAPI만 docker compose로 띄움. (crawler 불필요)
  - .env 에 PB_URL=http://localhost:8090, PB_ADMIN_*, MS_*, CRAWLER_TARGET_USERS 등 설정.
  - projects 테이블에 프로젝트 1개 이상, keywords 채워 둠.

실행:
  uv run test/xxx.py                    → 프로젝트 키워드에 매칭되는 최근 메일 1통 처리
  uv run test/xxx.py <message_id>       → 해당 Graph 메일 ID 1통만 처리
  uv run test/xxx.py --subject "제목"   → 제목에 "제목"이 포함된 메일 1통 처리
"""
import base64
import re
import sys
from io import BytesIO

import msal
import requests
from pocketbase import PocketBase
from pocketbase.client import FileUpload

from src.common.config import settings, get_target_users_list
from src.crawler.parser import clean_html_body, normalize_subject


# --- 1) 설정·PB 연결 ---
def get_pb():
    pb = PocketBase(settings.pb_url)
    pb.admins.auth_with_password(settings.pb_admin_email, settings.pb_admin_password)
    return pb


def get_graph_headers():
    authority = f"https://login.microsoftonline.com/{settings.ms_tenant_id}"
    app = msal.ConfidentialClientApplication(
        settings.ms_client_id,
        authority=authority,
        client_credential=settings.ms_client_secret,
    )
    result = app.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])
    if "access_token" not in result:
        raise RuntimeError(f"Token 실패: {result.get('error_description')}")
    return {
        "Authorization": f"Bearer {result['access_token']}",
        "ConsistencyLevel": "eventual",
        "Prefer": 'IdType="ImmutableId"',
    }


# --- 2) PB에서 projects 조회 (키워드 리스트) ---
def load_projects(pb):
    raw = pb.collection("projects").get_full_list()
    out = []
    for r in raw:
        kw = getattr(r, "keywords", None)
        if isinstance(kw, str):
            try:
                import json
                kw = json.loads(kw) if kw else []
            except Exception:
                kw = []
        out.append({"id": r.id, "name": getattr(r, "name", "") or "", "keywords": kw or []})
    return out


def project_matches_subject(keywords: list, subject: str) -> bool:
    if not subject or not keywords:
        return False
    s = subject.lower()
    for k in keywords:
        if k and str(k).strip().lower() in s:
            return True
    return False


def first_matching_project(projects, subject: str):
    for p in projects:
        if project_matches_subject(p["keywords"], subject):
            return p
    return None


# --- 3) Graph에서 메일 1통 가져오기 ---
def fetch_message(user_email: str, message_id: str, headers: dict) -> dict:
    url = f"https://graph.microsoft.com/v1.0/users/{user_email}/messages/{message_id}"
    r = requests.get(url, headers=headers, params={"$select": "id,subject,receivedDateTime,body"}, timeout=30)
    r.raise_for_status()
    return r.json()


def fetch_recent_matching(user_email: str, headers: dict, projects: list, top: int = 20) -> dict | None:
    url = f"https://graph.microsoft.com/v1.0/users/{user_email}/messages"
    r = requests.get(
        url,
        headers=headers,
        params={"$top": top, "$orderby": "receivedDateTime desc", "$select": "id,subject,receivedDateTime,body"},
        timeout=30,
    )
    r.raise_for_status()
    for msg in r.json().get("value", []):
        if first_matching_project(projects, msg.get("subject") or ""):
            return msg
    return None


def fetch_by_subject(user_email: str, headers: dict, subject_substring: str) -> dict | None:
    """제목에 subject_substring 이 포함된 메일 1통 조회 (Graph $filter)."""
    # OData 문자열 내 작은따옴표는 '' 로 이스케이프
    escaped = subject_substring.replace("'", "''")
    url = f"https://graph.microsoft.com/v1.0/users/{user_email}/messages"
    r = requests.get(
        url,
        headers=headers,
        params={
            "$filter": f"contains(subject, '{escaped}')",
            "$top": 1,
            "$orderby": "receivedDateTime desc",
            "$select": "id,subject,receivedDateTime,body",
        },
        timeout=30,
    )
    r.raise_for_status()
    items = r.json().get("value", [])
    return items[0] if items else None


def fetch_attachments(user_email: str, message_id: str, headers: dict) -> list:
    url = f"https://graph.microsoft.com/v1.0/users/{user_email}/messages/{message_id}/attachments"
    r = requests.get(url, headers=headers, timeout=30)
    r.raise_for_status()
    return r.json().get("value", [])


# --- 4) 이슈 찾기/생성, 이메일 이미 있으면 스킵 ---
def find_or_create_issue(pb, project_id: str, normalized_title: str) -> str:
    try:
        recs = pb.collection("issues").get_list(1, 1, {"filter": f'title = "{normalized_title}" && project_id = "{project_id}"'})
        if recs.items:
            return recs.items[0].id
    except Exception:
        pass
    rec = pb.collection("issues").create({"title": normalized_title, "project_id": project_id, "status": "doing"})
    return rec.id


def email_already(pb, graph_message_id: str, issue_id: str) -> bool:
    try:
        pb.collection("emails").get_first_list_item(f'graph_message_id = "{graph_message_id}" && issue_id = "{issue_id}"')
        return True
    except Exception:
        return False


# --- 5) 메일 1통 처리: 본문 파싱 → 첨부 PB 업로드 → HTML src 치환 → emails 저장 ---
def process_one(user_email: str, message: dict, project_id: str, headers: dict):
    pb = get_pb()
    graph_id = message.get("id", "")
    subject = message.get("subject") or ""
    normalized = normalize_subject(subject)
    issue_id = find_or_create_issue(pb, project_id, normalized)
    if email_already(pb, graph_id, issue_id):
        print("  이미 존재함, 스킵:", graph_id)
        return

    body_obj = message.get("body") or {}
    html = body_obj.get("content", "") if isinstance(body_obj, dict) else ""
    soup, cid_list = clean_html_body(html)
    received_at = message.get("receivedDateTime") or ""

    # 이메일 레코드 생성 (body는 나중에)
    email_rec = pb.collection("emails").create({
        "subject": subject,
        "body": "",
        "received_at": received_at,
        "issue_id": issue_id,
        "graph_message_id": graph_id,
    })

    # 첨부에서 cid 매칭되는 것만 PB에 업로드, cid -> PB 파일명 맵
    attachments = fetch_attachments(user_email, graph_id, headers)
    cid_to_pb_name = {}
    for att in attachments:
        cid = (att.get("contentId") or "").strip()
        if cid not in cid_list:
            continue
        name = att.get("name") or f"{cid}.png"
        raw = att.get("contentBytes")
        if not raw:
            continue
        data = base64.b64decode(raw)
        try:
            updated = pb.collection("emails").update(email_rec.id, {"attachments+": FileUpload((name, BytesIO(data)))})
            pb_name = updated.attachments[-1] if getattr(updated, "attachments", None) else name
            cid_to_pb_name[cid] = pb_name
        except Exception:
            continue

    # HTML 내 cid -> /api/files/emails/... 치환
    base = settings.file_base_path.rstrip("/")
    for img in soup.find_all("img", src=re.compile(r"^cid:", re.I)):
        cid = img["src"].split(":", 1)[1]
        if cid in cid_to_pb_name:
            img["src"] = f"{base}/files/emails/{email_rec.id}/{cid_to_pb_name[cid]}"

    pb.collection("emails").update(email_rec.id, {"body": str(soup)})
    print("  저장 완료:", email_rec.id, "|", subject[:50])


def main():
    pb = get_pb()
    projects = load_projects(pb)
    if not projects:
        print("projects 테이블에 프로젝트가 없습니다.")
        return
    users = get_target_users_list(settings)
    if not users:
        print(".env 에 CRAWLER_TARGET_USERS 를 설정하세요.")
        return
    user_email = users[0]
    headers = get_graph_headers()

    # 세 갈래: --subject "제목" | message_id | 인자 없음
    if "--subject" in sys.argv:
        idx = sys.argv.index("--subject")
        if idx + 1 >= len(sys.argv):
            print("--subject 뒤에 제목(또는 일부)을 넣어주세요.")
            return
        subject_arg = sys.argv[idx + 1].strip()
        message = fetch_by_subject(user_email, headers, subject_arg)
        if not message:
            print("해당 제목의 메일을 찾지 못했습니다.")
            return
        proj = first_matching_project(projects, message.get("subject") or "")
        if not proj:
            print("제목이 어떤 프로젝트 키워드와도 매칭되지 않습니다.")
            return
        print("제목으로 조회한 메일 1통 처리:", message.get("subject", "")[:50])
        process_one(user_email, message, proj["id"], headers)

    elif len(sys.argv) >= 2:
        message_id = sys.argv[1].strip()
        message = fetch_message(user_email, message_id, headers)
        proj = first_matching_project(projects, message.get("subject") or "")
        if not proj:
            print("제목이 어떤 프로젝트 키워드와도 매칭되지 않습니다.")
            return
        print("메일 1통 처리 (id=%s)" % message_id)
        process_one(user_email, message, proj["id"], headers)
        
    else:
        message = fetch_recent_matching(user_email, headers, projects)
        if not message:
            print("프로젝트 키워드에 매칭되는 최근 메일이 없습니다.")
            return
        proj = first_matching_project(projects, message.get("subject") or "")
        print("최근 매칭 메일 1통 처리:", message.get("subject", "")[:50])
        process_one(user_email, message, proj["id"], headers)


if __name__ == "__main__":
    main()
