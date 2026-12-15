from io import BytesIO

from openpyxl import load_workbook

from app.core import exporter
from app.core.exporter import TEMPLATE_PATH
from app.core.references import add_references, build_references, read_references


def test_build_references_from_inputs():
    refs = build_references(
        file_names=["쿠폰_기획서.pdf"],
        notion_page_url="https://www.notion.so/x-0123456789abcdef0123456789abcdef",
        asana_task_url="https://app.asana.com/0/1/2",
        figma_url="https://www.figma.com/design/AbC/x?node-id=1-2",
        figma_context=True,
    )
    assert refs == [
        "기획서 파일: 쿠폰_기획서.pdf",
        "Notion: https://www.notion.so/x-0123456789abcdef0123456789abcdef",
        "Asana: https://app.asana.com/0/1/2",
        "Figma: https://www.figma.com/design/AbC/x?node-id=1-2",
        "Figma 화면 정보 (figma_context 직접 입력)",
    ]


def test_references_go_to_matching_sheet_row_and_merge():
    wb = load_workbook(TEMPLATE_PATH)
    add_references(wb, "App", ["기획서 파일: a.pdf"])
    add_references(wb, "App", ["기획서 파일: a.pdf", "Figma MCP: https://figma.com/design/x"])
    ws = wb["Project_Info"]
    app_row = next(r for r in range(1, 20) if ws.cell(r, 2).value == "App 기획서")
    assert ws.cell(app_row, 3).value == "- 기획서 파일: a.pdf\n- Figma MCP: https://figma.com/design/x"
    assert read_references(wb, "Web") == []


def test_export_writes_references(sample_spec):
    content = exporter.testcases_to_xlsx([], sheet="Cms", references=["Notion MCP: https://www.notion.so/spec"])
    wb = load_workbook(BytesIO(content))
    assert read_references(wb, "Cms") == ["Notion MCP: https://www.notion.so/spec"]
