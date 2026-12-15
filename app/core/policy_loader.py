from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]
POLICY_DIR = BASE_DIR / "docs" / "policies"

GLOBAL_POLICY_FILES = [
    POLICY_DIR / "global" / "qa_policy.md",
    POLICY_DIR / "global" / "focus_policy.md",
    POLICY_DIR / "global" / "testcase_style_guide.md",
    POLICY_DIR / "global" / "defect_policy.md",
    POLICY_DIR / "global" / "release_checklist.md",
    POLICY_DIR / "global" / "qa_question_checklist.md",
]

DOMAIN_POLICY_FILES = [
    POLICY_DIR / "domain" / "domain_terms.md",
]

# 도메인/기능 정책은 파일 상단의 `keywords:` 줄로 매칭한다.
# 예) keywords: 쿠폰, coupon, 할인
# 기획서·요구사항·Figma context에 키워드가 하나라도 있으면 해당 정책을 주입한다.
KEYWORD_POLICY_DIRS = [
    POLICY_DIR / "domain",
    POLICY_DIR / "feature",
]


@dataclass(frozen=True)
class PolicyContext:
    text: str
    loaded_files: list[str]


def load_policy_context(*context_hints: str) -> PolicyContext:
    """Load global policies, shared terms, and keyword-matched domain/feature policies."""
    hint_text = "\n".join(hint for hint in context_hints if hint).lower()

    selected_files: list[Path] = []
    selected_files.extend(GLOBAL_POLICY_FILES)
    selected_files.extend(DOMAIN_POLICY_FILES)

    for path, keywords in _collect_keyword_policies().items():
        if any(keyword.lower() in hint_text for keyword in keywords):
            selected_files.append(path)

    existing_files = _dedupe_existing_files(selected_files)
    sections = [_format_policy_file(path) for path in existing_files]

    return PolicyContext(
        text="\n\n".join(section for section in sections if section),
        loaded_files=[_relative_policy_path(path) for path in existing_files],
    )


def _collect_keyword_policies() -> dict[Path, list[str]]:
    policies: dict[Path, list[str]] = {}

    for directory in KEYWORD_POLICY_DIRS:
        if not directory.exists():
            continue
        for path in sorted(directory.glob("*.md")):
            keywords = _read_keywords(path)
            if keywords:
                policies[path] = keywords

    return policies


def _read_keywords(path: Path) -> list[str]:
    for line in path.read_text(encoding="utf-8").splitlines()[:10]:
        if line.lower().startswith("keywords:"):
            return [item.strip() for item in line.split(":", 1)[1].split(",") if item.strip()]
    return []


def _dedupe_existing_files(paths: list[Path]) -> list[Path]:
    seen: set[Path] = set()
    result: list[Path] = []

    for path in paths:
        resolved = path.resolve()
        if resolved in seen or not path.exists():
            continue
        seen.add(resolved)
        result.append(path)

    return result


def _format_policy_file(path: Path) -> str:
    content = path.read_text(encoding="utf-8").strip()
    if not content:
        return ""

    return f"[Policy: {_relative_policy_path(path)}]\n{content}"


def _relative_policy_path(path: Path) -> str:
    return str(path.relative_to(BASE_DIR))
