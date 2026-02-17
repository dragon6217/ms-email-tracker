"""PocketBase에 이슈·이메일 적재, 첨부 업로드, HTML 내 이미지 src를 /api/... 로 치환."""
import base64
import re
from io import BytesIO

from pocketbase import PocketBase
from pocketbase.client import FileUpload

from src.common.config import settings
from src.crawler.parser import clean_html_body, normalize_subject


def _get_pb() -> PocketBase:
    pb = PocketBase(settings.pb_url)
    pb.admins.auth_with_password(settings.pb_admin_email, settings.pb_admin_password)
    return pb


def find_or_create_issue(pb: PocketBase, project_id: str, normalized_title: str) -> str:
    """해당 project 내에서 normalized_title로 issue 찾거나 생성. issue id 반환."""
    try:
        records = pb.collection("issues").get_list(1, 1, {"filter": f'title = "{normalized_title}" && project_id = "{project_id}"'})
        if records.items:
            return records.items[0].id
    except Exception:
        pass
    rec = pb.collection("issues").create({
        "title": normalized_title,
        "project_id": project_id,
        "status": "doing",
    })
    return rec.id


def email_already_exists(pb: PocketBase, graph_message_id: str, issue_id: str) -> bool:
    """동일 graph_message_id가 이미 이 issue에 있으면 True (같은 메일이 여러 프로젝트에 속할 수 있음)."""
    try:
        pb.collection("emails").get_first_list_item(
            f'graph_message_id = "{graph_message_id}" && issue_id = "{issue_id}"'
        )
        return True
    except Exception:
        return False


def build_cid_to_pb_filename(
    attachments: list[dict],
    cid_list: list[str],
) -> dict[str, tuple[str, bytes]]:
    """Graph attachments 중 contentId가 cid_list에 있는 것만 매핑: cid -> (name, contentBytes)."""
    cid_to_data: dict[str, tuple[str, bytes]] = {}
    for att in attachments:
        cid = (att.get("contentId") or "").strip()
        if not cid or cid not in cid_list:
            continue
        name = att.get("name") or f"{cid}.png"
        raw = att.get("contentBytes")
        if raw:
            cid_to_data[cid] = (name, base64.b64decode(raw))
    return cid_to_data


def process_and_store_email(
    user_email: str,
    message: dict,
    attachments: list[dict],
    project_id: str,
    headers: dict,
) -> None:
    """
    메시지 1통 처리: 이슈 매칭, 본문 파싱, 첨부 PB 업로드, HTML src 치환 후 emails 레코드 생성.
    Graph 첨부는 호출측에서 fetch_attachments로 넘겨줌.
    """
    from src.crawler.graph_client import fetch_attachments

    pb = _get_pb()
    graph_id = message.get("id", "")
    if not graph_id:
        return
    subject = message.get("subject") or ""
    normalized = normalize_subject(subject)
    issue_id = find_or_create_issue(pb, project_id, normalized)
    if email_already_exists(pb, graph_id, issue_id):
        return

    body_obj = message.get("body") or {}
    html = body_obj.get("content", "") if isinstance(body_obj, dict) else ""
    soup, cid_list = clean_html_body(html)

    # 첨부 가져오기 (아직 안 넘겼으면)
    if not attachments:
        attachments = fetch_attachments(user_email, graph_id, headers)
    cid_to_data = build_cid_to_pb_filename(attachments, cid_list)

    received_at = message.get("receivedDateTime") or ""

    # 1) 이메일 레코드 먼저 생성 (body는 나중에)
    email_record = pb.collection("emails").create({
        "subject": subject,
        "body": "",
        "received_at": received_at,
        "issue_id": issue_id,
        "graph_message_id": graph_id,
    })

    cid_to_pb_name: dict[str, str] = {}
    for cid, (name, data) in cid_to_data.items():
        try:
            # PB가 파일명을 변환할 수 있으므로 업로드 후 반환된 이름 사용
            updated = pb.collection("emails").update(
                email_record.id,
                {"attachments+": FileUpload((name, BytesIO(data)))},
            )
            pb_name = updated.attachments[-1] if getattr(updated, "attachments", None) else name
            cid_to_pb_name[cid] = pb_name
        except Exception:
            continue

    # 2) HTML 내 cid -> /api/files/emails/record_id/pb_name 치환
    base = settings.file_base_path.rstrip("/")
    for img in soup.find_all("img", src=re.compile(r"^cid:", re.I)):
        cid = img["src"].split(":", 1)[1]
        if cid in cid_to_pb_name:
            img["src"] = f"{base}/files/emails/{email_record.id}/{cid_to_pb_name[cid]}"

    # 3) 최종 body 업데이트
    pb.collection("emails").update(email_record.id, {"body": str(soup)})
