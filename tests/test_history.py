from datetime import date
from io import BytesIO

from openpyxl import load_workbook

from app.core import exporter
from app.core.exporter import TEMPLATE_PATH, record_revision
from app.core.history import append_history, read_history, revision_label
from app.schemas.testcase import TestCase


def make_tc(no: int, priority: str = "High") -> TestCase:
    return TestCase(
        testcase_id=f"TC-{no:03d}",
        requirement_id="REQ-001",
        perspective="QA",
        priority=priority,
        test_type="Functional",
        title=f"쿠폰 영역 노출 확인 {no}",
        test_screen="상품 > 상세",
        preconditions=["로그인O", "쿠폰 보유X"],
        steps=["상세 화면 진입", "쿠폰받기 클릭"],
        expected_result="쿠폰 발급 토스트 노출 확인\n받기 완료 비활성 확인",
    )


def history(xlsx: bytes):
    return read_history(load_workbook(BytesIO(xlsx)))


def test_revision_labels():
    assert [revision_label(i) for i in range(3)] == ["초안", "1차 수정", "2차 수정"]


def test_first_export_is_draft_and_formats_bullets():
    content = exporter.testcases_to_xlsx([make_tc(1), make_tc(2)], sheet="Cms")
    entries = history(content)
    assert [e.version for e in entries] == ["초안"]
    assert entries[0].description == "Cms 시트 TC 2건 초안 작성"
    assert entries[0].date == date.today()

    wb = load_workbook(BytesIO(content))
    assert wb["Project_Info"]["C3"].value.date() == date.today()
    ws = wb["Cms"]
    assert ws["I11"].value == "- 로그인O\n- 쿠폰 보유X"  # Pre_Condition
    assert ws["J11"].value == "1. 상세 화면 진입\n2. 쿠폰받기 클릭"  # Step
    assert ws["K11"].value == "- 쿠폰 발급 토스트 노출 확인\n- 받기 완료 비활성 확인"  # Result


def test_reexport_with_base_adds_revision_only_when_changed():
    draft = exporter.testcases_to_xlsx([make_tc(1), make_tc(2)], sheet="Web")
    same = exporter.testcases_to_xlsx([make_tc(1), make_tc(2)], sheet="Web", base_xlsx=draft)
    assert [e.version for e in history(same)] == ["초안"]

    changed = exporter.testcases_to_xlsx([make_tc(1, "Low")], sheet="Web", base_xlsx=same, revision_note="Priority 조정, 중복 TC 삭제")
    entries = history(changed)
    assert [e.version for e in entries] == ["초안", "1차 수정"]
    assert entries[-1].description == "Priority 조정, 중복 TC 삭제"
    ws = load_workbook(BytesIO(changed))["Web"]
    assert ws["C11"].value == "Low" and ws["B12"].value is None  # 이전 2번째 행이 남지 않음


def test_history_grows_past_template_rows_keeping_layout():
    wb = load_workbook(TEMPLATE_PATH)
    for i in range(6):
        append_history(wb, f"수정 {i}")
    entries = read_history(wb)
    assert [e.version for e in entries][-1] == "5차 수정" and len(entries) == 6

    ws = wb["Project_Info"]
    merged = {str(r) for r in ws.merged_cells.ranges}
    assert {"C15:H15", "C16:H16", "C17:H17"} <= merged
    opinion_row = next(r for r in range(1, ws.max_row + 1) if ws.cell(r, 2).value == "QA 진행 후, 의견사항")
    assert f"B{opinion_row}:I{opinion_row}" in merged


def test_same_day_same_note_is_not_duplicated():
    wb = load_workbook(TEMPLATE_PATH)
    append_history(wb, "초안 작성")
    append_history(wb, "초안 작성")
    assert len(read_history(wb)) == 1


def test_record_revision_on_manually_edited_file():
    draft = exporter.testcases_to_xlsx([make_tc(1)], sheet="App")
    revised = record_revision(draft, "iOS 전용 케이스 2건 추가")
    assert [e.version for e in history(revised)] == ["초안", "1차 수정"]
