---
name: testcase-writing-style
description: QA 테스트케이스(TC) 작성 시 엑셀 템플릿 양식과 어투를 규정하는 가이드. scripts/**/*.py 나 docs/testcases/** 아래 파일을 작성/수정하거나, TC의 Title/Step/Result/Pre_Condition을 새로 쓰거나 다듬어야 할 때 사용한다.
---

# TC 작성 스타일 가이드

TC는 `templates/testcase_form.xlsx` 양식에 맞춰 작성한다.

| 시트 | 열 (B열부터) |
|---|---|
| Web | No. / Priority / **Platform** / Title / 1~4 depth / Pre_Condition / Step / Result / Status / Comment / Issue Ticket |
| App | No. / Priority / Title / 1~4 depth / Pre_Condition / Step / Result / **And Status / iOS Status** / Comment / Issue Ticket |
| Cms | No. / Priority / Title / 1~4 depth / Pre_Condition / Step / Result / Status / Comment / Issue Ticket |

10행이 헤더, 11행부터 TC. Status 값은 Pass / Fail / Fixed / Won't fix / Blocked.

## 공통 원칙
- 모든 셀은 **문장이 아니라 명사형으로 끊는다.** "~한다", "~된다", "~합니다"로 끝내지 않는다.
- 한 셀에 항목이 **여러 줄이면 각 줄 앞에 `- ` 불릿**을 붙인다. 한 줄이면 불릿 없이 쓴다.
- Step은 불릿 대신 `1.` `2.` 번호를 붙인다.

## Title
- 한 TC는 한 가지 검증 의도만 가진다.
- 조건값은 Title에 길게 쓰지 않는다. 조건은 Pre_Condition에 작성한다.
- "~확인" 형태로 짧게 끝맺는다.

❌ BAD: "보유한 A 금액이 B 금액보다 클 때 A가 노출되는지 확인한다"
✅ GOOD: "[케이스①-a] 보유 A 노출 확인"

## Pre_Condition
- 검증에 필요한 구체적인 조건값(금액, 날짜, 상태)을 명시한다.
- 조건이 여러 개면 줄마다 `- ` 불릿을 붙인다.
- 기획서에 없는 조건을 추정해야 하면 `확인 필요`를 남긴다.

❌ BAD: "로그인한 상태이고 쿠폰을 보유하고 있다"
✅ GOOD:
"- 로그인O
- 다운로드 가능 쿠폰 보유
- 쿠폰 보유X"

## Step
- 사용자가 실제 수행하는 순서대로 `1.` `2.` 번호를 붙인다.
- 동작을 명사형으로 짧게 끊는다: `~진입`, `~클릭`, `~탭`, `~입력`, `~스크롤`, `~확인`

❌ BAD:
"1. 상세 화면에 진입한다.
2. 버튼을 클릭한다."

✅ GOOD:
"1. 상세 화면 진입
2. 버튼 클릭"

## Result
- 관찰 가능한 결과를 "~확인" 형태로 끝맺는다: `~노출 확인`, `~미노출 확인`, `~랜딩 확인`, `~활성 확인`, `~비활성 확인`, `~전환 확인`
- "정상 동작 확인"처럼 추상적인 결과는 쓰지 않는다.
- 결과가 여러 개면 줄마다 `- ` 불릿을 붙인다.

❌ BAD:
"배너가 노출된다.
버튼 클릭 시 상세 화면으로 이동한다."

✅ GOOD (여러 줄):
"- 배너 노출 확인
- 버튼 미노출 확인
- 상세 화면 랜딩 확인"

✅ GOOD (한 줄): "쿠폰 영역 노출 확인"

## Comment
- 기획서 근거가 부족한 기대 결과는 단정하지 않고 Comment에 `확인 필요`로 남긴다.
- Status(App은 And/iOS Status), Issue Ticket은 QA 수행 중 입력하므로 비워 둔다.

## 참고 자료 (Project_Info > Reference)
- TC 작성에 참고한 기획서 파일명, Notion·Asana·Figma URL, 사용한 MCP를 해당 시트 줄(Web 기획서 / App 기획서 / Cms 기획서)에 적는다.
- 여러 개면 줄마다 `- ` 불릿. 예: `- 기획서 파일: 쿠폰_기획서_v1.2.pdf\n- Figma MCP: https://www.figma.com/design/...`
- 직접 쓰지 않는다. `scripts/generate_*_tc_excel.py`의 `REFERENCES`에 적고 실행하면 자동으로 기록된다.

## 수정 이력 (Project_Info > History)
- TC 파일을 처음 만들면 `초안`, 이후 고칠 때마다 `1차 수정`, `2차 수정` … 순서로 History 표에 한 줄씩 남긴다.
- 날짜(B열) / Description(C~H열, 무엇을 바꿨는지 한 줄) / Version(I열, 초안·n차 수정)
- 직접 쓰지 않는다. `scripts/generate_*_tc_excel.py`의 `REVISION_NOTE`에 수정 내용을 적고 실행하면 자동으로 기록된다.
- 처음 작성한 날짜는 Creation date(C3)에도 들어간다.
