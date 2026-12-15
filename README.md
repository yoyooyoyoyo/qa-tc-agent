# qa-tc-agent

기획서를 기획자 / 개발자 / QA 관점으로 나눠 분석하고, 테스트 설계 표를 만든 뒤 회사 TC 엑셀 양식에 맞춰 테스트케이스 초안을 작성하는 QA 도구입니다.

> 실무 프로젝트에서 회사 기획서, 실제 TC, 도메인 정책 내용을 제거하고 **구조만** 남긴 공개용 버전입니다.
> `samples/`와 `docs/policies/feature/sample_coupon_policy.md`는 이 레포용으로 새로 만든 가상 데이터입니다.

> **© 2026 CHOI. All rights reserved.**
> 이 저장소의 코드·문서·설계(워크플로, 프롬프트, 스킬, 정책 구조 포함)는 채용 과정의 검토 목적으로만 열람할 수 있습니다.
> 작성자의 서면 동의 없이 전부 또는 일부를 복제·수정·배포하거나 업무·서비스에 사용하는 것을 금합니다. 자세한 내용은 [저작권](#저작권) 절을 참고하세요.

## 한눈에 보기

```mermaid
flowchart LR
    subgraph IN[입력]
      D[기획서<br/>PDF·Word·Excel·MD]
      N[Notion 페이지]
      AS[Asana 태스크<br/>+ 댓글]
      F[Figma 화면]
    end
    IN --> B[1. 요구사항 추출]
    B --> P1[PM 분석]
    B --> P2[DEV 분석]
    B --> P3[QA 분석]
    P1 & P2 & P3 --> M[2. 분석 병합<br/>핵심도·누락/모호점]
    M --> QQ[QA 질문 리스트<br/>PM · 개발 / 블로커]
    QQ --> H1{{✋ 답변 확인}}
    H1 --> DS[3. 테스트 설계<br/>EP·BV·ST·DT]
    DS --> G[4. TC 생성<br/>설계 ID 추적]
    G --> RV[5. 커버리지 + 리뷰 에이전트]
    RV --> H2{{✋ QA 승인}}
    POL[docs/policies<br/>global · domain · feature] -.주입·캐싱.-> P1 & P2 & P3 & DS & G & RV
    H2 --> X[엑셀 · 질문 리스트 · 리뷰 리포트]
    X --> Q[QA 검토 · 보완]
```

| 단계 | 하는 일 | 위치 |
|---|---|---|
| 0. 입력 | 파일 업로드, 텍스트, Notion 페이지, Asana 태스크(댓글 포함), Figma 화면 정보를 하나의 기획서 텍스트로 합침 | `app/core/parser.py`, `app/core/sources/`, `figma_*.py` |
| 1. 요구사항 추출 | 기능 단위 요구사항 JSON (원문 인용 `source_quote` 포함) | `extractor.py` |
| 2. 3관점 분석 | **PM → DEV → QA 관점으로 따로 분석**한 뒤 병합. 요구사항별 핵심도(deep/smoke/omit), 기획 누락 | `requirement_analyzer.py` |
| 2-1. QA 질문 리스트 | QA가 기획서를 보다 이상한 곳(UX·기능·정책·연동)을 추려 **PM 질문 / 개발 질문**으로 나눔. 블로커(답 없으면 TC 못 씀)는 먼저, 답 없을 때 가정까지 | `question_reporter.py`, `docs/policies/global/qa_question_checklist.md` |
| 3. 테스트 설계 | TC 전에 **동등분할(EP) / 경계값(BV) / 상태전이(ST, 비허용 전이 포함) / 결정테이블(DT)** 표를 먼저 만듦 | `test_designer.py` |
| 4. TC 생성 | 설계 표 각 항목을 TC로 커버하고 설계 ID를 traceability에 남김. 근거 없는 기대결과는 "확인 필요" | `testcase_generator.py` |
| 5. 커버리지·리뷰 | 비즈니스 규칙·설계 항목별 커버리지 매트릭스 + 작성과 분리된 리뷰 에이전트 + 어투 린트 | `coverage.py`, `reviewer.py`, `style_lint.py` |
| 6. 내보내기 | 회사 TC 양식 Web/App/Cms 시트, Gap 리포트, 리뷰 리포트 | `exporter.py`, `*_reporter.py` |

전체 흐름은 `app/core/pipeline.py` 한 파일에서 볼 수 있습니다.

## 결과 예시

가상 기획서 `samples/specs/coupon_download_spec.md`로 대화형 흐름을 끝까지 실행한 결과입니다 → [`samples/outputs/`](samples/outputs/)

**1) TC 작성 전 QA 질문 리스트** (11건 중 일부)

