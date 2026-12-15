"""LLM_PROVIDER=mock 일 때 쓰는 규칙 기반 생성 로직. API 키 없이 파이프라인 구조를 확인하기 위한 용도다."""
from __future__ import annotations

import re
from typing import Any

from app.schemas.requirement import Requirement


_SECTION_HEADING = re.compile(r"^#{2,3}\s+(?:\d+[\.\)]\s*)?(.+)$")
_SKIP_SECTIONS = ("개요", "목적", "배경", "변경 이력", "미정", "참고")
_ENTRY_PATTERN = re.compile(r"진입\s*경로\s*[:：]\s*(.+)")


def _rule_based_requirement_extraction(document_text: str) -> list[dict[str, Any]]:
    """마크다운 섹션(##)이 있으면 섹션 = 기능, 섹션 안 항목 = 규칙으로 추출한다."""
    sections = _split_sections(document_text)
    if len(sections) >= 2:
        return _section_based_extraction(document_text, sections)
    return _line_based_extraction(document_text)


def _split_sections(document_text: str) -> list[tuple[str, list[str]]]:
    sections: list[tuple[str, list[str]]] = []
    for raw in document_text.splitlines():
        line = raw.strip()
        heading = _SECTION_HEADING.match(line)
        if heading:
            sections.append((heading.group(1).strip(), []))
        elif sections and line and not line.startswith(">"):
            sections[-1][1].append(re.sub(r"^[\-\*]\s+", "", line))
    return sections


def _section_based_extraction(document_text: str, sections: list[tuple[str, list[str]]]) -> list[dict[str, Any]]:
    platforms = _detect_platforms(document_text)
    entry_match = _ENTRY_PATTERN.search(document_text)
    entry_point = entry_match.group(1).strip() if entry_match else ""
    open_questions = [
        line for title, lines in sections if any(k in title for k in ("미정", "확인")) for line in lines
    ]

    requirements: list[dict[str, Any]] = []
    for title, lines in sections:
        if not lines or any(k in title for k in _SKIP_SECTIONS):
            continue
        idx = len(requirements) + 1
        requirements.append(
            {
                "feature_id": f"REQ-{idx:03d}",
                "feature_name": title,
                "platform": platforms,
                "actor": "어드민" if "어드민" in " ".join(lines) and "연동" not in title else "사용자",
                "entry_point": entry_point,
                "preconditions": [line for line in lines if "로그인" in line][:2],
                "business_rules": lines[:10],
                "states": _extract_states(lines)[:5],
                "dependencies": _extract_dependencies(lines)[:5],
                "open_questions": open_questions or ["세부 정책/예외 케이스 추가 확인 필요"],
                "source_section": title,
                "source_quote": lines[0],
                "confidence": 0.6,
                "evidence": lines[:3],
            }
        )
    return requirements or _line_based_extraction(document_text)


def _line_based_extraction(document_text: str) -> list[dict[str, Any]]:
    cleaned_lines = [_clean_line(line) for line in document_text.splitlines()]
    lines = [line for line in cleaned_lines if line]

    feature_candidates = _extract_feature_candidates(lines)
    platforms = _detect_platforms(document_text)
    business_rules = _extract_business_rules(lines)
    states = _extract_states(lines)
    dependencies = _extract_dependencies(lines)

    if not feature_candidates:
        feature_candidates = ["문서 전체 기능"]

    requirements: list[dict[str, Any]] = []
    for idx, feature_name in enumerate(feature_candidates[:8], start=1):
        requirements.append(
            {
                "feature_id": f"REQ-{idx:03d}",
                "feature_name": feature_name,
                "platform": platforms,
                "actor": "사용자",
                "entry_point": "",
                "preconditions": [],
                "business_rules": business_rules[:5],
                "states": states[:5],
                "dependencies": dependencies[:5],
                "open_questions": ["세부 정책/예외 케이스 추가 확인 필요"],
                "source_section": feature_name,
                "source_quote": feature_name,
                "confidence": 0.55,
                "evidence": [feature_name],
            }
        )

    return requirements


def _clean_line(line: str) -> str:
    line = re.sub(r"\s+", " ", line).strip()
    return line


def _extract_feature_candidates(lines: list[str]) -> list[str]:
    candidates: list[str] = []

    for line in lines:
        normalized = re.sub(r"^[\-\*\d\.\)\s]+", "", line).strip()

        if not normalized:
            continue

        if len(normalized) > 60:
            continue

        if "\t" in normalized or "|" in normalized:
            continue

        if normalized.lower().startswith("[page"):
            continue

        if normalized.lower().startswith("[sheet:"):
            continue

        candidates.append(normalized)

    unique: list[str] = []
    seen: set[str] = set()

    for item in candidates:
        if item in seen:
            continue
        seen.add(item)
        unique.append(item)

    return unique[:10]


