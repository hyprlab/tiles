"""The repository tooling: the commit-msg hook, the documentation check and the release notes.
These rules are what keep the history clean, so they are tested like code."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
HOOK = ROOT / "tools" / "git-hooks" / "commit-msg"


def hook(tmp_path, message: str) -> int:
    msg = tmp_path / "msg"
    msg.write_text(message, encoding="utf-8")
    return subprocess.run([sys.executable, str(HOOK), str(msg)], capture_output=True).returncode


@pytest.mark.parametrize(
    "message",
    [
        "feat(auth): add a sign-in throttle",
        "fix(db): keep deleted records deleted (#12)",
        "feat(auth): OAuth sign-in for Google",
        "chore(release): 1.4.0",
        "feat(api)!: rename the items endpoint",
        "docs: explain the backup command\n\nA paragraph on one line, explaining why.",
        "fix: credit a person\n\nCo-Authored-By: Jane Doe <1+jane@users.noreply.github.com>",
        'Revert "feat: something"',
    ],
)
def test_commit_messages_accepted(tmp_path, message):
    assert hook(tmp_path, message) == 0


@pytest.mark.parametrize(
    "message",
    [
        "Add a sign-in throttle",
        "feat(auth): Add a sign-in throttle",
        "feat(auth): add a sign-in throttle.",
        "feat: " + "x" * 80,
        "fix: thing\n\nCo-Authored-By: Claude <noreply@anthropic.com>",
        "fix: thing\n\nGenerated with Claude Code",
        "fix: thing\n\nClaude-Session: abc",
        "fix: thing — with a dash",
        "fix: thing\n\n" + "word " * 101,
        "fix: thing\nA body with no blank line before it.",
        "Merge branch 'x'\n\nCo-Authored-By: Claude <noreply@anthropic.com>",
    ],
)
def test_commit_messages_refused(tmp_path, message):
    assert hook(tmp_path, message) == 1


def test_documentation_check_passes():
    result = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "check-docs.py")], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr


def test_a_patch_compares_from_the_series_before_its_own(tmp_path):
    """The Releases page keeps the newest of each X.Y, so a patch's compare link
    starts from the last release of the series before, whose tag stays."""
    (tmp_path / "tools").mkdir()
    script = tmp_path / "tools" / "release-notes.sh"
    script.write_bytes((ROOT / "tools" / "release-notes.sh").read_bytes())
    script.chmod(0o755)
    (tmp_path / "CHANGELOG.md").write_text("# Changelog\n\n## [1.1.2] - 2026-12-18\n\n### Fixed\n- A fix\n")

    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)

    git("init", "-q")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Test")
    git("remote", "add", "origin", "https://github.com/example/app.git")
    for version in ("1.0.0", "1.1.0", "1.1.1", "1.1.2"):
        git("commit", "-q", "--allow-empty", "-m", f"chore(release): {version}")
        git("tag", f"v{version}")
    git("tag", "-d", "v1.1.0")  # trimmed, as the Releases page does

    def run(*args):
        return subprocess.run(
            [str(script), *args], cwd=tmp_path, capture_output=True, text=True, check=True
        ).stdout

    assert run("--base", "1.1.2").strip() == "v1.0.0"
    assert "compare/v1.0.0...v1.1.2" in run("1.1.2")
