"""Delta 재개용 sync_state: delta_link 저장/조회."""
from pocketbase import PocketBase

from src.common.config import settings


def _get_pb() -> PocketBase:
    pb = PocketBase(settings.pb_url)
    pb.admins.auth_with_password(settings.pb_admin_email, settings.pb_admin_password)
    return pb


def get_delta_link(mailbox: str) -> str | None:
    """해당 mailbox의 delta_link 반환. 없으면 None."""
    pb = _get_pb()
    try:
        rec = pb.collection("sync_state").get_first_list_item(f'mailbox = "{mailbox}"')
        return getattr(rec, "delta_link", None) or None
    except Exception:
        return None


def set_delta_link(mailbox: str, delta_link: str) -> None:
    """delta_link 저장. 레코드 없으면 생성, 있으면 갱신."""
    pb = _get_pb()
    try:
        rec = pb.collection("sync_state").get_first_list_item(f'mailbox = "{mailbox}"')
        pb.collection("sync_state").update(rec.id, {"delta_link": delta_link})
    except Exception:
        pb.collection("sync_state").create({"mailbox": mailbox, "delta_link": delta_link})
