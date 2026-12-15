"""요구사항 → 테스트 설계 표(동등분할/경계값/상태전이/결정테이블).

TC를 바로 쓰게 하면 모델이 '떠오르는 케이스'만 쓰고 경계값·비허용 전이를 자주 빠뜨린다.
설계 표를 먼저 만들고, TC 생성 단계에서 표의 각 항목 ID를 traceability로 남기게 해서
커버리지를 기계적으로 확인할 수 있게 한다.
"""
from __future__ import annotations

from app.core.llm_client import BaseLLMClient, get_llm_client
from app.core.llm_output import parse_llm_output
from app.prompts.design_prompt import build_test_design_prompt
from app.schemas.analysis import RequirementAnalysisResult
from app.schemas.design import TestDesignResult
from app.schemas.requirement import Requirement


def design_tests(
    requirements: list[Requirement],
    analysis: RequirementAnalysisResult | None = None,
    policy_context: str = "",
    llm_client: BaseLLMClient | None = None,
) -> TestDesignResult:
    if not requirements:
        raise ValueError("requirements is required.")

    omitted = _omitted_requirement_ids(analysis)
    targets = [requirement for requirement in requirements if requirement.feature_id not in omitted]
    if not targets:
        return TestDesignResult(design_notes=["모든 요구사항이 omit으로 분류되어 설계를 생략함"])

    prompt = build_test_design_prompt(targets, analysis=analysis, policy_context=policy_context)
    client = llm_client or get_llm_client()
    raw = client.design_tests(requirements=targets, prompt=prompt)
    return TestDesignResult.model_validate(parse_llm_output(raw))


def _omitted_requirement_ids(analysis: RequirementAnalysisResult | None) -> set[str]:
    if not analysis:
        return set()
    return {
        focus.requirement_id
        for focus in analysis.requirement_focus
        if focus.recommended_depth.lower() == "omit"
    }
