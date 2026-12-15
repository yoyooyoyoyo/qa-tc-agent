import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SAMPLE_SPEC = ROOT / "samples" / "specs" / "coupon_download_spec.md"


@pytest.fixture(autouse=True)
def mock_provider(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.setenv("ENABLE_LLM_REVIEW", "true")
    for key in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "NOTION_TOKEN", "ASANA_ACCESS_TOKEN", "FIGMA_ACCESS_TOKEN"):
        monkeypatch.delenv(key, raising=False)


@pytest.fixture
def sample_spec() -> str:
    return SAMPLE_SPEC.read_text(encoding="utf-8")
