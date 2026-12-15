"""Numbers(.numbers) TC 양식 → Excel(.xlsx) 변환.

값, 수식(÷ → /, 0건일 때 #DIV/0! 대신 0%), 병합, 열너비/행높이, 글꼴, 배경, 정렬, 테두리, 퍼센트 서식,
Status 드롭다운(Pass / Fail / Fixed / Won't fix / Blocked)을 옮긴다.

  pip install numbers-parser
  python scripts/numbers_to_xlsx.py 양식.numbers templates/testcase_form.xlsx --sanitize

--sanitize: 공개 레포용. 작성자 이름, 이력 날짜, 예시 TC 행을 비우고 구조·수식·서식만 남긴다.
"""
import re
import sys

from numbers_parser import Document
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

STATUS = ["Pass", "Fail", "Fixed", "Won't fix", "Blocked"]


def hex_rgb(c):
    return f"{c.r:02X}{c.g:02X}{c.b:02X}" if c else None


def side(b):
    if b is None or not getattr(b, "width", 0):
        return Side()
    style = "medium" if b.width >= 2.5 else "thin"
    if str(b.style).endswith("dashes"):
        style = "dashed"
    elif str(b.style).endswith("dots"):
        style = "dotted"
    return Side(style=style, color=hex_rgb(b.color))


H = {"left": "left", "center": "center", "right": "right", "justify": "justify", "auto": None}
V = {"top": "top", "middle": "center", "bottom": "bottom"}


def convert_formula(f):
    f = f.replace("÷", "/").replace("×", "*").replace("−", "-")
    if "/" in f:  # TC가 0건일 때 #DIV/0! 대신 0%
        return f"=IFERROR({f},0)"
    return "=" + f


def main(src, dst, sanitize=False):
    doc = Document(src)
    wb = Workbook()
    wb.remove(wb.active)
    for sheet in doc.sheets:
        t = sheet.tables[0]
        ws = wb.create_sheet(sheet.name)
        ws.sheet_view.showGridLines = False
        for c in range(t.num_cols):
            ws.column_dimensions[get_column_letter(c + 1)].width = round(t.col_width(c) * 0.19, 1)
        last = 0
        for r in range(t.num_rows):
            for c in range(t.num_cols):
                cell = t.cell(r, c)
                if cell.value not in (None, "") or cell.formula:
                    last = max(last, r)
        max_row = max(last + 1, 12)
        for r in range(max_row):
            ws.row_dimensions[r + 1].height = round(t.row_height(r), 1)
            for c in range(t.num_cols):
                cell = t.cell(r, c)
                x = ws.cell(row=r + 1, column=c + 1)
                if cell.formula:
                    x.value = convert_formula(cell.formula)
                    if "%" in (cell.formatted_value or ""):
                        x.number_format = "0%"
                elif cell.value not in (None, ""):
                    v = cell.value
                    if isinstance(v, float) and v.is_integer():
                        v = int(v)
                    x.value = v
                    if hasattr(v, "year") and hasattr(v, "hour"):
                        x.number_format = "yyyy-mm-dd"
                    if "%" in str(cell.formatted_value or ""):
                        x.number_format = "0%"
                s = cell.style
                if s is not None:
                    x.font = Font(name=s.font_name, size=s.font_size, bold=s.bold, italic=s.italic,
                                  color=hex_rgb(s.font_color))
                    if s.bg_color:
                        x.fill = PatternFill("solid", fgColor=hex_rgb(s.bg_color))
                    h = H.get(str(s.alignment.horizontal).split(".")[-1].lower()) if s.alignment else None
                    v_ = V.get(str(s.alignment.vertical).split(".")[-1].lower(), "top") if s.alignment else "top"
                    x.alignment = Alignment(horizontal=h, vertical=v_, wrap_text=True)
                b = cell.border
                if b is not None:
                    x.border = Border(top=side(b.top), bottom=side(b.bottom), left=side(b.left), right=side(b.right))
        for rng in t.merge_ranges:
            ws.merge_cells(rng)
        # Status 드롭다운: 10행 헤더에서 "Status"가 들어간 열
        for c in range(1, t.num_cols + 1):
            head = ws.cell(row=10, column=c).value
            if isinstance(head, str) and head.endswith("Status"):
                dv = DataValidation(type="list", formula1='"' + ",".join(STATUS) + '"', allow_blank=True)
                ws.add_data_validation(dv)
                col = get_column_letter(c)
                dv.add(f"{col}11:{col}1000")
        if sanitize:
            sanitize_sheet(ws)
    wb.save(dst)


def sanitize_sheet(ws):
    """공개 레포용: 작성자 이름, 이력 날짜, 예시 TC 행을 비운다. 구조·수식·서식은 유지."""
    if ws.title == "Project_Info":
        for ref in ("C2", "B12", "C12", "I12"):
            ws[ref].value = None
    if ws.title in ("Web", "App", "Cms"):
        for row in ws.iter_rows(min_row=11, max_row=ws.max_row):
            for cell in row:
                if cell.data_type != "f" and not (isinstance(cell.value, str) and cell.value.startswith("=")):
                    cell.value = None


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sanitize="--sanitize" in sys.argv)
