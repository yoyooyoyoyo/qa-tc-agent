from __future__ import annotations

import json

from app.prompts.common import policy_block
from app.schemas.analysis import RequirementAnalysisResult
from app.schemas.requirement import Requirement


def build_test_design_prompt(
    requirements: list[Requirement],
    analysis: RequirementAnalysisResult | None = None,
    policy_context: str = "",
) -> str:
    requirement_payload = [requirement.model_dump(mode="json") for requirement in requirements]
    focus_payload = (
        [focus.model_dump(mode="json") for focus in analysis.requirement_focus] if analysis else []
    )

    return f"""
{policy_block(policy_context)}

너는 테스트 설계 기법(ISTQB)에 익숙한 QA 리드다.
TC를 바로 쓰지 말고, 먼저 요구사항을 테스트 설계 표로 정리하라. 이 표가 다음 단계 TC 생성의 근거가 된다.

작성할 표:
1. equivalence_partitions (EP-001~): 입력/조건별 유효·무효 동등 클래스
2. boundary_values (BV-001~): 수치·기간·수량·금액 기준이 있으면 경계-1 / 경계 / 경계+1 값
3. state_transitions (ST-001~): 상태값 사이의 허용 전이와, 허용되면 안 되는 전이(is_invalid=true)
4. decision_rules (DT-001~): 조건이 2개 이상 얽혀 결과가 달라지는 경우 조건 조합별 기대 동작

원칙:
- 기획서(요구사항 JSON)와 정책에 근거가 있는 기준만 표로 만든다.
- 경계 포함 여부(이상/초과, 이하/미만)가 기획서에 없으면 expected에 "확인 필요"를 남기고 design_notes에도 적는다.
- recommended_depth가 smoke인 요구사항은 EP 1개 정도로 가볍게, deep인 요구사항은 네 가지 표를 빠짐없이 검토한다.
- 조합이 너무 많아지면(결정테이블 8행 초과) 리스크가 큰 조합만 남기고 나머지는 design_notes에 축약 사유를 적는다.
- id는 종류별로 001부터 순서대로 매기고, requirement_id는 입력 요구사항의 feature_id를 그대로 쓴다.
- 반드시 JSON만 반환한다.

요구사항 핵심도 (분석 결과):
{json.dumps(focus_payload, ensure_ascii=False, indent=2)}

요구사항 JSON:
{json.dumps(requirement_payload, ensure_ascii=False, indent=2)}
""".strip()
