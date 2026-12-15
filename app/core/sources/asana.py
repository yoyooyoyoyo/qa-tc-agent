"""Asana 태스크 → 기획서 텍스트 (태스크 설명 + 커스텀 필드 + 하위 태스크 + 댓글).

정책 결정이 댓글로 오가는 경우가 많아서 댓글(comment story)도 함께 읽는다.
ASANA_ACCESS_TOKEN: Asana Personal Access Token
"""
from __future__ import annotations

import os
import re
from typing import Any

import requests

ASANA_API_BASE_URL = "https://app.asana.com/api/1.0"


def parse_asana_task_gid(url_or_gid: str) -> str:
    value = url_or_gid.strip()
    if value.isdigit():
        return value

    path = value.split("?")[0].split("#")[0].rstrip("/")
    match = re.search(r"/task/(\d+)", path)
    if match:
        return match.group(1)

    numbers = [part for part in path.split("/") if part.isdigit()]
    if path.endswith("/f") and numbers:
        return numbers[-1]
    if len(numbers) >= 2:  # https://app.asana.com/0/{project}/{task}
        return numbers[-1]
    raise ValueError("Invalid Asana URL: task gid not found.")


class AsanaClient:
    def __init__(self) -> None:
        self.token = os.getenv("ASANA_ACCESS_TOKEN", "")
        self.base_url = os.getenv("ASANA_API_BASE_URL", ASANA_API_BASE_URL)
        self.timeout = float(os.getenv("ASANA_TIMEOUT_SECONDS", "60"))
        if not self.token:
            raise ValueError("ASANA_ACCESS_TOKEN is required to read Asana tasks.")

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        response = requests.get(
            f"{self.base_url.rstrip('/')}/{path.lstrip('/')}",
            headers={"Authorization": f"Bearer {self.token}"},
            params=params or {},
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json().get("data")

    def task(self, gid: str) -> dict[str, Any]:
        return self._get(
            f"tasks/{gid}",
            {"opt_fields": "name,notes,permalink_url,custom_fields.name,custom_fields.display_value"},
        ) or {}

    def subtasks(self, gid: str) -> list[dict[str, Any]]:
        return self._get(f"tasks/{gid}/subtasks", {"opt_fields": "name,notes"}) or []

    def comments(self, gid: str) -> list[dict[str, Any]]:
        stories = self._get(f"tasks/{gid}/stories", {"opt_fields": "type,text,created_by.name"}) or []
        return [story for story in stories if story.get("type") == "comment"]


def fetch_asana_task_text(url_or_gid: str, client: AsanaClient | None = None) -> str:
    client = client or AsanaClient()
    gid = parse_asana_task_gid(url_or_gid)
    task = client.task(gid)

    lines = [f"# {task.get('name', '')}".rstrip()]
    if task.get("notes"):
        lines += ["", task["notes"].strip()]

    fields = [
        f"- {field.get('name')}: {field.get('display_value')}"
        for field in task.get("custom_fields", []) or []
        if field.get("display_value")
    ]
    if fields:
        lines += ["", "## 속성", *fields]

    subtasks = client.subtasks(gid)
    if subtasks:
        lines += ["", "## 하위 태스크"]
        for sub in subtasks:
            lines.append(f"### {sub.get('name', '')}")
            if sub.get("notes"):
                lines.append(sub["notes"].strip())

    comments = client.comments(gid)
    if comments:
        lines += ["", "## 댓글 (정책 결정 이력)"]
        lines += [f"- {c.get('text', '').strip()}" for c in comments if c.get("text")]

    text = "\n".join(lines).strip()
    if not text or text == "#":
        raise ValueError("Asana task is empty or not accessible.")
    return text
