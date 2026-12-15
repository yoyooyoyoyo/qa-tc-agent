# qa-tc-agent

기획서(PDF·Word·Excel·MD·Notion·Asana) + Figma 화면 정보를 읽고, 회사 TC 엑셀 양식에 맞는 테스트케이스 초안을 만드는 QA 도구다.
같은 흐름을 **대화형(Claude Code)** 과 **API형(FastAPI/Swagger)** 두 가지로 쓸 수 있다.

## 작업 요청별 진입점

| 요청 | 할 일 |
|---|---|
| "이 기획서로 TC 작성해줘" | `tc-generation` 스킬을 따른다 |
| "기획서 검토해줘", "PM·개발한테 물어볼 거 뽑아줘" | `spec-review` 스킬을 따른다 |
| "기획서에서 확정된 정책 반영해줘" | `policy-update` 스킬을 따른다 |
| "이 TC 검토해줘" | `tc-reviewer` 서브에이전트에 맡긴다 (작성자와 분리) |
| TC 엑셀 파일 만들기 | `scripts/generate_tc_excel.py` 복사 → TCS 채우기 → 실행 |

## 반드시 지킬 것

- TC 작성 전(질문 리스트)과 엑셀 저장 전(QA 승인), 두 번은 사용자 확인을 받고 진행한다. AI 결과는 초안이고 판단은 QA가 한다.
- **근거 없는 기대 결과는 단정하지 않는다.** 기획서·정책에 없으면 Comment에 `확인 필요`로 남긴다.
- **어투 규칙**은 `.claude/skills/testcase-writing-style/SKILL.md`. TC 스크립트를 저장하면 hook(`scripts/lint_tc_style.py`)이 위반을 알려주니 바로 고친다. 엑셀을 만든 뒤에는 `python scripts/lint_tc_style.py <xlsx>`로 한 번 더 확인한다.
- TC 작성에 참고한 파일명·URL·MCP는 스크립트 `REFERENCES`에 넣어 Project_Info Reference에 남긴다.
- TC를 고치면 `REVISION_NOTE`에 수정 내용을 적고 스크립트를 다시 돌려 Project_Info History에 `n차 수정`을 남긴다. 이력을 손으로 쓰지 않는다.
- 정책은 프롬프트가 아니라 `docs/policies/`에 둔다. 새 정책 파일은 첫 줄에 `keywords:`를 쓴다.
- 기획서 원문, 실제 TC, 회사 도메인 정책은 이 레포에 커밋하지 않는다. 예시는 `samples/`의 가상 데이터만 쓴다.
- API 키·토큰(`ANTHROPIC_API_KEY`, `FIGMA_ACCESS_TOKEN`, `NOTION_TOKEN`, `ASANA_ACCESS_TOKEN`)은 `.env`로만 관리한다.

## 입력 가져오기 (MCP)

`.mcp.json`에 Figma, Notion MCP가 등록돼 있다. 처음 한 번 `/mcp`에서 인증한다. Asana는 README의 `claude mcp add` 명령으로 추가한다.
- Figma: frame 링크를 받으면 화면명·버튼명·문구를 읽어 `test_screen`(1~4depth)과 Step/Result 문구에 쓴다.
- Notion / Asana: 기획서 페이지·태스크를 읽는다. Asana는 댓글에 정책 결정이 있는 경우가 많으니 댓글도 확인한다.

## 개발 명령

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload            # http://127.0.0.1:8000/docs
pytest -q                                 # mock 모드, API 키 불필요
python scripts/lint_tc_style.py           # TC 어투 검사
python scripts/eval_golden.py             # 샘플 기획서 골든셋 평가
```

`LLM_PROVIDER`: `mock`(기본) / `anthropic` / `openai`. 코드 구조는 README의 "구조" 절 참고.
