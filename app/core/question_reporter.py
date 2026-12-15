"""QA 질문 리스트 → PM·개발에 그대로 공유할 수 있는 마크다운.

블로커(TC 작성 전 답 필요)를 먼저, 그다음 PM / DEV 순으로 묶는다.
답변란을 비워 두어 슬랙·컨플루언스에 붙여넣고 답을 받을 수 있게 한다.
"""
from __future__ import annotations

from datetime import datetime

from app.schemas.analysis import RequirementAnalysisResult, SpecQuestion


def questions_to_markdown(
    analysis: RequirementAnalysisResult,
    *,
    title: str = "기획서 QA 질문 리스트",
    source: str = "",
) -> str:
    questions = analysis.questions
    blocking = [q for q in questions if q.blocking]
    lines = [
        f"# {title}",
        "",
        f"- 작성일: {datetime.now().strftime('%Y-%m-%d')}",
    ]
    if source:
        lines.append(f"- 기획서: {source}")
    lines += [
        f"- 질문 {len(questions)}건 (PM {sum(q.target.upper() == 'PM' for q in questions)}"
        f" / 개발 {sum(q.target.upper() == 'DEV' for q in questions)}),"
        f" 이 중 **TC 작성 전 답이 필요한 질문 {len(blocking)}건**",
        "- 답을 못 받은 항목은 '가정'으로 TC를 작성하고 해당 TC Comment에 `확인 필요(Q-번호)`를 남깁니다.",
        "",
    ]

    for heading, target in (("PM 확인 요청", "PM"), ("개발 확인 요청", "DEV")):
        group = [q for q in questions if q.target.upper() == target]
        lines += [f"## {heading} ({len(group)}건)", ""]
        if not group:
            lines += ["- 없음", ""]
            continue
        lines += ["| ID | 구분 | 질문 | 왜 필요한지 | 기획서 근거 | 답 없을 때 가정 | 답변 |", "|---|---|---|---|---|---|---|"]
        for q in group:
            lines.append(_row(q))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _row(q: SpecQuestion) -> str:
    mark = "🔴 블로커 · " if q.blocking else ""
    return (
        f"| {q.id} | {mark}{q.category} | {_cell(q.question)} | {_cell(q.why)} "
        f"| {_cell(q.source_quote)} | {_cell(q.assumption)} |  |"
    )


def _cell(text: str) -> str:
    return (text or "").replace("|", "/").replace("\n", " ")
