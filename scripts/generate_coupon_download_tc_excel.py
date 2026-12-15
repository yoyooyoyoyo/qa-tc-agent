"""
[샘플] 상품 상세 쿠폰 다운로드 TC — tc-generation 스킬 흐름으로 작성한 결과 예시

- 기획서: samples/specs/coupon_download_spec.md (가상)
- 정책: docs/policies/feature/sample_coupon_policy.md (가상, keywords 자동 주입)
- 질문 리스트: samples/outputs/coupon_download_qa_questions.md (블로커 4건 '가정'으로 진행)
- 출력: samples/outputs/coupon_download_tc.xlsx

  python scripts/generate_coupon_download_tc_excel.py --preview   # 검토용 마크다운
  python scripts/generate_coupon_download_tc_excel.py             # 엑셀 (History·Reference 자동 기록)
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
OUTPUT_PATH = BASE_DIR / "samples" / "outputs" / "coupon_download_tc.xlsx"
SHEET = "Web"
PLATFORM = "Web"
REVISION_NOTE = "쿠폰 다운로드 TC 초안 작성 (블로커 4건 가정 진행)"
REFERENCES: list[str] = [
    "기획서 파일: samples/specs/coupon_download_spec.md",
    "정책: docs/policies/feature/sample_coupon_policy.md",
    "QA 질문 리스트: samples/outputs/coupon_download_qa_questions.md",
]

# ──────────────────────────────────────────────────────────────────────
# 테스트 설계 표 (TC Title 앞 [ID]로 연결)
# ──────────────────────────────────────────────────────────────────────
DESIGN = [
    ("EP-001", "동등분할", "로그인 상태", "로그인 / 비로그인"),
    ("BV-001", "경계값", "최소 주문금액 10,000원 이상", "9,999원 / 10,000원 / 10,001원 (정책: 이상은 경계 포함)"),
    ("BV-002", "경계값", "최대 할인 5,000원", "할인 계산값 4,999원 / 5,000원 / 5,001원"),
    ("BV-003", "경계값", "선착순 100명", "100번째 / 101번째"),
    ("BV-004", "경계값", "다운로드 기간", "종료일 당일 / 종료 다음날"),
    ("ST-001", "상태전이", "미사용 → 사용완료", "쿠폰 적용 결제 완료"),
    ("ST-002", "상태전이", "사용완료 → 사용취소", "주문 취소 완료"),
    ("ST-003", "상태전이", "사용취소 → 사용완료", "사용취소 쿠폰으로 재결제"),
    ("ST-004", "상태전이(비허용)", "사용완료 → 사용완료", "사용완료 쿠폰 재사용 시도 → 차단"),
    ("DT-001", "결정테이블", "쿠폰받기 버튼 상태",
     "로그인·기간 내·미보유·수량 있음 → 활성 / 보유 → 받기 완료 / 기간 종료 → 미노출 / 소진 → 소진"),
]

_rows: list[tuple] = []


def T(priority, title, d, pre, step, result, comment=""):
    d = list(d) + [""] * (4 - len(d))
    _rows.append((len(_rows) + 1, priority, title, *d[:4], pre, step, result, comment))


PDP = ("상품 상세", "쿠폰 영역")
PAY = ("결제", "쿠폰 선택")
ORD = ("주문내역", "주문 취소")
ADM = ("어드민", "쿠폰 설정")

# ── 쿠폰받기 버튼 노출 (2) ──
T("High", "[EP-001][DT-001] 로그인 회원 쿠폰받기 버튼 노출 확인", PDP,
  "- 로그인O\n- 다운로드 기간 내 쿠폰\n- 쿠폰 미보유",
  "1. 상품 상세 진입\n2. 쿠폰 영역 확인",
  "쿠폰받기 버튼 활성 확인")
T("High", "[EP-001] 비로그인 쿠폰받기 버튼 노출 확인", PDP,
  "- 비로그인\n- 다운로드 기간 내 쿠폰",
  "1. 상품 상세 진입\n2. 쿠폰 영역 확인",
  "쿠폰받기 버튼 노출 확인",
  "확인 필요(Q-001): 기획서 '로그인 사용자에게만 노출'과 '비로그인 클릭 시 로그인 이동'이 충돌, 비로그인 노출로 가정")
T("High", "[EP-001] 비로그인 쿠폰받기 클릭 시 로그인 이동 확인", PDP,
  "비로그인",
  "1. 상품 상세 진입\n2. 쿠폰받기 클릭\n3. 로그인",
  "- 로그인 화면 이동 확인\n- 로그인 후 상품 상세 복귀 확인",
  "확인 필요(Q-001, Q-006): 받기 자동 실행 여부 미정")
T("High", "쿠폰 다운로드 성공 확인", PDP,
  "- 로그인O\n- 다운로드 기간 내 쿠폰\n- 쿠폰 미보유",
  "1. 상품 상세 진입\n2. 쿠폰받기 클릭",
  "- 쿠폰 다운로드 완료 확인\n- 버튼 '받기 완료' 비활성 전환 확인")
T("High", "[DT-001] 이미 받은 쿠폰 받기 완료 비활성 확인", PDP,
  "- 로그인O\n- 쿠폰 다운로드 완료",
  "1. 상품 상세 진입\n2. 쿠폰 영역 확인",
  "'받기 완료' 비활성 버튼 노출 확인")
T("High", "[BV-004][DT-001] 다운로드 기간 종료 쿠폰 버튼 미노출 확인", PDP,
  "- 로그인O\n- 다운로드 기간 종료 다음날",
  "1. 상품 상세 진입\n2. 쿠폰 영역 확인",
  "쿠폰받기 버튼 미노출 확인")
T("High", "[BV-004] 다운로드 기간 종료일 당일 버튼 노출 확인", PDP,
  "- 로그인O\n- 다운로드 기간 종료일 23:59",
  "1. 상품 상세 진입\n2. 쿠폰 영역 확인",
  "쿠폰받기 버튼 노출 확인",
  "확인 필요: 기간 종료 시각 기준 미정, 종료일 당일 포함으로 가정")

# ── 다운로드 제한 (3) ──
T("High", "1인 1회 중복 다운로드 불가 확인", PDP,
  "- 로그인O\n- 쿠폰 다운로드 완료",
  "1. 상품 상세 재진입\n2. 받기 완료 버튼 클릭",
  "- 추가 다운로드 미발생 확인\n- 보유 쿠폰 1장 유지 확인",
  "확인 필요(Q-004): 다운로드 1회 기준으로 가정")
T("High", "[BV-003] 선착순 100번째 다운로드 확인", PDP,
  "- 로그인O\n- 99명 다운로드 완료",
  "1. 상품 상세 진입\n2. 쿠폰받기 클릭",
  "쿠폰 다운로드 완료 확인")
T("High", "[BV-003][DT-001] 선착순 101번째 다운로드 불가 확인", PDP,
  "- 로그인O\n- 100명 다운로드 완료",
  "1. 상품 상세 진입\n2. 쿠폰 영역 확인",
  "- 버튼 '소진' 비활성 노출 확인\n- 수량 소진 안내 문구 노출 확인",
  "정책: 소진 쿠폰은 숨기지 않고 '소진' 노출\n확인 필요(Q-005): 안내 문구 미정")
T("High", "[BV-003] 마지막 1장 동시 다운로드 시 초과 발급 방지 확인", PDP,
  "- 99명 다운로드 완료\n- 로그인 계정 2개",
  "1. 두 계정 상품 상세 진입\n2. 두 계정 동시 쿠폰받기 클릭",
  "- 1개 계정만 다운로드 완료 확인\n- 다른 계정 '소진' 노출 확인",
  "확인 필요(Q-008): 서버 차단 가정, 개발 협조 필요")
T("Medium", "쿠폰받기 연타 시 중복 발급 방지 확인", PDP,
  "- 로그인O\n- 쿠폰 미보유",
  "1. 상품 상세 진입\n2. 쿠폰받기 연속 클릭",
  "보유 쿠폰 1장만 발급 확인",
  "확인 필요(Q-008)")
T("High", "다운로드 API 실패 토스트 확인", PDP,
  "- 로그인O\n- 다운로드 API 실패 응답 (테스트 환경)",
  "1. 상품 상세 진입\n2. 쿠폰받기 클릭",
  "- '잠시 후 다시 시도해주세요' 토스트 노출 확인\n- 보유 쿠폰 미증가 확인\n- 쿠폰받기 버튼 유지 확인",
  "정책: 다운로드 실패 시 보유 수량 변동 없음")
T("Medium", "다운로드 API timeout 처리 확인", PDP,
  "- 로그인O\n- 다운로드 API 응답 지연 (테스트 환경)",
  "1. 상품 상세 진입\n2. 쿠폰받기 클릭",
  "- '잠시 후 다시 시도해주세요' 토스트 노출 확인\n- 보유 쿠폰 미증가 확인",
  "확인 필요(Q-009): timeout도 같은 토스트로 가정")

# ── 어드민 설정 반영 (5) ──
T("Medium", "어드민 발급 수량 증가 반영 확인", (*ADM, "발급 수량"),
  "- 발급 수량 100장 전부 소진\n- 어드민 로그인O",
  "1. 어드민 발급 수량 150장 변경\n2. 상품 상세 새로고침",
  "쿠폰받기 버튼 활성 확인",
  "확인 필요(Q-010): 즉시 반영으로 가정")
T("Medium", "어드민 다운로드 기간 연장 반영 확인", (*ADM, "다운로드 기간"),
  "- 다운로드 기간 종료 쿠폰\n- 어드민 로그인O",
  "1. 어드민 다운로드 기간 연장\n2. 상품 상세 새로고침",
  "쿠폰받기 버튼 노출 확인",
  "확인 필요(Q-010)")

# ── 쿠폰 사용 조건 (4) ──
T("High", "[BV-001] 주문금액 9,999원 쿠폰 사용 불가 확인", PAY,
  "- 로그인O\n- 쿠폰 보유\n- 주문금액 9,999원",
  "1. 결제 화면 진입\n2. 쿠폰 목록 확인",
  "쿠폰 선택 불가 확인",
  "확인 필요: 사용 불가 쿠폰 표시 방식(비활성·미노출) 미정")
T("High", "[BV-001] 주문금액 10,000원 쿠폰 사용 가능 확인", PAY,
  "- 로그인O\n- 쿠폰 보유\n- 주문금액 10,000원",
  "1. 결제 화면 진입\n2. 쿠폰 선택",
  "쿠폰 할인 적용 확인",
  "정책: '이상'은 경계 포함")
T("Medium", "[BV-001] 주문금액 10,001원 쿠폰 사용 가능 확인", PAY,
  "- 로그인O\n- 쿠폰 보유\n- 주문금액 10,001원",
  "1. 결제 화면 진입\n2. 쿠폰 선택",
  "쿠폰 할인 적용 확인")
T("High", "[BV-002] 할인 계산값 4,999원 적용 확인", PAY,
  "- 로그인O\n- 정률 쿠폰 보유\n- 할인 계산값 4,999원 주문",
  "1. 결제 화면 진입\n2. 쿠폰 선택",
  "4,999원 할인 적용 확인",
  "확인 필요(Q-003): 정률 쿠폰으로 가정")
T("High", "[BV-002] 할인 계산값 5,000원 적용 확인", PAY,
  "- 로그인O\n- 정률 쿠폰 보유\n- 할인 계산값 5,000원 주문",
  "1. 결제 화면 진입\n2. 쿠폰 선택",
  "5,000원 할인 적용 확인",
  "확인 필요(Q-003)")
T("High", "[BV-002] 할인 계산값 5,001원 최대 5,000원 제한 확인", PAY,
  "- 로그인O\n- 정률 쿠폰 보유\n- 할인 계산값 5,001원 주문",
  "1. 결제 화면 진입\n2. 쿠폰 선택",
  "5,000원 할인 적용 확인",
  "확인 필요(Q-003): 초과 시 5,000원까지 할인으로 가정")

# ── 쿠폰 상태 전이 (4) ──
T("High", "[ST-001] 쿠폰 결제 시 사용완료 전환 확인", PAY,
  "- 로그인O\n- 미사용 쿠폰 보유\n- 주문금액 10,000원 이상",
  "1. 결제 화면 진입\n2. 쿠폰 적용\n3. 결제 완료\n4. 쿠폰 목록 확인",
  "쿠폰 상태 '사용완료' 확인")
T("High", "[ST-004] 사용완료 쿠폰 재사용 차단 확인", PAY,
  "- 로그인O\n- 사용완료 쿠폰 보유\n- 신규 주문",
  "1. 결제 화면 진입\n2. 쿠폰 목록 확인",
  "사용완료 쿠폰 선택 차단 확인")
T("High", "[ST-002] 주문 취소 시 쿠폰 사용취소 전환 확인", ORD,
  "- 로그인O\n- 쿠폰 적용 주문 1건",
  "1. 주문내역 진입\n2. 주문 취소\n3. 취소 완료 확인\n4. 쿠폰 목록 확인",
  "쿠폰 상태 '사용취소' 확인",
  "확인 필요(Q-011): 취소 완료 시점 전환으로 가정")
T("High", "[ST-003] 사용취소 쿠폰 재사용 확인", PAY,
  "- 로그인O\n- 사용취소 쿠폰 보유\n- 주문금액 10,000원 이상",
  "1. 결제 화면 진입\n2. 사용취소 쿠폰 적용\n3. 결제 완료",
  "- 쿠폰 할인 적용 확인\n- 쿠폰 상태 '사용완료' 전환 확인")
T("High", "[ST-003] 사용취소 쿠폰 유효기간 만료 후 사용 불가 확인", PAY,
  "- 로그인O\n- 사용취소 쿠폰 보유\n- 원래 유효기간 종료 다음날",
  "1. 결제 화면 진입\n2. 쿠폰 목록 확인",
  "사용취소 쿠폰 선택 불가 확인",
  "확인 필요(Q-002): 기획서 미정, 원래 유효기간 유지로 가정")
T("Medium", "사용취소 쿠폰 목록 노출 확인", PAY,
  "- 로그인O\n- 사용취소 쿠폰 보유",
  "1. 결제 화면 진입\n2. 쿠폰 목록 확인",
  "사용취소 쿠폰 사용 가능 상태 노출 확인",
  "확인 필요(Q-007): 미사용과 동일 노출로 가정")
T("Medium", "사용취소 쿠폰 재다운로드 불가 확인", PDP,
  "- 로그인O\n- 사용취소 쿠폰 보유",
  "1. 상품 상세 진입\n2. 쿠폰 영역 확인",
  "'받기 완료' 비활성 버튼 유지 확인",
  "확인 필요(Q-004)")

TCS = _rows


def preview_markdown() -> str:
    lines = ["# [샘플] 상품 상세 쿠폰 다운로드 — TC 초안 (검토용)", "", "## 테스트 설계 표", "",
             "| ID | 기법 | 대상 | 값 / 조건 |", "|---|---|---|---|"]
    lines += [f"| {i} | {k} | {t} | {v} |" for i, k, t, v in DESIGN]
    lines += ["", f"## TC ({len(TCS)}건, Web 시트)", "",
              "| No | Priority | Title | 화면 | Pre_Condition | Step | Result | Comment |",
              "|---|---|---|---|---|---|---|---|"]
    br = lambda s: (s or "").replace("|", "/").replace("\n", "<br>")
    for no, pr, title, d1, d2, d3, d4, pre, step, result, comment in TCS:
        screen = " > ".join(x for x in (d1, d2, d3, d4) if x)
        lines.append(f"| {no} | {pr} | {br(title)} | {screen} | {br(pre)} | {br(step)} | {br(result)} | {br(comment)} |")
    return "\n".join(lines) + "\n"


def to_rows(tc_list):
    return [
        {"no": no, "priority": pr, "platform": PLATFORM, "title": title, "depth": [d1, d2, d3, d4],
         "pre_condition": pre, "step": step, "result": result, "comment": comment}
        for no, pr, title, d1, d2, d3, d4, pre, step, result, comment in tc_list
    ]


def main():
    if "--preview" in sys.argv:
        out = OUTPUT_PATH.with_name("coupon_download_tc_preview.md")
        out.write_text(preview_markdown(), encoding="utf-8")
        print(f"검토용 저장: {out.relative_to(BASE_DIR)} ({len(TCS)}건)")
        return

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not OUTPUT_PATH.exists():
        shutil.copy(TEMPLATE_PATH, OUTPUT_PATH)
    wb = openpyxl.load_workbook(OUTPUT_PATH)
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
    print(f"저장 완료: {OUTPUT_PATH.relative_to(BASE_DIR)} ({SHEET} {len(TCS)}건, History: {history})")


if __name__ == "__main__":
    main()