| ID | 대상 | 질문 |
|---|---|---|
| Q-001 | PM · 블로커 | "로그인 사용자에게만 쿠폰받기 버튼 노출"과 "비로그인 사용자가 쿠폰받기 클릭 시 로그인 화면으로 이동"이 서로 맞지 않아요. 비로그인에게도 버튼이 보이나요? |
| Q-003 | PM · 블로커 | "최대 5,000원 제한"이면 정률 쿠폰인가요? 할인 계산값이 5,000원을 넘으면 5,000원까지만 할인하나요? |
| Q-008 | 개발 | 100번째 자리를 두고 동시에 다운로드하면 초과 발급을 서버에서 막나요? |

**2) 설계 표 → TC** (29건 중 일부, 회사 양식 엑셀로 출력)

| No | Title | Pre_Condition | Step | Result | Comment |
|---|---|---|---|---|---|
| 10 | [BV-003][DT-001] 선착순 101번째 다운로드 불가 확인 | - 로그인O<br>- 100명 다운로드 완료 | 1. 상품 상세 진입<br>2. 쿠폰 영역 확인 | - 버튼 '소진' 비활성 노출 확인<br>- 수량 소진 안내 문구 노출 확인 | 정책: 소진 쿠폰은 숨기지 않고 '소진' 노출<br>확인 필요(Q-005) |
| 22 | [BV-002] 할인 계산값 5,001원 최대 5,000원 제한 확인 | - 정률 쿠폰 보유<br>- 할인 계산값 5,001원 주문 | 1. 결제 화면 진입<br>2. 쿠폰 선택 | 5,000원 할인 적용 확인 | 확인 필요(Q-003) |

**3) 골든셋 비교**: mock 49건 → 필수 포인트 10/11, Claude 흐름 29건 → 11/11

## 설계에서 신경 쓴 점

| 고민 | 선택 |
|---|---|
| 한 번에 "TC 써줘" 하면 떠오르는 케이스만 나오고 경계값·비허용 전이가 빠짐 | **설계 표를 먼저** 만들고 TC가 표의 각 ID를 커버하게 함 → 빠진 항목을 기계적으로 셀 수 있음 |
| 한 프롬프트에 모든 관점을 넣으면 QA 관점에 쏠림 | PM / DEV / QA를 **각각 따로 호출**하고 병합 |
| 기획서가 모호하면 리뷰를 아무리 해도 "확인 필요" TC만 늘어남 | TC 전에 **PM·개발 질문 리스트**를 먼저 뽑고, 블로커는 답을 받거나 가정을 명시한 뒤 작성 |
| AI가 끝까지 혼자 판단하면 현업 맥락이 빠짐 | **사람 확인 지점 2곳**: 작성 전 질문 답변, 엑셀 저장 전 QA 승인. QA가 바꾼 판단은 정책 문서로 쌓여 다음 TC에 반영 |
| 생성한 모델이 스스로 검토하면 관대해짐 | **리뷰는 별도 프롬프트**(대화형은 별도 서브에이전트), TC를 고치지 않고 지적만 |
| 어투 규칙을 문서로만 두면 가끔 어김 | 같은 규칙을 **정규식 린트**로도 검사. API 결과엔 경고로, Claude Code에선 저장 직후 hook으로 |
| 정책이 바뀔 때마다 프롬프트 수정 | 정책은 **문서(`docs/policies`)로 관리**, `keywords:` 매칭으로 필요한 것만 주입 |
| 같은 정책을 단계마다 반복 전송 | 정책을 프롬프트 맨 앞 블록에 두고 Claude **prompt caching** 적용 |
| 프롬프트를 바꿨을 때 좋아졌는지 감으로 판단 | **골든셋 평가**(`scripts/eval_golden.py`)로 필수 검증 포인트 recall 비교 |

## 두 가지 사용 방식

### 1) 대화형 — Claude Code

레포를 열고 "이 기획서로 TC 작성해줘"라고 하면 `CLAUDE.md` → `tc-generation` 스킬 순서로 진행합니다.

```text
.claude/
  skills/
    tc-generation/            # 입력 수집 → 3관점 분석 → 질문 확인 ✋ → 설계 표 → TC → 리뷰 → QA 승인 ✋ → 엑셀
      references/test-design.md
    spec-review/              # 기획서를 QA 관점으로 검토해 PM·개발 질문 리스트 작성
    policy-update/            # 기획서에서 확정 정책만 docs/policies에 누적
    testcase-writing-style/   # TC 양식·어투 규칙
  agents/
    pm-analyst.md  dev-analyst.md  qa-analyst.md   # 병렬로 도는 관점별 분석 서브에이전트
    tc-reviewer.md                                  # 작성과 분리된 리뷰 서브에이전트
  settings.json               # PostToolUse hook: TC 파일 저장 시 어투 린트
.mcp.json                     # Figma, Notion MCP
```

