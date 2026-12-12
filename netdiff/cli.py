"""netdiff OLD NEW | git-diff ... | install | log FILE | bisect FILE --good --bad --check"""
import argparse
import sys
from pathlib import Path

from .bisect import bisect
from .diff import diff
from .gitutil import GitError, git, show, subject
from .parse import parse

ATTR_LINES = ["*.cir diff=netdiff", "*.sp diff=netdiff", "*.spi diff=netdiff", "*.net diff=netdiff"]


def _print_diff(old_text: str, new_text: str, header: str | None = None) -> int:
    changes = diff(parse(old_text or "\n"), parse(new_text or "\n"))
    if header:
        print(header)
    if not changes:
        print("  no circuit changes (formatting, comments or order only)")
    for c in changes:
        print(f"  {c}")
    return 1 if changes else 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # git calls an external diff driver with 7 positional args.
    if argv and argv[0] == "git-diff":
        path, old_file, _, _, new_file, _, _ = argv[1:8]
        read = lambda f: "" if f == "/dev/null" else Path(f).read_text(encoding="utf-8", errors="replace")
        _print_diff(read(old_file), read(new_file), f"netdiff {path}")
        return 0

    ap = argparse.ArgumentParser(prog="netdiff")
    sub = ap.add_subparsers(dest="cmd")
    d = sub.add_parser("show", help="diff two netlist files"); d.add_argument("old"); d.add_argument("new")
    i = sub.add_parser("install", help="register netdiff as git's diff driver for netlists")
    i.add_argument("--global", dest="glob", action="store_true")
    lg = sub.add_parser("log", help="semantic change log of one netlist"); lg.add_argument("file")
    lg.add_argument("-n", type=int, default=20)
    b = sub.add_parser("bisect", help="find the commit that broke a netlist")
    b.add_argument("file"); b.add_argument("--good", required=True); b.add_argument("--bad", default="HEAD")
    b.add_argument("--check", required=True, help="command; {file} is replaced, exit 0 means good")
    if argv and argv[0] not in {"show", "install", "log", "bisect", "-h", "--help"}:
        argv = ["show", *argv]
    args = ap.parse_args(argv)

    try:
        if args.cmd == "show":
            r = lambda p: Path(p).read_text(encoding="utf-8", errors="replace")
            return _print_diff(r(args.old), r(args.new))
        if args.cmd == "install":
            scope = ["--global"] if args.glob else []
            git("config", *scope, "diff.netdiff.command", "netdiff git-diff")
            if not args.glob:
                attrs = Path(".gitattributes")
                existing = attrs.read_text().splitlines() if attrs.exists() else []
                attrs.write_text("\n".join(existing + [l for l in ATTR_LINES if l not in existing]) + "\n")
            print("netdiff is now git's diff driver for .cir, .sp, .spi and .net files")
            return 0
        if args.cmd == "log":
            revs = git("log", f"-{args.n}", "--format=%H", "--", args.file).split()
            for rev in revs:
                _print_diff(show(f"{rev}^", args.file), show(rev, args.file), subject(rev))
            return 0
        if args.cmd == "bisect":
            res = bisect(args.file, args.good, args.bad, args.check)
            print(f"{res.candidates} commits changed {args.file}; tested {len(res.tested)}")
            for rev, ok in res.tested:
                print(f"  {'good' if ok else 'bad '}  {subject(rev)}")
            if res.first_bad is None:
                print("nothing to bisect")
                return 1
            print(f"\nfirst bad commit: {subject(res.first_bad)}")
            _print_diff(show(f"{res.first_bad}^", args.file), show(res.first_bad, args.file))
            return 0
    except GitError as e:
        print(f"netdiff: {e}", file=sys.stderr)
        return 2
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
