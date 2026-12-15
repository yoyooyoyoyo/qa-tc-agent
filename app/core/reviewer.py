"""생성 → 리뷰 2단계 중 리뷰 단계.

1) 규칙 검사: 어투 린트 + 커버리지 미충족 (결정적, 항상 실행)
2) 리뷰 에이전트: 생성에 쓰지 않은 별도 프롬프트로 근거 없는 기대결과, 중복 의도,
   부정 케이스 누락, 우선순위 불일치를 지적 (use_llm=True일 때)
TC를 고쳐 쓰지는 않는다. 사람이 판단할 수 있게 지적만 모은다.
"""
from __future__ import annotations

import os

from app.core.llm_client import BaseLLMClient, get_llm_client
from app.core.llm_output import parse_llm_output
from app.core.style_lint import format_cell, format_steps, lint_testcase_fields
from app.prompts.review_prompt import build_review_prompt
from app.schemas.requirement import Requirement
from app.schemas.review import CoverageReport, ReviewIssue, ReviewResult
from app.schemas.testcase import TestCase


def review_testcases(
    requirements: list[Requirement],
    testcases: list[TestCase],
    coverage: CoverageReport | None = None,
    policy_context: str = "",
    use_llm: bool | None = None,
    llm_client: BaseLLMClient | None = None,
) -> ReviewResult:
    rule_issues = _rule_issues(testcases, coverage)

    if use_llm is None:
        use_llm = os.getenv("ENABLE_LLM_REVIEW", "true").lower() != "false"

    llm_result = ReviewResult()
    if use_llm and testcases:
        prompt = build_review_prompt(requirements, testcases, coverage=coverage, policy_context=policy_context)
        client = llm_client or get_llm_client()
        raw = client.review_testcases(testcases=testcases, prompt=prompt)
        llm_result = ReviewResult.model_validate(parse_llm_output(raw))
        for issue in llm_result.issues:
            issue.source = "llm"

    return ReviewResult(
        summary=llm_result.summary or _default_summary(testcases, rule_issues, coverage),
        issues=rule_issues + llm_result.issues,
        missing_testcases=llm_result.missing_testcases,
    )


def _rule_issues(testcases: list[TestCase], coverage: CoverageReport | None) -> list[ReviewIssue]:
    issues: list[ReviewIssue] = []

    for tc in testcases:
        for lint in lint_testcase_fields(
            title=tc.title,
            steps=format_steps(tc.steps),
            expected_result=tc.expected_result,
            preconditions=format_cell(tc.preconditions),
        ):
            issues.append(
                ReviewIssue(
                    testcase_id=tc.testcase_id,
                    issue_type="style",
                    severity="Low",
                    detail=f"{lint.field}: {lint.message}",
                    suggestion=lint.text,
                    source="rule",
                )
            )

    if coverage:
        for item in coverage.uncovered:
            issues.append(
                ReviewIssue(
                    testcase_id="",
                    issue_type="coverage_gap",
                    severity="High" if item.item_type == "design" else "Medium",
                    detail=f"{item.requirement_id} {item.item_id} 미커버: {item.description}",
                    suggestion="해당 항목을 검증하는 TC 추가 또는 의도적 제외 사유 기록",
                    source="rule",
                )
            )
        for requirement_id in coverage.requirements_without_tc:
            issues.append(
                ReviewIssue(
                    testcase_id="",
                    issue_type="coverage_gap",
                    severity="High",
                    detail=f"{requirement_id}에 연결된 TC가 없음",
                    suggestion="omit 판단이면 사유를 남기고, 아니면 대표 TC 추가",
                    source="rule",
                )
            )

    return issues


def _default_summary(
    testcases: list[TestCase],
    issues: list[ReviewIssue],
    coverage: CoverageReport | None,
) -> str:
    rate = f"{coverage.coverage_rate:.0%}" if coverage else "-"
    style = sum(1 for issue in issues if issue.issue_type == "style")
    gaps = sum(1 for issue in issues if issue.issue_type == "coverage_gap")
    return f"TC {len(testcases)}건, 커버리지 {rate}, 어투 위반 {style}건, 커버리지 공백 {gaps}건"
