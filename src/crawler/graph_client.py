"""MS Graph API 클라이언트: 인증, delta, 메시지 목록 조회."""
import requests
import msal

from src.common.config import settings


def get_graph_headers() -> dict[str, str]:
    """Graph API 호출용 헤더 (ImmutableId 사용)."""
    authority = f"https://login.microsoftonline.com/{settings.ms_tenant_id}"
    scope = ["https://graph.microsoft.com/.default"]
    app = msal.ConfidentialClientApplication(
        settings.ms_client_id,
        authority=authority,
        client_credential=settings.ms_client_secret,
    )
    result = app.acquire_token_for_client(scopes=scope)
    if "access_token" not in result:
        raise RuntimeError(f"Token acquisition failed: {result.get('error_description')}")
    return {
        "Authorization": f"Bearer {result['access_token']}",
        "ConsistencyLevel": "eventual",
        "Prefer": 'IdType="ImmutableId"',
    }


def fetch_delta_page(
    user_email: str,
    headers: dict[str, str],
    delta_link: str | None = None,
) -> tuple[list[dict], str | None]:
    """
    messages/delta 한 페이지 조회.
    delta_link가 없으면 첫 delta 요청.
    반환: (메시지 리스트, 다음 delta_link 또는 None)
    """
    if delta_link:
        url = delta_link
        params = None
    else:
        url = f"https://graph.microsoft.com/v1.0/users/{user_email}/messages/delta"
        params = {"$select": "id,subject,receivedDateTime,body"}

    response = requests.get(url, headers=headers, params=params, timeout=60)
    response.raise_for_status()
    data = response.json()
    messages = data.get("value", [])
    next_link = data.get("@odata.nextLink")
    delta_link_next = data.get("@odata.deltaLink")

    if next_link:
        return messages, next_link
    return messages, delta_link_next


def fetch_delta_next_page(
    headers: dict[str, str],
    next_link: str,
) -> tuple[list[dict], str | None]:
    """delta의 @odata.nextLink로 다음 페이지 조회."""
    response = requests.get(next_link, headers=headers, timeout=60)
    response.raise_for_status()
    data = response.json()
    messages = data.get("value", [])
    next_link_again = data.get("@odata.nextLink")
    delta_link_next = data.get("@odata.deltaLink")
    if next_link_again:
        return messages, next_link_again
    return messages, delta_link_next


def fetch_recent_messages(
    user_email: str,
    headers: dict[str, str],
    days: int = 30,
    top: int = 100,
) -> list[dict]:
    """최근 N일(또는 상위 N통) 메시지 조회. 프로젝트 재스캔용."""
    from datetime import datetime, timedelta, timezone

    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    url = f"https://graph.microsoft.com/v1.0/users/{user_email}/messages"
    params = {
        "$filter": f"receivedDateTime ge {since}",
        "$orderby": "receivedDateTime desc",
        "$top": top,
        "$select": "id,subject,receivedDateTime,body",
    }
    response = requests.get(url, headers=headers, params=params, timeout=60)
    response.raise_for_status()
    return response.json().get("value", [])


def fetch_attachments(
    user_email: str,
    message_id: str,
    headers: dict[str, str],
) -> list[dict]:
    """메시지 첨부파일 목록 (contentBytes 포함)."""
    url = f"https://graph.microsoft.com/v1.0/users/{user_email}/messages/{message_id}/attachments"
    response = requests.get(url, headers=headers, timeout=60)
    response.raise_for_status()
    return response.json().get("value", [])
