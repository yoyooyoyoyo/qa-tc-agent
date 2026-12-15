"""TC 엑셀 수정 이력 (Project_Info 탭 > History 표).

TC 파일을 처음 만들면 "초안", 이후 TC 내용이 바뀌어 저장할 때마다 "1차 수정", "2차 수정" … 순서로 한 줄씩 쌓는다.
  B열: 날짜 / C~H열(병합): Description / I열: Version(초안·n차 수정)
History 표의 빈 줄이 모자라면 같은 서식으로 줄을 추가한다.
"""
from __future__ import annotations

from copy import copy
from dataclasses import dataclass
from datetime import date, datetime

HISTORY_SHEET = "Project_Info"
HISTORY_LABEL = "History"
CREATION_DATE_CELL = "C3"
DATE_COL, DESC_COL, DESC_END_COL, VERSION_COL = 2, 3, 8, 9  # B, C~H, I


@dataclass
class HistoryEntry:
    date: date | None
    description: str
    version: str


def revision_label(index: int) -> str:
    """0 → 초안, 1 → 1차 수정, 2 → 2차 수정 …"""
    return "초안" if index == 0 else f"{index}차 수정"


def read_history(workbook) -> list[HistoryEntry]:
    ws = _sheet(workbook)
    if ws is None:
        return []
    header, rows = _history_rows(ws)
    entries: list[HistoryEntry] = []
    for row in rows:
        when = ws.cell(row=row, column=DATE_COL).value
        desc = ws.cell(row=row, column=DESC_COL).value
        version = ws.cell(row=row, column=VERSION_COL).value
        if when in (None, "") and desc in (None, "") and version in (None, ""):
            continue
        entries.append(HistoryEntry(_to_date(when), str(desc or ""), str(version or "")))
    return entries


def append_history(workbook, description: str, when: date | None = None) -> HistoryEntry | None:
    """History 표에 다음 차수를 기록한다. 같은 날 같은 내용이 마지막 줄이면 중복 기록하지 않는다."""
    ws = _sheet(workbook)
    if ws is None:
        return None

    when = when or date.today()
    entries = read_history(workbook)
    if entries and entries[-1].description == description and entries[-1].date == when:
        return entries[-1]

    entry = HistoryEntry(when, description, revision_label(len(entries)))
    header, rows = _history_rows(ws)
    target = next((r for r in rows if _is_empty_row(ws, r)), None)
    if target is None:
        target = _insert_history_row(ws, (rows[-1] if rows else header))

    date_cell = ws.cell(row=target, column=DATE_COL, value=entry.date)
    date_cell.number_format = "yyyy-mm-dd"
    ws.cell(row=target, column=DESC_COL, value=entry.description)
    ws.cell(row=target, column=VERSION_COL, value=entry.version)

    if entry.version == "초안" and not ws[CREATION_DATE_CELL].value:
        ws[CREATION_DATE_CELL].value = entry.date
        ws[CREATION_DATE_CELL].number_format = "yyyy-mm-dd"
    return entry


def _sheet(workbook):
    return workbook[HISTORY_SHEET] if HISTORY_SHEET in workbook.sheetnames else None


def _history_rows(ws) -> tuple[int, list[int]]:
    """History 헤더 행과, 그 아래 Description(C~H) 병합이 이어지는 데이터 행들."""
    header = next(
        (r for r in range(1, ws.max_row + 1) if str(ws.cell(row=r, column=DATE_COL).value or "").strip() == HISTORY_LABEL),
        None,
    )
    if header is None:
        raise ValueError("Project_Info 탭에서 History 표를 찾지 못했습니다.")

    merged = {str(rng) for rng in ws.merged_cells.ranges}
    rows: list[int] = []
    r = header + 1
    while f"C{r}:H{r}" in merged:
        rows.append(r)
        r += 1
    return header, rows


def _is_empty_row(ws, row: int) -> bool:
    return all(ws.cell(row=row, column=c).value in (None, "") for c in (DATE_COL, DESC_COL, VERSION_COL))


def _insert_history_row(ws, after: int) -> int:
    """after 바로 아래에 한 줄을 끼워 넣고 서식·병합·행 높이를 맞춘다."""
    new_row = after + 1
    below = [rng for rng in ws.merged_cells.ranges if rng.min_row >= new_row]
    shifted = [(rng.min_col, rng.min_row + 1, rng.max_col, rng.max_row + 1) for rng in below]
    for rng in list(below):
        ws.unmerge_cells(str(rng))

    heights = {r: ws.row_dimensions[r].height for r in range(new_row, ws.max_row + 1)}
    ws.insert_rows(new_row)
    for r, h in heights.items():
        ws.row_dimensions[r + 1].height = h

    for min_col, min_row, max_col, max_row in shifted:
        ws.merge_cells(start_row=min_row, start_column=min_col, end_row=max_row, end_column=max_col)

    ws.row_dimensions[new_row].height = ws.row_dimensions[after].height
    for col in range(1, ws.max_column + 1):
        src = ws.cell(row=after, column=col)
        dst = ws.cell(row=new_row, column=col)
        if src.has_style:
            dst.font, dst.border, dst.fill = copy(src.font), copy(src.border), copy(src.fill)
            dst.alignment, dst.number_format = copy(src.alignment), src.number_format
    ws.merge_cells(start_row=new_row, start_column=DESC_COL, end_row=new_row, end_column=DESC_END_COL)
    return new_row


def _to_date(value) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return datetime.strptime(value.strip()[:10], "%Y-%m-%d").date()
        except ValueError:
            return None
    return None
