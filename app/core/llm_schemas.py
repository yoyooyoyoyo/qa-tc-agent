"""LLM 구조화 출력용 JSON 스키마. OpenAI json_schema / Anthropic tool input_schema 양쪽에서 같이 쓴다."""
from __future__ import annotations

from typing import Any


REQUIREMENT_EXTRACTION_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "requirements": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "feature_id": {"type": "string"},
                    "feature_name": {"type": "string"},
                    "platform": {"type": "array", "items": {"type": "string"}},
                    "actor": {"type": "string"},
                    "entry_point": {"type": "string"},
                    "preconditions": {"type": "array", "items": {"type": "string"}},
                    "business_rules": {"type": "array", "items": {"type": "string"}},
                    "states": {"type": "array", "items": {"type": "string"}},
                    "dependencies": {"type": "array", "items": {"type": "string"}},
                    "open_questions": {"type": "array", "items": {"type": "string"}},
                    "source_section": {"type": "string"},
                    "source_quote": {"type": "string"},
                    "confidence": {"type": "number"},
                    "evidence": {"type": "array", "items": {"type": "string"}},
                },
                "required": [
                    "feature_id",
                    "feature_name",
                    "platform",
                    "actor",
                    "entry_point",
                    "preconditions",
                    "business_rules",
                    "states",
                    "dependencies",
                    "open_questions",
                    "source_section",
                    "source_quote",
                    "confidence",
                    "evidence",
                ],
            },
        }
    },
    "required": ["requirements"],
}


REQUIREMENT_ANALYSIS_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "analyses": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "perspective": {"type": "string"},
                    "findings": {"type": "array", "items": {"type": "string"}},
                    "risks": {"type": "array", "items": {"type": "string"}},
                    "open_questions": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["perspective", "findings", "risks", "open_questions"],
            },
        },
        "requirement_focus": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "requirement_id": {"type": "string"},
                    "is_core": {"type": "boolean"},
                    "focus_score": {"type": "integer"},
                    "focus_reason": {"type": "array", "items": {"type": "string"}},
                    "recommended_depth": {"type": "string"},
                },
                "required": [
                    "requirement_id",
                    "is_core",
                    "focus_score",
                    "focus_reason",
                    "recommended_depth",
                ],
            },
        },
        "scenario_gaps": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "requirement_id": {"type": "string"},
                    "gap_type": {"type": "string"},
                    "area": {"type": "string"},
                    "scenario": {"type": "string"},
                    "issue": {"type": "string"},
                    "missing_detail": {"type": "string"},
                    "why_it_matters": {"type": "string"},
                    "risk": {"type": "string"},
                    "question": {"type": "string"},
                    "suggested_test": {"type": "string"},
                    "severity": {"type": "string"},
                },
                "required": [
                    "requirement_id",
                    "gap_type",
                    "area",
                    "scenario",
                    "issue",
                    "missing_detail",
                    "why_it_matters",
                    "risk",
                    "question",
                    "suggested_test",
                    "severity",
                ],
            },
        },
        "gap_report": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "requirement_id": {"type": "string"},
                    "gap_type": {"type": "string"},
                    "area": {"type": "string"},
                    "scenario": {"type": "string"},
                    "issue": {"type": "string"},
                    "missing_detail": {"type": "string"},
                    "why_it_matters": {"type": "string"},
                    "risk": {"type": "string"},
                    "question": {"type": "string"},
                    "suggested_test": {"type": "string"},
                    "severity": {"type": "string"},
                },
                "required": [
                    "requirement_id",
                    "gap_type",
                    "area",
                    "scenario",
                    "issue",
                    "missing_detail",
                    "why_it_matters",
                    "risk",
                    "question",
                    "suggested_test",
                    "severity",
                ],
            },
        },
        "questions": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string"},
                    "target": {"type": "string", "enum": ["PM", "DEV"]},
                    "category": {"type": "string", "enum": ["UX", "기능", "정책", "데이터", "연동", "예외"]},
                    "requirement_id": {"type": "string"},
                    "question": {"type": "string"},
                    "why": {"type": "string"},
                    "source_quote": {"type": "string"},
                    "blocking": {"type": "boolean"},
                    "assumption": {"type": "string"},
                },
                "required": [
                    "id", "target", "category", "requirement_id", "question",
                    "why", "source_quote", "blocking", "assumption",
                ],
            },
        },
        "questions_for_pm": {"type": "array", "items": {"type": "string"}},
        "questions_for_dev": {"type": "array", "items": {"type": "string"}},
        "policy_conflicts": {"type": "array", "items": {"type": "string"}},
        "assumptions": {"type": "array", "items": {"type": "string"}},
        "inferred_test_candidates": {"type": "array", "items": {"type": "string"}},
        "contradictions": {"type": "array", "items": {"type": "string"}},
        "missing_policies": {"type": "array", "items": {"type": "string"}},
        "untestable_items": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "analyses",
        "requirement_focus",
        "scenario_gaps",
        "gap_report",
        "questions",
        "questions_for_pm",
        "questions_for_dev",
        "policy_conflicts",
        "assumptions",
        "inferred_test_candidates",
        "contradictions",
        "missing_policies",
        "untestable_items",
    ],
}


