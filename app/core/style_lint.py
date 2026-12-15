"""TC 어투 규칙 검사 (.claude/skills/testcase-writing-style 규칙을 코드로 옮긴 것).

규칙
- 모든 셀은 문장이 아니라 명사형으로 끊는다 ("~한다/~된다" 금지)
- 한 셀에 여러 줄이면 줄마다 "- " 불릿, 한 줄이면 불릿 없이
- Step은 불릿 대신 "1." "2." 번호
- Title·Result는 "~확인"으로 끝맺는다

규칙 문서만 두면 모델이 가끔 어긴다. 같은 규칙을 코드로도 검사해서
- API 결과에는 quality_warnings로 붙이고
- Claude Code에서는 PostToolUse hook(scripts/lint_tc_style.py)으로 저장 직후 바로 알려준다.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

BULLET = "- "
_OTHER_BULLETS = ("• ", "* ", "· ", "ㆍ")
_STEP_NUMBER = re.compile(r"^\s*\d+[\.\)]\s*")
_SENTENCE_ENDING = re.compile(r"(한다|된다|합니다|됩니다|하다|되다|있다|없다|이다)\.?$")
_ABSTRACT_RESULTS = ["정상 동작", "정상동작", "문제없이", "요구사항에 맞게", "잘 된다", "정상적으로 처리"]
_RESULT_ENDINGS = ("확인", "확인 필요")


@dataclass(frozen=True)
class LintIssue:
    field: str
    rule: str
    message: str
    text: str

    def as_warning(self) -> str:
        return f"[어투] {self.field}: {self.message} ({self.text})"


def split_lines(value: list[str] | str | None) -> list[str]:
    if isinstance(value, list):
        raw: list[str] = []
        for item in value:
            raw.extend(str(item).splitlines())
    else:
        raw = str(value or "").splitlines()
    return [line.strip() for line in raw if line and line.strip()]


def strip_bullet(line: str) -> str:
    line = line.strip()
    for mark in (BULLET, *_OTHER_BULLETS):
        if line.startswith(mark):
            return line[len(mark):].strip()
    if line.startswith("-") and len(line) > 1 and line[1] != " ":
        return line[1:].strip()
    return line


def format_cell(value: list[str] | str | None) -> str:
    """셀 텍스트를 규칙대로 정리한다: 여러 줄이면 줄마다 "- ", 한 줄이면 불릿 없이."""
    lines = [strip_bullet(line) for line in split_lines(value)]
    lines = [line for line in lines if line]
    if len(lines) <= 1:
        return lines[0] if lines else ""
    return "\n".join(f"{BULLET}{line}" for line in lines)


def format_steps(value: list[str] | str | None) -> str:
    """Step은 "1. ..." 번호 형식으로."""
    lines = [_STEP_NUMBER.sub("", strip_bullet(line)) for line in split_lines(value)]
    return "\n".join(f"{n}. {line}" for n, line in enumerate((l for l in lines if l), start=1))


def lint_testcase_fields(
    *,
    title: str,
    steps: list[str] | str,
    expected_result: str,
    preconditions: list[str] | str = "",
) -> list[LintIssue]:
    issues: list[LintIssue] = []
    issues.extend(_lint_title(title))
    issues.extend(_lint_steps(split_lines(steps)))
    issues.extend(_lint_result(split_lines(expected_result)))
    issues.extend(_lint_list_cell("Pre_Condition", split_lines(preconditions)))
    return issues


def _lint_title(title: str) -> list[LintIssue]:
    title = (title or "").strip()
    issues: list[LintIssue] = []
    if not title:
        return [LintIssue("Title", "empty", "Title이 비어 있음", "")]
    if not title.endswith(_RESULT_ENDINGS):
        issues.append(LintIssue("Title", "title_ending", '"~확인"으로 끝맺기', title))
    if re.search(r"(한다|된다|되는지|하는지)", title):
        issues.append(LintIssue("Title", "title_sentence", "문장형 대신 짧은 명사형으로, 조건은 Pre_Condition으로", title))
    if len(title) > 60:
        issues.append(LintIssue("Title", "title_length", "60자 이하로 줄이고 조건값은 Pre_Condition으로", title))
    return issues


def _lint_steps(lines: list[str]) -> list[LintIssue]:
    issues: list[LintIssue] = []
    for line in lines:
        if line.startswith((BULLET, *_OTHER_BULLETS)):
            issues.append(LintIssue("Step", "step_bullet", 'Step은 불릿 대신 "1." "2." 번호', line))
        elif len(lines) > 1 and not _STEP_NUMBER.match(line):
            issues.append(LintIssue("Step", "step_number", 'Step 앞에 "1." "2." 번호', line))
        body = _STEP_NUMBER.sub("", strip_bullet(line))
        if _SENTENCE_ENDING.search(body):
            issues.append(LintIssue("Step", "step_sentence", '문장 대신 명사형(~진입/~클릭/~입력)', line))
    return issues


def _lint_result(lines: list[str]) -> list[LintIssue]:
    issues = _lint_list_cell("Result", lines, check_sentence=False)
    for line in lines:
        body = strip_bullet(line).rstrip(".").strip()
        if any(phrase in body for phrase in _ABSTRACT_RESULTS):
            issues.append(LintIssue("Result", "result_abstract", "관찰 가능한 결과로 구체화", line))
        if _SENTENCE_ENDING.search(body):
            issues.append(LintIssue("Result", "result_sentence", '문장 대신 "~확인"', line))
        elif not body.endswith(_RESULT_ENDINGS):
            issues.append(LintIssue("Result", "result_ending", '"~확인"으로 끝맺기', line))
    return issues


def _lint_list_cell(field: str, lines: list[str], check_sentence: bool = True) -> list[LintIssue]:
    issues: list[LintIssue] = []
    for line in lines:
        if line.startswith(_OTHER_BULLETS):
            issues.append(LintIssue(field, "bullet_style", '불릿은 "- "로 통일', line))
        elif len(lines) > 1 and not line.startswith(BULLET):
            issues.append(LintIssue(field, "bullet_missing", '여러 줄이면 줄마다 "- " 불릿', line))
        if check_sentence and _SENTENCE_ENDING.search(strip_bullet(line).rstrip(".")):
            issues.append(LintIssue(field, "sentence", "문장 대신 명사형으로", line))
    return issues
