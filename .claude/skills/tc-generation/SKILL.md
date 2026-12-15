---
name: tc-generation
description: 기획서(파일·Notion·Asana)와 Figma 화면을 읽고 회사 TC 양식 엑셀 초안을 만드는 전체 작업 순서. "TC 작성해줘", "테스트케이스 뽑아줘", "기획서 분석해줘" 같은 요청에 사용한다.
---

# TC 생성 워크플로

API형(`app/core/pipeline.py`)과 같은 단계를 대화형으로 진행한다. 단계마다 산출물을 사용자에게 보여주고 다음으로 넘어간다.

## 0. 입력 모으기
- 기획서: 첨부 파일, Notion 페이지(Notion MCP), Asana 태스크(Asana MCP, 댓글 포함)
- 화면: Figma frame 링크가 있으면 Figma MCP로 화면명·버튼명·문구를 읽는다
- **읽은 자료는 바로 목록으로 남긴다** (4단계 `REFERENCES`에 그대로 넣음)
  - 파일: `기획서 파일: <파일명>`
  - MCP로 읽은 것: `Notion MCP: <URL>`, `Asana MCP: <URL>`, `Figma MCP: <frame URL>`
  - 사용자가 붙여 넣은 텍스트: `기획서 텍스트 직접 입력 (<요약>)`
- 정책: `docs/policies/global/*` 전부 + `domain/`, `feature/` 중 첫 줄 `keywords:`가 기획서에 등장하는 문서

## 1. 요구사항 추출
기능 단위로 `feature_id / feature_name / business_rules / states / dependencies / open_questions / source_quote`를 정리한다.
원문 인용(`source_quote`)이 없는 요구사항은 만들지 않는다.

## 2. 3관점 분석 (서브에이전트)
`pm-analyst`, `dev-analyst`, `qa-analyst` 서브에이전트를 **병렬로** 호출하고 요구사항 목록과 정책 파일 경로를 넘긴다.
각자 자기 관점만 깊게 보고, 발견사항과 함께 질문 후보를 `spec-review` 스킬 형식으로 돌려준다.
합칠 때 요구사항별 핵심도(deep / smoke / omit)를 정한다.

## 2-1. QA 질문 리스트 → ✋ 사용자 확인 (작성 전 멈춤)
`spec-review` 스킬 기준으로 세 에이전트의 질문 후보를 합치고, 중복·기획서에 답이 있는 것은 뺀다.
- 블로커 → PM → 개발 순, `Q-001` 번호, 공유용 파일 `docs/testcases/<기능명>_qa_questions.md` 저장
- 사용자에게 질문 리스트를 보여주고 **TC 작성 전에 멈춰서** 묻는다:
  1. 답을 받아온다 → 받은 답을 알려주면 확정 내용은 `policy-update`로 `docs/policies/feature/`에 반영 후 진행
  2. 가정으로 진행한다 → 블로커는 "답 없을 때 가정"으로 쓰고 해당 TC Comment에 `확인 필요(Q-번호)`
- 블로커가 0건이면 질문 리스트만 보여주고 바로 다음 단계로 간다.

## 3. 테스트 설계 표
TC를 바로 쓰지 않는다. [references/test-design.md](references/test-design.md) 기준으로 표를 먼저 만든다.
- EP(동등분할), BV(경계값), ST(상태전이, 비허용 전이 포함), DT(결정테이블)
- 경계 포함 여부(이상/초과)가 기획서에 없으면 표에 `확인 필요`

## 4. TC 작성
- `testcase-writing-style` 스킬의 어투를 따른다
- 설계 표의 각 항목을 최소 1개 TC로 커버하고 Title 앞에 `[BV-001]`처럼 설계 ID를 붙인다
- 근거 없는 기대 결과는 단정하지 않고 Comment에 `확인 필요`
- 셀 안이 여러 줄이면 줄마다 `- ` 불릿, Step은 `1.` 번호. 모든 셀은 문장이 아니라 명사형
- 0단계에서 모은 참고 자료를 스크립트의 `REFERENCES`에 넣는다 → Project_Info > Reference의 `<시트> 기획서` 줄에 기록된다
- 작성 위치: `scripts/generate_tc_excel.py`를 `scripts/generate_<기능명>_tc_excel.py`로 복사해 `TCS`를 채운다
  (저장할 때 hook이 어투를 검사한다. 지적되면 바로 고친다)

## 5. 리뷰 (작성자와 분리)
`tc-reviewer` 서브에이전트에 요구사항·설계 표·TC 파일 경로를 넘긴다. 작성한 맥락을 모르는 상태에서 검토해야 효과가 있다.
돌아온 지적 중 근거가 분명한 것은 반영하고, 반영하지 않은 것은 이유를 남긴다.

## 5-1. ✋ QA 승인 (엑셀 저장 전 멈춤)
엑셀을 만들기 전에 아래를 짧게 보여주고 **승인을 받을 때까지 멈춘다.**
- TC 수 (시트별), 설계 항목 커버리지
- 리뷰 지적: 반영한 것 / 반영하지 않은 것과 이유
- 아직 `확인 필요`인 TC와 걸린 질문 번호
QA가 고칠 점을 말하면 반영하고 다시 보여준다. QA가 직접 바꾼 판단 중 다음에도 적용할 내용은 `policy-update`로 정책 문서에 남긴다.
승인을 받으면 6단계로 간다.

## 6. 엑셀 생성과 보고
```bash
python scripts/generate_<기능명>_tc_excel.py
python scripts/lint_tc_style.py docs/testcases/<기능명>_testcases.xlsx
```
- 처음 실행하면 Project_Info > History에 `초안`이 남는다.
- **TC를 고칠 때마다** 스크립트의 `REVISION_NOTE`에 무엇을 바꿨는지 한 줄 적고 다시 실행한다 → `1차 수정`, `2차 수정` … 이 오늘 날짜로 기록된다.
  기존 엑셀을 덮어쓰지 않고 이어서 쓰므로 다른 시트와 이력은 유지된다. 내용이 그대로면 이력은 추가되지 않는다.

사용자에게는 TC 수, 커버리지(설계 항목 중 TC가 있는 비율), PM 확인 질문, 리뷰 반영 내역, 이번 History 차수를 짧게 보고한다.
