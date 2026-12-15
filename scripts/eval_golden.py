"""골든셋 평가: 샘플 기획서로 파이프라인을 돌리고, QA가 미리 뽑아둔 필수 검증 포인트를 몇 개 커버하는지 잰다.

프롬프트·정책·모델을 바꿨을 때 결과가 좋아졌는지 감으로 판단하지 않고 같은 기준으로 비교하기 위한 스크립트다.

  LLM_PROVIDER=mock      python scripts/eval_golden.py
  LLM_PROVIDER=anthropic python scripts/eval_golden.py --min-recall 0.8
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from dotenv import load_dotenv  # noqa: E402

from app.core.pipeline import run_pipeline  # noqa: E402
from app.schemas.testcase import TestCase  # noqa: E402

DEFAULT_GOLDEN = BASE_DIR / "samples" / "golden" / "coupon_download_golden.json"


def tc_text(tc: TestCase) -> str:
    return " ".join([tc.title, " ".join(tc.preconditions), " ".join(tc.steps), tc.expected_result, tc.notes])


def evaluate(golden: dict, testcases: list[TestCase]) -> list[dict]:
    rows = []
    for item in golden["must_cover"]:
        hits = [
            tc.testcase_id
            for tc in testcases
            if any(all(keyword in tc_text(tc) for keyword in group) for group in item["match"])
        ]
        rows.append({"id": item["id"], "description": item["description"], "hits": hits})
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--golden", type=Path, default=DEFAULT_GOLDEN)
    parser.add_argument("--min-recall", type=float, default=0.0, help="이 값보다 낮으면 exit 1 (CI용)")
    parser.add_argument("--json", type=Path, help="결과를 JSON으로 저장")
    args = parser.parse_args()

    load_dotenv(BASE_DIR / ".env")
    golden = json.loads(args.golden.read_text(encoding="utf-8"))
    spec = (BASE_DIR / golden["spec"]).read_text(encoding="utf-8")
    result = run_pipeline(spec, run_review=False)
    rows = evaluate(golden, result.testcases)

    covered = sum(1 for row in rows if row["hits"])
    recall = covered / len(rows) if rows else 0.0

    print(f"provider={os.getenv('LLM_PROVIDER', 'mock')}  TC={len(result.testcases)}  coverage={result.coverage.coverage_rate:.0%}")
    print(f"golden recall = {covered}/{len(rows)} ({recall:.0%})\n")
    for row in rows:
        mark = "✓" if row["hits"] else "✗"
        sample = ", ".join(row["hits"][:3]) + (" …" if len(row["hits"]) > 3 else "")
        print(f" {mark} {row['id']} {row['description']}  {sample}")

    if args.json:
        args.json.write_text(
            json.dumps({"recall": recall, "testcase_count": len(result.testcases), "items": rows}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return 0 if recall >= args.min_recall else 1


if __name__ == "__main__":
    sys.exit(main())
