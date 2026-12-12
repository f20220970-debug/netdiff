import subprocess
import sys
from pathlib import Path

import pytest

from netdiff.bisect import bisect

pytestmark = pytest.mark.skipif(subprocess.run(["git", "--version"], capture_output=True).returncode != 0,
                                reason="git not installed")

NET = "rc\nV1 in 0 1\nR1 in out {r1}\nC1 out 0 1u\nR2 out 0 {r2}\n.end\n"
BREAK_AT = 21   # the 21st change to the netlist pushes r2 past the spec


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "t")
    (tmp_path / "notes.txt").write_text("start\n")
    (tmp_path / "rc.cir").write_text(NET.format(r1="1k", r2="1k"))
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "initial")
    for i in range(1, 33):
        # One unrelated commit between every netlist change.
        (tmp_path / "notes.txt").write_text(f"note {i}\n")
        git(tmp_path, "commit", "-qam", f"notes {i}")
        r2 = f"{1 + (i >= BREAK_AT) * 9}k"
        (tmp_path / "rc.cir").write_text(NET.format(r1=f"{1 + i / 100:.2f}k", r2=r2))
        git(tmp_path, "commit", "-qam", f"tune r1, change {i}")
    return tmp_path


def test_bisect_finds_first_bad_commit_in_log2_steps(repo):
    first = git(repo, "rev-list", "--max-parents=0", "HEAD").strip()
    res = bisect("rc.cir", first, "HEAD", "", cwd=str(repo), checker=lambda text: "R2 out 0 1k" in text)
    msg = git(repo, "log", "-1", "--format=%s", res.first_bad).strip()
    assert msg == f"tune r1, change {BREAK_AT}"
    assert res.candidates == 32 and len(res.tested) == 5       # log2(32); plain git bisect walks 64 commits


def test_bisect_with_shell_check(repo):
    first = git(repo, "rev-list", "--max-parents=0", "HEAD").strip()
    check = f'"{sys.executable}" -c "import sys; sys.exit(0 if \'R2 out 0 1k\' in open(sys.argv[1]).read() else 1)" {{file}}'
    res = bisect("rc.cir", first, "HEAD", check, cwd=str(repo))
    assert git(repo, "log", "-1", "--format=%s", res.first_bad).strip() == f"tune r1, change {BREAK_AT}"


def test_git_diff_driver(repo):
    root = Path(__file__).resolve().parents[1]
    git(repo, "config", "diff.netdiff.command", f'"{sys.executable}" -m netdiff git-diff')
    (repo / ".gitattributes").write_text("*.cir diff=netdiff\n")
    env_path = str(root)
    out = subprocess.run(["git", "diff", "HEAD~2", "HEAD", "--", "rc.cir"], cwd=repo, capture_output=True, text=True,
                         env={**__import__("os").environ, "PYTHONPATH": env_path}).stdout
    assert "netdiff rc.cir" in out and "R1: 1.31k -> 1.32k" in out
