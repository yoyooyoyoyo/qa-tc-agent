from __future__ import annotations

import json
import re
from typing import Any

from app.core.llm_client import BaseLLMClient, get_llm_client
from app.core.policy_loader import load_policy_context
from app.prompts.analysis_prompt import build_requirement_analysis_prompt
from app.schemas.analysis import RequirementAnalysisResult
from app.schemas.requirement import Requirement

DEFAULT_PERSPECTIVES = ["PM", "DEV", "QA"]


def analyze_requirements(
    requirements: list[Requirement],
    policy_context: str = "",
    perspectives: list[str] | None = None,
    llm_client: BaseLLMClient | None = None,
) -> RequirementAnalysisResult:
    """기획서 요구사항을 PM / DEV / QA 관점으로 각각 한 번씩(총 3회) 분석한 뒤 합친다."""
    if not requirements:
        raise ValueError("requirements is required.")

    resolved_policy_context = policy_context or load_policy_context(
        json.dumps([requirement.model_dump(mode="json") for requirement in requirements], ensure_ascii=False)
    ).text
    client = llm_client or get_llm_client()

    results: list[RequirementAnalysisResult] = []
    for perspective in perspectives or DEFAULT_PERSPECTIVES:
        prompt = build_requirement_analysis_prompt(
            requirements,
            policy_context=resolved_policy_context,
            perspective=perspective,
        )
        raw_output = client.analyze_requirements(requirements=requirements, prompt=prompt)
        result = RequirementAnalysisResult.model_validate(_normalize_llm_output(raw_output))
        result.analyses = [
            analysis for analysis in result.analyses if analysis.perspective.upper() == perspective.upper()
        ] or result.analyses
        results.append(result)

    return merge_analysis_results(results)


def merge_analysis_results(results: list[RequirementAnalysisResult]) -> RequirementAnalysisResult:
    """관점별 분석 결과를 하나로 합친다. 중복 항목은 제거하고, 핵심도는 가장 높은 판단을 따른다."""
    merged = RequirementAnalysisResult()
    seen_perspectives: set[str] = set()
    focus_by_requirement: dict[str, Any] = {}
    seen_gaps: set[tuple[str, str]] = set()

    for result in results:
        for analysis in result.analyses:
            if analysis.perspective.upper() in seen_perspectives:
                continue
            seen_perspectives.add(analysis.perspective.upper())
            merged.analyses.append(analysis)

        for focus in result.requirement_focus:
            current = focus_by_requirement.get(focus.requirement_id)
            if current is None or focus.focus_score > current.focus_score:
                focus_by_requirement[focus.requirement_id] = focus

        for field in ("scenario_gaps", "gap_report"):
            for gap in getattr(result, field):
                key = (field, f"{gap.requirement_id}|{gap.scenario.strip()}")
                if key in seen_gaps:
                    continue
                seen_gaps.add(key)
                getattr(merged, field).append(gap)

        seen_questions = {q.question.strip() for q in merged.questions}
        for question in result.questions:
            if question.question.strip() and question.question.strip() not in seen_questions:
                seen_questions.add(question.question.strip())
                merged.questions.append(question)

        for field in (
            "questions_for_pm",
            "questions_for_dev",
            "policy_conflicts",
            "assumptions",
            "inferred_test_candidates",
            "contradictions",
            "missing_policies",
            "untestable_items",
        ):
            target = getattr(merged, field)
            for item in getattr(result, field):
                if item not in target:
                    target.append(item)

    merged.requirement_focus = list(focus_by_requirement.values())
    # 블로커 → PM → DEV 순으로 정렬하고 번호를 다시 매긴다
    merged.questions.sort(key=lambda q: (not q.blocking, q.target.upper() != "PM"))
    for index, question in enumerate(merged.questions, start=1):
        question.id = f"Q-{index:03d}"
    for question in merged.questions:
        target = merged.questions_for_pm if question.target.upper() == "PM" else merged.questions_for_dev
        if question.question not in target:
            target.append(question.question)
    return merged


def _normalize_llm_output(raw_output: Any) -> dict[str, Any]:
    if isinstance(raw_output, dict):
        return raw_output

    if isinstance(raw_output, str):
        return _parse_json_string(raw_output)

    raise ValueError("Unsupported LLM output format.")


def _parse_json_string(raw_text: str) -> Any:
    text = raw_text.strip()

    text = re.sub(r"^```json\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^```\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"LLM output is not valid JSON: {exc}") from exc
