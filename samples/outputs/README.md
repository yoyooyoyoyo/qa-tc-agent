# 결과 예시 (가상 기획서)

`samples/specs/coupon_download_spec.md`(가상 "샘플몰" 쿠폰 다운로드 기획서)로 대화형 흐름(`tc-generation` 스킬)을 끝까지 실행한 결과입니다.
실제 서비스·회사 자료는 포함하지 않습니다.

| 단계 | 결과물 | 내용 |
|---|---|---|
| 2-1. QA 질문 리스트 | [`coupon_download_qa_questions.md`](coupon_download_qa_questions.md) | 질문 11건 (PM 7 / 개발 4), 블로커 4건. 정책 문서로 답이 나온 3건은 질문에서 제외 |
| ✋ 사용자 확인 | — | "가정으로 진행" 선택 → 블로커는 가정으로 작성, Comment에 `확인 필요(Q-번호)` |
| 3~5. 설계 표 → TC → 리뷰 | [`coupon_download_tc_preview.md`](coupon_download_tc_preview.md) | 설계 10항목(EP·BV·ST·DT) 전부 커버, TC 29건, 어투 위반 0건 |
| ✋ QA 승인 → 6. 엑셀 | [`coupon_download_tc.xlsx`](coupon_download_tc.xlsx) | 회사 양식 Web 시트, Project_Info History `초안`·Reference 자동 기록 |
| TC 데이터 | [`../../scripts/generate_coupon_download_tc_excel.py`](../../scripts/generate_coupon_download_tc_excel.py) | 수정 후 `REVISION_NOTE`를 적고 다시 실행하면 `1차 수정`으로 기록 |

## 골든셋 비교 (`samples/golden/coupon_download_golden.json`)

| 생성 방식 | TC 수 | 필수 검증 포인트 커버 |
|---|---|---|
| mock (규칙 기반, `LLM_PROVIDER=mock`) | 49 | 10 / 11 |
| Claude 대화형 흐름 (이 폴더) | 29 | 11 / 11 |

- mock은 문장이 거칠고 TC 수만 많습니다. Claude 흐름은 설계 표 기준으로 더 적은 TC로 필수 포인트를 모두 커버했습니다.
- 골든셋은 같은 작성자가 만든 기준이라 절대 평가가 아니라, 프롬프트·정책을 바꿀 때 전후를 비교하는 용도입니다.
