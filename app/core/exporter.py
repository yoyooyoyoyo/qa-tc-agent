from __future__ import annotations

import csv
from io import BytesIO, StringIO
from pathlib import Path
from typing import Iterable

from app.core.history import append_history, read_history
from app.core.references import add_references
from app.core.style_lint import format_cell, format_steps
from app.schemas.testcase import TestCase


TESTCASE_EXPORT_HEADERS = [
    "testcase_id",
    "requirement_id",
    "perspective",
    "priority",
    "test_type",
    "category",
    "severity",
    "automation_candidate",
    "title",
    "test_screen",
    "preconditions",
    "steps",
    "test_data",
    "expected_result",
    "related_risks",
    "traceability",
    "source_quote",
    "source_policy",
    "related_policy",
    "generation_scope",
    "risk_basis",
    "omit_reason",
    "quality_warnings",
    "notes",
]

TESTCASE_XLSX_HEADERS = [
    "no.",
    "title",
    "테스트 진행 화면",
    "precondition",
    "steps",
    "expected result",
    "test-result",
    "comment",
    "issue ticket",
]

STATUS_OPTIONS = ["Pass", "Fail", "Fixed", "Won't fix", "Blocked"]
TEST_RESULT_OPTIONS = STATUS_OPTIONS  # 이전 이름 호환

# 회사 TC 양식 템플릿. 있으면 이 양식에 맞춰 작성하고, 없으면 기본 단일 시트로 내보낸다.
TEMPLATE_PATH = Path(__file__).resolve().parents[2] / "templates" / "testcase_form.xlsx"
TEMPLATE_SHEETS = ["Web", "App", "Cms"]
TEMPLATE_HEADER_ROW = 10
TEMPLATE_DATA_START_ROW = 11

# 기본 열 배치 (templates/testcase_form.xlsx 기준). 실제 쓸 때는 10행 헤더 이름으로 다시 찾으므로
# 회사 양식의 열 순서가 달라도 헤더 이름만 같으면 그대로 동작한다.
#   Web: No / Priority / Platform / Title / 1~4 depth / Pre_Condition / Step / Result / Status / Comment / Issue Ticket
#   App: No / Priority / Title / 1~4 depth / Pre_Condition / Step / Result / And Status / iOS Status / Comment / Issue Ticket
#   Cms: No / Priority / Title / 1~4 depth / Pre_Condition / Step / Result / Status / Comment / Issue Ticket
TEMPLATE_LAYOUTS: dict[str, dict] = {
    "Web": {"no": 2, "priority": 3, "platform": 4, "title": 5, "depth": [6, 7, 8, 9], "pre_condition": 10,
            "step": 11, "result": 12, "status": [13], "comment": 14, "issue_ticket": 15},
    "App": {"no": 2, "priority": 3, "title": 4, "depth": [5, 6, 7, 8], "pre_condition": 9,
            "step": 10, "result": 11, "status": [12, 13], "comment": 14, "issue_ticket": 15},
    "Cms": {"no": 2, "priority": 3, "title": 4, "depth": [5, 6, 7, 8], "pre_condition": 9,
            "step": 10, "result": 11, "status": [12], "comment": 13, "issue_ticket": 14},
}
TEMPLATE_COLUMNS = TEMPLATE_LAYOUTS["Cms"]  # 이전 이름 호환

_HEADER_KEYS = {
    "no": "no", "no.": "no", "priority": "priority", "platform": "platform", "title": "title",
    "pre_condition": "pre_condition", "precondition": "pre_condition", "step": "step", "steps": "step",
    "result": "result", "expected result": "result", "comment": "comment", "issue ticket": "issue_ticket",
}


def detect_layout(worksheet, sheet: str | None = None) -> dict:
    """10행 헤더 이름으로 열 위치를 찾는다. 못 찾으면 기본 배치를 쓴다."""
    layout: dict = {"depth": [], "status": []}
    for cell in worksheet[TEMPLATE_HEADER_ROW]:
        name = str(cell.value or "").strip().lower()
        if not name:
            continue
        compact = name.replace(" ", "")
        if compact.endswith("depth") and compact[:1].isdigit():
            layout["depth"].append(cell.column)
        elif name.endswith("status"):
            layout["status"].append(cell.column)
        elif name in _HEADER_KEYS:
            layout[_HEADER_KEYS[name]] = cell.column

    required = {"no", "title", "step", "result"}
    if required <= layout.keys():
        return layout
    return TEMPLATE_LAYOUTS.get(sheet or worksheet.title, TEMPLATE_LAYOUTS["Cms"])


