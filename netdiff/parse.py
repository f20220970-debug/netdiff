"""Netlist to a comparable model: elements keyed by name, values canonical.

Subcircuit bodies are flattened with an 'X.' style prefix ('inv/M1') so
a change inside a subcircuit is reported where it happened.
"""
import re
from dataclasses import dataclass, field

SUFFIX = {"t": 1e12, "g": 1e9, "meg": 1e6, "k": 1e3, "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15}
NUM = re.compile(r"^([-+]?\d*\.?\d+(?:e[-+]?\d+)?)(meg|[tgkmunpf])?([a-z]*)$", re.I)
TERMINALS = {"R": 2, "C": 2, "L": 2, "V": 2, "I": 2, "D": 2, "Q": 3, "M": 4, "E": 4, "G": 4, "F": 2, "H": 2}
GROUND = {"0", "gnd", "gnd!"}


def number(tok: str) -> float | None:
    m = NUM.match(tok)
    return float(m.group(1)) * SUFFIX.get((m.group(2) or "").lower(), 1.0) if m else None


def pretty(v: float) -> str:
    for s, f in (("meg", 1e6), ("k", 1e3), ("", 1.0), ("m", 1e-3), ("u", 1e-6), ("n", 1e-9), ("p", 1e-12), ("f", 1e-15)):
        if abs(v) >= f or (s == "f"):
            return f"{v / f:.4g}{s}"
    return f"{v:.4g}"


@dataclass(frozen=True)
class Element:
    name: str          # as written, scoped: "M1" or "inv/M1"
    kind: str
    nodes: tuple[str, ...]
    value: str         # canonical: number as repr, or the raw model/expression text
    params: tuple[tuple[str, str], ...] = ()
    line: int = 0

    @property
    def key(self) -> str:
        return self.name.lower()


@dataclass
class Netlist:
    elements: dict[str, Element] = field(default_factory=dict)   # key -> element
    commands: list[str] = field(default_factory=list)
    subckts: dict[str, list[str]] = field(default_factory=dict)  # name -> ports


def _canon_token(t: str) -> str:
    n = number(t)
    # 12 significant digits: 180n and 0.18u differ in the last float bit.
    return f"{n:.12g}" if n is not None else t.lower()


def parse(text: str) -> Netlist:
    net = Netlist()
    joined: list[tuple[int, str]] = []
    for i, raw in enumerate(text.splitlines()[1:], 2):
        s = raw.split(";")[0].split("$ ")[0].strip()
        if not s or s.startswith("*"):
            continue
        if s.startswith("+") and joined:
            joined[-1] = (joined[-1][0], joined[-1][1] + " " + s[1:].strip())
        else:
            joined.append((i, s))
    scope = ""
    for line_no, s in joined:
        toks = s.replace("(", " ").replace(")", " ").split()
        head = toks[0].lower()
        if head == ".subckt":
            scope = toks[1].lower()
            net.subckts[scope] = [t.lower() for t in toks[2:] if "=" not in t]
            continue
        if head == ".ends":
            scope = ""
            continue
        if head.startswith(".end"):
            break
        if head.startswith("."):
            net.commands.append(" ".join(_canon_token(t) for t in toks))
            continue
        kind = toks[0][0].upper()
        pos = [t for t in toks[1:] if "=" not in t]
        kv = tuple(sorted((k.lower(), _canon_token(v)) for k, v in (t.split("=", 1) for t in toks[1:] if "=" in t)))
        if kind == "X":
            nodes, value = pos[:-1], pos[-1].lower() if pos else ""
        else:
            n = TERMINALS.get(kind, 2)
            nodes, rest = pos[:n], pos[n:]
            value = " ".join(_canon_token(t) for t in rest)
        nodes = tuple("0" if x.lower() in GROUND else x.lower() for x in nodes)
        name = f"{scope}/{toks[0]}" if scope else toks[0]
        el = Element(name, kind, nodes, value, kv, line_no)
        net.elements[el.key] = el
    return net
