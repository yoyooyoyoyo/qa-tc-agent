"""Notion 페이지 → 기획서 텍스트.

NOTION_TOKEN: Notion internal integration 토큰. 읽을 페이지에 integration을 연결(Connections)해야 한다.
"""
from __future__ import annotations

import os
import re
from typing import Any

import requests

NOTION_API_BASE_URL = "https://api.notion.com/v1"
MAX_DEPTH = 3

_PAGE_ID = re.compile(r"([0-9a-fA-F]{32}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})")

_PREFIX = {
    "heading_1": "# ",
    "heading_2": "## ",
    "heading_3": "### ",
    "bulleted_list_item": "- ",
    "numbered_list_item": "1. ",
    "to_do": "[ ] ",
    "quote": "> ",
    "callout": "※ ",
    "toggle": "▸ ",
}


def parse_notion_page_id(url_or_id: str) -> str:
    path = url_or_id.split("?")[0].split("#")[0]
    matches = _PAGE_ID.findall(path)
    if not matches:
        raise ValueError("Invalid Notion URL: page id not found.")
    return matches[-1].replace("-", "")


class NotionClient:
    def __init__(self) -> None:
        self.token = os.getenv("NOTION_TOKEN", "")
        self.base_url = os.getenv("NOTION_API_BASE_URL", NOTION_API_BASE_URL)
        self.version = os.getenv("NOTION_VERSION", "2022-06-28")
        self.timeout = float(os.getenv("NOTION_TIMEOUT_SECONDS", "60"))
        if not self.token:
            raise ValueError("NOTION_TOKEN is required to read Notion pages.")

    def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        response = requests.get(
            f"{self.base_url.rstrip('/')}/{path.lstrip('/')}",
            headers={"Authorization": f"Bearer {self.token}", "Notion-Version": self.version},
            params=params or {},
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()

    def page_title(self, page_id: str) -> str:
        page = self._get(f"pages/{page_id}")
        for prop in page.get("properties", {}).values():
            if prop.get("type") == "title":
                return _plain_text(prop.get("title", []))
        return ""

    def block_children(self, block_id: str) -> list[dict[str, Any]]:
        blocks: list[dict[str, Any]] = []
        cursor: str | None = None
        while True:
            params: dict[str, Any] = {"page_size": 100}
            if cursor:
                params["start_cursor"] = cursor
            data = self._get(f"blocks/{block_id}/children", params)
            blocks.extend(data.get("results", []))
            if not data.get("has_more"):
                return blocks
            cursor = data.get("next_cursor")


def fetch_notion_page_text(url_or_id: str, client: NotionClient | None = None) -> str:
    client = client or NotionClient()
    page_id = parse_notion_page_id(url_or_id)
    lines: list[str] = []
    title = client.page_title(page_id)
    if title:
        lines.append(f"# {title}")
    _walk(client, page_id, lines, depth=0)
    text = "\n".join(line for line in lines if line.strip())
    if not text:
        raise ValueError("Notion page is empty or the integration has no access.")
    return text


def _walk(client: NotionClient, block_id: str, lines: list[str], depth: int) -> None:
    for block in client.block_children(block_id):
        line = block_to_text(block)
        if line:
            lines.append(("  " * depth) + line)
        if block.get("has_children") and depth < MAX_DEPTH and block.get("type") != "child_page":
            _walk(client, block["id"], lines, depth + 1)


def block_to_text(block: dict[str, Any]) -> str:
    block_type = block.get("type", "")
    body = block.get(block_type, {}) or {}

    if block_type == "table_row":
        return "\t".join(_plain_text(cell) for cell in body.get("cells", []))
    if block_type == "child_page":
        return f"[하위 페이지] {body.get('title', '')}"
    if block_type == "to_do":
        mark = "[x] " if body.get("checked") else "[ ] "
        return mark + _plain_text(body.get("rich_text", []))
    if block_type == "code":
        return _plain_text(body.get("rich_text", []))
    if "rich_text" in body:
        return _PREFIX.get(block_type, "") + _plain_text(body["rich_text"])
    return ""


def _plain_text(rich_text: list[dict[str, Any]]) -> str:
    return "".join(part.get("plain_text", "") for part in rich_text or []).strip()