def testcase_to_template_row(index: int, testcase: TestCase, platform: str = "") -> dict:
    return {
        "no": index,
        "priority": testcase.priority,
        "platform": platform,
        "title": testcase.title,
        "depth": [part.strip() for part in testcase.test_screen.split(">") if part.strip()][:4],
        "pre_condition": format_cell(testcase.preconditions),
        "step": format_steps(testcase.steps),
        "result": format_cell(testcase.expected_result),
        "comment": _comment_text(testcase),
    }


def write_template_rows(worksheet, rows: list[dict], sheet: str | None = None) -> None:
    """템플릿 시트 11행부터 TC를 쓴다. 서식은 템플릿 11행(데이터 첫 행) 셀 서식을 복사한다."""
    from copy import copy

    from openpyxl.styles import Alignment, Font
    from openpyxl.worksheet.datavalidation import DataValidation

    layout = detect_layout(worksheet, sheet)
    start = TEMPLATE_DATA_START_ROW
    base_height = worksheet.row_dimensions[start].height or 80
    styles = {}
    for col in range(2, max(_all_columns(layout)) + 1):
        ref = worksheet.cell(row=start, column=col)
        styles[col] = (copy(ref.font), copy(ref.border), copy(ref.fill), copy(ref.alignment)) if ref.has_style else None

    for offset, data in enumerate(rows):
        row = start + offset
        worksheet.row_dimensions[row].height = base_height
        values = {
            layout["no"]: data.get("no"),
            layout.get("priority"): data.get("priority"),
            layout.get("platform"): data.get("platform"),
            layout["title"]: data.get("title"),
            layout.get("pre_condition"): data.get("pre_condition"),
            layout["step"]: data.get("step"),
            layout["result"]: data.get("result"),
            layout.get("comment"): data.get("comment"),
        }
        for col, depth in zip(layout["depth"], data.get("depth", [])):
            values[col] = depth

        for col in range(2, max(_all_columns(layout)) + 1):
            cell = worksheet.cell(row=row, column=col)
            if styles.get(col):
                cell.font, cell.border, cell.fill, cell.alignment = (copy(x) for x in styles[col])
            else:
                cell.font = Font(name="Arial", size=9)
                cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            if col in values and values[col] not in (None, ""):
                cell.value = values[col]
            if col in (layout["no"], layout.get("priority"), layout.get("platform")):
                cell.alignment = Alignment(horizontal="center", vertical="top", wrap_text=True)

    _ensure_status_dropdown(worksheet, layout, DataValidation)


def default_revision_note(workbook, sheet: str, count: int) -> str:
    first = not read_history(workbook)
    return f"{sheet} 시트 TC {count}건 초안 작성" if first else f"{sheet} 시트 TC {count}건으로 수정"


def sheet_snapshot(worksheet, sheet: str | None = None) -> list[tuple]:
    """TC 영역 값 스냅샷. 다시 저장할 때 실제로 바뀐 게 있는지 비교하는 데 쓴다."""
    columns = _all_columns(detect_layout(worksheet, sheet))
    rows = []
    for row in range(TEMPLATE_DATA_START_ROW, worksheet.max_row + 1):
        values = tuple(worksheet.cell(row=row, column=col).value for col in columns)
        if any(v not in (None, "") for v in values):
            rows.append(values)
    return rows


def clear_template_rows(worksheet, sheet: str | None = None) -> None:
    """기존 TC 값을 지운다 (서식·드롭다운은 유지). 재생성할 때 이전 행이 남지 않게 한다."""
    from openpyxl.cell.cell import MergedCell

    layout = detect_layout(worksheet, sheet)
    columns = _all_columns(layout)
    for row in range(TEMPLATE_DATA_START_ROW, worksheet.max_row + 1):
        for col in columns:
            cell = worksheet.cell(row=row, column=col)
            if not isinstance(cell, MergedCell):
                cell.value = None


