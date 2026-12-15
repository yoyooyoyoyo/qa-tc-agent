from __future__ import annotations

import json
from typing import Any

from app.core.llm_client import BaseLLMClient, get_llm_client
from app.core.llm_output import parse_llm_output
from app.core.policy_loader import load_policy_context
from app.core.quality import improve_testcase_quality
from app.prompts.testcase_prompt import build_testcase_generation_prompt
from app.schemas.analysis import RequirementAnalysisResult
from app.schemas.design import TestDesignResult
from app.schemas.requirement import Requirement
from app.schemas.testcase import TestCase


def generate_testcases_from_requirements(
    requirements: list[Requirement],
    perspectives: list[str] | None = None,
    analysis: RequirementAnalysisResult | None = None,
    figma_context: str = "",
    policy_context: str = "",
    test_design: TestDesignResult | None = None,
    llm_client: BaseLLMClient | None = None,
) -> list[TestCase]:
    if not requirements:
        raise ValueError("requirements is required.")

    selected_perspectives = perspectives or ["PM", "DEV", "QA"]
    requirement_context = json.dumps(
        [requirement.model_dump(mode="json") for requirement in requirements],
        ensure_ascii=False,
    )
    resolved_policy_context = policy_context or load_policy_context(
        requirement_context,
        figma_context,
    ).text
    prompt = build_testcase_generation_prompt(
        requirements,
        selected_perspectives,
        analysis=analysis,
        figma_context=figma_context,
        policy_context=resolved_policy_context,
        test_design=test_design,
    )

    client = llm_client or get_llm_client()
    raw_output = client.generate_testcases(
        requirements=requirements,
        perspectives=selected_perspectives,
        prompt=prompt,
        test_design=test_design.model_dump(mode="json") if test_design else None,
    )

    raw_items = _normalize_llm_output(raw_output)
    testcases = [TestCase.model_validate(item) for item in raw_items]
    testcases = improve_testcase_quality(testcases, requirements)
    return _mark_blocking_questions(testcases, analysis)


def _mark_blocking_questions(
    testcases: list[TestCase],
    analysis: RequirementAnalysisResult | None,
) -> list[TestCase]:
    """답을 못 받은 블로커 질문이 걸린 요구사항의 TC에 '확인 필요(Q-00x)'를 남긴다."""
    if not analysis:
        return testcases
    blocking: dict[str, list[str]] = {}
    for question in analysis.questions:
        if question.blocking and question.requirement_id:
            blocking.setdefault(question.requirement_id, []).append(question.id)

    for testcase in testcases:
        ids = [qid for qid in blocking.get(testcase.requirement_id, []) if qid and qid not in testcase.notes]
        if ids:
            note = f"확인 필요({', '.join(ids)})"
            testcase.notes = f"{testcase.notes}\n{note}".strip() if testcase.notes else note
    return testcases


def _normalize_llm_output(raw_output: Any) -> list[dict[str, Any]]:
    parsed = parse_llm_output(raw_output)

    if isinstance(parsed, list):
        return parsed
    if isinstance(parsed, dict):
        if isinstance(parsed.get("testcases"), list):
            return parsed["testcases"]
        return [parsed]

    raise ValueError("Unsupported LLM output format.")
