"""TC 작성에 참고한 자료를 Project_Info 탭 Reference 표에 남긴다.

Reference 표: B열 라벨(Web 기획서 / App 기획서 / Cms 기획서 / Pms 기획서), C~I열(병합)에 내용.
작성한 시트와 이름이 같은 줄(Web 시트 → "Web 기획서")에 기록하고, 다시 저장하면 기존 항목과 합친다.
여러 줄이면 줄마다 "- " 불릿 (어투 규칙과 동일).
"""
from __future__ import annotations

from openpyxl.styles import Alignment

from app.core.style_lint import format_cell, split_lines, strip_bullet

REFERENCE_SHEET = "Project_Info"
REFERENCE_LABEL = "Reference"
LABEL_COL, VALUE_COL = 2, 3  # B, C~I
LINE_HEIGHT = 19  # 12pt 글꼴 한 줄 높이


def build_references(
    *,
    file_names: list[str] | None = None,
    text_input: bool = False,
    notion_page_url: str | None = None,
    asana_task_url: str | None = None,
    figma_url: str | None = None,
    figma_context: bool = False,
    extra: list[str] | None = None,
) -> list[str]:
    """API 입력값을 Reference 문구로 바꾼다."""
    refs: list[str] = [f"기획서 파일: {name}" for name in file_names or [] if name]
    if notion_page_url and notion_page_url.strip():
        refs.append(f"Notion: {notion_page_url.strip()}")
    if asana_task_url and asana_task_url.strip():
        refs.append(f"Asana: {asana_task_url.strip()}")
    if figma_url and figma_url.strip():
        refs.append(f"Figma: {figma_url.strip()}")
    if figma_context:
        refs.append("Figma 화면 정보 (figma_context 직접 입력)")
    if text_input:
        refs.append("기획서 텍스트 직접 입력")
    refs.extend(r.strip() for r in extra or [] if r and r.strip())
    return refs


def add_references(workbook, sheet: str, references: list[str]) -> list[str]:
    """시트에 맞는 Reference 줄에 참고 자료를 추가하고, 합쳐진 목록을 돌려준다."""
    if not references or REFERENCE_SHEET not in workbook.sheetnames:
        return []
    ws = workbook[REFERENCE_SHEET]
    row = _target_row(ws, sheet)
    if row is None:
        return []

    cell = ws.cell(row=row, column=VALUE_COL)
    merged: list[str] = []
    for item in [*(strip_bullet(line) for line in split_lines(cell.value)), *references]:
        if item and item not in merged:
            merged.append(item)

    cell.value = format_cell(merged)
    cell.alignment = Alignment(horizontal=cell.alignment.horizontal, vertical="top", wrap_text=True)
    ws.row_dimensions[row].height = max(ws.row_dimensions[row].height or 18, LINE_HEIGHT * len(merged) + 6)
    return merged


def read_references(workbook, sheet: str) -> list[str]:
    if REFERENCE_SHEET not in workbook.sheetnames:
        return []
    ws = workbook[REFERENCE_SHEET]
    row = _target_row(ws, sheet)
    return [strip_bullet(line) for line in split_lines(ws.cell(row=row, column=VALUE_COL).value)] if row else []


def _target_row(ws, sheet: str) -> int | None:
    header = next(
        (r for r in range(1, ws.max_row + 1) if str(ws.cell(row=r, column=LABEL_COL).value or "").strip() == REFERENCE_LABEL),
        None,
    )
    if header is None:
        return None

    rows: list[int] = []
    for r in range(header + 1, ws.max_row + 1):
        label = str(ws.cell(row=r, column=LABEL_COL).value or "").strip()
        if not label:
            break
        rows.append(r)
    if not rows:
        return None

    key = sheet.lower()
    for r in rows:
        if str(ws.cell(row=r, column=LABEL_COL).value).strip().lower().startswith(key):
            return r
    return rows[0]
