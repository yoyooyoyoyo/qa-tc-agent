from __future__ import annotations

import json
import re
from typing import Any


def parse_llm_output(raw_output: Any) -> Any:
    """dict/list는 그대로, 문자열이면 ```json 펜스를 벗기고 JSON으로 파싱한다."""
    if isinstance(raw_output, (dict, list)):
        return raw_output

    if isinstance(raw_output, str):
        text = raw_output.strip()
        text = re.sub(r"^```json\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"^```\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"LLM output is not valid JSON: {exc}") from exc

    raise ValueError("Unsupported LLM output format.")
