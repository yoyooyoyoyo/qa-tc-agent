from __future__ import annotations

from pydantic import BaseModel, Field



class ReviewIssue(BaseModel):
    testcase_id: str = Field(default="", description="대상 TC. 전체 이슈면 빈 값")
    issue_type: str = Field(
        ...,
        description="style, ungrounded_result, duplicate_intent, missing_negative, priority_mismatch, coverage_gap 등",
    )
    severity: str = Field(default="Medium", description="High, Medium, Low")
    detail: str
    suggestion: str = Field(default="")
    source: str = Field(default="llm", description="rule(규칙 검사) 또는 llm(리뷰 에이전트)")


class MissingTestCase(BaseModel):
    requirement_id: str
    title: str
    reason: str = Field(default="")


class ReviewResult(BaseModel):
    summary: str = Field(default="")
    issues: list[ReviewIssue] = Field(default_factory=list)
    missing_testcases: list[MissingTestCase] = Field(default_factory=list)


class CoverageItem(BaseModel):
    item_type: str = Field(..., description="business_rule 또는 design")
    requirement_id: str
    item_id: str
    description: str
    covered_by: list[str] = Field(default_factory=list, description="커버하는 TC ID")

    @property
    def covered(self) -> bool:
        return bool(self.covered_by)


class RequirementCoverage(BaseModel):
    requirement_id: str
    feature_name: str = ""
    testcase_count: int = 0
    rules_total: int = 0
    rules_covered: int = 0
    design_total: int = 0
    design_covered: int = 0


class CoverageReport(BaseModel):
    coverage_rate: float = Field(default=0.0, description="커버된 항목 / 전체 항목 (0~1)")
    requirements: list[RequirementCoverage] = Field(default_factory=list)
    items: list[CoverageItem] = Field(default_factory=list)
    requirements_without_tc: list[str] = Field(default_factory=list)

    @property
    def uncovered(self) -> list[CoverageItem]:
        return [item for item in self.items if not item.covered_by]
