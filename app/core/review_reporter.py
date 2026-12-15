from __future__ import annotations

from datetime import datetime

from app.schemas.design import TestDesignResult
from app.schemas.review import CoverageReport, ReviewResult


def review_to_markdown(
    coverage: CoverageReport,
    review: ReviewResult | None,
    test_design: TestDesignResult | None = None,
    *,
    title: str = "TC 커버리지·리뷰 리포트",
) -> str:
    lines = [
        f"# {title}",
        "",
        f"- 생성일시: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"- 커버리지: {coverage.coverage_rate:.0%} (비즈니스 규칙 + 테스트 설계 항목 기준)",
    ]
    if review and review.summary:
        lines.append(f"- 리뷰 요약: {review.summary}")
    lines += ["", "## 요구사항별 커버리지", "", "| 요구사항 | 기능 | TC 수 | 규칙 커버 | 설계 커버 |", "|---|---|---|---|---|"]
    for item in coverage.requirements:
        lines.append(
            f"| {item.requirement_id} | {item.feature_name} | {item.testcase_count} "
            f"| {item.rules_covered}/{item.rules_total} | {item.design_covered}/{item.design_total} |"
        )

    lines += ["", "## 미커버 항목", ""]
    uncovered = coverage.uncovered
    lines += [f"- `{u.item_id}` ({u.item_type}) {u.description}" for u in uncovered] or ["- 없음"]

    if test_design:
        lines += ["", "## 테스트 설계 요약", ""]
        lines.append(
            f"- 동등분할 {len(test_design.equivalence_partitions)} / 경계값 {len(test_design.boundary_values)} "
            f"/ 상태전이 {len(test_design.state_transitions)} / 결정테이블 {len(test_design.decision_rules)}"
        )
        lines += [f"- 메모: {note}" for note in test_design.design_notes]

    if review:
        lines += ["", "## 리뷰 지적사항", ""]
        content_issues = [i for i in review.issues if i.issue_type not in {"style", "coverage_gap"}]
        style_issues = [i for i in review.issues if i.issue_type == "style"]
        if content_issues:
            lines += ["| TC | 유형 | 심각도 | 내용 | 제안 |", "|---|---|---|---|---|"]
            for i in content_issues:
                lines.append(f"| {i.testcase_id or '-'} | {i.issue_type} | {i.severity} | {_cell(i.detail)} | {_cell(i.suggestion)} |")
        else:
            lines.append("- 내용 지적 없음")
        lines += ["", f"### 어투 위반 ({len(style_issues)}건)", ""]
        lines += [f"- {i.testcase_id}: {i.detail} — `{_cell(i.suggestion)}`" for i in style_issues] or ["- 없음"]

        lines += ["", "## 추가 제안 TC", ""]
        lines += [f"- {m.requirement_id} {m.title} — {m.reason}" for m in review.missing_testcases] or ["- 없음"]

    return "\n".join(lines).rstrip() + "\n"


def _cell(text: str) -> str:
    return (text or "").replace("|", "/").replace("\n", " ")
