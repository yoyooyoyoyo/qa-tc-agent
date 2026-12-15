"""
기능별 TC 엑셀 생성 스크립트 (구조 예시)
- 템플릿: templates/testcase_form.xlsx
- 출력: docs/testcases/<기능명>_testcases.xlsx

[작업 흐름]
1. AI(Claude Code)가 기획서 + docs/policies + .claude/skills를 읽고 아래 TCS 데이터를 작성
2. QA가 검토·보완 (누락 분기 추가, 우선순위 조정, 확인 필요 정리)
3. 이 스크립트로 회사 양식 엑셀에 기록

[작성 규칙]  → .claude/skills/testcase-writing-style/SKILL.md
- 공통    : 문장이 아니라 명사형으로 끊기 ('~한다/~된다' 금지)
- Title   : '~확인' 형태로 짧게. 조건값은 Pre_Condition에 작성
- Step    : '1.' '2.' 번호 + 명사형 (~진입 / ~클릭 / ~탭 / ~입력)
- Result  : '~확인' 종결 (~노출 확인 / ~미노출 확인 / ~랜딩 확인 / ~활성 확인)
- 셀 구분  : 여러 줄이면 줄마다 '- ' 불릿, 한 줄이면 불릿 없이

[참고 자료]
- REFERENCES에 참고한 기획서 파일명, Notion/Asana/Figma URL, 사용한 MCP를 적으면
  Project_Info > Reference의 해당 시트 줄(Web 기획서 / App 기획서 / Cms 기획서)에 기록된다.

[수정 이력]
- 처음 실행하면 Project_Info > History에 '초안', 이후 다시 실행할 때마다 '1차 수정', '2차 수정' … 이 오늘 날짜로 남는다.
- 고칠 때는 REVISION_NOTE에 무엇을 바꿨는지 한 줄 적고 실행한다. (같은 날 같은 내용이면 중복 기록 안 함)
"""

import shutil
import sys
from pathlib import Path

import openpyxl

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app.core.exporter import (  # noqa: E402
    clear_template_rows,
    default_revision_note,
    sheet_snapshot,
    write_template_rows,
)
from app.core.history import append_history, read_history  # noqa: E402
from app.core.references import add_references  # noqa: E402

TEMPLATE_PATH = BASE_DIR / "templates" / "testcase_form.xlsx"
OUTPUT_PATH = BASE_DIR / "docs" / "testcases" / "example_testcases.xlsx"
SHEET = "Web"  # Web(Platform 열 있음) / App(And·iOS Status 2열) / Cms
PLATFORM = "Web"  # Web 시트 Platform 열 값
REVISION_NOTE = ""  # 수정 내용 한 줄 (비우면 자동: "Web 시트 TC n건 초안 작성" / "...으로 수정")

# TC 작성에 참고한 자료 → Project_Info > Reference의 "<SHEET> 기획서" 줄에 누적 기록
# 예) "기획서 파일: 쿠폰_다운로드_기획서_v1.2.pdf"
#     "Notion MCP: https://www.notion.so/..."
#     "Figma MCP: https://www.figma.com/design/...?node-id=1-2"
#     "Asana MCP: https://app.asana.com/0/.../..." (댓글 포함)
REFERENCES: list[str] = []

D1 = "기능명"

# ──────────────────────────────────────────────────────────────────────
# TC 데이터
# (no, priority, title, 1depth, 2depth, 3depth, 4depth, pre, step, result, comment)
# ──────────────────────────────────────────────────────────────────────
TCS = [
    (1, "High",
     "[케이스①] 대상 영역 노출 확인",
     D1, "화면명", "영역명", "",
     "- 로그인O\n- 조건값 (금액/날짜/상태)",
     "1. 화면 진입\n2. 대상 영역 확인",
     "- 대상 영역 노출 확인\n- 버튼 활성 확인",
     ""),

    (2, "High",
     "[케이스②] 조건 미충족 시 미노출 확인",
     D1, "화면명", "영역명", "",
     "- 로그인O\n- 조건 미충족 데이터",
     "1. 화면 진입\n2. 대상 영역 확인",
     "대상 영역 미노출 확인",
     "기획서 미정 시 확인 필요로 기재"),

    (3, "Medium",
     "버튼 클릭 시 상세 랜딩 확인",
     D1, "화면명", "버튼", "",
     "로그인O",
     "1. 화면 진입\n2. 버튼 클릭",
     "상세 화면 랜딩 확인",
     ""),
]


def to_rows(tc_list):
    """튜플 → 템플릿 행. 열 위치는 템플릿 10행 헤더 이름으로 찾는다 (app/core/exporter.py)."""
    rows = []
    for no, priority, title, d1, d2, d3, d4, pre, step, result, comment in tc_list:
        rows.append(
            {
                "no": no,
                "priority": priority,
                "platform": PLATFORM if SHEET == "Web" else "",
                "title": title,
                "depth": [d for d in (d1, d2, d3, d4)],
                "pre_condition": pre,
                "step": step,
                "result": result,
                "comment": comment,
            }
        )
    return rows


def main():
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not OUTPUT_PATH.exists():
        shutil.copy(TEMPLATE_PATH, OUTPUT_PATH)  # 처음: 템플릿에서 시작 → 초안
    wb = openpyxl.load_workbook(OUTPUT_PATH)     # 이후: 기존 파일의 다른 시트·이력 유지 → n차 수정
    before = sheet_snapshot(wb[SHEET], SHEET)
    clear_template_rows(wb[SHEET], SHEET)
    write_template_rows(wb[SHEET], to_rows(TCS), SHEET)

    if sheet_snapshot(wb[SHEET], SHEET) == before and read_history(wb):
        history = "변경 없음 (이력 추가 안 함)"
    else:
        entry = append_history(wb, REVISION_NOTE or default_revision_note(wb, SHEET, len(TCS)))
        history = f"{entry.version} {entry.date}"
    add_references(wb, SHEET, REFERENCES)
    wb.active = wb.sheetnames.index(SHEET)
    wb.save(OUTPUT_PATH)
    print(f"저장 완료: {OUTPUT_PATH.relative_to(BASE_DIR)} ({SHEET} 탭 {len(TCS)}개 TC, History: {history})")


if __name__ == "__main__":
    main()
