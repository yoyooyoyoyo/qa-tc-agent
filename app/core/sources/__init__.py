"""기획서 입력 소스: 파일 업로드 외에 Notion 페이지, Asana 태스크를 텍스트로 가져온다.

API형(FastAPI)은 토큰 기반 REST API로 직접 읽고,
대화형(Claude Code)은 .mcp.json의 Notion/Figma MCP와 Asana MCP를 쓴다.
"""
from __future__ import annotations

from app.core.sources.asana import fetch_asana_task_text, parse_asana_task_gid
from app.core.sources.notion import fetch_notion_page_text, parse_notion_page_id


def load_external_sources(
    *,
    notion_page_url: str | None = None,
    asana_task_url: str | None = None,
) -> list[tuple[str, str]]:
    """(소스 이름, 텍스트) 목록. 지정한 소스만 읽는다."""
    sources: list[tuple[str, str]] = []
    if notion_page_url and notion_page_url.strip():
        sources.append((f"notion:{parse_notion_page_id(notion_page_url)}", fetch_notion_page_text(notion_page_url)))
    if asana_task_url and asana_task_url.strip():
        sources.append((f"asana:{parse_asana_task_gid(asana_task_url)}", fetch_asana_task_text(asana_task_url)))
    return sources


__all__ = [
    "fetch_asana_task_text",
    "fetch_notion_page_text",
    "load_external_sources",
    "parse_asana_task_gid",
    "parse_notion_page_id",
]
