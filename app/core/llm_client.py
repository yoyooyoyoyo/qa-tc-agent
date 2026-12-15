"""LLM 호출 계층.

모든 단계는 "프롬프트 문자열 → JSON(dict 또는 JSON 문자열)" 계약만 지킨다.
- mock      : 규칙 기반. API 키 없이 파이프라인 구조 확인용 (기본값)
- anthropic : Claude Messages API. tool use로 JSON 스키마를 강제하고, 정책 블록은 prompt caching
- openai    : OpenAI Responses API. json_schema strict 모드
- external  : 다른 사내 LLM 게이트웨이를 붙일 때 쓰는 뼈대
"""
from __future__ import annotations

import logging
import os
from abc import ABC, abstractmethod
from typing import Any

import requests

from app.core.llm_schemas import (
    REQUIREMENT_ANALYSIS_JSON_SCHEMA,
    REQUIREMENT_EXTRACTION_JSON_SCHEMA,
    REVIEW_JSON_SCHEMA,
    TEST_DESIGN_JSON_SCHEMA,
    TESTCASE_GENERATION_JSON_SCHEMA,
)
from app.core.mock_rules import (
    _rule_based_requirement_analysis,
    _rule_based_requirement_extraction,
    _rule_based_review,
    _rule_based_test_design,
    _rule_based_testcase_generation,
)
from app.prompts.common import split_cacheable_prefix
from app.schemas.requirement import Requirement

logger = logging.getLogger(__name__)


# 단계별 역할(system)과 출력 스키마. 프로바이더가 달라도 같은 계약을 쓴다.
STAGES: dict[str, dict[str, Any]] = {
    "extract": {
        "name": "requirement_extraction_result",
        "description": "기획서에서 추출한 테스트 가능한 요구사항 목록을 기록한다.",
        "system": "너는 기획자, 개발자, QA 관점으로 기획서를 분석하는 요구사항 추출 에이전트다. 반드시 JSON 스키마를 준수한다.",
        "schema": REQUIREMENT_EXTRACTION_JSON_SCHEMA,
    },
    "analyze": {
        "name": "requirement_analysis_result",
        "description": "요구사항 분석 결과(관점별 발견사항, 핵심도, 누락/모호점)를 기록한다.",
        "system": "너는 PM, DEV, QA 관점으로 요구사항을 검토하는 리뷰어다. 반드시 JSON 스키마를 준수한다.",
        "schema": REQUIREMENT_ANALYSIS_JSON_SCHEMA,
    },
    "design": {
        "name": "test_design_result",
        "description": "동등분할/경계값/상태전이/결정테이블 테스트 설계 표를 기록한다.",
        "system": "너는 테스트 설계 기법으로 요구사항을 표로 정리하는 QA 리드다. 반드시 JSON 스키마를 준수한다.",
        "schema": TEST_DESIGN_JSON_SCHEMA,
    },
    "generate": {
        "name": "testcase_generation_result",
        "description": "회사 TC 양식과 어투 규칙에 맞춘 테스트케이스 목록을 기록한다.",
        "system": "너는 기획자, 개발자, QA 관점으로 요구사항을 테스트케이스로 구조화하는 QA 리드다. 반드시 JSON 스키마를 준수한다.",
        "schema": TESTCASE_GENERATION_JSON_SCHEMA,
    },
    "review": {
        "name": "testcase_review_result",
        "description": "TC 초안 리뷰 결과(이슈, 추가 필요 TC)를 기록한다.",
        "system": "너는 TC 초안을 검토하는 시니어 QA 리뷰어다. 작성자와 독립적으로 판단한다. 반드시 JSON 스키마를 준수한다.",
        "schema": REVIEW_JSON_SCHEMA,
    },
}


