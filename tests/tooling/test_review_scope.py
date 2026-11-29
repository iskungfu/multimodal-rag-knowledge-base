import json
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.review_scope import collect_scope


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root).decode().strip()


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.name", "Tooling Test")
    git(tmp_path, "config", "user.email", "tooling@example.invalid")
    (tmp_path / "tracked.txt").write_text("base\n", encoding="utf-8")
    (tmp_path / ".gitignore").write_text(".env\n", encoding="utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "base")
    return tmp_path


def test_empty_commit_diff_still_lists_all_worktree_layers(repo):
    (repo / "tracked.txt").write_text("staged\n", encoding="utf-8")
    git(repo, "add", "tracked.txt")
    (repo / "tracked.txt").write_text("unstaged\n", encoding="utf-8")
    (repo / "中文 new.txt").write_text("new\n", encoding="utf-8")
    (repo / ".env").write_text("PRIVATE=value\n", encoding="utf-8")
    scope = collect_scope(repo, "HEAD")
    assert scope["has_changes"] and scope["dirty"] and scope["warnings"]
    assert scope["layers"]["committed"] == []
    assert scope["layers"]["staged"] == [{"status": "M", "path": "tracked.txt"}]
    assert scope["layers"]["unstaged"] == [{"status": "M", "path": "tracked.txt"}]
    assert scope["layers"]["untracked"] == [{"status": "?", "path": "中文 new.txt"}]
    assert scope["review_files"] == ["tracked.txt", "中文 new.txt"]
    assert "PRIVATE" not in json.dumps(scope)


def test_merge_base_excludes_upstream_changes_and_exact_mode_is_explicit(repo):
    baseline = git(repo, "rev-parse", "HEAD")
    git(repo, "checkout", "-qb", "target")
    (repo / "upstream.txt").write_text("upstream\n", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "upstream")
    git(repo, "checkout", "-qb", "feature", baseline)
    git(repo, "mv", "tracked.txt", "renamed 中文.txt")
    git(repo, "commit", "-qm", "rename")
    scope = collect_scope(repo, "target")
    assert scope["baseline"] == baseline
    assert scope["review_files"] == ["renamed 中文.txt", "tracked.txt"]
    assert {item["status"] for item in scope["layers"]["committed"]} == {"A", "D"}
    assert not scope["dirty"]
    exact = collect_scope(repo, "target", exact=True)
    assert exact["baseline"] == git(repo, "rev-parse", "target")
    assert "upstream.txt" in exact["review_files"]


def test_clean_repository_reports_no_changes(repo):
    scope = collect_scope(repo, "HEAD")
    assert not scope["has_changes"]
    assert not scope["dirty"]
    assert scope["warnings"] == []


def test_missing_base_fails_instead_of_emitting_an_empty_review(repo):
    script = Path(__file__).resolve().parents[2] / "scripts/review_scope.py"
    result = subprocess.run([sys.executable, str(script), "--base", "missing-review-base"],
                            cwd=repo, capture_output=True)
    assert result.returncode == 2
    assert b'"has_changes"' not in result.stdout
