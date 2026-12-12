"""Semantic netlist diff.

Order of detection matters:
1. Net renames. If every terminal that was on net 'a' is now on net 'b',
   'a' no longer exists and 'b' did not exist before, that is one rename,
   not a rewire of every element touching it.
2. Element renames. A removed and an added element with the same type,
   nodes, value and parameters are the same part with a new name.
3. Everything else, element by element: value, parameter and wiring
   changes, then whole additions and removals, then dot-command changes.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass

from .parse import Element, Netlist, pretty

ORDER = ["net_renamed", "renamed", "value", "param", "rewired", "type", "added", "removed", "command_added",
         "command_removed"]


@dataclass(frozen=True)
class Change:
    kind: str
    subject: str
    text: str

    def __str__(self):
        return self.text


def _show(value: str) -> str:
    """Canonical values are stored as float reprs; print them with SI suffixes."""
    out = []
    for tok in value.split():
        try:
            out.append(pretty(float(tok)))
        except ValueError:
            out.append(tok)
    return " ".join(out)


def _nodes(net: Netlist) -> set[str]:
    return {n for e in net.elements.values() for n in e.nodes}


def detect_net_renames(old: Netlist, new: Netlist) -> dict[str, str]:
    votes: dict[str, Counter] = defaultdict(Counter)
    for k, a in old.elements.items():
        b = new.elements.get(k)
        if b is None or b.kind != a.kind or len(a.nodes) != len(b.nodes):
            continue
        for x, y in zip(a.nodes, b.nodes):
            votes[x][y] += 1
    old_nodes, new_nodes = _nodes(old), _nodes(new)
    renames = {}
    for x, c in votes.items():
        if len(c) != 1:
            continue                       # net 'x' split across several nets: not a rename
        (y, _), = c.items()
        if x != y and x not in new_nodes and y not in old_nodes:
            renames[x] = y
    # A rename target must be claimed by one source only.
    dup = {y for y, n in Counter(renames.values()).items() if n > 1}
    return {x: y for x, y in renames.items() if y not in dup}


def _apply(el: Element, renames: dict[str, str]) -> Element:
    return Element(el.name, el.kind, tuple(renames.get(n, n) for n in el.nodes), el.value, el.params, el.line)


def diff(old: Netlist, new: Netlist) -> list[Change]:
    changes: list[Change] = []
    renames = detect_net_renames(old, new)
    for x, y in sorted(renames.items()):
        changes.append(Change("net_renamed", x, f"net {x} renamed to {y}"))
    olds = {k: _apply(e, renames) for k, e in old.elements.items()}
    news = dict(new.elements)

    removed = {k: e for k, e in olds.items() if k not in news}
    added = {k: e for k, e in news.items() if k not in olds}
    for rk, r in sorted(removed.items()):
        sig = (r.kind, r.nodes, r.value, r.params)
        match = next((ak for ak, a in sorted(added.items()) if (a.kind, a.nodes, a.value, a.params) == sig), None)
        if match:
            changes.append(Change("renamed", r.name, f"{r.name} renamed to {added[match].name}"))
            del added[match]
            olds.pop(rk)
            news.pop(match)

    for k in sorted(set(olds) & set(news)):
        a, b = olds[k], news[k]
        if a.kind != b.kind:
            changes.append(Change("type", b.name, f"{b.name}: type {a.kind} -> {b.kind}"))
            continue
        if a.value != b.value:
            changes.append(Change("value", b.name, f"{b.name}: {_show(a.value) or '(none)'} -> {_show(b.value) or '(none)'}"))
        pa, pb = dict(a.params), dict(b.params)
        for p in sorted(set(pa) | set(pb)):
            if pa.get(p) != pb.get(p):
                va = _show(pa[p]) if p in pa else "(unset)"
                vb = _show(pb[p]) if p in pb else "(unset)"
                changes.append(Change("param", b.name, f"{b.name}: {p} {va} -> {vb}"))
        if a.nodes != b.nodes:
            moved = [f"{x}->{y}" for x, y in zip(a.nodes, b.nodes) if x != y]
            changes.append(Change("rewired", b.name, f"{b.name}: rewired {', '.join(moved)}"))

    for k, e in sorted(news.items()):
        if k not in olds:
            changes.append(Change("added", e.name, f"+ {e.name} {' '.join(e.nodes)} {_show(e.value)}".rstrip()))
    for k, e in sorted(olds.items()):
        if k not in news:
            changes.append(Change("removed", e.name, f"- {e.name} {' '.join(e.nodes)} {_show(e.value)}".rstrip()))

    oc, nc = Counter(old.commands), Counter(new.commands)
    for c in sorted((nc - oc).elements()):
        changes.append(Change("command_added", c, f"+ {_show(c)}"))
    for c in sorted((oc - nc).elements()):
        changes.append(Change("command_removed", c, f"- {_show(c)}"))
    return sorted(changes, key=lambda c: (ORDER.index(c.kind), c.subject.lower()))