**MCP 연결** (처음 한 번)

```bash
# Figma, Notion은 .mcp.json에 등록돼 있음 → Claude Code에서 /mcp 로 인증
# Asana는 MCP 앱(Client ID/Secret) 등록 후 추가
claude mcp add --transport http --client-id <ASANA_CLIENT_ID> --client-secret --callback-port 8080 asana https://mcp.asana.com/v2/mcp
```

**어투 hook**: Claude가 TC 데이터 스크립트(`scripts/generate_*_tc_excel.py`)를 저장하면 `scripts/lint_tc_style.py --hook`이 돌고, 위반이 있으면 Claude에게 바로 돌려줘서 고치게 합니다.

### 2) API형 — FastAPI / Swagger

AI 도구가 없는 팀원도 Swagger에서 기획서를 올리고 엑셀을 내려받을 수 있습니다.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # LLM_PROVIDER, API 키 설정

uvicorn app.main:app --reload        # http://127.0.0.1:8000/docs
```

| LLM_PROVIDER | 설명 |
|---|---|
| `mock` (기본) | API 키 없이 규칙 기반으로 동작. 구조 확인·테스트용 |
| `anthropic` | Claude. tool use로 JSON 스키마를 강제하고, 정책 블록은 prompt caching (`ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`) |
| `openai` | OpenAI Responses API json_schema strict 모드 (`OPENAI_API_KEY`, `OPENAI_MODEL`) |

입력 소스 토큰 (API형, 선택): `FIGMA_ACCESS_TOKEN`, `NOTION_TOKEN`(읽을 페이지에 integration 연결 필요), `ASANA_ACCESS_TOKEN`(PAT).
토큰은 `.env`로만 관리하고 커밋하지 않습니다.

## 바로 돌려보기 (API 키 불필요)

```bash
pytest -q                                  # 49개 테스트, mock 모드
python scripts/eval_golden.py              # 샘플 기획서 골든셋 평가
```

```text
provider=mock  TC=49  coverage=97%
golden recall = 10/11 (91%)
 ✓ G07 최소 주문금액 미만 9,999원 사용 불가  TC-019
 ✗ G03 이미 받은 쿠폰 받기 완료 비활성
 ...
```

Swagger에서는 `POST /export-testcases-from-document-xlsx`에 `samples/specs/coupon_download_spec.md`를 올리면 템플릿 양식 엑셀이 내려옵니다.

## 폴더 구조

```text
CLAUDE.md                     # Claude Code 진입점
.claude/ .mcp.json            # 스킬·서브에이전트·hook·MCP (위 참고)
.cursor/rules/                # 어투 규칙 (Cursor용)
app/
  main.py                     # FastAPI 엔드포인트
  core/
    pipeline.py               # 전체 흐름
    sources/                  # Notion, Asana 입력
    llm_client.py             # mock / anthropic / openai
    llm_schemas.py            # 단계별 출력 JSON 스키마
    mock_rules.py             # mock 모드 규칙
    requirement_analyzer.py   # 3관점 분석
    test_designer.py          # 테스트 설계 표
    testcase_generator.py quality.py style_lint.py
    coverage.py reviewer.py review_reporter.py gap_reporter.py question_reporter.py
    exporter.py history.py references.py
  prompts/                    # 단계별 프롬프트 (common.py: 정책 블록·캐싱 규칙)
  schemas/                    # Pydantic 모델
docs/policies/                # global / domain / feature 정책 (keywords: 매칭 주입)
samples/                      # 가상 기획서, Figma context 예시, 골든셋, 결과 예시(outputs/)
scripts/
  generate_tc_excel.py        # 대화형에서 TC 데이터 → 템플릿 엑셀
  lint_tc_style.py            # 어투 린트 (CLI / hook)
  eval_golden.py              # 골든셋 평가
  numbers_to_xlsx.py          # Numbers TC 양식 → 엑셀 템플릿 변환
