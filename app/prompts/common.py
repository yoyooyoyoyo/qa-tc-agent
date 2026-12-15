"""프롬프트 공통 규칙.

정책 컨텍스트는 모든 단계(3관점 분석 → 테스트 설계 → TC 생성 → 리뷰)에서 똑같이 들어간다.
그래서 항상 프롬프트 맨 앞 <policy_context> 블록에 둔다.
Anthropic 클라이언트는 이 블록을 잘라 prompt caching 대상으로 보내고,
같은 정책으로 여러 번 호출할 때 두 번째 호출부터는 캐시를 읽는다.
"""
from __future__ import annotations

POLICY_OPEN = "<policy_context>"
POLICY_CLOSE = "</policy_context>"


def policy_block(policy_context: str) -> str:
    body = policy_context.strip() or "제공된 정책 컨텍스트 없음"
    return f"{POLICY_OPEN}\n{body}\n{POLICY_CLOSE}"


def split_cacheable_prefix(prompt: str) -> tuple[str, str]:
    """프롬프트가 <policy_context> 블록으로 시작하면 (정책 블록, 나머지)로 나눈다."""
    stripped = prompt.lstrip()
    if not stripped.startswith(POLICY_OPEN) or POLICY_CLOSE not in stripped:
        return "", prompt

    end = stripped.index(POLICY_CLOSE) + len(POLICY_CLOSE)
    return stripped[:end], stripped[end:].lstrip()