def record_revision(
    xlsx: bytes,
    description: str,
    references: list[str] | None = None,
    sheet: str = "Web",
) -> bytes:
    """엑셀을 직접 고친 뒤 이력만 남길 때: History에 다음 차수(n차 수정)를 오늘 날짜로 추가한다.
    새로 참고한 자료가 있으면 Reference의 해당 시트 줄에 추가한다."""
    from openpyxl import load_workbook

    workbook = load_workbook(BytesIO(xlsx))
    if append_history(workbook, description.strip() or "TC 수정") is None:
        raise ValueError("Project_Info 탭이 없는 엑셀입니다.")
    add_references(workbook, sheet, references or [])
    stream = BytesIO()
    workbook.save(stream)
    return stream.getvalue()


def _all_columns(layout: dict) -> list[int]:
    cols: list[int] = []
    for value in layout.values():
        cols.extend(value if isinstance(value, list) else [value])
    return [c for c in cols if isinstance(c, int)] or [14]


def _ensure_status_dropdown(worksheet, layout: dict, data_validation_cls) -> None:
    from openpyxl.utils import get_column_letter

    covered = " ".join(str(dv.sqref) for dv in worksheet.data_validations.dataValidation)
    for col in layout["status"]:
        letter = get_column_letter(col)
        if f"{letter}{TEMPLATE_DATA_START_ROW}" in covered:
            continue
        dv = data_validation_cls(type="list", formula1='"' + ",".join(STATUS_OPTIONS) + '"', allow_blank=True)
        worksheet.add_data_validation(dv)
        dv.add(f"{letter}{TEMPLATE_DATA_START_ROW}:{letter}1000")


def testcases_to_tsv(testcases: Iterable[TestCase]) -> str:
    output = StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=TESTCASE_EXPORT_HEADERS,
        delimiter="\t",
        lineterminator="\n",
    )
    writer.writeheader()

    for testcase in testcases:
        writer.writerow(_flatten_testcase(testcase))

    return output.getvalue()


def testcases_to_xlsx(
    testcases: Iterable[TestCase],
    sheet: str = "Web",
    base_xlsx: bytes | None = None,
    revision_note: str = "",
    references: list[str] | None = None,
) -> bytes:
    if base_xlsx or TEMPLATE_PATH.exists():
        return testcases_to_template_xlsx(
            testcases, sheet=sheet, base_xlsx=base_xlsx, revision_note=revision_note, references=references
        )
    return _testcases_to_plain_xlsx(testcases)


def testcases_to_template_xlsx(
    testcases: Iterable[TestCase],
    sheet: str = "Web",
    base_xlsx: bytes | None = None,
    revision_note: str = "",
    references: list[str] | None = None,
) -> bytes:
    """템플릿(또는 이전에 만든 TC 엑셀 base_xlsx)의 지정 시트에 TC를 기록하고 History에 차수를 남긴다.

    base_xlsx가 없으면 새 파일 → History "초안"
    base_xlsx가 있으면 해당 시트 TC만 새로 쓰고 다른 시트·이력은 유지 → History "n차 수정"
    references: 참고한 기획서 파일명·URL·MCP → Project_Info Reference의 해당 시트 줄에 누적
    """
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise RuntimeError("openpyxl is required for xlsx export.") from exc

    if sheet not in TEMPLATE_SHEETS:
        raise ValueError(f"sheet must be one of {TEMPLATE_SHEETS}")

    workbook = load_workbook(BytesIO(base_xlsx)) if base_xlsx else load_workbook(TEMPLATE_PATH)
    if sheet not in workbook.sheetnames:
        raise ValueError(f"{sheet} 시트가 엑셀에 없습니다.")
    worksheet = workbook[sheet]
    before = sheet_snapshot(worksheet, sheet)
    if base_xlsx:
        clear_template_rows(worksheet, sheet)

    platform = "Web" if sheet == "Web" else ""
    rows = [testcase_to_template_row(idx, tc, platform) for idx, tc in enumerate(testcases, start=1)]
    write_template_rows(worksheet, rows, sheet)
    if sheet_snapshot(worksheet, sheet) != before or not read_history(workbook):
        append_history(workbook, revision_note or default_revision_note(workbook, sheet, len(rows)))
    add_references(workbook, sheet, references or [])

    workbook.active = workbook.sheetnames.index(sheet)
    stream = BytesIO()
    workbook.save(stream)
    return stream.getvalue()