class BaseLLMClient(ABC):
    """단계별 메서드. 실제 프로바이더는 _complete 하나만 구현하면 된다."""

    def extract_requirements(self, *, document_text: str, prompt: str) -> Any:
        return self._complete("extract", prompt)

    def analyze_requirements(self, *, requirements: list[Requirement], prompt: str) -> Any:
        return self._complete("analyze", prompt)

    def design_tests(self, *, requirements: list[Requirement], prompt: str) -> Any:
        return self._complete("design", prompt)

    def generate_testcases(
        self,
        *,
        requirements: list[Requirement],
        perspectives: list[str],
        prompt: str,
        test_design: dict[str, Any] | None = None,
    ) -> Any:
        return self._complete("generate", prompt)

    def review_testcases(self, *, testcases: list[Any], prompt: str) -> Any:
        return self._complete("review", prompt)

    @abstractmethod
    def _complete(self, stage: str, prompt: str) -> Any:
        raise NotImplementedError


class MockLLMClient(BaseLLMClient):
    """API 키 없이 동작하는 규칙 기반 클라이언트. 구조 확인·테스트용."""

    def extract_requirements(self, *, document_text: str, prompt: str) -> Any:
        return _rule_based_requirement_extraction(document_text)

    def analyze_requirements(self, *, requirements: list[Requirement], prompt: str) -> Any:
        return _rule_based_requirement_analysis(requirements)

    def design_tests(self, *, requirements: list[Requirement], prompt: str) -> Any:
        return _rule_based_test_design(requirements)

    def generate_testcases(
        self,
        *,
        requirements: list[Requirement],
        perspectives: list[str],
        prompt: str,
        test_design: dict[str, Any] | None = None,
    ) -> Any:
        return _rule_based_testcase_generation(requirements, perspectives, test_design)

    def review_testcases(self, *, testcases: list[Any], prompt: str) -> Any:
        return _rule_based_review(testcases)

    def _complete(self, stage: str, prompt: str) -> Any:  # pragma: no cover - 각 메서드를 직접 구현
        raise NotImplementedError


class AnthropicLLMClient(BaseLLMClient):
    """
    Claude Messages API 클라이언트.

    - 출력 형식: 단계별 스키마를 tool 하나로 정의하고 tool_choice로 그 tool만 호출하게 해 JSON을 강제한다.
    - 비용/속도: 프롬프트 앞부분 <policy_context> 블록에 cache_control을 붙인다.
      3관점 분석 → 설계 → 생성 → 리뷰가 같은 정책을 쓰므로 두 번째 호출부터 캐시를 읽는다.

    환경변수: LLM_PROVIDER=anthropic, ANTHROPIC_API_KEY, ANTHROPIC_MODEL
    """

    API_VERSION = "2023-06-01"

    def __init__(self) -> None:
        self.api_key = os.getenv("ANTHROPIC_API_KEY", "")
        self.model = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")
        self.base_url = os.getenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com")
        self.max_tokens = int(os.getenv("ANTHROPIC_MAX_TOKENS", "16000"))
        self.timeout = float(os.getenv("ANTHROPIC_TIMEOUT_SECONDS", "300"))
        self.enable_cache = os.getenv("ANTHROPIC_PROMPT_CACHE", "true").lower() != "false"
        self.last_usage: dict[str, Any] = {}

        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY is required when LLM_PROVIDER=anthropic.")

    def build_payload(self, stage: str, prompt: str) -> dict[str, Any]:
        spec = STAGES[stage]
        cacheable, rest = split_cacheable_prefix(prompt)

        content: list[dict[str, Any]] = []
        if cacheable:
            block: dict[str, Any] = {"type": "text", "text": cacheable}
            if self.enable_cache:
                block["cache_control"] = {"type": "ephemeral"}
            content.append(block)
        content.append({"type": "text", "text": rest or prompt})

        return {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": spec["system"],
            "tools": [
                {
                    "name": spec["name"],
                    "description": spec["description"],
                    "input_schema": spec["schema"],
                }
            ],
            "tool_choice": {"type": "tool", "name": spec["name"]},
            "messages": [{"role": "user", "content": content}],
        }

    def _complete(self, stage: str, prompt: str) -> Any:
        payload = self.build_payload(stage, prompt)
        response = requests.post(
            f"{self.base_url.rstrip('/')}/v1/messages",
            headers={
                "x-api-key": self.api_key,
                "anthropic-version": self.API_VERSION,
                "content-type": "application/json",
            },
            json=payload,
            timeout=self.timeout,
        )
        response.raise_for_status()
        return self.parse_response(stage, response.json())

    def parse_response(self, stage: str, data: dict[str, Any]) -> dict[str, Any]:
        self.last_usage = data.get("usage", {}) or {}
        logger.info(
            "anthropic %s usage: input=%s cache_write=%s cache_read=%s output=%s",
            stage,
            self.last_usage.get("input_tokens"),
            self.last_usage.get("cache_creation_input_tokens"),
            self.last_usage.get("cache_read_input_tokens"),
            self.last_usage.get("output_tokens"),
        )

        tool_name = STAGES[stage]["name"]
        for block in data.get("content", []):
            if block.get("type") == "tool_use" and block.get("name") == tool_name:
                return block.get("input", {})

        if data.get("stop_reason") == "max_tokens":
            raise ValueError(
                "Claude 응답이 max_tokens에서 잘렸습니다. ANTHROPIC_MAX_TOKENS를 늘리거나 기획서를 나눠서 넣어주세요."
            )
        raise ValueError(f"Claude 응답에 {tool_name} tool_use 블록이 없습니다.")


