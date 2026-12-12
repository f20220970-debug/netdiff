"""Thin wrappers over the git CLI."""
import subprocess


class GitError(RuntimeError):
    pass


def git(*args: str, cwd: str = ".") -> str:
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if p.returncode != 0:
        raise GitError(f"git {' '.join(args)}: {p.stderr.strip()}")
    return p.stdout


def show(rev: str, path: str, cwd: str = ".") -> str:
    """File content at a revision, or '' if it did not exist there."""
    try:
        return git("show", f"{rev}:{path}", cwd=cwd)
    except GitError:
        return ""


def commits_touching(path: str, good: str, bad: str, cwd: str = ".") -> list[str]:
    """Commits after `good` up to and including `bad` that changed `path`, oldest first."""
    out = git("rev-list", "--reverse", "--ancestry-path", f"{good}..{bad}", "--", path, cwd=cwd)
    return out.split()


def subject(rev: str, cwd: str = ".") -> str:
    return git("log", "-1", "--format=%h %s", rev, cwd=cwd).strip()
