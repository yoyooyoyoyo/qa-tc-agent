"""TC 어투 검사 CLI.

사용법
  python scripts/lint_tc_style.py                       # scripts/generate_*_tc_excel.py, docs/testcases/*.xlsx 전체
  python scripts/lint_tc_style.py docs/testcases/a.xlsx  # 지정 파일만
  python scripts/lint_tc_style.py --hook                 # Claude Code PostToolUse hook (stdin JSON)

hook 모드에서는 방금 저장한 파일이 TC 파일일 때만 검사하고, 위반이 있으면 exit 2 + stderr로
Claude에게 알려준다. Claude는 그 메시지를 보고 바로 고친다.
"""
from __future__ import annotations

import argparse
import json
import runpy
import sys
from fnmatch import fnmatch
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app.core.style_lint import LintIssue, lint_testcase_fields  # noqa: E402

TC_SCRIPT_GLOB = "generate_*tc_excel.py"
TC_XLSX_GLOB = "*.xlsx"
TEMPLATE_SHEETS = ["Web", "App", "Cms"]
DATA_START_ROW = 11


def lint_script(path: Path) -> list[tuple[str, LintIssue]]:
    """generate_*_tc_excel.py의 TCS 튜플 (no, priority, title, d1~d4, pre, step, result, comment)."""
    module = runpy.run_path(str(path), run_name="lint_tc_style")
    findings: list[tuple[str, LintIssue]] = []
    for key, value in module.items():
        if not key.startswith("TCS") or not isinstance(value, list):
            continue
        for tc in value:
            if not isinstance(tc, tuple) or len(tc) < 10:
                continue
            no, _priority, title, *_depths, pre, step, result = tc[:10]
            for issue in lint_testcase_fields(title=title, steps=step, expected_result=result, preconditions=pre):
                findings.append((f"{key}#{no}", issue))
    return findings


def lint_xlsx(path: Path) -> list[tuple[str, LintIssue]]:
    from openpyxl import load_workbook

    from app.core.exporter import detect_layout

    workbook = load_workbook(path)
    findings: list[tuple[str, LintIssue]] = []
    for sheet in TEMPLATE_SHEETS:
        if sheet not in workbook.sheetnames:
            continue
        ws = workbook[sheet]
        layout = detect_layout(ws, sheet)
        for r in range(DATA_START_ROW, ws.max_row + 1):
            def cell(key: str) -> str:
                col = layout.get(key)
                return str(ws.cell(row=r, column=col).value or "") if col else ""

            if not cell("title"):
                continue
            for issue in lint_testcase_fields(
                title=cell("title"),
                steps=cell("step"),
                expected_result=cell("result"),
                preconditions=cell("pre_condition"),
            ):
                findings.append((f"{sheet}#{cell('no')}", issue))
    return findings


def lint_path(path: Path) -> list[tuple[str, LintIssue]]:
    try:
        if path.suffix == ".py":
            return lint_script(path)
        if path.suffix == ".xlsx":
            return lint_xlsx(path)
    except ImportError as exc:  # hook이 venv 밖 python3로 돌 때 openpyxl이 없을 수 있음
        print(f"[lint_tc_style] {path.name} 검사 건너뜀: {exc} (pip install -r requirements.txt)", file=sys.stderr)
    return []


def is_tc_file(path: Path) -> bool:
    try:
        relative = path.resolve().relative_to(BASE_DIR)
    except ValueError:
        return False
    parts = relative.parts
    if parts[:1] == ("scripts",) and fnmatch(relative.name, TC_SCRIPT_GLOB):
        return True
    return parts[:2] == ("docs", "testcases") and fnmatch(relative.name, TC_XLSX_GLOB) and not relative.name.startswith("~$")


def default_targets() -> list[Path]:
    scripts = sorted((BASE_DIR / "scripts").glob(TC_SCRIPT_GLOB))
    sheets = sorted(p for p in (BASE_DIR / "docs" / "testcases").glob(TC_XLSX_GLOB) if not p.name.startswith("~$"))
    return scripts + sheets


def display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(BASE_DIR))
    except ValueError:
        return str(path)


def format_findings(path: Path, findings: list[tuple[str, LintIssue]]) -> str:
    lines = [f"{display(path)}: 어투 위반 {len(findings)}건"]
    lines += [f"  {where} {issue.field}: {issue.message} → {issue.text}" for where, issue in findings]
    return "\n".join(lines)


def run_hook() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    file_path = (payload.get("tool_input") or {}).get("file_path", "")
    if not file_path:
        return 0
    path = Path(file_path)
    if not is_tc_file(path) or not path.exists():
        return 0
    findings = lint_path(path)
    if not findings:
        return 0
    print(format_findings(path.resolve(), findings), file=sys.stderr)
    print("규칙: .claude/skills/testcase-writing-style/SKILL.md — 위 항목을 고쳐주세요.", file=sys.stderr)
    return 2


def main() -> int:
    parser = argparse.ArgumentParser(description="TC 어투 검사")
    parser.add_argument("paths", nargs="*", type=Path)
    parser.add_argument("--hook", action="store_true", help="Claude Code PostToolUse hook 모드")
    args = parser.parse_args()

    if args.hook:
        return run_hook()

    targets = [p.resolve() for p in args.paths] or default_targets()
    total = 0
    for path in targets:
        findings = lint_path(path)
        total += len(findings)
        print(format_findings(path, findings) if findings else f"{display(path)}: OK")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
