"""전체 파이프라인.

기획서 텍스트
  → 1. 요구사항 추출
  → 2. 정책 주입 (global 항상 + keyword 매칭 domain/feature)
  → 3. PM / DEV / QA 3관점 분석 (각각 따로 호출 후 병합)
  → 4. 테스트 설계 (동등분할 / 경계값 / 상태전이 / 결정테이블)
  → 5. TC 생성 (설계 ID를 traceability로 남김) + 규칙 기반 품질 보정
  → 6. 커버리지 매트릭스 + 리뷰 에이전트
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.core.coverage import build_coverage_report
from app.core.extractor import extract_requirements_from_text
from app.core.llm_client import BaseLLMClient, get_llm_client
from app.core.policy_loader import load_policy_context
from app.core.requirement_analyzer import analyze_requirements
from app.core.reviewer import review_testcases
from app.core.test_designer import design_tests
from app.core.testcase_generator import generate_testcases_from_requirements
from app.schemas.analysis import RequirementAnalysisResult
from app.schemas.design import TestDesignResult
from app.schemas.requirement import Requirement
from app.schemas.review import CoverageReport, ReviewResult
from app.schemas.testcase import TestCase

DEFAULT_PERSPECTIVES = ["PM", "DEV", "QA"]


@dataclass
class PipelineResult:
    requirements: list[Requirement]
    analysis: RequirementAnalysisResult
    test_design: TestDesignResult
    testcases: list[TestCase]
    coverage: CoverageReport
    review: ReviewResult | None
    policy_files: list[str] = field(default_factory=list)


def run_pipeline(
    document_text: str,
    *,
    perspectives: list[str] | None = None,
    figma_context: str = "",
    run_review: bool = True,
    llm_client: BaseLLMClient | None = None,
) -> PipelineResult:
    client = llm_client or get_llm_client()
    requirements = extract_requirements_from_text(document_text, llm_client=client)
    return run_pipeline_from_requirements(
        requirements,
        perspectives=perspectives,
        figma_context=figma_context,
        policy_hint=document_text,
        run_review=run_review,
        llm_client=client,
    )


def run_pipeline_from_requirements(
    requirements: list[Requirement],
    *,
    perspectives: list[str] | None = None,
    figma_context: str = "",
    policy_hint: str = "",
    run_review: bool = True,
    llm_client: BaseLLMClient | None = None,
) -> PipelineResult:
    if not requirements:
        raise ValueError("requirements is required.")

    client = llm_client or get_llm_client()
    selected = perspectives or DEFAULT_PERSPECTIVES
    requirement_hint = " ".join(
        " ".join([r.feature_name, *r.business_rules, *r.states, r.entry_point]) for r in requirements
    )
    policy = load_policy_context(policy_hint, requirement_hint, figma_context)

    analysis = analyze_requirements(
        requirements,
        policy_context=policy.text,
        perspectives=selected,
        llm_client=client,
    )
    test_design = design_tests(
        requirements,
        analysis=analysis,
        policy_context=policy.text,
        llm_client=client,
    )
    testcases = generate_testcases_from_requirements(
        requirements=requirements,
        perspectives=selected,
        analysis=analysis,
        figma_context=figma_context,
        policy_context=policy.text,
        test_design=test_design,
        llm_client=client,
    )
    coverage = build_coverage_report(requirements, testcases, test_design)
    review = (
        review_testcases(
            requirements,
            testcases,
            coverage=coverage,
            policy_context=policy.text,
            llm_client=client,
        )
        if run_review
        else None
    )

    return PipelineResult(
        requirements=requirements,
        analysis=analysis,
        test_design=test_design,
        testcases=testcases,
        coverage=coverage,
        review=review,
        policy_files=policy.loaded_files,
    )
