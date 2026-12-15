from app.core.pipeline import run_pipeline
from app.prompts.common import split_cacheable_prefix
from app.prompts.testcase_prompt import build_testcase_generation_prompt


def test_pipeline_end_to_end(sample_spec):
    result = run_pipeline(sample_spec)

    assert len(result.requirements) >= 3
    assert {a.perspective for a in result.analysis.analyses} == {"PM", "DEV", "QA"}
    assert result.test_design.boundary_values, "금액/수량 기준이 있으면 경계값 설계가 나와야 함"
    assert any(t.is_invalid for t in result.test_design.state_transitions), "비허용 전이가 포함돼야 함"

    boundary_values = {v for bv in result.test_design.boundary_values for v in bv.values}
    assert "9,999원" in boundary_values and "10,001원" in boundary_values

    design_ids = {item.id for item in result.test_design.boundary_values}
    traced = {x for tc in result.testcases for x in tc.traceability}
    assert design_ids <= traced, "모든 경계값 설계 항목이 TC traceability에 있어야 함"

    assert result.coverage.coverage_rate > 0.8
    assert result.review is not None and result.review.summary
    assert "docs/policies/feature/sample_coupon_policy.md" in result.policy_files


def test_testcase_ids_are_sequential(sample_spec):
    result = run_pipeline(sample_spec, run_review=False)
    assert [tc.testcase_id for tc in result.testcases][:3] == ["TC-001", "TC-002", "TC-003"]
    assert result.review is None


def test_prompts_put_policy_first_for_caching(sample_spec):
    result = run_pipeline(sample_spec, run_review=False)
    prompt = build_testcase_generation_prompt(
        result.requirements, ["QA"], policy_context="정책 본문", test_design=result.test_design
    )
    prefix, rest = split_cacheable_prefix(prompt)
    assert prefix.startswith("<policy_context>") and "정책 본문" in prefix
    assert "BV-001" in rest
    assert "정책 본문" not in rest
