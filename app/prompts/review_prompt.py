from __future__ import annotations

import json

from app.prompts.common import policy_block
from app.schemas.requirement import Requirement
from app.schemas.review import CoverageReport
from app.schemas.testcase import TestCase


def build_review_prompt(
    requirements: list[Requirement],
    testcases: list[TestCase],
    coverage: CoverageReport | None = None,
    policy_context: str = "",
) -> str:
    requirement_payload = [requirement.model_dump(mode="json") for requirement in requirements]
    testcase_payload = [
        {
            "testcase_id": tc.testcase_id,
            "requirement_id": tc.requirement_id,
            "priority": tc.priority,
            "category": tc.category,
            "title": tc.title,
            "preconditions": tc.preconditions,
            "steps": tc.steps,
            "expected_result": tc.expected_result,
            "traceability": tc.traceability,
            "notes": tc.notes,
        }
        for tc in testcases
    ]
    uncovered = [item.model_dump(mode="json") for item in coverage.uncovered] if coverage else []

    return f"""
{policy_block(policy_context)}

너는 TC를 작성하지 않은 별도의 시니어 QA 리뷰어다.
다른 사람이 작성한 TC 초안을 아래 체크리스트로 검토하고, 고쳐야 할 점만 issues로 남겨라. TC를 다시 쓰지는 않는다.

체크리스트 (issue_type):
- ungrounded_result: 기대 결과가 요구사항/정책 근거 없이 단정됨 ("확인 필요"로 남겨야 함)
- duplicate_intent: 화면명만 다르고 검증 의도가 같은 TC
- missing_negative: 정상 케이스만 있고 실패/권한 없음/데이터 없음/중복 요청 케이스가 없음
- priority_mismatch: 금액·상태전이·권한 같은 핵심 리스크인데 Priority가 낮음, 또는 그 반대
- multi_intent: 한 TC가 여러 검증 의도를 섞음
- untestable: 관찰 가능한 기대 결과가 없음
- style: 어투 규칙(문장 대신 명사형, Title·Result "~확인", 여러 줄이면 "- " 불릿, Step은 번호) 위반

원칙:
- 근거가 분명한 지적만 쓴다. 취향 차이는 쓰지 않는다.
- testcase_id는 입력 TC의 ID를 그대로 쓴다. 전체 구조에 대한 지적이면 빈 문자열로 둔다.
- 커버리지 미충족 항목이 있으면 missing_testcases에 추가할 TC 제목을 제안한다 (제목만, 어투 규칙 준수).
- summary는 2~3문장으로 전체 품질과 가장 먼저 고칠 점을 쓴다.
- 반드시 JSON만 반환한다.

커버리지 미충족 항목 (규칙 기반 계산 결과):
{json.dumps(uncovered, ensure_ascii=False, indent=2)}

요구사항 JSON:
{json.dumps(requirement_payload, ensure_ascii=False, indent=2)}

검토할 TC 초안:
{json.dumps(testcase_payload, ensure_ascii=False, indent=2)}
""".strip()
