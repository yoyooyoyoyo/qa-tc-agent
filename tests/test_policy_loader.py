from app.core.policy_loader import load_policy_context


def test_global_policies_always_loaded():
    context = load_policy_context("아무 관련 없는 기획서")
    assert "docs/policies/global/qa_policy.md" in context.loaded_files
    assert "docs/policies/feature/sample_coupon_policy.md" not in context.loaded_files


def test_keyword_policy_injected_when_spec_mentions_it(sample_spec):
    context = load_policy_context(sample_spec)
    assert "docs/policies/feature/sample_coupon_policy.md" in context.loaded_files