def _detect_platforms(text: str) -> list[str]:
    upper_text = text.upper()
    platforms: list[str] = []

    mappings = {
        "WEB": ["WEB", "웹"],
        "APP": ["APP", "앱", "모바일"],
        "ADMIN": ["ADMIN", "어드민", "관리자"],
        "CMS": ["CMS"],
        "CRM": ["CRM"],
    }

    for platform, keywords in mappings.items():
        if any(keyword in upper_text or keyword in text for keyword in keywords):
            platforms.append(platform)

    return platforms


def _extract_business_rules(lines: list[str]) -> list[str]:
    keywords = ["필수", "불가", "가능", "노출", "제한", "예외", "오류", "중복", "저장", "수정", "삭제"]
    matched: list[str] = []

    for line in lines:
        if any(keyword in line for keyword in keywords):
            matched.append(line)

    return matched[:10]


def _rule_based_requirement_analysis(
    requirements: list[Requirement],
) -> dict[str, Any]:
    all_open_questions = []
    dependency_risks = []
    state_risks = []
    requirement_focus = []
    scenario_gaps = []

    for requirement in requirements:
        all_open_questions.extend(requirement.open_questions)
        requirement_focus.append(_build_requirement_focus(requirement))
        scenario_gaps.extend(_build_scenario_gaps(requirement))

        if requirement.dependencies:
            dependency_risks.append(
                f"{requirement.feature_id} {requirement.feature_name}: 의존 요소 연동 확인 필요"
            )

        if requirement.states:
            state_risks.append(
                f"{requirement.feature_id} {requirement.feature_name}: 상태별 전이/표시 확인 필요"
            )

    return {
        "analyses": [
            {
                "perspective": "PM",
                "findings": ["요구사항별 정책과 노출 조건을 테스트 기준으로 검토 필요"],
                "risks": ["세부 정책이 부족하면 기대 결과가 추상화될 수 있음"],
                "open_questions": _dedupe(all_open_questions),
            },
            {
                "perspective": "DEV",
                "findings": ["API, 상태값, 데이터 의존성을 테스트 데이터로 명시 필요"],
                "risks": dependency_risks,
                "open_questions": [],
            },
            {
                "perspective": "QA",
                "findings": ["정상, 예외, 상태 전이 케이스를 분리해 작성 필요"],
                "risks": state_risks,
                "open_questions": [],
            },
        ],
        "requirement_focus": requirement_focus,
        "scenario_gaps": scenario_gaps,
        "gap_report": scenario_gaps,
        "questions": (questions := _build_questions(requirements)),
        "questions_for_pm": _dedupe(
            [gap["question"] for gap in scenario_gaps if gap.get("question")]
            + [q["question"] for q in questions if q["target"] == "PM"]
        ),
        "questions_for_dev": _dedupe([q["question"] for q in questions if q["target"] == "DEV"]),
        "policy_conflicts": [],
        "assumptions": _build_assumptions(scenario_gaps),
        "inferred_test_candidates": _dedupe(
            [gap["suggested_test"] for gap in scenario_gaps if gap.get("suggested_test")]
        ),
        "contradictions": [],
        "missing_policies": _dedupe(all_open_questions),
        "untestable_items": [],
    }


def _build_assumptions(scenario_gaps: list[dict[str, Any]]) -> list[str]:
    assumptions: list[str] = []
    for gap in scenario_gaps:
        gap_type = gap.get("gap_type", "")
        area = gap.get("area", "")
        if gap_type:
            assumptions.append(f"{area or '해당 영역'}의 {gap_type}은 확인 전까지 추론 기반으로만 다룸")
    return _dedupe(assumptions)


