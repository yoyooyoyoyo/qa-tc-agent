from io import BytesIO

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.main import app

client = TestClient(app)


def test_generate_from_document_text(sample_spec):
    response = client.post("/generate-testcases-from-document", data={"text": sample_spec})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["testcase_count"] > 0
    assert body["test_design"]["boundary_values"]
    assert body["coverage"]["coverage_rate"] > 0
    assert body["review"]["summary"]
    assert body["sources"] == ["inline-text"]


def test_generate_from_uploaded_file(sample_spec):
    files = {"file": ("spec.md", sample_spec.encode("utf-8"), "text/markdown")}
    response = client.post("/extract-requirements", files=files)
    assert response.status_code == 200, response.text
    assert response.json()["requirement_count"] >= 3


def test_export_xlsx_uses_template(sample_spec):
    response = client.post("/export-testcases-from-document-xlsx", data={"text": sample_spec, "sheet": "App"})
    assert response.status_code == 200, response.text
    workbook = load_workbook(BytesIO(response.content))
    sheet = workbook["App"]
    assert sheet.cell(row=11, column=2).value == 1  # No
    assert sheet.cell(row=11, column=4).value  # Title
    assert workbook.active.title == "App"


def test_review_report_markdown(sample_spec):
    response = client.post("/export-review-report-from-document-md", data={"text": sample_spec})
    assert response.status_code == 200
    text = response.content.decode("utf-8")
    assert "## 요구사항별 커버리지" in text and "## 리뷰 지적사항" in text


def test_missing_source_returns_400():
    response = client.post("/generate-testcases-from-document", data={})
    assert response.status_code == 400


def test_notion_without_token_returns_400():
    response = client.post(
        "/fetch-source", data={"notion_page_url": "https://www.notion.so/x-0123456789abcdef0123456789abcdef"}
    )
    assert response.status_code == 400
    assert "NOTION_TOKEN" in response.json()["detail"]


def test_template_layout_per_sheet(sample_spec):
    """Web은 Platform 열, App은 And/iOS Status 2열, 모두 10행 헤더 이름으로 열을 찾는다."""
    web = load_workbook(BytesIO(client.post("/export-testcases-from-document-xlsx", data={"text": sample_spec, "sheet": "Web"}).content))["Web"]
    assert web["D10"].value == "Platform" and web["D11"].value == "Web"
    assert web["E11"].value and web["E10"].value == "Title"
    assert web["K11"].value.startswith("1. ")  # Step

    app_ws = load_workbook(BytesIO(client.post("/export-testcases-from-document-xlsx", data={"text": sample_spec, "sheet": "App"}).content))["App"]
    assert app_ws["L10"].value == "And Status" and app_ws["M10"].value == "iOS Status"
    dropdowns = " ".join(str(dv.sqref) for dv in app_ws.data_validations.dataValidation)
    assert "L11" in dropdowns and "M11" in dropdowns
    assert "Won't fix" in app_ws.data_validations.dataValidation[0].formula1


def test_regenerate_with_base_and_record_revision(sample_spec):
    from app.core.history import read_history

    draft = client.post("/export-testcases-from-document-xlsx", data={"text": sample_spec}).content
    assert [e.version for e in read_history(load_workbook(BytesIO(draft)))] == ["초안"]

    files = {"base_xlsx": ("draft.xlsx", draft, "application/octet-stream")}
    changed_spec = sample_spec.replace("선착순 100명", "선착순 200명")
    revised = client.post(
        "/export-testcases-from-document-xlsx",
        data={"text": changed_spec, "revision_note": "선착순 수량 변경 반영"},
        files=files,
    )
    assert revised.status_code == 200, revised.text
    entries = read_history(load_workbook(BytesIO(revised.content)))
    assert [e.version for e in entries] == ["초안", "1차 수정"] and entries[-1].description == "선착순 수량 변경 반영"

    manual = client.post(
        "/record-revision",
        data={"description": "QA 검토 후 Priority 조정"},
        files={"file": ("tc.xlsx", revised.content, "application/octet-stream")},
    )
    assert manual.status_code == 200
    assert read_history(load_workbook(BytesIO(manual.content)))[-1].version == "2차 수정"


def test_export_records_uploaded_file_and_figma_as_reference(sample_spec):
    from app.core.references import read_references

    response = client.post(
        "/export-testcases-from-document-xlsx",
        data={"figma_context": "[Screen] 상품 상세", "sheet": "App"},
        files={"file": ("쿠폰_기획서_v1.md", sample_spec.encode("utf-8"), "text/markdown")},
    )
    assert response.status_code == 200, response.text
    refs = read_references(load_workbook(BytesIO(response.content)), "App")
    assert refs == ["기획서 파일: 쿠폰_기획서_v1.md", "Figma 화면 정보 (figma_context 직접 입력)"]
