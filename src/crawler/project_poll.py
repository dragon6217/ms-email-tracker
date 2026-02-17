"""프로젝트 폴링: projects 스냅샷 비교 후 변경 시 재스캔 대상 반환."""
from pocketbase import PocketBase

from src.common.config import settings


def _get_pb() -> PocketBase:
    pb = PocketBase(settings.pb_url)
    pb.admins.auth_with_password(settings.pb_admin_email, settings.pb_admin_password)
    return pb


def get_projects_snapshot() -> list[dict]:
    """현재 projects 전체 조회. 각 항목: {id, name, keywords (list)}."""
    pb = _get_pb()
    try:
        items = pb.collection("projects").get_full_list()
    except Exception:
        return []
    out = []
    for rec in items:
        kw = getattr(rec, "keywords", None)
        if isinstance(kw, str):
            import json
            try:
                kw = json.loads(kw) if kw else []
            except Exception:
                kw = []
        if not isinstance(kw, list):
            kw = []
        out.append({
            "id": rec.id,
            "name": getattr(rec, "name", "") or "",
            "keywords": kw,
        })
    return out


def project_matches_subject(keywords: list[str], subject: str) -> bool:
    """제목에 키워드 중 하나라도 포함되면 True."""
    if not subject or not keywords:
        return False
    sub = subject.lower()
    for k in keywords:
        if k and k.strip() and (k.strip().lower() in sub):
            return True
    return False


def get_projects_for_subject(projects_snapshot: list[dict], subject: str) -> list[str]:
    """제목에 매칭되는 project id 목록 (여러 프로젝트에 동시 속할 수 있음)."""
    return [
        p["id"]
        for p in projects_snapshot
        if project_matches_subject(p.get("keywords") or [], subject)
    ]


# 이전 스냅샷은 모듈 레벨에 보관 (주기 폴링 시 비교용)
_prev_snapshot: list[dict] | None = None


def get_changed_or_new_project_ids(current: list[dict]) -> list[str]:
    """
    이전 스냅샷과 비교해 새로 생겼거나 키워드가 바뀐 프로젝트 id 목록.
    첫 호출 시에는 current 전체를 '변경됨'으로 간주.
    """
    global _prev_snapshot
    if _prev_snapshot is None:
        _prev_snapshot = current
        return [p["id"] for p in current]
    prev_by_id = {p["id"]: p for p in _prev_snapshot}
    changed = []
    for p in current:
        pid = p["id"]
        prev = prev_by_id.get(pid)
        if prev is None:
            changed.append(pid)
            continue
        prev_kw = sorted((prev.get("keywords") or []))
        cur_kw = sorted((p.get("keywords") or []))
        if prev_kw != cur_kw:
            changed.append(pid)
    _prev_snapshot = current
    return changed
