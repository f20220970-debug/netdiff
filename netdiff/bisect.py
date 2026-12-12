"""Find the commit that broke a netlist.

Like `git bisect`, but it only visits commits that changed the netlist
file, and it never checks out the working tree: each candidate version
is written to a temp file and handed to the check command. The check
exits 0 for good and non-zero for bad.
"""
import os
import shlex
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from .gitutil import commits_touching, show


@dataclass
class BisectResult:
    first_bad: str | None
    tested: list[tuple[str, bool]] = field(default_factory=list)   # (commit, good?)
    candidates: int = 0


def run_check(check: str, content: str, suffix: str = ".cir", timeout_s: float = 300) -> bool:
    fd, path = tempfile.mkstemp(suffix=suffix)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        cmd = check.replace("{file}", shlex.quote(path) if os.name != "nt" else f'"{path}"')
        p = subprocess.run(cmd, shell=True, capture_output=True, timeout=timeout_s)
        return p.returncode == 0
    finally:
        os.unlink(path)


def bisect(path: str, good: str, bad: str, check: str, cwd: str = ".", checker=None) -> BisectResult:
    """Binary search over the commits that touched `path` between good and bad.

    Invariant: everything at or before `lo` is good and `hi` is bad. Each
    step tests the middle commit, so n candidates need about log2(n) checks.
    """
    checker = checker or (lambda content: run_check(check, content, Path(path).suffix or ".cir"))
    commits = commits_touching(path, good, bad, cwd)
    res = BisectResult(None, candidates=len(commits))
    if not commits:
        return res
    lo, hi = -1, len(commits) - 1          # index -1 stands for `good` itself
    while hi - lo > 1:
        mid = (lo + hi) // 2
        ok = checker(show(commits[mid], path, cwd))
        res.tested.append((commits[mid], ok))
        if ok:
            lo = mid
        else:
            hi = mid
    res.first_bad = commits[hi]
    return res