def _build_scenario_gaps(requirement: Requirement) -> list[dict[str, Any]]:
    gaps: list[dict[str, Any]] = []
    text = " ".join(
        [
            requirement.feature_name,
            " ".join(requirement.business_rules),
            " ".join(requirement.states),
            " ".join(requirement.dependencies),
        ]
    )

    if requirement.states and not any(keyword in text for keyword in ["실패", "취소", "재시도", "롤백"]):
        gaps.append(
            {
                "requirement_id": requirement.feature_id,
                "gap_type": "missing_state_transition",
                "area": requirement.feature_name,
                "scenario": "상태 전이 중 실패 또는 취소가 발생하는 경우",
                "issue": "실패/취소/재시도 상태 전이 기준이 없음",
                "missing_detail": "실패/취소/재시도 시 상태 전이와 화면 표시 기준이 명확하지 않음",
                "why_it_matters": "상태 기준이 없으면 화면과 백엔드 상태가 다르게 보일 수 있음",
                "risk": "사용자 화면 상태와 백엔드 상태가 불일치할 수 있음",
                "question": "각 상태에서 실패/취소/재시도 시 최종 상태와 사용자 안내 문구는 무엇인가?",
                "suggested_test": "상태 전이 중 실패/취소/재시도 발생 시 목록/상세 상태와 안내 문구 확인",
                "severity": "High",
            }
        )

    if requirement.dependencies:
        gaps.append(
            {
                "requirement_id": requirement.feature_id,
                "gap_type": "missing_exception_handling",
                "area": requirement.feature_name,
                "scenario": "외부 API 또는 서버 연동이 실패하거나 지연되는 경우",
                "issue": "연동 실패/지연 시 처리 기준이 없음",
                "missing_detail": "연동 실패, timeout, 지연 응답에 대한 사용자 안내와 재시도 정책이 부족함",
                "why_it_matters": "사용자가 처리 결과를 알 수 없으면 중복 요청이나 운영 문의가 발생할 수 있음",
                "risk": "처리 결과를 사용자가 알 수 없거나 중복 요청이 발생할 수 있음",
                "question": "연동 실패/지연 시 화면 표시, 재시도 가능 여부, 데이터 저장 기준은 무엇인가?",
                "suggested_test": "외부 API timeout 또는 실패 응답 시 화면 안내, 재시도, 저장 데이터 정합성 확인",
                "severity": "High",
            }
        )

    if any(keyword in text for keyword in ["과금", "결제", "금액", "환불", "지원금", "쿠폰"]):
        gaps.append(
            {
                "requirement_id": requirement.feature_id,
                "gap_type": "missing_cancel_or_rollback",
                "area": requirement.feature_name,
                "scenario": "금액 또는 과금 처리 후 취소/실패가 발생하는 경우",
                "issue": "과금 후 취소/실패/롤백 기준이 없음",
                "missing_detail": "취소/실패/재처리 시 과금, 환불, 금액 정합성 기준이 명확하지 않음",
                "why_it_matters": "금액 정합성 오류는 사용자 클레임과 정산 문제로 이어질 수 있음",
                "risk": "과금 오류 또는 사용자 클레임으로 이어질 수 있음",
                "question": "처리 실패 또는 취소 시 과금/환불/금액 재계산 기준은 무엇인가?",
                "suggested_test": "과금 처리 후 실패/취소 발생 시 금액, 환불, 이력, 화면 상태 정합성 확인",
                "severity": "High",
            }
        )

    return gaps


def _build_requirement_focus(requirement: Requirement) -> dict[str, Any]:
    text = " ".join(
        [
            requirement.feature_name,
            requirement.actor,
            requirement.entry_point,
            " ".join(requirement.business_rules),
            " ".join(requirement.states),
            " ".join(requirement.dependencies),
        ]
    )
    focus_reason: list[str] = []
    score = 20

    criteria = [
        ("business", ["저장", "수정", "삭제", "결제", "예약", "취소", "로그인", "발송", "확정"]),
        ("state", ["상태", "대기", "완료", "실패", "성공", "전이", "확정", "취소"]),
        ("api", ["api", "서버", "db", "백엔드", "연동", "배치", "어드민"]),
        ("auth", ["권한", "인증", "개인정보", "동의"]),
        ("money", ["과금", "금액", "결제", "부가세", "환불", "지원금", "쿠폰"]),
    ]

    lowered = text.lower()
    for reason, keywords in criteria:
        if any(keyword.lower() in lowered for keyword in keywords):
            focus_reason.append(reason)
            score += 15

    if requirement.states:
        score += 10
    if requirement.dependencies:
        score += 10

    score = min(score, 100)
    is_core = score >= 50

    return {
        "requirement_id": requirement.feature_id,
        "is_core": is_core,
        "focus_score": score,
        "focus_reason": focus_reason or ["low-impact-ui"],
        "recommended_depth": "deep" if is_core else "smoke",
    }


def _extract_states(lines: list[str]) -> list[str]:
    keywords = ["상태", "대기", "완료", "취소", "실패", "성공", "예약확정", "적용가능", "적용불가"]
    matched: list[str] = []

    for line in lines:
        if any(keyword in line for keyword in keywords):
            matched.append(line)

    return matched[:10]


