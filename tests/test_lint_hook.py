import importlib.util
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("lint_tc_style", ROOT / "scripts" / "lint_tc_style.py")
lint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lint)

BAD_SCRIPT = r'''
TCS = [
    (1, "High", "쿠폰이 노출되는지 확인한다", "기능", "", "", "", "로그인 상태\n쿠폰 보유", "1. 상세 화면에 진입한다.", "쿠폰이 노출된다.", ""),
]
'''


def run_hook(monkeypatch, file_path):
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"tool_input": {"file_path": str(file_path)}})))
    return lint.run_hook()


def test_hook_ignores_non_tc_files(monkeypatch):
    assert run_hook(monkeypatch, ROOT / "README.md") == 0


def test_hook_blocks_bad_tc_script(monkeypatch, tmp_path, capsys):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    target = scripts / "generate_sample_tc_excel.py"
    target.write_text(BAD_SCRIPT, encoding="utf-8")
    monkeypatch.setattr(lint, "BASE_DIR", tmp_path)

    assert run_hook(monkeypatch, target) == 2
    err = capsys.readouterr().err
    assert "Step" in err and "Result" in err and "Pre_Condition" in err


def test_example_script_passes():
    assert lint.lint_path(ROOT / "scripts" / "generate_tc_excel.py") == []