TESTCASE_GENERATION_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "testcases": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "testcase_id": {"type": "string"},
                    "requirement_id": {"type": "string"},
                    "perspective": {"type": "string"},
                    "priority": {"type": "string"},
                    "test_type": {"type": "string"},
                    "title": {"type": "string"},
                    "test_screen": {"type": "string"},
                    "preconditions": {"type": "array", "items": {"type": "string"}},
                    "steps": {"type": "array", "items": {"type": "string"}},
                    "test_data": {"type": "string"},
                    "expected_result": {"type": "string"},
                    "notes": {"type": "string"},
                    "category": {"type": "string"},
                    "severity": {"type": "string"},
                    "automation_candidate": {"type": "boolean"},
                    "related_risks": {"type": "array", "items": {"type": "string"}},
                    "traceability": {"type": "array", "items": {"type": "string"}},
                    "source_quote": {"type": "string"},
                    "source_policy": {"type": "array", "items": {"type": "string"}},
                    "related_policy": {"type": "array", "items": {"type": "string"}},
                    "generation_scope": {"type": "string"},
                    "risk_basis": {"type": "array", "items": {"type": "string"}},
                    "omit_reason": {"type": "string"},
                    "quality_warnings": {"type": "array", "items": {"type": "string"}},
                },
                "required": [
                    "testcase_id",
                    "requirement_id",
                    "perspective",
                    "priority",
                    "test_type",
                    "title",
                    "test_screen",
                    "preconditions",
                    "steps",
                    "test_data",
                    "expected_result",
                    "notes",
                    "category",
                    "severity",
                    "automation_candidate",
                    "related_risks",
                    "traceability",
                    "source_quote",
                    "source_policy",
                    "related_policy",
                    "generation_scope",
                    "risk_basis",
                    "omit_reason",
                    "quality_warnings",
                ],
            },
        }
    },
    "required": ["testcases"],
}


TEST_DESIGN_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "equivalence_partitions": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string"},
                    "requirement_id": {"type": "string"},
                    "input_name": {"type": "string"},
                    "valid_classes": {"type": "array", "items": {"type": "string"}},
                    "invalid_classes": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["id", "requirement_id", "input_name", "valid_classes", "invalid_classes"],
            },
        },
        "boundary_values": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string"},
                    "requirement_id": {"type": "string"},
                    "input_name": {"type": "string"},
                    "boundary": {"type": "string"},
                    "values": {"type": "array", "items": {"type": "string"}},
                    "expected": {"type": "string"},
                },
                "required": ["id", "requirement_id", "input_name", "boundary", "values", "expected"],
            },
        },
        "state_transitions": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string"},
                    "requirement_id": {"type": "string"},
                    "from_state": {"type": "string"},
                    "event": {"type": "string"},
                    "to_state": {"type": "string"},
                    "expected": {"type": "string"},
                    "is_invalid": {"type": "boolean"},
                },
                "required": ["id", "requirement_id", "from_state", "event", "to_state", "expected", "is_invalid"],
            },
        },
        "decision_rules": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string"},
                    "requirement_id": {"type": "string"},
                    "conditions": {"type": "array", "items": {"type": "string"}},
                    "action": {"type": "string"},
                },
                "required": ["id", "requirement_id", "conditions", "action"],
            },
        },
        "design_notes": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "equivalence_partitions",
        "boundary_values",
        "state_transitions",
        "decision_rules",
        "design_notes",
    ],
}


REVIEW_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "summary": {"type": "string"},
        "issues": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "testcase_id": {"type": "string"},
                    "issue_type": {"type": "string"},
                    "severity": {"type": "string"},
                    "detail": {"type": "string"},
                    "suggestion": {"type": "string"},
                },
                "required": ["testcase_id", "issue_type", "severity", "detail", "suggestion"],
            },
        },
        "missing_testcases": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "requirement_id": {"type": "string"},
                    "title": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["requirement_id", "title", "reason"],
            },
        },
    },
    "required": ["summary", "issues", "missing_testcases"],
}
