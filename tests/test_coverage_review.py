from app.core.coverage import build_coverage_report
from app.core.reviewer import review_testcases
from app.schemas.design import BoundaryValue, TestDesignResult
from app.schemas.requirement import Requirement
from app.schemas.testcase import TestCase

REQ = Requirement(
    feature_id="REQ-001",
    feature_name="쿠폰 사용",
    business_rules=["최소 주문금액 10,000원 이상 사용 가능", "할인 금액은 최대 5,000원 제한"],
)
DESIGN = TestDesignResult(
    boundary_values=[
        BoundaryValue(id="BV-001", requirement_id="REQ-001", input_name="주문금액", boundary="10,000원", values=["9,999원", "10,000원"])
    ]
)


def tc(tc_id, title, expected, traceability=None):
    return TestCase(
        testcase_id=tc_id,
        requirement_id="REQ-001",
        perspective="QA",
        priority="High",
        test_type="Functional",
        title=title,
        steps=["결제 화면 진입"],
        expected_result=expected,
        traceability=traceability or ["REQ-001"],
    )


def test_uncovered_items_are_reported():
    report = build_coverage_report([REQ], [tc("TC-001", "최소 주문금액 10,000원 사용 확인", "쿠폰 적용 확인")], DESIGN)
    uncovered = {item.item_id for item in report.uncovered}
    assert "REQ-001-R02" in uncovered  # 최대 할인 규칙 미커버
    assert "BV-001" in uncovered  # 설계 ID가 traceability에 없음
    assert 0 < report.coverage_rate < 1


def test_design_id_in_traceability_counts_as_covered():
    report = build_coverage_report(
        [REQ], [tc("TC-001", "[BV-001] 9,999원 사용 불가 확인", "쿠폰 적용 불가 안내 노출 확인", ["REQ-001", "BV-001"])], DESIGN
    )
    assert "BV-001" not in {item.item_id for item in report.uncovered}


def test_rule_review_flags_style_and_gaps():
    bad = tc("TC-001", "쿠폰이 적용되는지", "쿠폰이 적용된다.")
    report = build_coverage_report([REQ], [bad], DESIGN)
    review = review_testcases([REQ], [bad], coverage=report, use_llm=False)
    types = {issue.issue_type for issue in review.issues}
    assert {"style", "coverage_gap"} <= types
    assert all(issue.source == "rule" for issue in review.issues)