def _comment_text(testcase: TestCase) -> str:
    """Comment 열: 비고(확인 필요 등) + 자동 검토 경고. QA가 검토할 때 한 칸에서 보도록 합친다."""
    lines = [testcase.notes.strip()] if testcase.notes.strip() else []
    lines.extend(f"[검토] {warning}" for warning in testcase.quality_warnings)
    return format_cell(lines)


def _testcases_to_plain_xlsx(testcases: Iterable[TestCase]) -> bytes:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.worksheet.datavalidation import DataValidation
    except ImportError as exc:
        raise RuntimeError("openpyxl is required for xlsx export.") from exc

    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "testcases"
    worksheet.append(TESTCASE_XLSX_HEADERS)

    for idx, testcase in enumerate(testcases, start=1):
        row = _flatten_testcase_for_xlsx(idx, testcase)
        worksheet.append([row[header] for header in TESTCASE_XLSX_HEADERS])

    _style_testcase_worksheet(
        worksheet,
        header_font=Font(bold=True, color="FFFFFF"),
        header_fill=PatternFill("solid", fgColor="4F81BD"),
        wrap_alignment=Alignment(wrap_text=True, vertical="top"),
    )
    _add_test_result_dropdown(worksheet, DataValidation)

    stream = BytesIO()
    workbook.save(stream)
    return stream.getvalue()


def _flatten_testcase(testcase: TestCase) -> dict[str, str]:
    return {
        "testcase_id": testcase.testcase_id,
        "requirement_id": testcase.requirement_id,
        "perspective": testcase.perspective,
        "priority": testcase.priority,
        "test_type": testcase.test_type,
        "category": testcase.category,
        "severity": testcase.severity,
        "automation_candidate": str(testcase.automation_candidate),
        "title": testcase.title,
        "test_screen": testcase.test_screen,
        "preconditions": "\n".join(testcase.preconditions),
        "steps": "\n".join(testcase.steps),
        "test_data": testcase.test_data,
        "expected_result": testcase.expected_result,
        "related_risks": "\n".join(testcase.related_risks),
        "traceability": "\n".join(testcase.traceability),
        "source_quote": testcase.source_quote,
        "source_policy": "\n".join(testcase.source_policy),
        "related_policy": "\n".join(testcase.related_policy),
        "generation_scope": testcase.generation_scope,
        "risk_basis": "\n".join(testcase.risk_basis),
        "omit_reason": testcase.omit_reason,
        "quality_warnings": "\n".join(testcase.quality_warnings),
        "notes": testcase.notes,
    }


def _flatten_testcase_for_xlsx(idx: int, testcase: TestCase) -> dict[str, str]:
    return {
        "no.": str(idx),
        "title": testcase.title,
        "테스트 진행 화면": testcase.test_screen,
        "precondition": "\n".join(testcase.preconditions),
        "steps": "\n".join(testcase.steps),
        "expected result": testcase.expected_result,
        "test-result": "",
        "comment": _comment_text(testcase),
        "issue ticket": "",
    }


def _style_testcase_worksheet(
    worksheet,
    *,
    header_font,
    header_fill,
    wrap_alignment,
) -> None:
    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = worksheet.dimensions

    widths = {
        "A": 8,
        "B": 36,
        "C": 28,
        "D": 30,
        "E": 48,
        "F": 42,
        "G": 18,
        "H": 34,
        "I": 24,
    }

    for column, width in widths.items():
        worksheet.column_dimensions[column].width = width

    for cell in worksheet[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = wrap_alignment

    for row in worksheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = wrap_alignment


def _add_test_result_dropdown(worksheet, data_validation_cls) -> None:
    options = ",".join(STATUS_OPTIONS)
    validation = data_validation_cls(
        type="list",
        formula1=f'"{options}"',
        allow_blank=True,
    )
    validation.error = "Pass, Fail, Fixed, Won't fix, Blocked 중 하나를 선택하세요."
    validation.errorTitle = "Invalid test result"
    validation.prompt = "Pass, Fail, Fixed, Won't fix, Blocked 중 선택"
    validation.promptTitle = "test-result"

    worksheet.add_data_validation(validation)
    max_row = max(worksheet.max_row, 1000)
    validation.add(f"G2:G{max_row}")