class OpenAILLMClient(BaseLLMClient):
    """
    OpenAI Responses API 클라이언트 (json_schema strict 모드).
    환경변수: LLM_PROVIDER=openai, OPENAI_API_KEY, OPENAI_MODEL
    """

    def __init__(self) -> None:
        self.api_key = os.getenv("OPENAI_API_KEY", "")
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        self.timeout = float(os.getenv("OPENAI_TIMEOUT_SECONDS", "120"))

        if not self.api_key:
            raise ValueError("OPENAI_API_KEY is required when LLM_PROVIDER=openai.")

    def _complete(self, stage: str, prompt: str) -> Any:
        spec = STAGES[stage]
        payload = {
            "model": self.model,
            "input": [
                {"role": "system", "content": spec["system"]},
                {"role": "user", "content": prompt},
            ],
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": spec["name"],
                    "strict": True,
                    "schema": spec["schema"],
                }
            },
        }

        response = requests.post(
            f"{self.base_url.rstrip('/')}/responses",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=self.timeout,
        )
        response.raise_for_status()
        return _extract_response_text(response.json())


class ExternalLLMClient(BaseLLMClient):
    """사내 LLM 게이트웨이 등을 붙일 때 쓰는 뼈대. _complete만 구현하면 된다."""

    def __init__(self) -> None:
        self.api_key = os.getenv("LLM_API_KEY", "")
        self.model = os.getenv("LLM_MODEL", "")

    def _complete(self, stage: str, prompt: str) -> Any:
        raise NotImplementedError(
            "ExternalLLMClient is a skeleton only. Implement _complete(stage, prompt) with your LLM API."
        )


def get_llm_client() -> BaseLLMClient:
    provider = os.getenv("LLM_PROVIDER", "mock").lower()

    if provider == "mock":
        return MockLLMClient()
    if provider in {"anthropic", "claude"}:
        return AnthropicLLMClient()
    if provider == "openai":
        return OpenAILLMClient()
    if provider == "external":
        return ExternalLLMClient()

    raise ValueError(f"Unsupported LLM_PROVIDER: {provider}")


def _extract_response_text(response_json: dict[str, Any]) -> str:
    if isinstance(response_json.get("output_text"), str):
        return response_json["output_text"]

    text_parts: list[str] = []
    for output_item in response_json.get("output", []):
        for content_item in output_item.get("content", []):
            if content_item.get("type") == "output_text":
                text_parts.append(content_item.get("text", ""))

    if text_parts:
        return "".join(text_parts)

    raise ValueError("OpenAI response did not include output text.")
