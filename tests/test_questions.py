from fastapi.testclient import TestClient

from app.core.pipeline import run_pipeline
from app.core.question_reporter import questions_to_markdown
from app.main import app


def test_questions_are_split_by_target_and_blockers_first(sample_spec):
    analysis = run_pipeline(sample_spec, run_review=False).analysis
    questions = analysis.questions
    assert {q.target for q in questions} == {"PM", "DEV"}
    assert [q.id for q in questions][:2] == ["Q-001", "Q-002"]

    blocking_flags = [q.blocking for q in questions]
    assert blocking_flags == sorted(blocking_flags, reverse=True), "블로커가 먼저 와야 함"
    assert all(q.question and q.why and q.assumption for q in questions)
    assert analysis.questions_for_dev and analysis.questions_for_pm


def test_open_item_goes_to_related_requirement_and_marks_tc(sample_spec):
    result = run_pipeline(sample_spec, run_review=False)
    undecided = next(q for q in result.analysis.questions if "유효기간 연장" in q.question)
    assert undecided.blocking
    related = [tc for tc in result.testcases if tc.requirement_id == undecided.requirement_id]
    assert related and all(undecided.id in tc.notes for tc in related)
    unrelated = [tc for tc in result.testcases if tc.requirement_id != undecided.requirement_id]
    assert all(undecided.id not in tc.notes for tc in unrelated)


def test_question_markdown_has_answer_column(sample_spec):
    analysis = run_pipeline(sample_spec, run_review=False).analysis
    md = questions_to_markdown(analysis, source="spec.md")
    assert "## PM 확인 요청" in md and "## 개발 확인 요청" in md
    assert "| 답변 |" in md and "블로커" in md


def test_question_export_api(sample_spec):
    response = TestClient(app).post("/export-questions-from-document-md", data={"text": sample_spec})
    assert response.status_code == 200
    assert "기획서 QA 질문 리스트" in response.content.decode("utf-8")