templates/testcase_form.xlsx  # TC 양식 (Project_Info / Screen / Web / App / Cms)
tests/
```

## TC 어투 규칙

| 항목 | 규칙 | 예시 |
|---|---|---|
| Title | "~확인"으로 짧게, 조건값은 Pre_Condition으로 | `[BV-003] 10,000원 경계 9,999원 확인` |
| Step | "~한다" 없이 명사형 | `1. 상세 화면 진입` `2. 쿠폰받기 클릭` |
| Result | "~된다" 없이 "~확인" | `- 배너 노출 확인\n- 버튼 미노출 확인` |
| 셀 구분 | 여러 줄이면 줄마다 `- ` 불릿, 문장 대신 명사형 | `- 로그인O\n- 쿠폰 보유X` |
| 수정 이력 | 저장할 때마다 Project_Info History에 날짜와 초안 / n차 수정 기록 | `2026-12-15 · Web TC 수정 · 1차 수정` |

전체 규칙: [`.claude/skills/testcase-writing-style/SKILL.md`](.claude/skills/testcase-writing-style/SKILL.md)

## 운영 원칙

- 정책은 모델이나 프롬프트가 아니라 **문서로 관리**한다. 정책이 바뀌면 `docs/policies`만 고친다.
- 기획서에 근거가 없는 기대 결과는 단정하지 않고 **"확인 필요"** 로 남긴다.
- AI 결과는 초안이다. 리뷰 리포트의 지적사항과 커버리지 공백을 QA가 확인한 뒤 사용한다.

---

# API 상세

## 입력 (모든 기획서 기반 API 공통 form 필드)

| 필드 | 설명 |
|---|---|
| `file` | txt, md, pdf, docx, xlsx, xls 기획서 |
| `text` | 파일 대신 바로 분석할 텍스트 |
| `notion_page_url` | Notion 기획서 페이지 (`NOTION_TOKEN`) |
| `asana_task_url` | Asana 태스크. 설명·커스텀 필드·하위 태스크·댓글을 읽음 (`ASANA_ACCESS_TOKEN`) |
| `figma_url` | Figma file/frame URL (`FIGMA_ACCESS_TOKEN`) |
| `figma_context` | Figma MCP 등으로 뽑은 화면/문구 텍스트 (예: `samples/figma_context_example.txt`) |

여러 소스를 같이 넣으면 하나의 기획서로 합쳐서 분석합니다. `POST /fetch-source`로 Notion/Asana에서 읽어온 텍스트를 미리 볼 수 있습니다.

## 엔드포인트

| 구분 | API | 설명 |
|---|---|---|
| pipeline | `POST /generate-testcases-from-document` | 추출 → 분석 → 설계 → TC → 커버리지·리뷰를 JSON으로 |
| pipeline | `POST /export-testcases-from-document-xlsx` | 같은 흐름 → 템플릿 엑셀 (`sheet`: Web/App/Cms). `base_xlsx`에 이전 TC 엑셀을 넣으면 그 시트만 다시 쓰고 History에 `n차 수정` |
| pipeline | `POST /export-testcases-from-document-tsv` | 같은 흐름 → TSV |
| pipeline | `POST /export-questions-from-document-md` | **TC 작성 전에** PM·개발에 보낼 QA 질문 리스트 (블로커 우선, 답변 칸 포함) |
| pipeline | `POST /export-gap-report-from-document-md` | 기획 누락·모호점·PM/개발 질문 리포트 |
| pipeline | `POST /export-review-report-from-document-md` | 커버리지 매트릭스 + 리뷰 지적사항 리포트 |
| steps | `POST /extract-requirements` | 요구사항 JSON만 |
| steps | `POST /design-tests` | 요구사항 JSON → 테스트 설계 표 |
| steps | `POST /generate-testcases` | 요구사항 JSON → 분석·설계·TC·리뷰 |
| steps | `POST /review-testcases` | **직접 쓴 TC**도 넣어서 커버리지·리뷰만 받기 |
| export | `POST /export-testcases-xlsx`, `-tsv`, `/export-gap-report-md`, `/export-review-report-md` | JSON → 파일 |
| export | `POST /record-revision` | 직접 고친 TC 엑셀을 올리면 History에 오늘 날짜로 `n차 수정` 기록 (새로 참고한 자료는 `references`로 Reference에 추가) |
| sources | `POST /extract-figma-context`, `POST /fetch-source` | 입력 미리보기 |

## 응답 주요 필드

- `requirements`: 기능별 요구사항 (`business_rules`, `states`, `dependencies`, `open_questions`, `source_quote`)
- `analysis`: 관점별 발견사항, `requirement_focus`(핵심도), `gap_report`, `policy_conflicts`
- `analysis.questions`: QA 질문 리스트 (`target` PM/DEV, `category`, `question`, `why`, `source_quote`, `blocking`, `assumption`). 블로커 질문이 걸린 TC의 Comment에는 `확인 필요(Q-번호)`가 자동으로 붙음
- `test_design`: `equivalence_partitions`, `boundary_values`, `state_transitions`(`is_invalid`), `decision_rules`, `design_notes`
- `testcases`: TC 본문 + `traceability`(요구사항·설계 ID), `source_policy`, `generation_scope`, `quality_warnings`
- `coverage`: `coverage_rate`, 요구사항별 규칙/설계 커버 수, 미커버 항목
- `review`: `summary`, `issues`(style / coverage_gap / ungrounded_result / duplicate_intent / missing_negative / priority_mismatch …), `missing_testcases`
- `policy_files`: 이번 생성에 주입된 정책 문서

## 엑셀 양식

`templates/testcase_form.xlsx`는 실무에서 쓰는 TC 양식(Numbers)을 변환하고 작성자·예시 행을 비운 버전입니다.
시트는 Project_Info(플랫폼별 결과 집계) / Screen / Web / App / Cms이고, 각 TC 시트는 10행이 헤더, 11행부터 TC입니다.

| 시트 | 열 (B열부터) |
|---|---|
| Web | No. / Priority / **Platform** / Title / 1~4 depth / Pre_Condition / Step / Result / Status / Comment / Issue Ticket |
| App | No. / Priority / Title / 1~4 depth / Pre_Condition / Step / Result / **And Status / iOS Status** / Comment / Issue Ticket |
| Cms | No. / Priority / Title / 1~4 depth / Pre_Condition / Step / Result / Status / Comment / Issue Ticket |

- 시트 상단(2~7행)에 TC 수와 Status별 비율이 수식으로 자동 집계됩니다.
- `test_screen`(`A > B > C`)은 1~4 depth 열로 나뉩니다.
- Status는 `Pass / Fail / Fixed / Won't fix / Blocked` 드롭다운이고, Status와 Issue Ticket은 비워 둡니다.
- `Comment`에는 "확인 필요" 메모와 자동 검토 경고(`[검토] ...`)가 같이 들어갑니다.
- 열 위치는 **10행 헤더 이름으로 찾기 때문에**, 다른 양식으로 바꿔도 헤더 이름만 같으면 코드 수정 없이 동작합니다 (`app/core/exporter.py`의 `detect_layout`).
- **참고 자료**: TC를 만들 때 참고한 기획서 파일명, Notion·Asana·Figma URL, 사용한 MCP를 Project_Info 탭 Reference 표의 해당 시트 줄(Web 기획서 / App 기획서 / Cms 기획서)에 불릿으로 기록합니다. 다시 저장하면 기존 항목과 합칩니다 (`app/core/references.py`).
  - API형은 업로드 파일명과 입력한 URL을 자동으로, 대화형은 `scripts/generate_*_tc_excel.py`의 `REFERENCES`에 적은 내용을 기록
