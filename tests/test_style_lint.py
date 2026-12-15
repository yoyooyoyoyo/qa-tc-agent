from app.core.style_lint import format_cell, format_steps, lint_testcase_fields


def rules(**kwargs):
    defaults = {"title": "쿠폰 노출 확인", "steps": ["1. 상세 화면 진입"], "expected_result": "쿠폰 노출 확인"}
    defaults.update(kwargs)
    return {issue.rule for issue in lint_testcase_fields(**defaults)}


def test_good_tc_has_no_issues():
    assert rules(
        title="[케이스①] 쿠폰받기 버튼 노출 확인",
        steps="1. 상세 화면 진입\n2. 쿠폰받기 클릭",
        expected_result="- 쿠폰 발급 토스트 노출 확인\n- 받기 완료 비활성 확인",
        preconditions="- 로그인O\n- 쿠폰 보유X",
    ) == set()


def test_single_line_needs_no_bullet():
    assert rules(expected_result="쿠폰 영역 노출 확인", preconditions="로그인O") == set()


def test_multi_line_without_bullets_is_flagged():
    assert "bullet_missing" in rules(preconditions="로그인O\n쿠폰 보유X")
    assert "bullet_missing" in rules(expected_result="배너 노출 확인\n버튼 미노출 확인")
    assert "bullet_style" in rules(expected_result="• 배너 노출 확인\n• 버튼 미노출 확인")


def test_sentences_are_flagged_in_every_cell():
    assert "step_sentence" in rules(steps="1. 상세 화면에 진입한다.")
    assert "result_sentence" in rules(expected_result="배너가 노출된다.")
    assert "sentence" in rules(preconditions="로그인한 상태이다")
    assert "title_ending" in rules(title="쿠폰이 노출되는지")


def test_steps_use_numbers_not_bullets():
    assert "step_bullet" in rules(steps="- 상세 화면 진입\n- 쿠폰받기 클릭")
    assert "step_number" in rules(steps="상세 화면 진입\n쿠폰받기 클릭")


def test_abstract_result_is_flagged():
    assert "result_abstract" in rules(expected_result="정상 동작 확인")


def test_format_helpers():
    assert format_cell(["로그인O", "쿠폰 보유X"]) == "- 로그인O\n- 쿠폰 보유X"
    assert format_cell("• 배너 노출 확인\n버튼 미노출 확인") == "- 배너 노출 확인\n- 버튼 미노출 확인"
    assert format_cell(["- 로그인O"]) == "로그인O"
    assert format_steps(["상세 화면 진입", "2. 쿠폰받기 클릭"]) == "1. 상세 화면 진입\n2. 쿠폰받기 클릭"
