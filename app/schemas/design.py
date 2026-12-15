from __future__ import annotations

from pydantic import BaseModel, Field


class EquivalencePartition(BaseModel):
    id: str = Field(..., description="EP-001 형식")
    requirement_id: str
    input_name: str = Field(..., description="분할 대상 입력/조건")
    valid_classes: list[str] = Field(default_factory=list, description="유효 동등 클래스")
    invalid_classes: list[str] = Field(default_factory=list, description="무효 동등 클래스")


class BoundaryValue(BaseModel):
    id: str = Field(..., description="BV-001 형식")
    requirement_id: str
    input_name: str = Field(..., description="경계값 대상 입력/조건")
    boundary: str = Field(..., description="기준값 (예: 최소 주문금액 10,000원)")
    values: list[str] = Field(default_factory=list, description="검증 값 (경계-1, 경계, 경계+1)")
    expected: str = Field(default="", description="값별 기대 동작 요약")


class StateTransition(BaseModel):
    id: str = Field(..., description="ST-001 형식")
    requirement_id: str
    from_state: str
    event: str
    to_state: str
    expected: str = Field(default="")
    is_invalid: bool = Field(default=False, description="허용되지 않아야 하는 전이 여부")


class DecisionRule(BaseModel):
    id: str = Field(..., description="DT-001 형식")
    requirement_id: str
    conditions: list[str] = Field(default_factory=list, description="조건 조합 (예: 로그인=Y, 쿠폰 보유=N)")
    action: str = Field(..., description="해당 조합의 기대 동작")


class TestDesignResult(BaseModel):
    """TC를 쓰기 전에 만드는 테스트 설계 중간 산출물. 각 항목 ID가 TC traceability에 남는다."""

    equivalence_partitions: list[EquivalencePartition] = Field(default_factory=list)
    boundary_values: list[BoundaryValue] = Field(default_factory=list)
    state_transitions: list[StateTransition] = Field(default_factory=list)
    decision_rules: list[DecisionRule] = Field(default_factory=list)
    design_notes: list[str] = Field(default_factory=list, description="설계 시 가정/확인 필요")

    def item_ids_by_requirement(self) -> dict[str, list[tuple[str, str]]]:
        """requirement_id -> [(design_id, 설명)]"""
        result: dict[str, list[tuple[str, str]]] = {}
        for item in self.equivalence_partitions:
            result.setdefault(item.requirement_id, []).append((item.id, f"동등분할: {item.input_name}"))
        for item in self.boundary_values:
            result.setdefault(item.requirement_id, []).append((item.id, f"경계값: {item.boundary}"))
        for item in self.state_transitions:
            label = "비허용 전이" if item.is_invalid else "상태 전이"
            result.setdefault(item.requirement_id, []).append(
                (item.id, f"{label}: {item.from_state} → {item.to_state} ({item.event})")
            )
        for item in self.decision_rules:
            result.setdefault(item.requirement_id, []).append(
                (item.id, f"결정테이블: {', '.join(item.conditions)} → {item.action}")
            )
        return result
