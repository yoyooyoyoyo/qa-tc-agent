import pytest

from app.core.sources.asana import fetch_asana_task_text, parse_asana_task_gid
from app.core.sources.notion import block_to_text, fetch_notion_page_text, parse_notion_page_id


def test_parse_notion_page_id():
    url = "https://www.notion.so/team/Coupon-Spec-0123456789abcdef0123456789abcdef?pvs=4"
    assert parse_notion_page_id(url) == "0123456789abcdef0123456789abcdef"
    with pytest.raises(ValueError):
        parse_notion_page_id("https://www.notion.so/no-id-here")


def test_parse_asana_task_gid():
    assert parse_asana_task_gid("https://app.asana.com/0/1200000000000001/1200000000000099") == "1200000000000099"
    assert parse_asana_task_gid("https://app.asana.com/1/111/project/222/task/333") == "333"
    assert parse_asana_task_gid("444") == "444"


def test_notion_blocks_to_text():
    heading = {"type": "heading_2", "heading_2": {"rich_text": [{"plain_text": "다운로드 제한"}]}}
    bullet = {"type": "bulleted_list_item", "bulleted_list_item": {"rich_text": [{"plain_text": "1인 1회"}]}}
    assert block_to_text(heading) == "## 다운로드 제한"
    assert block_to_text(bullet) == "- 1인 1회"


class FakeNotion:
    def page_title(self, page_id):
        return "쿠폰 기획서"

    def block_children(self, block_id):
        if block_id == "child":
            return [{"type": "paragraph", "paragraph": {"rich_text": [{"plain_text": "하위 내용"}]}}]
        return [
            {"id": "child", "has_children": True, "type": "toggle", "toggle": {"rich_text": [{"plain_text": "상세"}]}},
        ]


def test_fetch_notion_page_text_walks_children():
    text = fetch_notion_page_text("0123456789abcdef0123456789abcdef", client=FakeNotion())
    assert text.splitlines() == ["# 쿠폰 기획서", "▸ 상세", "  하위 내용"]


class FakeAsana:
    def task(self, gid):
        return {"name": "쿠폰 다운로드", "notes": "1인 1회", "custom_fields": [{"name": "배포", "display_value": "v1.2"}]}

    def subtasks(self, gid):
        return [{"name": "어드민 수량 설정", "notes": ""}]

    def comments(self, gid):
        return [{"text": "사용취소 쿠폰은 원래 유효기간 유지로 확정"}]


def test_fetch_asana_task_includes_comments():
    text = fetch_asana_task_text("123", client=FakeAsana())
    assert "# 쿠폰 다운로드" in text and "- 배포: v1.2" in text
    assert "사용취소 쿠폰은 원래 유효기간 유지로 확정" in text


def test_tokens_required(monkeypatch):
    with pytest.raises(ValueError, match="NOTION_TOKEN"):
        fetch_notion_page_text("0123456789abcdef0123456789abcdef")
    with pytest.raises(ValueError, match="ASANA_ACCESS_TOKEN"):
        fetch_asana_task_text("123")
