"""이메일 본문 파싱: HTML 정제, cid 추출, 제목 정규화."""
import re
from bs4 import BeautifulSoup


def clean_html_body(html_content: str) -> tuple[BeautifulSoup, list[str]]:
    """
    BeautifulSoup으로 본문 청소.
    - HR(답장 이력) 이후 제거, 불필요 마커/답장 본문/서명 제거.
    - cid 이미지 목록 추출.
    반환: (soup, cid_list)
    """
    if not html_content:
        soup = BeautifulSoup("", "html.parser")
        return soup, []

    soup = BeautifulSoup(html_content, "html.parser")

    # 1. 특정 HR 태그 이후(답장 이력) 제거
    target_hr = soup.find("hr", style=re.compile(r"^display:\s*inline-block", re.I))
    if target_hr:
        for next_node in target_hr.find_all_next():
            next_node.decompose()
        target_hr.decompose()

    # 2. 기타 불필요 마커 제거
    for marker_id in ["appendonsend"]:
        marker = soup.find(id=marker_id)
        if marker:
            marker.decompose()

    # 3. 답장/전달 본문 컨테이너 제거
    reply_tags = soup.find_all(id=re.compile(r"^(x_)*reply_forward_body"))
    for tag in reply_tags:
        tag.decompose()

    # 4. 하이웍스 서명 블록 제거
    for hw_node in soup.find_all("img", src=re.compile(r"hiworks\.com", re.I)):
        parent = hw_node.find_parent("table") or hw_node
        parent.decompose()

    # 5. cid 목록 추출 (순서 유지)
    cid_list: list[str] = []
    for img in soup.find_all("img", src=re.compile(r"^cid:", re.I)):
        cid = img["src"].split(":", 1)[1]
        if cid not in cid_list:
            cid_list.append(cid)

    return soup, cid_list


# Re:/RE:/Re: 등 제거용
_RE_PREFIX = re.compile(r"^\s*(Re:\s*|RE:\s*)+", re.I)


def normalize_subject(subject: str) -> str:
    """제목에서 Re:/RE: 등을 제거한 이슈 키 반환."""
    if not subject or not subject.strip():
        return ""
    return _RE_PREFIX.sub("", subject).strip()