- **수정 이력**: Project_Info 탭 History 표에 날짜 / Description / Version(`초안`, `1차 수정`, `2차 수정` …)이 자동으로 쌓입니다.
  - 처음 만들 때 `초안`(Creation date도 같이 기록), 이후 TC 내용이 바뀌어 저장될 때마다 다음 차수
  - 내용이 그대로면 이력을 추가하지 않고, History 빈 줄이 모자라면 같은 서식으로 줄을 늘립니다 (`app/core/history.py`)
  - 대화형은 `scripts/generate_*_tc_excel.py`의 `REVISION_NOTE`, API형은 `revision_note` 또는 `/record-revision`
- Numbers 양식은 `python scripts/numbers_to_xlsx.py 양식.numbers templates/testcase_form.xlsx --sanitize`로 변환합니다 (`pip install numbers-parser`).

## 정책 주입

`docs/policies/global/*.md`와 `domain/domain_terms.md`는 항상, 나머지 `domain/`·`feature/` 문서는 첫 줄 `keywords:`가 기획서에 나올 때만 주입합니다.
자세한 규칙: [`docs/policies/README.md`](docs/policies/README.md)

---

## 저작권

© 2026 CHOI. All rights reserved.

- 이 저장소에는 오픈소스 라이선스가 없으며, 모든 권리는 작성자에게 있습니다.
- 채용 과정에서 내용을 **열람·검토**하는 것은 허용합니다.
- 작성자의 서면 동의 없이 코드·문서·설계(워크플로, 프롬프트, 스킬·에이전트 정의, 정책 구조, 양식 처리 방식 포함)의 전부 또는 일부를 복제·수정·배포하거나, 업무·서비스·내부 도구에 사용하는 것을 금합니다.
- 사용을 원하시면 GitHub([@yoyooyoyoyo](https://github.com/yoyooyoyoyo))로 연락해 주세요.
