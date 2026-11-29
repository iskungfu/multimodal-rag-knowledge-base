import json
import subprocess

import pytest

from scripts.evidence import run_evidence


def repository(tmp_path, check_source):
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    (root / "scripts/check.py").write_text(check_source, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=Tooling Test", "-c", "user.email=tooling@example.invalid",
                    "commit", "-qm", "fixture"], cwd=root, check=True)
    return root


def test_report_contains_log_scope_and_stable_source_but_no_ci_claim(tmp_path):
    root = repository(tmp_path, "print('离线检查输出')\n")
    output = tmp_path / "evidence"
    report = run_evidence(output, root=root, base="HEAD")
    assert report["passed"]
    assert report["github_ci"] == "not_checked"
    assert report["provenance"]["source_unchanged"]
    assert "离线检查输出" in (output / "check.log").read_text(encoding="utf-8")
    assert json.loads((output / "report.json").read_text(encoding="utf-8")) == report
    assert json.loads((output / "review-scope.json").read_text(encoding="utf-8"))["has_changes"] is False


def test_failure_keeps_log_and_never_runs_screenshots(tmp_path):
    root = repository(tmp_path, "print('failure evidence')\nraise SystemExit(7)\n")
    output = tmp_path / "failed"
    report = run_evidence(output, root=root, base="HEAD", screenshots=True)
    assert not report["passed"]
    assert [step["exit_code"] for step in report["steps"]] == [7]
    assert "failure evidence" in (output / "check.log").read_text(encoding="utf-8")
    assert not (output / "screenshots").exists()


def test_source_change_invalidates_a_successful_check(tmp_path):
    root = repository(tmp_path, "from pathlib import Path\nPath('scripts/changed.py').write_text('pass')\n")
    report = run_evidence(tmp_path / "changed", root=root, base="HEAD")
    assert report["steps"][0]["exit_code"] == 0
    assert not report["passed"]
    assert report["provenance"]["changed_files"] == ["scripts/changed.py"]


def test_existing_evidence_is_never_overwritten(tmp_path):
    root = repository(tmp_path, "print('ok')\n")
    output = tmp_path / "existing"
    output.mkdir()
    previous = output / "report.json"
    previous.write_text('previous evidence', encoding="utf-8")
    with pytest.raises(FileExistsError):
        run_evidence(output, root=root, base="HEAD")
    assert previous.read_text(encoding="utf-8") == 'previous evidence'


def test_missing_base_preserves_failed_report_without_running_checks(tmp_path):
    root = repository(tmp_path, "print('must not run')\n")
    output = tmp_path / "missing"
    report = run_evidence(output, root=root, base="missing-base")
    assert not report["passed"]
    assert report["steps"] == []
    assert not (output / "check.log").exists()
    assert (output / "report.json").is_file()