def _extract_dependencies(lines: list[str]) -> list[str]:
    keywords = ["API", "서버", "DB", "백엔드", "프론트", "배치", "어드민", "외부", "연동"]
    matched: list[str] = []

    for line in lines:
        if any(keyword.lower() in line.lower() for keyword in keywords):
            matched.append(line)

    return matched[:10]


def _rule_based_testcase_generation(
    requirements: list[Requirement],
    perspectives: list[str],
    test_design: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    testcases: list[dict[str, Any]] = []
    counter = 1

    for requirement in requirements:
        for perspective in perspectives:
            perspective_upper = perspective.upper()
            focus = _build_requirement_focus(requirement)
            testcases.append(
                {
                    "testcase_id": f"TC-{counter:03d}",
                    "requirement_id": requirement.feature_id,
                    "perspective": perspective_upper,
                    "priority": _guess_priority(requirement, perspective_upper),
                    "test_type": _guess_test_type(requirement, perspective_upper),
                    "title": _build_testcase_title(requirement, perspective_upper),
                    "test_screen": _build_test_screen(requirement),
                    "preconditions": requirement.preconditions,
                    "steps": _build_test_steps(requirement, perspective_upper),
                    "test_data": _build_test_data(requirement),
                    "expected_result": _build_expected_result(requirement, perspective_upper),
                    "notes": _build_notes(requirement),
                    "category": _guess_category(requirement, perspective_upper),
                    "severity": _guess_severity(requirement),
                    "automation_candidate": perspective_upper in {"DEV", "QA"},
                    "related_risks": _build_related_risks(requirement, perspective_upper),
                    "traceability": _build_traceability(requirement),
                    "source_quote": requirement.source_quote,
                    "source_policy": [],
                    "related_policy": [],
                    "generation_scope": "core-deep" if focus["is_core"] else "smoke-only",
                    "risk_basis": focus["focus_reason"],
                    "omit_reason": "" if focus["is_core"] else "비핵심 기능으로 판단되어 smoke 범위로 축약 생성",
                    "quality_warnings": [],
                }
            )
            counter += 1

    testcases.extend(_design_based_testcases(requirements, test_design, counter))
    return testcases


def _guess_priority(requirement: Requirement, perspective: str) -> str:
    high_keywords = ["결제", "로그인", "예약", "삭제", "권한", "인증", "오류"]
    text = f"{requirement.feature_name} {' '.join(requirement.business_rules)}"

    if perspective == "QA" or any(keyword in text for keyword in high_keywords):
        return "High"

    return "Medium"


def _guess_test_type(requirement: Requirement, perspective: str) -> str:
    if perspective == "DEV" and requirement.dependencies:
        return "Integration"

    if perspective == "PM":
        return "Policy"

    if requirement.states:
        return "State"

    return "Functional"


def _guess_category(requirement: Requirement, perspective: str) -> str:
    if perspective == "PM":
        return "정책"

    if "권한" in requirement.feature_name or any("권한" in rule for rule in requirement.business_rules):
        return "권한"

    if requirement.states:
        return "상태전이"

    if requirement.dependencies and perspective == "DEV":
        return "API"

    return "정상/예외"


def _guess_severity(requirement: Requirement) -> str:
    critical_keywords = ["결제", "인증", "권한", "삭제"]
    major_keywords = ["로그인", "예약", "저장", "수정", "오류"]
    text = f"{requirement.feature_name} {' '.join(requirement.business_rules)}"

    if any(keyword in text for keyword in critical_keywords):
        return "Critical"

    if any(keyword in text for keyword in major_keywords):
        return "Major"

    return "Medium"


def _build_testcase_title(requirement: Requirement, perspective: str) -> str:
    suffix_by_perspective = {
        "PM": "정책 노출 조건 확인",
        "DEV": "의존 데이터 연동 확인",
        "QA": "정상/예외 시나리오 확인",
    }
    suffix = suffix_by_perspective.get(perspective, "동작 확인")
    return f"{requirement.feature_name} - {suffix}"


def _build_test_screen(requirement: Requirement) -> str:
    if requirement.entry_point:
        return requirement.entry_point

    if requirement.source_section:
        return requirement.source_section

    return requirement.feature_name


def _build_test_steps(requirement: Requirement, perspective: str) -> list[str]:
    steps = []

    if requirement.entry_point:
        steps.append(f"{requirement.entry_point} 진입")
    else:
        steps.append(f"{requirement.feature_name} 화면 진입")

    if perspective == "PM":
        steps.append("노출/정책/문구 조건 확인")
    elif perspective == "DEV":
        steps.append("API/상태값/데이터 의존 조건 준비")
    else:
        steps.append("정상/예외 시나리오 수행")

    steps.append("화면/응답/상태 변경 결과 확인")
    return steps


def _build_test_data(requirement: Requirement) -> str:
    parts = []

    if requirement.states:
        parts.append(f"states={', '.join(requirement.states)}")

    if requirement.dependencies:
        parts.append(f"dependencies={', '.join(requirement.dependencies)}")

    return " | ".join(parts)


def _build_expected_result(requirement: Requirement, perspective: str) -> str:
    if requirement.business_rules:
        return "\n".join(f"{rule.lstrip('- ').rstrip('.')} 확인" for rule in requirement.business_rules[:3])

    if perspective == "DEV" and requirement.dependencies:
        return "의존 요소 연동 후 응답/상태값 반영 확인"

    return f"{requirement.feature_name} 기대 결과 확인 필요"


def _build_notes(requirement: Requirement) -> str:
    if requirement.open_questions:
        return "확인 필요: " + " / ".join(requirement.open_questions)

    return ""


def _build_related_risks(requirement: Requirement, perspective: str) -> list[str]:
    risks = []

    if requirement.dependencies:
        risks.append("의존 API/데이터 불일치 리스크")

    if requirement.states:
        risks.append("상태값별 노출/처리 누락 리스크")

    if perspective == "PM" and requirement.open_questions:
        risks.append("정책 미확정으로 기대 결과가 변경될 리스크")

    return risks


def _build_traceability(requirement: Requirement) -> list[str]:
    values = [requirement.feature_id]
    values.extend(requirement.evidence[:3])
    return _dedupe(values)


def _dedupe(values: list[str]) -> list[str]:
    deduped: list[str] = []
    seen: set[str] = set()

    for value in values:
        if not value or value in seen:
            continue
        seen.add(value)
        deduped.append(value)

    return deduped


# ──────────────────────────────────────────────────────────────────────
# 테스트 설계 (동등분할 / 경계값 / 상태전이 / 결정테이블) - mock
# ──────────────────────────────────────────────────────────────────────

_NUMBER_PATTERN = re.compile(r"(\d{1,3}(?:,\d{3})+|\d+)\s*(원|개|명|일|회|장|%|시간|분)")
_STATE_ARROW_PATTERN = re.compile(r"([가-힣A-Za-z0-9]+)\s*(?:→|->|>)\s*([가-힣A-Za-z0-9]+)")


def _rule_based_test_design(requirements: list[Requirement]) -> dict[str, Any]:
    partitions: list[dict[str, Any]] = []
    boundaries: list[dict[str, Any]] = []
    transitions: list[dict[str, Any]] = []
    decisions: list[dict[str, Any]] = []
    notes: list[str] = []

    for requirement in requirements:
        rules = requirement.business_rules

        for rule in rules:
            for raw_number, unit in _NUMBER_PATTERN.findall(rule):
                value = int(raw_number.replace(",", ""))
                if value <= 0:
                    continue
                boundaries.append(
                    {
                        "id": f"BV-{len(boundaries) + 1:03d}",
                        "requirement_id": requirement.feature_id,
                        "input_name": _short(rule),
                        "boundary": f"{raw_number}{unit}",
                        "values": [
                            f"{value - 1:,}{unit}",
                            f"{value:,}{unit}",
                            f"{value + 1:,}{unit}",
                        ],
                        "expected": "경계값 기준 허용/불가 분기 확인 (기획서 기준 이상/초과 여부 확인 필요)",
                    }
                )

            if any(keyword in rule for keyword in ["만 ", "만 ", "가능", "불가", "제한"]):
                partitions.append(
                    {
                        "id": f"EP-{len(partitions) + 1:03d}",
                        "requirement_id": requirement.feature_id,
                        "input_name": _short(rule),
                        "valid_classes": [f"{_short(rule)} 조건 충족"],
                        "invalid_classes": [f"{_short(rule)} 조건 미충족"],
                    }
                )

        condition_rules = [rule for rule in rules if any(k in rule for k in ["가능", "불가", "노출", "제한"])]
        if len(condition_rules) >= 2:
            first, second = condition_rules[:2]
            for a_ok in (True, False):
                for b_ok in (True, False):
                    decisions.append(
                        {
                            "id": f"DT-{len(decisions) + 1:03d}",
                            "requirement_id": requirement.feature_id,
                            "conditions": [
                                f"{_short(first)}={'Y' if a_ok else 'N'}",
                                f"{_short(second)}={'Y' if b_ok else 'N'}",
                            ],
                            "action": "기능 허용" if a_ok and b_ok else "기능 제한 및 안내 문구 확인 필요",
                        }
                    )

        state_names = _extract_state_names(requirement.states + rules)
        for from_state, to_state in zip(state_names, state_names[1:]):
            transitions.append(
                {
                    "id": f"ST-{len(transitions) + 1:03d}",
                    "requirement_id": requirement.feature_id,
                    "from_state": from_state,
                    "event": "상태 변경 이벤트",
                    "to_state": to_state,
                    "expected": f"{to_state} 상태 표시 확인",
                    "is_invalid": False,
                }
            )
        if len(state_names) >= 2:
            transitions.append(
                {
                    "id": f"ST-{len(transitions) + 1:03d}",
                    "requirement_id": requirement.feature_id,
                    "from_state": state_names[-1],
                    "event": "이전 상태로 되돌리기 시도",
                    "to_state": state_names[0],
                    "expected": "비허용 전이 차단 확인",
                    "is_invalid": True,
                }
            )

    if not (partitions or boundaries or transitions or decisions):
        notes.append("기획서에서 수치/상태/조건을 찾지 못해 설계 항목을 만들지 못함. 확인 필요")
    notes.append("mock 설계는 규칙 기반 추정이므로 경계 포함 여부(이상/초과)는 기획서 기준 확인 필요")

    return {
        "equivalence_partitions": partitions,
        "boundary_values": boundaries,
        "state_transitions": transitions,
        "decision_rules": decisions,
        "design_notes": notes,
    }


def _extract_state_names(lines: list[str]) -> list[str]:
    """'미사용 → 사용완료 → 사용취소' 같은 상태 흐름 표기에서 상태 이름을 순서대로 뽑는다."""
    names: list[str] = []
    for line in lines:
        if not _STATE_ARROW_PATTERN.search(line):
            continue
        body = line.split(":", 1)[-1]
        for part in re.split(r"\s*(?:→|->)\s*", body):
            name = part.strip().split()[-1] if part.strip() else ""
            if name and name not in names:
                names.append(name)
    return names[:6]


def _short(text: str, limit: int = 30) -> str:
    cleaned = re.sub(r"^[\-\*\d\.\)\s]+", "", text).strip().rstrip(".")
    return cleaned if len(cleaned) <= limit else cleaned[: limit - 1] + "…"


def _design_based_testcases(
    requirements: list[Requirement],
    test_design: dict[str, Any] | None,
    start_counter: int,
) -> list[dict[str, Any]]:
    if not test_design:
        return []

    requirement_by_id = {requirement.feature_id: requirement for requirement in requirements}
    testcases: list[dict[str, Any]] = []
    counter = start_counter

    def base(requirement_id: str, design_id: str) -> dict[str, Any]:
        requirement = requirement_by_id.get(requirement_id)
        screen = _build_test_screen(requirement) if requirement else ""
        entry = f"{requirement.entry_point} 진입" if requirement and requirement.entry_point else "대상 화면 진입"
        return {
            "requirement_id": requirement_id,
            "perspective": "QA",
            "priority": "High",
            "test_type": "Design",
            "test_screen": screen,
            "steps": [entry],
            "test_data": "",
            "notes": "",
            "severity": "Major",
            "automation_candidate": True,
            "related_risks": [],
            "traceability": [requirement_id, design_id],
            "source_quote": requirement.source_quote if requirement else "",
            "source_policy": [],
            "related_policy": [],
            "generation_scope": "core-deep",
            "risk_basis": ["design"],
            "omit_reason": "",
            "quality_warnings": [],
        }

    for item in test_design.get("boundary_values", []):
        for value in item.get("values", []):
            tc = base(item["requirement_id"], item["id"])
            tc.update(
                {
                    "testcase_id": f"TC-{counter:03d}",
                    "title": f"[{item['id']}] {item['boundary']} 경계 {value} 확인",
                    "category": "경계값",
                    "preconditions": [f"{item['input_name']}", f"입력값 {value}"],
                    "steps": tc["steps"] + [f"{value} 조건으로 기능 실행"],
                    "expected_result": f"{value} 기준 허용/불가 분기 확인 필요",
                    "notes": "확인 필요: 경계 포함 여부(이상/초과)",
                }
            )
            testcases.append(tc)
            counter += 1

    for item in test_design.get("state_transitions", []):
        tc = base(item["requirement_id"], item["id"])
        tc.update(
            {
                "testcase_id": f"TC-{counter:03d}",
                "title": f"[{item['id']}] {item['from_state']}→{item['to_state']} 전이 {'차단 ' if item.get('is_invalid') else ''}확인",
                "category": "상태전이",
                "preconditions": [f"{item['from_state']} 상태 데이터"],
                "steps": tc["steps"] + [f"{item['event']} 실행"],
                "expected_result": item.get("expected") or f"{item['to_state']} 상태 표시 확인",
            }
        )
        testcases.append(tc)
        counter += 1

    for item in test_design.get("decision_rules", []):
        tc = base(item["requirement_id"], item["id"])
        tc.update(
            {
                "testcase_id": f"TC-{counter:03d}",
                "title": f"[{item['id']}] 조건 조합별 동작 확인",
                "category": "결정테이블",
                "preconditions": list(item.get("conditions", [])),
                "steps": tc["steps"] + ["조건 조합 상태에서 기능 실행"],
                "expected_result": f"{item['action']}".rstrip() + ("" if item["action"].endswith("확인") or item["action"].endswith("확인 필요") else " 확인"),
            }
        )
        testcases.append(tc)
        counter += 1

    for item in test_design.get("equivalence_partitions", []):
        for label, classes in (("유효", item.get("valid_classes", [])), ("무효", item.get("invalid_classes", []))):
            for cls in classes[:1]:
                tc = base(item["requirement_id"], item["id"])
                tc.update(
                    {
                        "testcase_id": f"TC-{counter:03d}",
                        "title": f"[{item['id']}] {label} 클래스 동작 확인",
                        "category": "정상" if label == "유효" else "예외",
                        "preconditions": [cls],
                        "steps": tc["steps"] + ["기능 실행"],
                        "expected_result": f"{item['input_name']} 기능 허용 확인" if label == "유효" else f"{item['input_name']} 제한 및 안내 문구 노출 확인",
                        "priority": "High" if label == "무효" else "Medium",
                    }
                )
                testcases.append(tc)
                counter += 1

    return testcases


# ──────────────────────────────────────────────────────────────────────
# 리뷰 - mock (LLM 리뷰 없이 간단한 휴리스틱만)
# ──────────────────────────────────────────────────────────────────────


def _rule_based_review(testcases: list[dict[str, Any]] | list[Any]) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    has_negative: dict[str, bool] = {}

    for tc in testcases:
        data = tc if isinstance(tc, dict) else tc.model_dump()
        rid = data.get("requirement_id", "")
        if data.get("category") in {"예외", "경계값", "결정테이블"} or "미노출" in data.get("expected_result", ""):
            has_negative[rid] = True
        else:
            has_negative.setdefault(rid, False)

    missing = [
        {
            "requirement_id": rid,
            "title": "조건 미충족/실패 케이스 확인",
            "reason": "해당 요구사항에 예외·부정 케이스가 없음",
        }
        for rid, ok in has_negative.items()
        if not ok
    ]

    return {
        "summary": f"mock 리뷰: TC {len(testcases)}건 검토, 부정 케이스 누락 요구사항 {len(missing)}건",
        "issues": issues,
        "missing_testcases": missing,
    }


# ──────────────────────────────────────────────────────────────────────
# QA 질문 (PM / DEV) - mock 휴리스틱. 실제 모델은 qa_question_checklist 기준으로 판단한다.
# ──────────────────────────────────────────────────────────────────────

_COMPARATORS = ("이상", "이하", "초과", "미만")
_BOUNDARY_UNITS = ("원", "%", "일", "시간", "분")
_DISPLAY_TARGETS = ("버튼", "영역", "배너", "목록", "탭", "뱃지", "배지")


def _best_requirement(text: str, requirements: list[Requirement]) -> Requirement:
    """미정 사항처럼 문서 끝에 따로 적힌 내용을 가장 관련 있는 요구사항에 붙인다."""
    tokens = set(re.findall(r"[가-힣A-Za-z0-9]{2,}", text))

    def score(req: Requirement) -> int:
        body = " ".join([req.feature_name, *req.business_rules, *req.states])
        return sum(1 for token in tokens if token in body)

    return max(requirements, key=score)


def _build_questions(requirements: list[Requirement]) -> list[dict[str, Any]]:
    questions: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(req: Requirement, target: str, category: str, question: str, why: str, quote: str, blocking: bool, assumption: str) -> None:
        if question in seen:
            return
        seen.add(question)
        questions.append(
            {
                "id": "",
                "target": target,
                "category": category,
                "requirement_id": req.feature_id,
                "question": question,
                "why": why,
                "source_quote": quote,
                "blocking": blocking,
                "assumption": assumption,
            }
        )

    open_items = _dedupe([q for req in requirements for q in req.open_questions if "추가 확인 필요" not in q])
    for item in open_items:
        add(_best_requirement(item, requirements), "PM", "정책", f"'{_short(item, 40)}' 확정되었나요? 확정 내용을 알려주세요.",
            "미정 항목은 기대 결과를 정할 수 없음", item, True, "현재 기획서 기준으로 작성하고 확인 필요 표기")

    for req in requirements:
        rules = req.business_rules
        text = " ".join(rules)
        asked_concurrency = False

        for rule in rules:
            units = [unit for _, unit in _NUMBER_PATTERN.findall(rule)]
            if any(u in _BOUNDARY_UNITS for u in units) and not any(c in rule for c in _COMPARATORS) and "최대" not in rule:
                add(req, "PM", "정책", f"'{_short(rule, 40)}'의 기준값은 포함인가요(이상/이하), 미포함인가요(초과/미만)?",
                    "경계값 TC의 기대 결과가 달라짐", rule, True, "기준값 포함으로 가정")
            if "최대" in rule and _NUMBER_PATTERN.search(rule):
                add(req, "PM", "정책", f"'{_short(rule, 40)}' 초과 시 최대값으로 자르나요, 적용 불가인가요?",
                    "최대값 초과 경계 TC의 기대 결과가 달라짐", rule, True, "최대값으로 잘라 적용으로 가정")
            if "로그인" in rule and ("이동" in rule or "화면" in rule):
                add(req, "PM", "UX", "로그인 완료 후 원래 화면으로 돌아오나요? 하려던 동작(예: 받기)도 이어서 실행되나요?",
                    "흐름이 끊기면 사용자가 같은 동작을 다시 해야 함", rule, False, "원래 화면 복귀, 동작은 재실행 필요로 가정")
            if "선착순" in rule or "소진" in rule:
                add(req, "PM", "UX", f"'{_short(rule, 40)}' 이후 버튼은 숨기나요, '소진' 비활성으로 보여주나요?",
                    "소진 후 화면의 기대 결과가 달라짐", rule, False, "비활성 '소진' 노출로 가정")
            if not asked_concurrency and "어드민" not in rule and any(k in rule for k in ("선착순", "수량", "1인", "1회")):
                asked_concurrency = True
                add(req, "DEV", "데이터", f"{req.feature_name}: 동시 요청(연타·마지막 수량 경쟁) 시 초과 발급·중복 처리를 서버에서 막나요?",
                    "동시성 결함은 화면 테스트만으로 잡기 어려움", rule, False, "서버에서 차단으로 가정, 동시 요청 TC 추가")
            if "실패" in rule and ("API" in rule or "토스트" in rule):
                add(req, "DEV", "연동", "API 실패와 timeout을 구분하나요? 에러 코드별 화면 처리가 정해져 있나요?",
                    "실패 유형별 TC 범위가 달라짐", rule, False, "모든 실패를 같은 토스트로 처리한다고 가정")
            if "어드민" in rule:
                add(req, "DEV", "연동", "어드민에서 설정을 바꾸면 사용자 화면에 즉시 반영되나요(캐시·배치 여부)?",
                    "반영 시점에 따라 확인 시점과 TC 기대 결과가 달라짐", rule, False, "즉시 반영으로 가정")

        display_rules = [r for r in rules if "노출" in r and any(t in r for t in _DISPLAY_TARGETS)]
        if display_rules and not any(k in text for k in ("없을 때", "없는 경우", "빈 상태", "0건")):
            add(req, "PM", "UX", f"{req.feature_name}: 받을 수 있는 쿠폰·데이터가 하나도 없을 때 영역을 숨기나요, 안내 문구를 보여주나요?",
                "빈 상태 화면의 기대 결과가 없음", display_rules[0], False, "영역 미노출로 가정")

        cancel_rules = [r for r in rules if "취소" in r]
        if cancel_rules and _extract_state_names(rules + req.states):
            add(req, "PM", "정책", f"{req.feature_name}: 취소로 상태가 돌아간 뒤 유효기간·사용 조건은 원래 기준을 따르나요?",
                "되돌아간 상태의 기대 결과가 없음", cancel_rules[0], True, "원래 기준 유지로 가정")

    return questions
