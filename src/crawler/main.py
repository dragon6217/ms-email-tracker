"""
Crawler 진입점.
- 태스크 A: 1분마다 Delta 동기화.
- 태스크 B: 5분마다 프로젝트 폴링 후 변경된 프로젝트 최근분 재스캔.
"""
import asyncio
from concurrent.futures import ThreadPoolExecutor

from src.common.config import settings, get_target_users_list
from src.crawler.graph_client import (
    get_graph_headers,
    fetch_delta_page,
    fetch_delta_next_page,
    fetch_recent_messages,
    fetch_attachments,
)
from src.crawler.sync_state import get_delta_link, set_delta_link
from src.crawler.project_poll import (
    get_projects_snapshot,
    get_projects_for_subject,
    get_changed_or_new_project_ids,
    project_matches_subject,
)
from src.crawler.pb_writer import process_and_store_email


def _run_delta_sync() -> None:
    """동기: Delta 한 사이클 실행 (모든 대상 사용자)."""
    users = get_target_users_list(settings)
    if not users:
        return
    try:
        headers = get_graph_headers()
    except Exception as e:
        print(f"[Delta] Token 실패: {e}")
        return
    projects = get_projects_snapshot()
    if not projects:
        return

    for user_email in users:
        delta_link = get_delta_link(user_email)
        messages: list[dict] = []
        next_link: str | None = None
        new_delta_link: str | None = None

        if delta_link:
            page, next_or_delta = fetch_delta_page(user_email, headers, delta_link=delta_link)
        else:
            page, next_or_delta = fetch_delta_page(user_email, headers, delta_link=None)
        messages.extend(page)
        if next_or_delta and next_or_delta.startswith("http") and "delta" not in next_or_delta.lower():
            next_link = next_or_delta
        elif next_or_delta:
            new_delta_link = next_or_delta

        while next_link:
            page, next_or_delta = fetch_delta_next_page(headers, next_link)
            messages.extend(page)
            next_link = None
            if next_or_delta:
                if "delta" in next_or_delta.lower():
                    new_delta_link = next_or_delta
                else:
                    next_link = next_or_delta

        for msg in messages:
            if not msg.get("id"):
                continue
            subject = msg.get("subject") or ""
            project_ids = get_projects_for_subject(projects, subject)
            for project_id in project_ids:
                try:
                    attachments = fetch_attachments(user_email, msg["id"], headers)
                    process_and_store_email(user_email, msg, attachments, project_id, headers)
                except Exception as e:
                    print(f"[Delta] 메일 처리 오류 {msg.get('id')}: {e}")

        if new_delta_link:
            set_delta_link(user_email, new_delta_link)


def _run_project_poll_rescan() -> None:
    """동기: 프로젝트 스냅샷 비교 후 변경된 프로젝트에 대해 최근 메일 재스캔."""
    users = get_target_users_list(settings)
    if not users:
        return
    try:
        headers = get_graph_headers()
    except Exception as e:
        print(f"[ProjectPoll] Token 실패: {e}")
        return
    snapshot = get_projects_snapshot()
    changed_ids = get_changed_or_new_project_ids(snapshot)
    if not changed_ids:
        return
    changed_projects = [p for p in snapshot if p["id"] in changed_ids]
    for user_email in users:
        try:
            recent = fetch_recent_messages(user_email, headers, days=30, top=100)
        except Exception as e:
            print(f"[ProjectPoll] 최근 메일 조회 실패: {e}")
            continue
        for msg in recent:
            if not msg.get("id"):
                continue
            subject = msg.get("subject") or ""
            for proj in changed_projects:
                if not project_matches_subject(proj.get("keywords") or [], subject):
                    continue
                try:
                    attachments = fetch_attachments(user_email, msg["id"], headers)
                    process_and_store_email(user_email, msg, attachments, proj["id"], headers)
                except Exception as e:
                    print(f"[ProjectPoll] 메일 처리 오류 {msg.get('id')}: {e}")


async def delta_loop(executor: ThreadPoolExecutor) -> None:
    """1분마다 Delta 동기화."""
    loop = asyncio.get_event_loop()
    while True:
        await loop.run_in_executor(executor, _run_delta_sync)
        await asyncio.sleep(60)


async def project_poll_loop(executor: ThreadPoolExecutor) -> None:
    """5분마다 프로젝트 폴링 후 재스캔."""
    await asyncio.sleep(30)  # 시작 직후엔 30초 뒤 첫 폴링
    loop = asyncio.get_event_loop()
    while True:
        await loop.run_in_executor(executor, _run_project_poll_rescan)
        await asyncio.sleep(300)


async def main() -> None:
    print("Crawler 시작 (Delta 1분, 프로젝트 폴링 5분)")
    executor = ThreadPoolExecutor(max_workers=2)
    try:
        await asyncio.gather(
            delta_loop(executor),
            project_poll_loop(executor),
        )
    except asyncio.CancelledError:
        print("Crawler 종료")
    finally:
        executor.shutdown(wait=True)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
