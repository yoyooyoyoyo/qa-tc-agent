"""요구사항 ↔ TC 커버리지 매트릭스 (규칙 기반, LLM 호출 없음).

- business_rule: 요구사항의 비즈니스 규칙마다 그 내용을 다루는 TC가 있는지
- design: 테스트 설계 항목(EP/BV/ST/DT) ID가 어떤 TC의 traceability에 있는지
"""
from __future__ import annotations

import re

from app.schemas.design import TestDesignResult
from app.schemas.requirement import Requirement
from app.schemas.review import CoverageItem, CoverageReport, RequirementCoverage
from app.schemas.testcase import TestCase

_TOKEN = re.compile(r"[가-힣A-Za-z0-9,]+")
_STOPWORDS = {"확인", "노출", "가능", "시", "및", "등", "the", "a"}


def build_coverage_report(
    requirements: list[Requirement],
    testcases: list[TestCase],
    test_design: TestDesignResult | None = None,
) -> CoverageReport:
    tcs_by_requirement: dict[str, list[TestCase]] = {}
    for tc in testcases:
        tcs_by_requirement.setdefault(tc.requirement_id, []).append(tc)

    design_items = test_design.item_ids_by_requirement() if test_design else {}
    items: list[CoverageItem] = []
    summaries: list[RequirementCoverage] = []

    for requirement in requirements:
        rid = requirement.feature_id
        related = tcs_by_requirement.get(rid, [])
        summary = RequirementCoverage(
            requirement_id=rid,
            feature_name=requirement.feature_name,
            testcase_count=len(related),
        )

        for index, rule in enumerate(requirement.business_rules, start=1):
            covered_by = [tc.testcase_id for tc in related if _covers_rule(tc, rule)]
            items.append(
                CoverageItem(
                    item_type="business_rule",
                    requirement_id=rid,
                    item_id=f"{rid}-R{index:02d}",
                    description=rule,
                    covered_by=covered_by,
                )
            )
            summary.rules_total += 1
            summary.rules_covered += int(bool(covered_by))

        for design_id, description in design_items.get(rid, []):
            covered_by = [tc.testcase_id for tc in related if design_id in tc.traceability or f"[{design_id}]" in tc.title]
            items.append(
                CoverageItem(
                    item_type="design",
                    requirement_id=rid,
                    item_id=design_id,
                    description=description,
                    covered_by=covered_by,
                )
            )
            summary.design_total += 1
            summary.design_covered += int(bool(covered_by))

        summaries.append(summary)

    covered = sum(1 for item in items if item.covered_by)
    return CoverageReport(
        coverage_rate=round(covered / len(items), 3) if items else 1.0,
        requirements=summaries,
        items=items,
        requirements_without_tc=[s.requirement_id for s in summaries if s.testcase_count == 0],
    )


def _covers_rule(tc: TestCase, rule: str) -> bool:
    haystack = " ".join(
        [tc.title, tc.expected_result, tc.source_quote, " ".join(tc.traceability), " ".join(tc.preconditions), " ".join(tc.related_policy)]
    )
    if _normalize(rule) and _normalize(rule) in _normalize(haystack):
        return True

    rule_tokens = _tokens(rule)
    if not rule_tokens:
        return False
    overlap = rule_tokens & _tokens(haystack)
    return len(overlap) / len(rule_tokens) >= 0.6


def _normalize(text: str) -> str:
    return re.sub(r"[\s\.\-·]", "", text or "")


def _tokens(text: str) -> set[str]:
    return {token for token in _TOKEN.findall(text or "") if token not in _STOPWORDS and len(token) > 1}
